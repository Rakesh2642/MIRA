use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};

use parking_lot::Mutex;
use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager};

use crate::backend::BackendManager;
use crate::security::{PermissionMode, PermissionStore};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum OverlayState {
    Idle,
    Listening,
    Thinking,
    ToolExecution,
    Speaking,
    WaitingForApproval,
    Interrupted,
    Error,
    Offline,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ShellSettings {
    pub api_base: String,
    pub start_hidden: bool,
    pub background_mode: bool,
    pub overlay_always_on_top: bool,
    pub overlay_x: Option<f64>,
    pub overlay_y: Option<f64>,
    pub listen_on_launch: bool,
}

impl Default for ShellSettings {
    fn default() -> Self {
        Self {
            api_base: "http://127.0.0.1:8000".into(),
            start_hidden: false,
            background_mode: true,
            overlay_always_on_top: true,
            overlay_x: None,
            overlay_y: None,
            listen_on_launch: false,
        }
    }
}

pub struct AppState {
    pub backend: BackendManager,
    pub permissions: Mutex<PermissionStore>,
    pub settings: Mutex<ShellSettings>,
    pub overlay_state: Mutex<OverlayState>,
    pub emergency_stopped: AtomicBool,
    pub listening: AtomicBool,
    pub data_dir: PathBuf,
}

impl AppState {
    pub fn permissions_path(&self) -> PathBuf {
        self.data_dir.join("permissions.json")
    }

    pub fn settings_path(&self) -> PathBuf {
        self.data_dir.join("shell-settings.json")
    }

    pub fn persist_permissions(&self) -> Result<(), String> {
        self.permissions.lock().save(&self.permissions_path())
    }

    pub fn persist_settings(&self) -> Result<(), String> {
        let settings = self.settings.lock().clone();
        if let Some(parent) = self.settings_path().parent() {
            fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        fs::write(
            self.settings_path(),
            serde_json::to_string_pretty(&settings).map_err(|e| e.to_string())?,
        )
        .map_err(|e| e.to_string())
    }

    pub fn set_overlay_state(&self, app: &AppHandle, next: OverlayState) {
        *self.overlay_state.lock() = next.clone();
        crate::events::emit_typed(
            app,
            crate::events::OVERLAY_STATE,
            serde_json::json!({ "state": next }),
        );
    }
}

pub fn initialize_state(app: &AppHandle) -> Result<AppState, String> {
    let data_dir = app
        .path()
        .app_data_dir()
        .map_err(|e| e.to_string())?
        .join("shell");
    fs::create_dir_all(&data_dir).map_err(|e| e.to_string())?;

    let settings_path = data_dir.join("shell-settings.json");
    let settings: ShellSettings = fs::read_to_string(&settings_path)
        .ok()
        .and_then(|raw| serde_json::from_str(&raw).ok())
        .unwrap_or_default();

    let permissions = PermissionStore::load_or_default(&data_dir.join("permissions.json"));
    let backend = BackendManager::new(settings.api_base.clone());

    Ok(AppState {
        backend,
        permissions: Mutex::new(permissions),
        settings: Mutex::new(settings),
        overlay_state: Mutex::new(OverlayState::Offline),
        emergency_stopped: AtomicBool::new(false),
        listening: AtomicBool::new(false),
        data_dir,
    })
}

pub fn set_permission(state: &AppState, id: &str, mode: PermissionMode) -> Result<PermissionStore, String> {
    {
        let mut store = state.permissions.lock();
        store.set_mode(id, mode)?;
    }
    state.persist_permissions()?;
    Ok(state.permissions.lock().clone())
}

pub fn is_emergency_stopped(state: &AppState) -> bool {
    state.emergency_stopped.load(Ordering::SeqCst)
}

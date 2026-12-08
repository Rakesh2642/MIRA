use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use parking_lot::Mutex;
use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager};

use crate::events;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum ServiceStatus {
    Stopped,
    Starting,
    Running,
    Degraded,
    Stopping,
    Failed,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ManagedService {
    pub service_name: String,
    pub status: ServiceStatus,
    pub process_id: Option<u32>,
    pub health: String,
    pub last_heartbeat: Option<String>,
    pub restart_count: u32,
    pub last_error: Option<String>,
}

impl ManagedService {
    fn new(name: &str) -> Self {
        Self {
            service_name: name.to_string(),
            status: ServiceStatus::Stopped,
            process_id: None,
            health: "unknown".into(),
            last_heartbeat: None,
            restart_count: 0,
            last_error: None,
        }
    }
}

pub struct BackendManager {
    inner: Mutex<BackendInner>,
    pub api_base: String,
}

struct BackendInner {
    child: Option<Child>,
    we_spawned: bool,
    agent: ManagedService,
}

impl BackendManager {
    pub fn new(api_base: String) -> Self {
        Self {
            inner: Mutex::new(BackendInner {
                child: None,
                we_spawned: false,
                agent: ManagedService::new("agent_backend"),
            }),
            api_base,
        }
    }

    pub fn snapshot(&self) -> ManagedService {
        self.inner.lock().agent.clone()
    }

    pub async fn ensure_running(&self, app: &AppHandle) {
        if self.health_ok().await {
            let mut inner = self.inner.lock();
            inner.agent.status = ServiceStatus::Running;
            inner.agent.health = "ok".into();
            inner.agent.last_heartbeat = Some(chrono::Utc::now().to_rfc3339());
            events::emit_typed(app, events::BACKEND_READY, serde_json::json!({ "pid": inner.agent.process_id }));
            return;
        }

        {
            let mut inner = self.inner.lock();
            inner.agent.status = ServiceStatus::Starting;
        }

        match spawn_python_backend(app) {
            Ok(child) => {
                let pid = child.id();
                {
                    let mut inner = self.inner.lock();
                    inner.child = Some(child);
                    inner.we_spawned = true;
                    inner.agent.process_id = Some(pid);
                    inner.agent.status = ServiceStatus::Starting;
                    inner.agent.last_error = None;
                }
                for _ in 0..20 {
                    tokio::time::sleep(Duration::from_millis(400)).await;
                    if self.health_ok().await {
                        let mut inner = self.inner.lock();
                        inner.agent.status = ServiceStatus::Running;
                        inner.agent.health = "ok".into();
                        inner.agent.last_heartbeat = Some(chrono::Utc::now().to_rfc3339());
                        events::emit_typed(app, events::BACKEND_READY, serde_json::json!({ "pid": pid }));
                        return;
                    }
                }
                let mut inner = self.inner.lock();
                inner.agent.status = ServiceStatus::Degraded;
                inner.agent.health = "starting_timeout".into();
                inner.agent.last_error = Some("Backend process started but /api/v1/health did not respond in time.".into());
            }
            Err(err) => {
                let mut inner = self.inner.lock();
                inner.agent.status = ServiceStatus::Failed;
                inner.agent.last_error = Some(err.clone());
                events::emit_typed(
                    app,
                    events::BACKEND_DISCONNECTED,
                    serde_json::json!({ "status": "FAILED", "error": err }),
                );
            }
        }
    }

    pub async fn health_ok(&self) -> bool {
        let url = format!("{}/api/v1/health", self.api_base.trim_end_matches('/'));
        let client = reqwest::Client::builder()
            .timeout(Duration::from_secs(2))
            .build();
        let Ok(client) = client else {
            return false;
        };
        match client.get(url).send().await {
            Ok(resp) => resp.status().is_success(),
            Err(_) => false,
        }
    }

    pub async fn heartbeat(&self, app: &AppHandle) {
        let ok = self.health_ok().await;
        let mut inner = self.inner.lock();
        if ok {
            inner.agent.status = ServiceStatus::Running;
            inner.agent.health = "ok".into();
            inner.agent.last_heartbeat = Some(chrono::Utc::now().to_rfc3339());
            inner.agent.last_error = None;
        } else {
            inner.agent.health = "unreachable".into();
            if inner.agent.status == ServiceStatus::Running {
                inner.agent.status = ServiceStatus::Degraded;
                events::emit_typed(
                    app,
                    events::BACKEND_DISCONNECTED,
                    serde_json::json!({ "status": "DEGRADED" }),
                );
            }
        }
    }

    pub async fn restart(&self, app: &AppHandle) -> Result<(), String> {
        self.shutdown();
        {
            let mut inner = self.inner.lock();
            inner.agent.restart_count += 1;
        }
        self.ensure_running(app).await;
        Ok(())
    }

    pub fn shutdown(&self) {
        let mut inner = self.inner.lock();
        inner.agent.status = ServiceStatus::Stopping;
        if inner.we_spawned {
            if let Some(mut child) = inner.child.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
        inner.agent.status = ServiceStatus::Stopped;
        inner.agent.process_id = None;
        inner.we_spawned = false;
    }

    pub async fn post_emergency_stop(&self, reason: &str) -> Result<serde_json::Value, String> {
        let url = format!(
            "{}/api/v1/desktop/emergency-stop?reason={}",
            self.api_base.trim_end_matches('/'),
            urlencoding::encode(reason)
        );
        let client = reqwest::Client::builder()
            .timeout(Duration::from_secs(5))
            .build()
            .map_err(|e| e.to_string())?;
        let resp = client.post(url).send().await.map_err(|e| e.to_string())?;
        resp.json().await.map_err(|e| e.to_string())
    }

    pub async fn fetch_shell_state(&self) -> Result<serde_json::Value, String> {
        let url = format!("{}/api/v1/shell/state", self.api_base.trim_end_matches('/'));
        let client = reqwest::Client::builder()
            .timeout(Duration::from_secs(3))
            .build()
            .map_err(|e| e.to_string())?;
        let resp = client.get(url).send().await.map_err(|e| e.to_string())?;
        resp.json().await.map_err(|e| e.to_string())
    }
}

fn spawn_python_backend(app: &AppHandle) -> Result<Child, String> {
    let root = resolve_repo_root(app);
    let backend_dir = root.join("backend");
    let python = resolve_python(&backend_dir);
    if !python.exists() {
        return Err(format!(
            "Python interpreter not found at {}. Start the backend yourself or set MIRA_ROOT.",
            python.display()
        ));
    }
    let mut cmd = Command::new(python);
    cmd.args([
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ])
    .current_dir(&backend_dir)
    .stdin(Stdio::null())
    .stdout(Stdio::null())
    .stderr(Stdio::null());

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        const CREATE_NEW_PROCESS_GROUP: u32 = 0x00000200;
        cmd.creation_flags(CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP);
    }

    cmd.spawn().map_err(|e| format!("Failed to spawn MIRA backend: {e}"))
}

pub fn resolve_repo_root(app: &AppHandle) -> PathBuf {
    if let Ok(root) = std::env::var("MIRA_ROOT") {
        return PathBuf::from(root);
    }
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(cwd) = std::env::current_dir() {
        candidates.push(cwd.clone());
        candidates.push(cwd.join(".."));
        candidates.push(cwd.join("../.."));
        candidates.push(cwd.join("../../.."));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidates.push(dir.to_path_buf());
            candidates.push(dir.join("../.."));
            candidates.push(dir.join("../../../.."));
        }
    }
    if let Ok(res) = app.path().resource_dir() {
        candidates.push(res.join("../../.."));
    }
    for candidate in candidates {
        if let Ok(canon) = dunce_canonicalize(&candidate) {
            if canon.join("backend").join("app").join("main.py").exists() {
                return canon;
            }
        }
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
}

fn dunce_canonicalize(path: &Path) -> std::io::Result<PathBuf> {
    std::fs::canonicalize(path)
}

fn resolve_python(backend_dir: &Path) -> PathBuf {
    if cfg!(windows) {
        let venv = backend_dir.join(".venv").join("Scripts").join("python.exe");
        if venv.exists() {
            return venv;
        }
    } else {
        let venv = backend_dir.join(".venv").join("bin").join("python");
        if venv.exists() {
            return venv;
        }
    }
    PathBuf::from("python")
}

pub fn start_heartbeat_loop(app: AppHandle) {
    tauri::async_runtime::spawn(async move {
        let mut last_title = String::new();
        loop {
            tokio::time::sleep(Duration::from_secs(3)).await;
            let Some(state) = app.try_state::<crate::lifecycle::AppState>() else {
                continue;
            };
            state.backend.heartbeat(&app).await;
            if let Ok(win) = crate::platform::get_active_window() {
                if win.title != last_title {
                    last_title = win.title.clone();
                    events::emit_typed(
                        &app,
                        events::DESKTOP_WINDOW_CHANGED,
                        serde_json::json!({
                            "title": win.title,
                            "process_name": win.process_name,
                            "protected": win.protected,
                        }),
                    );
                }
            }
            if let Ok(shell) = state.backend.fetch_shell_state().await {
                if let Some(pending) = shell.get("pending_approvals").and_then(|v| v.as_u64()) {
                    if pending > 0 {
                        events::emit_typed(
                            &app,
                            events::SECURITY_APPROVAL_REQUIRED,
                            serde_json::json!({ "pending": pending }),
                        );
                    }
                }
            }
        }
    });
}

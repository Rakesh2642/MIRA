use std::sync::atomic::Ordering;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager, State};

use crate::lifecycle::{AppState, OverlayState, ShellSettings};
use crate::platform;
use crate::security::{classify_native_action, PermissionMode, PermissionStore, PolicyDecision};

#[derive(Debug, Serialize)]
pub struct ShellSnapshot {
    pub overlay_state: OverlayState,
    pub listening: bool,
    pub emergency_stopped: bool,
    pub backend: crate::backend::ManagedService,
    pub platform: String,
    pub display_backend: String,
    pub background_mode: bool,
    pub settings: ShellSettings,
}

#[tauri::command]
pub fn get_shell_snapshot(state: State<AppState>) -> ShellSnapshot {
    ShellSnapshot {
        overlay_state: state.overlay_state.lock().clone(),
        listening: state.listening.load(Ordering::SeqCst),
        emergency_stopped: state.emergency_stopped.load(Ordering::SeqCst),
        backend: state.backend.snapshot(),
        platform: platform::platform_name().into(),
        display_backend: platform::display_backend().into(),
        background_mode: state.settings.lock().background_mode,
        settings: state.settings.lock().clone(),
    }
}

#[tauri::command]
pub fn get_active_window(state: State<AppState>) -> Result<platform::NativeWindowInfo, String> {
    if !state.permissions.lock().is_enabled("window_read") {
        return Err("window_read permission is disabled.".into());
    }
    platform::get_active_window()
}

#[tauri::command]
pub fn list_open_windows(state: State<AppState>) -> Result<Vec<platform::NativeWindowInfo>, String> {
    if !state.permissions.lock().is_enabled("window_read") {
        return Err("window_read permission is disabled.".into());
    }
    Ok(platform::list_windows())
}

#[derive(Debug, Deserialize)]
pub struct CaptureRequest {
    pub window_title: Option<String>,
}

#[tauri::command]
pub async fn request_screen_capture(
    app: AppHandle,
    state: State<'_, AppState>,
    payload: CaptureRequest,
) -> Result<serde_json::Value, String> {
    let (decision, reason) =
        classify_native_action("capture_screen", payload.window_title.as_deref().unwrap_or(""));
    if decision == PolicyDecision::Block {
        return Err(reason);
    }
    let screen_ok = state.permissions.lock().is_enabled("screen_read");
    if !screen_ok {
        return Err(
            "Screen capture is off. Enable screen_read in Permissions, then ask MIRA to look at the screen."
                .into(),
        );
    }
    if !state.backend.health_ok().await {
        state.set_overlay_state(&app, OverlayState::Offline);
        return Err("Agent backend is offline. Screen capture is not available.".into());
    }
    let url = format!(
        "{}/api/v1/desktop/capture",
        state.backend.api_base.trim_end_matches('/')
    );
    let client = reqwest::Client::new();
    let resp = client
        .post(url)
        .json(&serde_json::json!({ "window_title": payload.window_title }))
        .send()
        .await
        .map_err(|e| e.to_string())?;
    resp.json().await.map_err(|e| e.to_string())
}

#[tauri::command]
pub fn list_permissions(state: State<AppState>) -> PermissionStore {
    state.permissions.lock().clone()
}

#[derive(Debug, Deserialize)]
pub struct SetPermissionRequest {
    pub id: String,
    pub mode: PermissionMode,
}

#[tauri::command]
pub fn set_permission(state: State<AppState>, payload: SetPermissionRequest) -> Result<PermissionStore, String> {
    crate::lifecycle::set_permission(&state, &payload.id, payload.mode)
}

#[tauri::command]
pub fn update_shell_settings(state: State<AppState>, settings: ShellSettings) -> Result<ShellSettings, String> {
    *state.settings.lock() = settings.clone();
    state.persist_settings()?;
    Ok(settings)
}

#[tauri::command]
pub fn show_window(app: AppHandle, label: String) -> Result<(), String> {
    match label.as_str() {
        "main" => crate::windows::show_main(&app),
        "overlay" => crate::windows::show_overlay(&app),
        "approval" => crate::windows::show_approval(&app),
        "settings" => crate::windows::show_settings(&app),
        "voice" => crate::windows::show_voice(&app),
        "screen-viewer" => crate::windows::show_screen_viewer(&app),
        _ => Err(format!("Unknown window '{label}'")),
    }
}

#[tauri::command]
pub fn expand_overlay(app: AppHandle, expanded: bool) -> Result<(), String> {
    crate::windows::expand_overlay(&app, expanded)
}

#[tauri::command]
pub fn set_overlay_state_cmd(app: AppHandle, state: State<AppState>, next: OverlayState) {
    if next != OverlayState::Offline && !state.backend.snapshot().status.eq(&crate::backend::ServiceStatus::Running)
    {
        state.set_overlay_state(&app, OverlayState::Offline);
        return;
    }
    state.set_overlay_state(&app, next);
}

#[tauri::command]
pub async fn restart_backend(app: AppHandle, state: State<'_, AppState>) -> Result<(), String> {
    state.backend.restart(&app).await
}

#[tauri::command]
pub async fn emergency_stop(app: AppHandle, reason: Option<String>) -> Result<(), String> {
    crate::shortcuts::emergency_stop(&app, &reason.unwrap_or_else(|| "Command emergency stop".into()));
    Ok(())
}

#[tauri::command]
pub async fn resume_desktop(state: State<'_, AppState>) -> Result<(), String> {
    state.emergency_stopped.store(false, Ordering::SeqCst);
    let url = format!("{}/api/v1/desktop/resume", state.backend.api_base.trim_end_matches('/'));
    let client = reqwest::Client::new();
    let _ = client.post(url).send().await;
    Ok(())
}

#[tauri::command]
pub fn classify_action(action: String, target: String) -> (PolicyDecision, String) {
    classify_native_action(&action, &target)
}

use std::sync::atomic::Ordering;

use tauri::AppHandle;
use tauri::Manager;
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};
use tauri_plugin_notification::NotificationExt;

use crate::events;
use crate::lifecycle::{AppState, OverlayState};

pub fn register(app: &AppHandle) -> Result<(), String> {
    let activate = Shortcut::new(Some(Modifiers::ALT | Modifiers::SHIFT), Code::KeyM);
    let listen = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::Space);
    let dashboard = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::KeyM);
    let estop = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::KeyX);

    app.global_shortcut()
        .on_shortcut(activate, |app, _sc, event| {
            if event.state() == ShortcutState::Pressed {
                let _ = crate::windows::show_overlay(app);
            }
        })
        .map_err(|e| e.to_string())?;

    app.global_shortcut()
        .on_shortcut(listen, |app, _sc, event| {
            if event.state() == ShortcutState::Pressed {
                toggle_listening(app);
            }
        })
        .map_err(|e| e.to_string())?;

    app.global_shortcut()
        .on_shortcut(dashboard, |app, _sc, event| {
            if event.state() == ShortcutState::Pressed {
                let _ = crate::windows::toggle_main(app);
            }
        })
        .map_err(|e| e.to_string())?;

    app.global_shortcut()
        .on_shortcut(estop, |app, _sc, event| {
            if event.state() == ShortcutState::Pressed {
                emergency_stop(app, "Global Ctrl+Shift+X Emergency Stop");
            }
        })
        .map_err(|e| e.to_string())?;

    Ok(())
}

pub fn toggle_listening(app: &AppHandle) {
    let next = app
        .try_state::<AppState>()
        .map(|s| !s.listening.load(Ordering::SeqCst))
        .unwrap_or(true);
    set_listening(app, next);
}

pub fn set_listening(app: &AppHandle, on: bool) {
    if let Some(state) = app.try_state::<AppState>() {
        state.listening.store(on, Ordering::SeqCst);
        if on {
            state.set_overlay_state(app, OverlayState::Listening);
        } else if *state.overlay_state.lock() == OverlayState::Listening {
            state.set_overlay_state(app, OverlayState::Idle);
        }
    }
    events::emit_typed(
        app,
        events::VOICE_LISTENING,
        serde_json::json!({ "listening": on }),
    );
    let _ = crate::windows::show_overlay(app);
}

pub fn emergency_stop(app: &AppHandle, reason: &str) {
    let reason = reason.to_string();
    if let Some(state) = app.try_state::<AppState>() {
        state.emergency_stopped.store(true, Ordering::SeqCst);
        state.listening.store(false, Ordering::SeqCst);
        state.set_overlay_state(app, OverlayState::Interrupted);
    }
    events::emit_typed(
        app,
        events::SECURITY_EMERGENCY_STOP,
        serde_json::json!({ "reason": reason.clone() }),
    );
    let handle = app.clone();
    tauri::async_runtime::spawn(async move {
        if let Some(state) = handle.try_state::<AppState>() {
            match state.backend.post_emergency_stop(&reason).await {
                Ok(_) => {}
                Err(err) => {
                    events::emit_typed(
                        &handle,
                        events::BACKEND_DISCONNECTED,
                        serde_json::json!({ "status": "FAILED", "error": err }),
                    );
                }
            }
        }
    });
    let _ = app
        .notification()
        .builder()
        .title("MIRA emergency stop")
        .body(&reason)
        .show();
}

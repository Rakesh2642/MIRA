use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{AppHandle, Manager};

use crate::lifecycle::AppState;

pub fn build_tray(app: &AppHandle) -> Result<(), String> {
    let open = MenuItem::with_id(app, "open_assistant", "Open Assistant", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let listen = MenuItem::with_id(app, "start_listening", "Start Listening", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let pause = MenuItem::with_id(app, "pause_listening", "Pause Listening", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let dashboard = MenuItem::with_id(app, "open_dashboard", "Open Dashboard", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let perms = MenuItem::with_id(app, "permissions", "Permissions", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let settings = MenuItem::with_id(app, "settings", "Settings", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let restart = MenuItem::with_id(app, "restart_backend", "Restart Backend", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let stop = MenuItem::with_id(app, "emergency_stop", "Emergency Stop", true, None::<&str>)
        .map_err(|e| e.to_string())?;
    let sep = PredefinedMenuItem::separator(app).map_err(|e| e.to_string())?;
    let quit = MenuItem::with_id(app, "quit", "Exit MIRA", true, None::<&str>)
        .map_err(|e| e.to_string())?;

    let menu = Menu::with_items(
        app,
        &[
            &open, &listen, &pause, &dashboard, &sep, &perms, &settings, &restart, &stop, &sep, &quit,
        ],
    )
    .map_err(|e| e.to_string())?;

    TrayIconBuilder::new()
        .menu(&menu)
        .tooltip("MIRA — AI Companion")
        .on_menu_event(|app, event| match event.id.as_ref() {
            "open_assistant" => {
                let _ = crate::windows::show_overlay(app);
            }
            "open_dashboard" => {
                let _ = crate::windows::show_main(app);
            }
            "start_listening" => crate::shortcuts::set_listening(app, true),
            "pause_listening" => crate::shortcuts::set_listening(app, false),
            "permissions" | "settings" => {
                let _ = crate::windows::show_settings(app);
            }
            "restart_backend" => {
                let handle = app.clone();
                tauri::async_runtime::spawn(async move {
                    if let Some(state) = handle.try_state::<AppState>() {
                        let _ = state.backend.restart(&handle).await;
                    }
                });
            }
            "emergency_stop" => crate::shortcuts::emergency_stop(app, "Tray Emergency Stop"),
            "quit" => {
                if let Some(state) = app.try_state::<AppState>() {
                    state.backend.shutdown();
                }
                app.exit(0);
            }
            _ => {}
        })
        .build(app)
        .map_err(|e| e.to_string())?;
    Ok(())
}

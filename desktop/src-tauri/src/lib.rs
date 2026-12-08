mod backend;
mod commands;
mod events;
mod lifecycle;
mod platform;
mod security;
mod shortcuts;
mod tray;
mod windows;

use tauri::Manager;
use tauri_plugin_autostart::MacosLauncher;

use crate::lifecycle::OverlayState;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            let _ = windows::show_main(app);
            let _ = windows::show_overlay(app);
        }))
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_autostart::init(
            MacosLauncher::LaunchAgent,
            Some(vec![]),
        ))
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .invoke_handler(tauri::generate_handler![
            commands::get_shell_snapshot,
            commands::get_active_window,
            commands::list_open_windows,
            commands::request_screen_capture,
            commands::list_permissions,
            commands::set_permission,
            commands::update_shell_settings,
            commands::show_window,
            commands::expand_overlay,
            commands::set_overlay_state_cmd,
            commands::restart_backend,
            commands::emergency_stop,
            commands::resume_desktop,
            commands::classify_action,
        ])
        .setup(|app| {
            let handle = app.handle().clone();
            let state = lifecycle::initialize_state(&handle)?;
            let start_hidden = state.settings.lock().start_hidden;
            app.manage(state);

            windows::wire_main_window(&handle)?;
            windows::create_or_show_overlay(&handle)?;
            tray::build_tray(&handle)?;
            shortcuts::register(&handle)?;

            if start_hidden {
                windows::hide_main(&handle)?;
            }

            let boot = handle.clone();
            tauri::async_runtime::spawn(async move {
                let state = boot.state::<lifecycle::AppState>();
                state.backend.ensure_running(&boot).await;
                if state.backend.health_ok().await {
                    state.set_overlay_state(&boot, OverlayState::Idle);
                } else {
                    state.set_overlay_state(&boot, OverlayState::Offline);
                }
            });
            backend::start_heartbeat_loop(handle);
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building MIRA desktop shell")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                if let Some(state) = app.try_state::<lifecycle::AppState>() {
                    state.backend.shutdown();
                }
            }
        });
}

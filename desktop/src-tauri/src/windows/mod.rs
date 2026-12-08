use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindowBuilder};

use crate::lifecycle::AppState;

pub fn wire_main_window(app: &AppHandle) -> Result<(), String> {
    let Some(main) = app.get_webview_window("main") else {
        return Ok(());
    };
    let handle = app.clone();
    main.on_window_event(move |event| {
        if let tauri::WindowEvent::CloseRequested { api, .. } = event {
            let background = handle
                .try_state::<AppState>()
                .map(|s| s.settings.lock().background_mode)
                .unwrap_or(true);
            if background {
                api.prevent_close();
                if let Some(win) = handle.get_webview_window("main") {
                    let _ = win.hide();
                }
            }
        }
    });
    Ok(())
}

pub fn create_or_show_overlay(app: &AppHandle) -> Result<(), String> {
    if let Some(existing) = app.get_webview_window("overlay") {
        let _ = existing.show();
        return Ok(());
    }

    let always_on_top = app
        .try_state::<AppState>()
        .map(|s| s.settings.lock().overlay_always_on_top)
        .unwrap_or(true);

    let (x, y) = overlay_default_position(app);
    let saved = app.try_state::<AppState>().and_then(|s| {
        let st = s.settings.lock();
        match (st.overlay_x, st.overlay_y) {
            (Some(sx), Some(sy)) => Some((sx, sy)),
            _ => None,
        }
    });
    let (pos_x, pos_y) = saved.unwrap_or((x, y));

    let window = WebviewWindowBuilder::new(app, "overlay", WebviewUrl::App("/overlay".into()))
        .title("MIRA Assistant")
        .inner_size(92.0, 92.0)
        .position(pos_x, pos_y)
        .resizable(false)
        .decorations(false)
        .transparent(true)
        .always_on_top(always_on_top)
        .skip_taskbar(true)
        .shadow(false)
        .visible(true)
        .build()
        .map_err(|e| e.to_string())?;

    let handle = app.clone();
    window.on_window_event(move |event| {
        if let tauri::WindowEvent::CloseRequested { api, .. } = event {
            api.prevent_close();
            if let Some(win) = handle.get_webview_window("overlay") {
                let _ = win.hide();
            }
        }
        if let tauri::WindowEvent::Moved(pos) = event {
            if let Some(state) = handle.try_state::<AppState>() {
                let mut settings = state.settings.lock();
                settings.overlay_x = Some(pos.x as f64);
                settings.overlay_y = Some(pos.y as f64);
                drop(settings);
                let _ = state.persist_settings();
            }
        }
    });
    Ok(())
}

pub fn expand_overlay(app: &AppHandle, expanded: bool) -> Result<(), String> {
    let Some(win) = app.get_webview_window("overlay") else {
        return create_or_show_overlay(app);
    };
    if expanded {
        let _ = win.set_size(tauri::LogicalSize::new(380.0, 520.0));
    } else {
        let _ = win.set_size(tauri::LogicalSize::new(92.0, 92.0));
    }
    let _ = win.show();
    Ok(())
}

pub fn show_main(app: &AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.show();
        let _ = win.unminimize();
        let _ = win.set_focus();
    }
    Ok(())
}

pub fn hide_main(app: &AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.hide();
    }
    Ok(())
}

pub fn toggle_main(app: &AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window("main") {
        if win.is_visible().unwrap_or(false) {
            let _ = win.hide();
        } else {
            show_main(app)?;
        }
    }
    Ok(())
}

pub fn show_overlay(app: &AppHandle) -> Result<(), String> {
    create_or_show_overlay(app)?;
    expand_overlay(app, true)?;
    if let Some(win) = app.get_webview_window("overlay") {
        let _ = win.set_focus();
    }
    Ok(())
}

pub fn create_or_show_labeled(
    app: &AppHandle,
    label: &str,
    path: &str,
    title: &str,
    width: f64,
    height: f64,
) -> Result<(), String> {
    if let Some(existing) = app.get_webview_window(label) {
        let _ = existing.show();
        let _ = existing.set_focus();
        return Ok(());
    }
    WebviewWindowBuilder::new(app, label, WebviewUrl::App(path.into()))
        .title(title)
        .inner_size(width, height)
        .resizable(true)
        .always_on_top(label == "approval")
        .visible(true)
        .build()
        .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn show_approval(app: &AppHandle) -> Result<(), String> {
    create_or_show_labeled(app, "approval", "/approval", "MIRA Approval", 460.0, 560.0)
}

pub fn show_settings(app: &AppHandle) -> Result<(), String> {
    create_or_show_labeled(app, "settings", "/shell-settings", "MIRA Settings", 640.0, 720.0)
}

pub fn show_voice(app: &AppHandle) -> Result<(), String> {
    create_or_show_labeled(app, "voice", "/voice-shell", "MIRA Voice", 360.0, 220.0)
}

pub fn show_screen_viewer(app: &AppHandle) -> Result<(), String> {
    create_or_show_labeled(
        app,
        "screen-viewer",
        "/screen-viewer",
        "MIRA Screen",
        720.0,
        480.0,
    )
}

fn overlay_default_position(app: &AppHandle) -> (f64, f64) {
    if let Ok(Some(monitor)) = app.primary_monitor() {
        let size = monitor.size();
        let scale = monitor.scale_factor();
        let pos = monitor.position();
        let x = (pos.x as f64 / scale) + (size.width as f64 / scale) - 120.0;
        let y = (pos.y as f64 / scale) + 48.0;
        return (x.max(12.0), y.max(12.0));
    }
    (40.0, 80.0)
}

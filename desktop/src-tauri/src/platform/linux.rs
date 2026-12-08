use serde::Serialize;

#[derive(Debug, Clone, Serialize)]
pub struct NativeWindowInfo {
    pub hwnd: isize,
    pub pid: u32,
    pub process_name: String,
    pub title: String,
    pub bounds: [i32; 4],
    pub is_foreground: bool,
    pub protected: bool,
}

pub fn list_windows() -> Vec<NativeWindowInfo> {
    Vec::new()
}

pub fn get_active_window() -> Result<NativeWindowInfo, String> {
    Err("Linux adapter reports X11 and Wayland separately; native window discovery is not enabled on this host.".into())
}

pub fn platform_name() -> &'static str {
    "linux"
}

pub fn display_backend() -> &'static str {
    if std::env::var("WAYLAND_DISPLAY").is_ok() {
        "wayland"
    } else if std::env::var("DISPLAY").is_ok() {
        "x11"
    } else {
        "unknown"
    }
}

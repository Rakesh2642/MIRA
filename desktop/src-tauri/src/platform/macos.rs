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
    Err("macOS adapter is a stub in this Windows-first shell. Enable Accessibility + Screen Recording on Darwin.".into())
}

pub fn platform_name() -> &'static str {
    "macos"
}

pub fn display_backend() -> &'static str {
    "axuielement"
}

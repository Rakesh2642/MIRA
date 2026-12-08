#[cfg(windows)]
pub mod windows;
#[cfg(target_os = "macos")]
pub mod macos;
#[cfg(target_os = "linux")]
pub mod linux;

#[cfg(windows)]
pub use windows::{display_backend, get_active_window, list_windows, platform_name, NativeWindowInfo};
#[cfg(target_os = "macos")]
pub use macos::{display_backend, get_active_window, list_windows, platform_name, NativeWindowInfo};
#[cfg(target_os = "linux")]
pub use linux::{display_backend, get_active_window, list_windows, platform_name, NativeWindowInfo};

#[cfg(not(any(windows, target_os = "macos", target_os = "linux")))]
mod fallback {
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
        Err("Unsupported platform".into())
    }
    pub fn platform_name() -> &'static str {
        "unknown"
    }
    pub fn display_backend() -> &'static str {
        "none"
    }
}
#[cfg(not(any(windows, target_os = "macos", target_os = "linux")))]
pub use fallback::*;

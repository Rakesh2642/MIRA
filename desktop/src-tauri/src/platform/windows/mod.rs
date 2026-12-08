#![cfg(windows)]

use serde::Serialize;
use windows_sys::Win32::Foundation::{BOOL, CloseHandle, HWND, LPARAM, RECT};
use windows_sys::Win32::System::Threading::{
    OpenProcess, QueryFullProcessImageNameW, PROCESS_QUERY_LIMITED_INFORMATION,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    EnumWindows, GetForegroundWindow, GetWindowRect, GetWindowTextLengthW, GetWindowTextW,
    GetWindowThreadProcessId, IsIconic, IsWindowVisible,
};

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

fn is_protected(title: &str, process_name: &str) -> bool {
    let hay = format!("{title} {process_name}").to_ascii_lowercase();
    [
        "1password",
        "bitwarden",
        "keepass",
        "lastpass",
        "windows security",
        "user account control",
        "credential manager",
        "consent.exe",
        "regedit",
    ]
    .iter()
    .any(|n| hay.contains(n))
}

fn process_name(pid: u32) -> String {
    unsafe {
        let handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if handle.is_null() {
            return String::new();
        }
        let mut buf = [0u16; 260];
        let mut size = buf.len() as u32;
        let ok = QueryFullProcessImageNameW(handle, 0, buf.as_mut_ptr(), &mut size);
        CloseHandle(handle);
        if ok == 0 || size == 0 {
            return String::new();
        }
        let full = String::from_utf16_lossy(&buf[..size as usize]);
        std::path::Path::new(&full)
            .file_name()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or(full)
    }
}

struct EnumState {
    foreground: HWND,
    windows: Vec<NativeWindowInfo>,
}

unsafe extern "system" fn enum_proc(hwnd: HWND, lparam: LPARAM) -> BOOL {
    let state = &mut *(lparam as *mut EnumState);
    unsafe {
        if IsWindowVisible(hwnd) == 0 || IsIconic(hwnd) != 0 {
            return 1;
        }
        let len = GetWindowTextLengthW(hwnd);
        if len <= 0 {
            return 1;
        }
        let mut buf = vec![0u16; (len + 1) as usize];
        let copied = GetWindowTextW(hwnd, buf.as_mut_ptr(), buf.len() as i32);
        if copied <= 0 {
            return 1;
        }
        let title = String::from_utf16_lossy(&buf[..copied as usize]).trim().to_string();
        if title.is_empty() {
            return 1;
        }
        let mut rect = RECT {
            left: 0,
            top: 0,
            right: 0,
            bottom: 0,
        };
        if GetWindowRect(hwnd, &mut rect) == 0 {
            return 1;
        }
        let w = (rect.right - rect.left).max(0);
        let h = (rect.bottom - rect.top).max(0);
        if w < 20 || h < 20 {
            return 1;
        }
        let mut pid: u32 = 0;
        GetWindowThreadProcessId(hwnd, &mut pid);
        let proc = process_name(pid);
        let protected = is_protected(&title, &proc);
        let safe_title = if protected {
            "[PROTECTED_WINDOW]".to_string()
        } else {
            title
        };
        state.windows.push(NativeWindowInfo {
            hwnd: hwnd as isize,
            pid,
            process_name: if proc.is_empty() { "unknown".into() } else { proc },
            title: safe_title,
            bounds: [rect.left, rect.top, w, h],
            is_foreground: hwnd == state.foreground,
            protected,
        });
    }
    1
}

pub fn list_windows() -> Vec<NativeWindowInfo> {
    unsafe {
        let mut state = EnumState {
            foreground: GetForegroundWindow(),
            windows: Vec::new(),
        };
        EnumWindows(Some(enum_proc), &mut state as *mut EnumState as LPARAM);
        state.windows.sort_by(|a, b| b.is_foreground.cmp(&a.is_foreground));
        state.windows.truncate(40);
        state.windows
    }
}

pub fn get_active_window() -> Result<NativeWindowInfo, String> {
    let windows = list_windows();
    windows
        .into_iter()
        .find(|w| w.is_foreground)
        .ok_or_else(|| "No visible foreground window detected.".into())
}

pub fn platform_name() -> &'static str {
    "windows"
}

pub fn display_backend() -> &'static str {
    "win32"
}

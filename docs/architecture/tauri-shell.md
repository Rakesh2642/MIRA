# MIRA Tauri Shell Technical Notes

Windows-first implementation of the 12-module desktop shell. Source lives in `desktop/src-tauri/src`.

| Module | Path | Role |
| --- | --- | --- |
| Lifecycle | `lifecycle/mod.rs` | Single AppState, settings restore, overlay states |
| Multi-window | `windows/mod.rs` | main, overlay, approval, settings, voice, screen-viewer |
| Overlay | frontend `/overlay` | Orb + expanded chat; state from typed events |
| Shortcuts | `shortcuts/mod.rs` | Global hotkeys including emergency stop |
| Tray | `tray/mod.rs` | Background controls; Exit is explicit |
| Backend manager | `backend/mod.rs` | Spawn/monitor Python uvicorn child |
| Desktop context | `platform/windows` | Win32 enumerate + active window |
| OS adapters | `platform/{windows,macos,linux}` | Same `NativeWindowInfo` interface |
| Browser bridge | existing Python + `extensions/ego-lite-bridge` | Not inlined into the UI |
| Permissions | `security/mod.rs` | Enable/ask/disable + allow/ask/block |
| Events | `events/mod.rs` + `shared/events/mira-events.json` | `mira://…` topics |
| Settings | frontend `/shell-settings` | Diagnostics remain available offline |

IPC: short Tauri commands for native ops; long AI work stays on FastAPI with overlay progress events.

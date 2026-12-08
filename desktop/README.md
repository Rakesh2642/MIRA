# MIRA Desktop Shell (Tauri 2)

Native Windows-first host for MIRA. The React dashboard stays the UI; Rust owns windows, tray, shortcuts, permissions, and the Python agent process; the FastAPI backend owns AI reasoning.

## What this shell provides

| Surface | Route | Behavior |
| --- | --- | --- |
| Main dashboard | `/` | Full MIRA app. Closing it hides the window if background mode is on. |
| Floating overlay | `/overlay` | Always-on-top orb that expands into a compact assistant. |
| Approval | `/approval` | Confirm sensitive desktop actions. |
| Settings | `/shell-settings` | Permissions, startup, diagnostics. Works if the AI backend is offline. |
| Voice | `/voice-shell` | Compact listening status. |
| Screen viewer | `/screen-viewer` | On-demand capture only after `screen_read` is enabled. |

### Shortcuts

- **Alt+Shift+M** — show / expand overlay
- **Ctrl+Shift+M** — toggle main dashboard
- **Ctrl+Shift+Space** — toggle listening
- **Ctrl+Shift+X** — emergency stop (cancels agent desktop actions, not just the overlay)

Tray **Exit MIRA** is the only action that quits the process.

## Run

1. Start the Next.js UI (`frontend`) on port 3000.
2. Optionally start FastAPI yourself; the shell will reuse `http://127.0.0.1:8000` or spawn `backend/.venv` uvicorn if it is missing.
3. Launch the shell:

```powershell
cd D:\InfoServices\POC\MIRA\desktop
pnpm install
pnpm run dev
```

Or use `start_mira_system.ps1` from the repo root.

Set `MIRA_ROOT` if the shell cannot find `backend/app/main.py`.

## Security boundary

- Screen capture is **off** until `screen_read` is enabled in Settings.
- Password managers, UAC, and Defender surfaces are blocked in Rust and again in Python.
- The webview cannot grant itself permissions.
- Emergency stop hits `POST /api/v1/desktop/emergency-stop` and local shell state.

## Architecture

```
React windows  →  Tauri commands  →  Rust security + process manager  →  Python agent
                                 ↘  Win32 active-window / overlay / tray / shortcuts
```

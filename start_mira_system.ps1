# Launch MIRA Full Stack + Tauri desktop shell (backend, frontend, native overlay)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:MIRA_ROOT = $Root

Write-Host "Starting MIRA Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

Write-Host "Starting MIRA Frontend (http://localhost:3000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; pnpm dev"

Start-Sleep -Seconds 4
Write-Host "Starting MIRA Tauri desktop shell (overlay, tray, Alt+Shift+M)..." -ForegroundColor Magenta
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\desktop'; if (-not (Test-Path node_modules)) { pnpm install }; pnpm run dev"

Write-Host "MIRA desktop shell launching. Alt+Shift+M overlay, Ctrl+Shift+X emergency stop, tray Exit to quit." -ForegroundColor Green

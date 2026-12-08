# MIRA System Multi-Tab Extension for Citro Labs `ego lite`

This Manifest V3 extension connects every non-incognito open tab in your existing `ego lite` browser window to your local MIRA agent without requiring `--remote-debugging-port=9222`.

## Security Design
- Excludes incognito/private tabs and internal browser URLs (`chrome://`, `ego://`, `edge://`, `about:`).
- Never reads password fields, cookies, or form credentials.
- Scrubs sensitive key/token strings server-side before saving.
- Includes an **Auto-sync** toggle inside the popup so you can pause background syncing anytime.

## Load Unpacked in `ego lite`
1. Open `ego://extensions` (or `chrome://extensions`) in `ego lite`.
2. Toggle **Developer mode** ON.
3. Click **Load unpacked** and select `d:\InfoServices\POC\MIRA\extensions\ego-lite-bridge`.
4. Your open tabs sync automatically! You can now ask MIRA (via Web UI or System HUD `Alt+Shift+M`):
   - *"What tabs are open?"*
   - *"Switch to YouTube tab"*
   - *"Check my active browser tab"*

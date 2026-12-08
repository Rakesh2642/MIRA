"use client";

import { useEffect, useState } from "react";
import {
  invokeShell,
  isTauriShell,
  type PermissionStore,
  type ShellSettings,
  type ShellSnapshot,
} from "@/lib/desktop-shell";

export default function ShellSettingsPage() {
  const [snap, setSnap] = useState<ShellSnapshot | null>(null);
  const [perms, setPerms] = useState<PermissionStore | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inShell = isTauriShell();

  async function reload() {
    if (!inShell) {
      setError("Open this page from the MIRA desktop app to manage native permissions and autostart.");
      return;
    }
    try {
      const [snapshot, store] = await Promise.all([
        invokeShell<ShellSnapshot>("get_shell_snapshot"),
        invokeShell<PermissionStore>("list_permissions"),
      ]);
      setSnap(snapshot);
      setPerms(store);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load shell settings.");
    }
  }

  useEffect(() => {
    void reload();
  }, []);

  async function setMode(id: string, mode: "enabled" | "disabled" | "ask") {
    const next = await invokeShell<PermissionStore>("set_permission", { payload: { id, mode } });
    setPerms(next);
  }

  async function saveSettings(patch: Partial<ShellSettings>) {
    if (!snap) return;
    const next = { ...snap.settings, ...patch };
    const saved = await invokeShell<ShellSettings>("update_shell_settings", { settings: next });
    setSnap({ ...snap, settings: saved });
  }

  return (
    <main className="mx-auto max-w-2xl px-6 py-8">
      <h1 className="text-2xl font-semibold">MIRA desktop settings</h1>
      <p className="mt-2 text-sm text-[var(--text-secondary)]">
        The shell stays usable when the AI backend is offline. Permissions live in the native app, not in
        the webpage.
      </p>
      {error && <p className="mt-4 text-sm text-amber-200">{error}</p>}

      {snap && (
        <section className="glass-panel mt-6 rounded-3xl p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-violet-300">Diagnostics</h2>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-[var(--text-muted)]">Backend</dt>
              <dd>{snap.backend.status}</dd>
            </div>
            <div>
              <dt className="text-[var(--text-muted)]">Health</dt>
              <dd>{snap.backend.health}</dd>
            </div>
            <div>
              <dt className="text-[var(--text-muted)]">Platform</dt>
              <dd>
                {snap.platform} / {snap.display_backend}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--text-muted)]">Last heartbeat</dt>
              <dd>{snap.backend.last_heartbeat || "—"}</dd>
            </div>
          </dl>
          {snap.backend.last_error && (
            <p className="mt-3 text-xs text-rose-200">{snap.backend.last_error}</p>
          )}
          <div className="mt-4 flex gap-2">
            <button
              type="button"
              className="rounded-xl bg-violet-500 px-3 py-2 text-sm"
              onClick={() => void invokeShell("restart_backend")}
            >
              Restart backend
            </button>
            <button
              type="button"
              className="rounded-xl bg-white/10 px-3 py-2 text-sm"
              onClick={() => void invokeShell("emergency_stop", { reason: "Settings emergency stop" })}
            >
              Emergency stop
            </button>
          </div>
        </section>
      )}

      {snap && (
        <section className="glass-panel mt-4 rounded-3xl p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-violet-300">Startup</h2>
          <label className="mt-3 flex items-center justify-between text-sm">
            Keep running after the dashboard closes
            <input
              type="checkbox"
              checked={snap.settings.background_mode}
              onChange={(e) => void saveSettings({ background_mode: e.target.checked })}
            />
          </label>
          <label className="mt-3 flex items-center justify-between text-sm">
            Start hidden in the tray
            <input
              type="checkbox"
              checked={snap.settings.start_hidden}
              onChange={(e) => void saveSettings({ start_hidden: e.target.checked })}
            />
          </label>
          <label className="mt-3 flex items-center justify-between text-sm">
            Overlay always on top
            <input
              type="checkbox"
              checked={snap.settings.overlay_always_on_top}
              onChange={(e) => void saveSettings({ overlay_always_on_top: e.target.checked })}
            />
          </label>
          <p className="mt-4 text-xs text-[var(--text-muted)]">
            Shortcuts: Alt+Shift+M overlay · Ctrl+Shift+Space listen · Ctrl+Shift+M dashboard ·
            Ctrl+Shift+X emergency stop
          </p>
        </section>
      )}

      {perms && (
        <section className="glass-panel mt-4 rounded-3xl p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-violet-300">Permissions</h2>
          <div className="mt-3 space-y-3">
            {Object.values(perms.permissions).map((perm) => (
              <div key={perm.id} className="rounded-2xl bg-black/20 p-3">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium">{perm.id.replaceAll("_", " ")}</div>
                    <p className="text-xs text-[var(--text-secondary)]">{perm.explanation}</p>
                  </div>
                  <select
                    className="rounded-lg bg-black/40 px-2 py-1 text-xs"
                    value={perm.mode}
                    onChange={(e) => void setMode(perm.id, e.target.value as "enabled" | "disabled" | "ask")}
                  >
                    <option value="enabled">Enabled</option>
                    <option value="ask">Ask</option>
                    <option value="disabled">Disabled</option>
                  </select>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

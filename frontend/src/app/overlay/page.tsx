"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { MiraLogoMark } from "@/components/MiraMascot";
import { miraApi } from "@/lib/api";
import {
  OverlayState,
  invokeShell,
  isTauriShell,
  listenShell,
  overlayLabel,
  overlayTone,
  startOverlayDrag,
  type NativeWindowInfo,
  type ShellSnapshot,
} from "@/lib/desktop-shell";

export default function OverlayPage() {
  const [expanded, setExpanded] = useState(false);
  const [state, setState] = useState<OverlayState>("IDLE");
  const [backendOk, setBackendOk] = useState(true);
  const [active, setActive] = useState<NativeWindowInfo | null>(null);
  const [pending, setPending] = useState(0);
  const [input, setInput] = useState("");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      if (isTauriShell()) {
        const snap = await invokeShell<ShellSnapshot>("get_shell_snapshot");
        setState(snap.overlay_state);
        setBackendOk(snap.backend.status === "RUNNING");
        try {
          const win = await invokeShell<NativeWindowInfo>("get_active_window");
          setActive(win);
        } catch {
          setActive(null);
        }
      }
      const shell = await miraApi.getShellState();
      setPending(shell.pending_approvals);
      if (shell.emergency_stopped) setState("INTERRUPTED");
      else if (shell.pending_approvals > 0) setState("WAITING_FOR_APPROVAL");
      if (!isTauriShell()) setBackendOk(true);
    } catch {
      setBackendOk(false);
      setState("OFFLINE");
    }
  }, []);

  useEffect(() => {
    document.body.style.background = "transparent";
    document.documentElement.style.background = "transparent";
    void refresh();
    const timer = window.setInterval(() => void refresh(), 4000);
    let unlisten: (() => void) | undefined;
    void listenShell("mira://overlay/state", (payload) => {
      const next = (payload as { state?: OverlayState }).state;
      if (next) setState(next);
    }).then((fn) => {
      unlisten = fn;
    });
    return () => {
      window.clearInterval(timer);
      unlisten?.();
    };
  }, [refresh]);

  useEffect(() => {
    if (!isTauriShell()) return;
    void invokeShell("expand_overlay", { expanded });
  }, [expanded]);

  async function onAsk(event: FormEvent) {
    event.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    setBusy(true);
    setState("THINKING");
    try {
      const res = await miraApi.chat(text, conversationId);
      setConversationId(res.conversation_id);
      setReply(res.reply);
      setInput("");
      setState(res.tool_calls?.length ? "TOOL_EXECUTION" : "IDLE");
    } catch (err) {
      setReply(err instanceof Error ? err.message : "MIRA could not answer.");
      setState(backendOk ? "ERROR" : "OFFLINE");
    } finally {
      setBusy(false);
    }
  }

  async function emergencyStop() {
    try {
      if (isTauriShell()) {
        await invokeShell("emergency_stop", { reason: "Overlay emergency stop" });
      } else {
        await miraApi.emergencyStopDesktop("Overlay emergency stop");
      }
      setState("INTERRUPTED");
    } catch {
      setState("ERROR");
    }
  }

  const displayState: OverlayState = backendOk ? state : "OFFLINE";

  return (
    <main className="min-h-screen bg-transparent p-1 text-white">
      {!expanded ? (
        <button
          type="button"
          className="flex h-[84px] w-[84px] items-center justify-center rounded-full border border-white/25 bg-[#1b1438]/80 shadow-[0_12px_40px_rgba(76,29,149,0.55)] backdrop-blur-xl"
          onMouseDown={() => void startOverlayDrag()}
          onClick={() => setExpanded(true)}
          aria-label="Open MIRA assistant"
        >
          <span className={`absolute h-20 w-20 rounded-full ${overlayTone(displayState)} opacity-25 blur-md`} />
          <MiraLogoMark size={52} />
        </button>
      ) : (
        <section className="glass-panel flex h-[500px] w-[360px] flex-col rounded-[28px] p-4">
          <header
            className="mb-3 flex cursor-grab items-center justify-between"
            onMouseDown={() => void startOverlayDrag()}
          >
            <div className="flex items-center gap-2">
              <MiraLogoMark size={28} />
              <div>
                <div className="text-sm font-semibold">MIRA</div>
                <div className="text-[11px] text-violet-200/80">{overlayLabel(displayState)}</div>
              </div>
            </div>
            <div className="flex gap-1">
              <button
                type="button"
                className="rounded-full bg-white/10 px-2 py-1 text-[11px]"
                onClick={() => void invokeShell("show_window", { label: "main" }).catch(() => undefined)}
              >
                Dashboard
              </button>
              <button
                type="button"
                className="rounded-full bg-white/10 px-2 py-1 text-[11px]"
                onClick={() => setExpanded(false)}
              >
                Hide
              </button>
            </div>
          </header>

          <div className="mb-3 rounded-2xl bg-black/25 px-3 py-2 text-[11px] text-violet-100/90">
            <div className="font-medium text-white/90">Active app</div>
            <div className="truncate">
              {active ? `${active.process_name} — ${active.title}` : "Window context unavailable"}
            </div>
            {pending > 0 && (
              <button
                type="button"
                className="mt-1 text-amber-300 underline"
                onClick={() => void invokeShell("show_window", { label: "approval" }).catch(() => undefined)}
              >
                {pending} action{pending === 1 ? "" : "s"} waiting for approval
              </button>
            )}
          </div>

          <div className="min-h-0 flex-1 overflow-auto rounded-2xl bg-black/20 p-3 text-sm leading-relaxed text-violet-50">
            {reply || "Ask MIRA anything. Closing the dashboard keeps this assistant running."}
          </div>

          <form onSubmit={onAsk} className="mt-3 flex gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={displayState === "OFFLINE" ? "Backend offline — settings still work" : "Talk to MIRA"}
              className="flex-1 rounded-2xl border border-white/10 bg-black/30 px-3 py-2 text-sm outline-none"
            />
            <button
              type="submit"
              disabled={busy || displayState === "OFFLINE"}
              className="rounded-2xl bg-violet-500 px-3 py-2 text-sm font-medium disabled:opacity-40"
            >
              Send
            </button>
          </form>
          <button
            type="button"
            onClick={() => void emergencyStop()}
            className="mt-2 rounded-2xl border border-rose-400/40 bg-rose-500/15 py-2 text-xs font-semibold text-rose-100"
          >
            Emergency stop
          </button>
        </section>
      )}
    </main>
  );
}

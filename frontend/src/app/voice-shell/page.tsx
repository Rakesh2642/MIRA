"use client";

import { useEffect, useState } from "react";
import { overlayLabel, OverlayState, listenShell, overlayTone } from "@/lib/desktop-shell";

export default function VoiceShellPage() {
  const [state, setState] = useState<OverlayState>("IDLE");

  useEffect(() => {
    document.body.style.background = "transparent";
    let unlisten: (() => void) | undefined;
    void listenShell("mira://overlay/state", (payload) => {
      const next = (payload as { state?: OverlayState }).state;
      if (next) setState(next);
    }).then((fn) => {
      unlisten = fn;
    });
    return () => unlisten?.();
  }, []);

  return (
    <main className="flex min-h-screen items-center justify-center bg-transparent p-4">
      <section className="glass-panel flex w-full max-w-sm flex-col items-center rounded-[28px] px-6 py-5">
        <div className={`h-16 w-16 rounded-full ${overlayTone(state)} opacity-80 blur-[1px]`} />
        <p className="mt-4 text-sm font-medium">{overlayLabel(state)}</p>
        <p className="mt-1 text-center text-xs text-[var(--text-secondary)]">
          Listening continues while the dashboard is hidden. Ctrl+Shift+X stops all actions.
        </p>
      </section>
    </main>
  );
}

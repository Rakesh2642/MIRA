"use client";

import { useState } from "react";
import { invokeShell, isTauriShell } from "@/lib/desktop-shell";
import { miraApi } from "@/lib/api";

export default function ScreenViewerPage() {
  const [image, setImage] = useState<string | null>(null);
  const [message, setMessage] = useState(
    "Screen capture only runs after you enable screen_read and request a look at the desktop."
  );

  async function capture() {
    try {
      if (isTauriShell()) {
        const res = await invokeShell<{
          ok?: boolean;
          image_base64_png?: string;
          message?: string;
        }>("request_screen_capture", { payload: { window_title: null } });
        if (res.image_base64_png) {
          setImage(`data:image/png;base64,${res.image_base64_png}`);
          setMessage("Captured the requested window. This is not a continuous desktop recording.");
          return;
        }
        setMessage(res.message || "Capture blocked by permissions or safety policy.");
        return;
      }
      const res = await miraApi.captureDesktopScreen();
      if (res.image_base64_png) {
        setImage(`data:image/png;base64,${res.image_base64_png}`);
        setMessage("Captured via the agent backend.");
      } else {
        setMessage(res.message || "Capture failed.");
      }
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Capture failed.");
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-6">
      <h1 className="text-xl font-semibold">Screen understanding</h1>
      <p className="mt-2 text-sm text-[var(--text-secondary)]">{message}</p>
      <button
        type="button"
        onClick={() => void capture()}
        className="mt-4 rounded-xl bg-violet-500 px-4 py-2 text-sm font-medium"
      >
        Capture once
      </button>
      {image && (
        <img src={image} alt="Requested screen capture" className="mt-4 max-h-[420px] rounded-2xl border border-white/10" />
      )}
    </main>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { DesktopActionApprovalItem, miraApi } from "@/lib/api";

export default function ApprovalPage() {
  const [items, setItems] = useState<DesktopActionApprovalItem[]>([]);
  const [notice, setNotice] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const rows = await miraApi.listDesktopApprovals();
      setItems(rows);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not load approvals.");
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 3000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function decide(item: DesktopActionApprovalItem, approved: boolean) {
    try {
      await miraApi.decideDesktopApproval(item.id, approved, item.action_fingerprint);
      setNotice(approved ? "Action approved and executed." : "Action rejected.");
      await refresh();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Decision failed.");
    }
  }

  const pending = items.filter((item) => item.status === "pending");

  return (
    <main className="mx-auto max-w-lg px-5 py-6">
      <h1 className="text-xl font-semibold">Confirm desktop action</h1>
      <p className="mt-1 text-sm text-[var(--text-secondary)]">
        MIRA will not click, type, or launch unrecognized apps until you approve the exact target.
      </p>
      {notice && <p className="mt-3 text-sm text-amber-200">{notice}</p>}
      <div className="mt-5 space-y-3">
        {pending.length === 0 && (
          <div className="glass-panel rounded-2xl p-4 text-sm text-[var(--text-secondary)]">
            No pending approvals. Sensitive actions will appear here.
          </div>
        )}
        {pending.map((item) => (
          <article key={item.id} className="glass-panel rounded-2xl p-4">
            <div className="text-xs uppercase tracking-wide text-violet-300">{item.action}</div>
            <div className="mt-1 font-medium">{item.target_name || item.window_title}</div>
            <div className="mt-1 text-xs text-[var(--text-secondary)]">
              {item.process_name} · {item.window_title}
            </div>
            {item.value_masked && (
              <div className="mt-2 rounded-xl bg-black/30 px-3 py-2 text-xs">{item.value_masked}</div>
            )}
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                className="flex-1 rounded-xl bg-violet-500 py-2 text-sm font-medium"
                onClick={() => void decide(item, true)}
              >
                Allow once
              </button>
              <button
                type="button"
                className="flex-1 rounded-xl bg-white/10 py-2 text-sm"
                onClick={() => void decide(item, false)}
              >
                Block
              </button>
            </div>
          </article>
        ))}
      </div>
    </main>
  );
}

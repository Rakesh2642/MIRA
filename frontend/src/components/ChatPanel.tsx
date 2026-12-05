"use client";

import { FormEvent, useState } from "react";
import { Sparkles, User, Wrench } from "lucide-react";
import { miraApi, ToolCallRecord } from "@/lib/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  provider?: string;
  toolCalls?: ToolCallRecord[];
}

const SUGGESTIONS = [
  "Plan my day",
  "List my pending tasks",
  "Show my daily summary",
];

export function ChatPanel({ onDataChanged }: { onDataChanged: () => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Ready when you are. Ask a question, create a task, log an activity, or request your daily summary.",
      intent: "greeting",
    },
  ]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const userMsg: ChatMessage = {
      id: `${Date.now()}-user`,
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);

    try {
      const res = await miraApi.chat(trimmed, conversationId);
      setConversationId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-assistant`,
          role: "assistant",
          content: res.reply,
          intent: res.intent,
          provider: res.provider,
          toolCalls: res.tool_calls,
        },
      ]);
      if (res.tool_calls.length > 0) {
        onDataChanged();
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-err`,
          role: "assistant",
          content:
            err instanceof Error
              ? `Could not reach MIRA backend: ${err.message}`
              : "Request failed.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  return (
    <section className="rounded-xl glass-panel p-4 flex flex-col h-[390px]">
      <div className="flex items-center justify-between pb-3 border-b border-white/[0.08]">
        <h2 className="text-sm font-semibold text-zinc-100">
          MIRA Assistant
        </h2>
        {conversationId && (
          <span className="text-[11px] font-mono text-zinc-500 tabular-nums">
            {conversationId.slice(0, 8)}
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto py-3 space-y-3 pr-1">
        {messages.map((msg) => (
          <div key={msg.id} className="flex items-start gap-2.5 text-[13px]">
            <div className="mt-0.5 h-6 w-6 shrink-0 rounded-full border border-white/[0.1] bg-white/[0.05] flex items-center justify-center text-zinc-400">
              {msg.role === "user" ? (
                <User className="h-3.5 w-3.5" />
              ) : (
                <Sparkles className="h-3.5 w-3.5 text-sky-400" />
              )}
            </div>

            <div className="flex-1 space-y-1">
              <div
                className={`whitespace-pre-wrap leading-relaxed ${
                  msg.role === "user" ? "text-zinc-100 font-medium" : "text-zinc-300"
                }`}
              >
                {msg.content}
              </div>

              {msg.role === "assistant" &&
                (msg.toolCalls?.length || msg.provider) && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-400">
                    {msg.provider && (
                      <span className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5">
                        {msg.provider}
                      </span>
                    )}
                    {msg.toolCalls?.map((tc, idx) => (
                      <span
                        key={`${tc.name}-${idx}`}
                        className="inline-flex items-center gap-1 rounded bg-sky-400/10 text-sky-300 border border-sky-400/20 px-1.5 py-0.5"
                      >
                        <Wrench className="h-3 w-3" />
                        {tc.name}
                      </span>
                    ))}
                  </div>
                )}
            </div>
          </div>
        ))}
      </div>

      <div className="pt-2 pb-2 flex flex-wrap gap-1.5">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => void sendMessage(s)}
            className="text-[11px] rounded-lg glass-btn-secondary px-2.5 py-1 transition-colors"
          >
            {s}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="pt-1 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask MIRA anything..."
          className="flex-1 rounded-lg glass-well px-3 py-2 text-[13px] text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-sky-400/70"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="rounded-lg glass-btn-primary disabled:opacity-50 px-4 py-2 text-[13px] font-semibold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-300"
        >
          {sending ? "..." : "Send"}
        </button>
      </form>
    </section>
  );
}

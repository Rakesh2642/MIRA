"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Languages, Sparkles, User, Wrench } from "lucide-react";
import { miraApi, ToolCallRecord } from "@/lib/api";

type LangMode = "auto" | "en" | "ta" | "te" | "hi";

const CHAT_LANG_OPTIONS: { id: LangMode; label: string }[] = [
  { id: "auto", label: "Auto" },
  { id: "en", label: "EN" },
  { id: "ta", label: "தமிழ்" },
  { id: "te", label: "తెలుగు" },
  { id: "hi", label: "हिंदी" },
];

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  provider?: string;
  detectedLanguage?: string;
  responseLanguage?: string;
  isCodeMixed?: boolean;
  toneHint?: string;
  latencyMs?: number;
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
      content: "Hey, I'm MIRA. How can I help?",
      intent: "greeting",
    },
  ]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [languageMode, setLanguageMode] = useState<LangMode>("auto");

  const syncLanguageMode = useCallback(async () => {
    try {
      const pref = await miraApi.getVoicePreferences();
      setLanguageMode(
        pref.input_mode === "auto" ? "auto" : pref.preferred_response_language
      );
    } catch {
      // Non-fatal while booting
    }
  }, []);

  useEffect(() => {
    void syncLanguageMode();
  }, [syncLanguageMode]);

  const handleLanguageChange = async (mode: LangMode) => {
    setLanguageMode(mode);
    try {
      if (mode === "auto") {
        await miraApi.updateVoicePreferences({ input_mode: "auto" });
      } else {
        await miraApi.updateVoicePreferences({
          input_mode: "preferred",
          preferred_response_language: mode,
        });
      }
    } catch {
      // Keep UI responsive
    }
  };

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
          detectedLanguage: res.detected_language,
          responseLanguage: res.response_language,
          isCodeMixed: res.is_code_mixed,
          toneHint: res.tone_hint,
          latencyMs: res.latency_ms,
          toolCalls: res.tool_calls,
        },
      ]);
      if (res.tool_calls.length > 0) {
        onDataChanged();
      }
      void syncLanguageMode();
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
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/[0.08]">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-[#F7F4FF]">
            MIRA Assistant
          </h2>
          {conversationId && (
            <span className="text-[11px] font-mono text-[#82799F] tabular-nums">
              {conversationId.slice(0, 8)}
            </span>
          )}
        </div>

        <div
          className="flex items-center rounded-lg glass-well p-0.5 text-[11px]"
          title="Auto detects your language per turn; click a language to lock it"
        >
          <Languages className="h-3 w-3 text-violet-400 ml-1.5 mr-1 shrink-0" />
          {CHAT_LANG_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => void handleLanguageChange(opt.id)}
              className={`px-2 py-0.5 rounded-md transition-colors ${
                languageMode === opt.id
                  ? "bg-white/[0.12] text-violet-300 font-medium"
                  : "text-[#B9B0D0] hover:text-[#F7F4FF]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto py-3 space-y-3 pr-1">
        {messages.map((msg) => (
          <div key={msg.id} className="flex items-start gap-2.5 text-[13px]">
            <div className="mt-0.5 h-6 w-6 shrink-0 rounded-full border border-white/[0.1] bg-white/[0.05] flex items-center justify-center text-[#B9B0D0]">
              {msg.role === "user" ? (
                <User className="h-3.5 w-3.5" />
              ) : (
                <Sparkles className="h-3.5 w-3.5 text-violet-400" />
              )}
            </div>

            <div className="flex-1 space-y-1">
              <div
                className={`whitespace-pre-wrap leading-relaxed ${
                  msg.role === "user" ? "text-[#F7F4FF] font-medium" : "text-[#E5DEF8]"
                }`}
              >
                {msg.content}
              </div>

              {msg.role === "assistant" &&
                (msg.toolCalls?.length || msg.provider || msg.responseLanguage) && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[#B9B0D0]">
                    {msg.provider && (
                      <span className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5">
                        {msg.provider}
                      </span>
                    )}
                    {msg.responseLanguage && (
                      <span className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 uppercase tracking-wide text-[#E5DEF8]">
                        {msg.detectedLanguage &&
                        msg.detectedLanguage !== msg.responseLanguage
                          ? `${msg.detectedLanguage}→${msg.responseLanguage}`
                          : msg.responseLanguage}
                        {msg.isCodeMixed ? " · mix" : ""}
                      </span>
                    )}
                    {msg.toneHint && msg.toneHint !== "neutral" && (
                      <span className="rounded border border-violet-400/20 bg-violet-400/10 px-1.5 py-0.5 text-violet-300">
                        {msg.toneHint.replaceAll("_", " ")}
                      </span>
                    )}
                    {typeof msg.latencyMs === "number" && msg.latencyMs > 0 && (
                      <span className="text-[10px] text-[#82799F] tabular-nums">
                        {msg.latencyMs}ms
                      </span>
                    )}
                    {msg.toolCalls?.map((tc, idx) => (
                      <span
                        key={`${tc.name}-${idx}`}
                        className="inline-flex items-center gap-1 rounded bg-violet-400/10 text-violet-300 border border-violet-400/20 px-1.5 py-0.5"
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
          className="flex-1 rounded-lg glass-well px-3 py-2 text-[13px] text-[#F7F4FF] placeholder:text-[#82799F] focus:outline-none focus:ring-2 focus:ring-violet-400/70"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="rounded-lg glass-btn-primary disabled:opacity-50 px-4 py-2 text-[13px] font-semibold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-300"
        >
          {sending ? "..." : "Send"}
        </button>
      </form>
    </section>
  );
}

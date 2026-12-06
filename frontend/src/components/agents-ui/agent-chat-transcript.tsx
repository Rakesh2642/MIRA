"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  useChat,
  useTranscriptions,
  useVoiceAssistant,
} from "@livekit/components-react";
import { Send } from "lucide-react";
import { cn } from "@/lib/utils";
import { AgentChatIndicator } from "./agent-chat-indicator";

export interface AgentChatTranscriptProps {
  className?: string;
  compact?: boolean;
}

export function AgentChatTranscript({
  className,
  compact = false,
}: AgentChatTranscriptProps) {
  const { state, agentTranscriptions } = useVoiceAssistant();
  const roomTranscriptions = useTranscriptions();
  const { chatMessages, send, isSending } = useChat();
  const [text, setText] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const entries = [
    ...(roomTranscriptions.length > 0
      ? roomTranscriptions.map((t, idx) => ({
          id: t.streamInfo?.id || `tr-${idx}`,
          speaker: t.participantInfo?.identity || "participant",
          text: t.text,
          kind: "voice" as const,
        }))
      : agentTranscriptions.map((t, idx) => ({
          id: t.id || `ag-${idx}`,
          speaker: "MIRA",
          text: t.text,
          kind: "voice" as const,
        }))),
    ...chatMessages.map((m) => ({
      id: m.id,
      speaker: m.from?.identity || "user",
      text: m.message,
      kind: "chat" as const,
    })),
  ];

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [entries.length]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || isSending) return;
    await send(trimmed);
    setText("");
  };

  return (
    <div
      className={cn(
        "rounded-xl glass-well p-3 space-y-2.5",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium text-[#E5DEF8]">
          Agent Chat Transcript
        </span>
        <AgentChatIndicator state={state} />
      </div>

      <div
        ref={scrollRef}
        className={cn(
          "overflow-y-auto space-y-2 pr-1 text-xs",
          compact ? "max-h-28" : "max-h-48"
        )}
      >
        {entries.length === 0 ? (
          <p className="text-[#82799F]">
            Speak or send a message below — live voice transcriptions and room chat appear here.
          </p>
        ) : (
          entries.map((entry) => {
            const isUser = entry.speaker.toLowerCase().includes("user");
            return (
              <div
                key={entry.id}
                className={cn(
                  "rounded-lg px-2.5 py-1.5",
                  isUser
                    ? "bg-blue-500/15 border border-blue-500/20 text-blue-100"
                    : "bg-[#15102B] border border-[#34285A] text-[#F7F4FF]"
                )}
              >
                <span className="font-semibold text-blue-400 mr-1.5">
                  {entry.speaker}:
                </span>
                <span>{entry.text}</span>
              </div>
            );
          })
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Message MIRA in live room..."
          className="flex-1 rounded-lg border border-[#34285A] bg-[#15102B] px-3 py-1.5 text-xs text-white placeholder:text-[#82799F] focus:outline-none focus:border-blue-500"
        />
        <button
          type="submit"
          disabled={isSending || !text.trim()}
          className="inline-flex items-center gap-1 rounded-lg bg-blue-500 hover:bg-blue-400 disabled:opacity-50 px-3 py-1.5 text-xs font-medium text-white"
        >
          <Send className="h-3 w-3" />
          Send
        </button>
      </form>
    </div>
  );
}

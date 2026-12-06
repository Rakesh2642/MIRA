"use client";

import { AgentState } from "@livekit/components-react";
import { Loader2, Mic, Sparkles, Volume2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface AgentChatIndicatorProps {
  state: AgentState;
  className?: string;
}

export function AgentChatIndicator({
  state,
  className,
}: AgentChatIndicatorProps) {
  const label =
    state === "thinking"
      ? "MIRA is thinking..."
      : state === "speaking"
      ? "MIRA is speaking"
      : state === "listening"
      ? "Listening..."
      : state === "connecting"
      ? "Connecting..."
      : "Ready";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium",
        state === "speaking"
          ? "border-blue-500/40 bg-blue-500/15 text-blue-300"
          : state === "thinking"
          ? "border-amber-500/40 bg-amber-500/15 text-amber-200"
          : state === "listening"
          ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
          : "border-[#34285A] bg-[#15102B] text-[#E5DEF8]",
        className
      )}
    >
      {state === "thinking" || state === "connecting" ? (
        <Loader2 className="h-3 w-3 animate-spin" />
      ) : state === "speaking" ? (
        <Volume2 className="h-3 w-3" />
      ) : state === "listening" ? (
        <Mic className="h-3 w-3" />
      ) : (
        <Sparkles className="h-3 w-3" />
      )}
      <span>{label}</span>
    </span>
  );
}

"use client";

import { Track } from "livekit-client";
import { MessageSquare } from "lucide-react";
import { cn } from "@/lib/utils";
import { AgentDisconnectButton } from "./agent-disconnect-button";
import { AgentTrackControl } from "./agent-track-control";
import { AgentTrackToggle } from "./agent-track-toggle";

export interface AgentControlBarProps {
  onDisconnect?: () => void;
  showChatToggle?: boolean;
  chatOpen?: boolean;
  onToggleChat?: () => void;
  compact?: boolean;
  className?: string;
}

export function AgentControlBar({
  onDisconnect,
  showChatToggle = false,
  chatOpen = false,
  onToggleChat,
  compact = false,
  className,
}: AgentControlBarProps) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-2 rounded-xl glass-well p-2.5",
        className
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        {compact ? (
          <AgentTrackToggle source={Track.Source.Microphone} label="Mic" />
        ) : (
          <AgentTrackControl
            source={Track.Source.Microphone}
            kind="audioinput"
            label="Mic"
          />
        )}

        <AgentTrackToggle source={Track.Source.Camera} label="Camera" />
        <AgentTrackToggle source={Track.Source.ScreenShare} label="Screen" />

        {showChatToggle && onToggleChat && (
          <button
            type="button"
            onClick={onToggleChat}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors",
              chatOpen
                ? "border-blue-500/40 bg-blue-500/15 text-blue-300"
                : "border-[#34285A] bg-[#15102B] text-[#F7F4FF] hover:bg-[#1D1638]"
            )}
          >
            <MessageSquare className="h-3.5 w-3.5" />
            <span>Transcript</span>
          </button>
        )}
      </div>

      <AgentDisconnectButton onClick={onDisconnect} />
    </div>
  );
}

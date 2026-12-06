"use client";

import {
  AgentState,
  TrackReferenceOrPlaceholder,
  isTrackReference,
  useTrackVolume,
} from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface AgentAudioVisualizerAuraProps {
  state?: AgentState;
  audioTrack?: TrackReferenceOrPlaceholder;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function AgentAudioVisualizerAura({
  state = "listening",
  audioTrack,
  size = "md",
  className,
}: AgentAudioVisualizerAuraProps) {
  const volume = useTrackVolume(
    audioTrack && isTrackReference(audioTrack) ? audioTrack : undefined
  );

  const ringSize =
    size === "sm" ? "h-12 w-12" : size === "lg" ? "h-24 w-24" : "h-16 w-16";
  const coreSize =
    size === "sm" ? "h-8 w-8" : size === "lg" ? "h-14 w-14" : "h-11 w-11";

  const active = state === "speaking" || state === "listening" || state === "thinking";
  const dynamicScale = 1 + Math.min(0.45, volume * 1.4);

  return (
    <div
      className={cn(
        "relative flex items-center justify-center select-none",
        className
      )}
    >
      <div
        className={cn(
          "rounded-full blur-md transition-transform duration-150",
          ringSize,
          state === "speaking"
            ? "bg-violet-400"
            : state === "thinking"
              ? "bg-amber-400 animate-pulse"
              : "bg-violet-500/80",
          active ? "opacity-80" : "opacity-40"
        )}
        style={{ transform: `scale(${dynamicScale})` }}
      />
      <div
        className={cn(
          "absolute rounded-full border border-violet-300/50 bg-[#050811]/85 flex items-center justify-center text-[9px] font-mono uppercase tracking-wider text-violet-200",
          coreSize
        )}
      >
        {state}
      </div>
    </div>
  );
}

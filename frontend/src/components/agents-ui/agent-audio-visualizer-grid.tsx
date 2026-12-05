"use client";

import {
  AgentState,
  TrackReferenceOrPlaceholder,
  useMultibandTrackVolume,
} from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface AgentAudioVisualizerGridProps {
  state?: AgentState;
  audioTrack?: TrackReferenceOrPlaceholder;
  rows?: number;
  cols?: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function AgentAudioVisualizerGrid({
  state = "listening",
  audioTrack,
  rows = 3,
  cols = 6,
  size = "md",
  className,
}: AgentAudioVisualizerGridProps) {
  const total = rows * cols;
  const bands = useMultibandTrackVolume(audioTrack, {
    bands: total,
    loPass: 60,
    hiPass: 500,
    updateInterval: 50,
  });

  const active = state === "speaking" || state === "listening" || state === "thinking";
  const cellClass =
    size === "sm" ? "h-2 w-2" : size === "lg" ? "h-4 w-4" : "h-3 w-3";

  return (
    <div
      className={cn("grid gap-1.5 items-center justify-center", className)}
      style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}
    >
      {Array.from({ length: total }).map((_, idx) => {
        const level = bands[idx] ?? 0;
        const lit = active && (level > 0.08 || (state === "thinking" && idx % 3 === 0));
        const opacity = lit ? Math.min(1, 0.45 + level * 1.4) : 0.25;
        return (
          <span
            key={idx}
            className={cn(
              "rounded-sm transition-all duration-100",
              cellClass,
              state === "speaking"
                ? "bg-blue-400"
                : state === "thinking"
                ? "bg-amber-400 animate-pulse"
                : "bg-blue-500"
            )}
            style={{
              opacity,
              transform: lit ? `scale(${1 + Math.min(0.4, level)})` : "scale(0.95)",
            }}
          />
        );
      })}
    </div>
  );
}

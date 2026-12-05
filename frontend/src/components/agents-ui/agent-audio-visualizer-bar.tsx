"use client";

import { AgentState, BarVisualizer, TrackReferenceOrPlaceholder } from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface AgentAudioVisualizerBarProps {
  state?: AgentState;
  audioTrack?: TrackReferenceOrPlaceholder;
  barCount?: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_CLASSES = {
  sm: "h-10",
  md: "h-14",
  lg: "h-20",
};

export function AgentAudioVisualizerBar({
  state = "listening",
  audioTrack,
  barCount = 9,
  size = "md",
  className,
}: AgentAudioVisualizerBarProps) {
  return (
    <BarVisualizer
      state={state}
      barCount={barCount}
      trackRef={audioTrack}
      className={cn(
        "w-full flex items-center justify-center gap-1.5",
        SIZE_CLASSES[size],
        className
      )}
    />
  );
}

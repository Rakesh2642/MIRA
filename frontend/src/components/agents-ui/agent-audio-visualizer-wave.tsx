"use client";

import {
  AgentState,
  TrackReferenceOrPlaceholder,
  useAudioWaveform,
} from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface AgentAudioVisualizerWaveProps {
  state?: AgentState;
  audioTrack?: TrackReferenceOrPlaceholder;
  barCount?: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function AgentAudioVisualizerWave({
  state = "listening",
  audioTrack,
  barCount = 28,
  size = "md",
  className,
}: AgentAudioVisualizerWaveProps) {
  const { bars } = useAudioWaveform(audioTrack, {
    barCount,
    volMultiplier: 1.4,
    updateInterval: 45,
  });

  const height = size === "sm" ? 40 : size === "lg" ? 80 : 58;
  const width = 260;
  const mid = height / 2;

  const points = (bars.length > 0 ? bars : Array(barCount).fill(0.05)).map((v, i) => {
    const x = (i / Math.max(1, barCount - 1)) * width;
    const amp =
      state === "thinking"
        ? Math.sin(i * 0.7) * 6
        : Math.max(2, v * (height * 0.42)) * (i % 2 === 0 ? 1 : -1);
    return `${x.toFixed(1)},${(mid + amp).toFixed(1)}`;
  });

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={cn("w-full max-w-md overflow-visible", className)}
      style={{ height }}
    >
      <polyline
        fill="none"
        stroke={state === "speaking" ? "#3b82f6" : "#60a5fa"}
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points.join(" ")}
      />
    </svg>
  );
}

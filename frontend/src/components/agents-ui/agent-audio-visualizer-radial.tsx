"use client";

import {
  AgentState,
  TrackReferenceOrPlaceholder,
  useMultibandTrackVolume,
} from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface AgentAudioVisualizerRadialProps {
  state?: AgentState;
  audioTrack?: TrackReferenceOrPlaceholder;
  barCount?: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function AgentAudioVisualizerRadial({
  state = "listening",
  audioTrack,
  barCount = 24,
  size = "md",
  className,
}: AgentAudioVisualizerRadialProps) {
  const bands = useMultibandTrackVolume(audioTrack, {
    bands: barCount,
    loPass: 80,
    hiPass: 600,
    updateInterval: 45,
  });

  const boxSize = size === "sm" ? 72 : size === "lg" ? 120 : 96;
  const radius = boxSize / 2 - 14;
  const cx = boxSize / 2;
  const cy = boxSize / 2;

  return (
    <div className={cn("relative flex items-center justify-center", className)}>
      <svg width={boxSize} height={boxSize} viewBox={`0 0 ${boxSize} ${boxSize}`}>
        {Array.from({ length: barCount }).map((_, i) => {
          const angle = (i / barCount) * Math.PI * 2 - Math.PI / 2;
          const level = bands[i] ?? 0;
          const baseLen = state === "thinking" ? 6 + ((i % 4) * 2) : 4 + level * 16;
          const x1 = cx + Math.cos(angle) * radius;
          const y1 = cy + Math.sin(angle) * radius;
          const x2 = cx + Math.cos(angle) * (radius + baseLen);
          const y2 = cy + Math.sin(angle) * (radius + baseLen);

          return (
            <line
              key={i}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={state === "speaking" ? "#3b82f6" : "#60a5fa"}
              strokeWidth={2.2}
              strokeLinecap="round"
              opacity={0.45 + Math.min(0.55, level * 1.3)}
            />
          );
        })}
      </svg>
      <span className="absolute text-[9px] font-mono uppercase tracking-wider text-slate-300">
        {state}
      </span>
    </div>
  );
}

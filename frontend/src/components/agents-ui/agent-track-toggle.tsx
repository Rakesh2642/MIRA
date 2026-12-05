"use client";

import { TrackToggle } from "@livekit/components-react";
import { Track } from "livekit-client";
import { cn } from "@/lib/utils";

export type SupportedToggleSource =
  | Track.Source.Microphone
  | Track.Source.Camera
  | Track.Source.ScreenShare;

export interface AgentTrackToggleProps {
  source: SupportedToggleSource;
  label?: string;
  className?: string;
}

export function AgentTrackToggle({
  source,
  label,
  className,
}: AgentTrackToggleProps) {
  return (
    <TrackToggle
      source={source}
      className={cn(
        "!inline-flex !items-center !gap-1.5 !rounded-lg !border !border-zinc-800 !bg-zinc-900 hover:!bg-zinc-800 !px-3 !py-1.5 !text-xs !font-medium !text-zinc-100 data-[lk-enabled=true]:!border-blue-500/50 data-[lk-enabled=true]:!bg-blue-500/20 data-[lk-enabled=true]:!text-blue-300 !transition-colors",
        className
      )}
    >
      {label}
    </TrackToggle>
  );
}

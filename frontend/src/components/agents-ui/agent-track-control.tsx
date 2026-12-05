"use client";

import {
  MediaDeviceMenu,
  useLocalParticipant,
  useTrackVolume,
} from "@livekit/components-react";
import { Track } from "livekit-client";
import { AgentTrackToggle, SupportedToggleSource } from "./agent-track-toggle";
import { cn } from "@/lib/utils";

export interface AgentTrackControlProps {
  source: SupportedToggleSource;
  kind?: "audioinput" | "videoinput" | "audiooutput";
  label?: string;
  showVolumeMeter?: boolean;
  className?: string;
}

export function AgentTrackControl({
  source,
  kind = "audioinput",
  label,
  showVolumeMeter = true,
  className,
}: AgentTrackControlProps) {
  const { microphoneTrack } = useLocalParticipant();
  const volume = useTrackVolume(
    source === Track.Source.Microphone
      ? microphoneTrack?.audioTrack
      : undefined
  );

  return (
    <div
      className={cn(
        "inline-flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-950/70 p-1",
        className
      )}
    >
      <AgentTrackToggle source={source} label={label} />

      {showVolumeMeter && source === Track.Source.Microphone && (
        <div
          className="h-5 w-1.5 rounded-full bg-slate-800 overflow-hidden flex items-end mx-0.5"
          title="Microphone input level"
        >
          <div
            className="w-full bg-emerald-400 transition-all duration-75"
            style={{ height: `${Math.min(100, Math.round(volume * 140))}%` }}
          />
        </div>
      )}

      <MediaDeviceMenu
        kind={kind}
        className="!rounded-lg !border !border-slate-700/80 !bg-slate-900 !px-2 !py-1.5 !text-xs !text-slate-300 hover:!bg-slate-800"
      />
    </div>
  );
}

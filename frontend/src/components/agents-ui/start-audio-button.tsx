"use client";

import { StartAudio } from "@livekit/components-react";
import { cn } from "@/lib/utils";

export interface StartAudioButtonProps {
  label?: string;
  className?: string;
}

export function StartAudioButton({
  label = "Enable Audio",
  className,
}: StartAudioButtonProps) {
  return (
    <StartAudio
      label={label}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/25 transition-colors",
        className
      )}
    />
  );
}

"use client";

import { DisconnectButton } from "@livekit/components-react";
import { PhoneOff } from "lucide-react";
import { cn } from "@/lib/utils";

export interface AgentDisconnectButtonProps {
  onClick?: () => void;
  className?: string;
  label?: string;
}

export function AgentDisconnectButton({
  onClick,
  className,
  label = "End Session",
}: AgentDisconnectButtonProps) {
  return (
    <DisconnectButton
      onClick={onClick}
      className={cn(
        "!inline-flex !items-center !gap-1.5 !rounded-lg !border !border-rose-500/30 !bg-rose-500/15 !px-3 !py-1.5 !text-xs !font-medium !text-rose-200 hover:!bg-rose-500/25 !transition-colors",
        className
      )}
    >
      <PhoneOff className="h-3.5 w-3.5" />
      <span>{label}</span>
    </DisconnectButton>
  );
}

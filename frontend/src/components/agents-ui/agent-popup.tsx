"use client";

import { useState } from "react";
import { useVoiceAssistant } from "@livekit/components-react";
import { Maximize2, Mic, Minimize2, X } from "lucide-react";
import { AgentAudioVisualizerAura } from "./agent-audio-visualizer-aura";
import { AgentChatIndicator } from "./agent-chat-indicator";
import { AgentChatTranscript } from "./agent-chat-transcript";
import { AgentControlBar } from "./agent-control-bar";
import { useMiraVoiceSession } from "./agent-session-provider";
import { StartAudioButton } from "./start-audio-button";

function ConnectedPopupBody({ onOpenFullView }: { onOpenFullView: () => void }) {
  const { state, audioTrack } = useVoiceAssistant();
  const { disconnect } = useMiraVoiceSession();
  const [expanded, setExpanded] = useState(true);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <AgentChatIndicator state={state} />
        <div className="flex items-center gap-1">
          <StartAudioButton label="Audio" className="px-2 py-1 text-[10px]" />
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="p-1 rounded text-slate-400 hover:text-white"
            title={expanded ? "Minimize" : "Expand"}
          >
            {expanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={onOpenFullView}
            className="text-[10px] rounded border border-slate-700 px-2 py-0.5 text-slate-300 hover:text-white"
          >
            Full Studio
          </button>
        </div>
      </div>

      <div className="flex justify-center py-2">
        <AgentAudioVisualizerAura state={state} audioTrack={audioTrack} size="md" />
      </div>

      {expanded && <AgentChatTranscript compact />}

      <AgentControlBar compact onDisconnect={disconnect} />
    </div>
  );
}

export function AgentPopup({
  activeSection,
  onOpenFullView,
}: {
  activeSection: string;
  onOpenFullView: () => void;
}) {
  const { connected, connecting, connect, tokenInfo, error } =
    useMiraVoiceSession();
  const [open, setOpen] = useState(false);

  // Hide popup when user is already looking at the main Dashboard or Voice Studio
  if (activeSection === "dashboard" || activeSection === "voice") {
    return null;
  }

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex items-center gap-2 rounded-full glass-panel hover:border-white/20 px-4 py-2.5 text-xs font-medium text-white shadow-xl"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              connected
                ? "bg-emerald-400 animate-pulse"
                : "bg-violet-400 shadow-[0_0_8px_rgba(139,92,246,0.8)]"
            }`}
          />
          <Mic className="h-3.5 w-3.5 text-violet-400" />
          <span>{connected ? "MIRA Live" : "Ask MIRA"}</span>
        </button>
      ) : (
        <div className="w-80 sm:w-96 rounded-xl glass-panel p-4 shadow-2xl space-y-3">
          <div className="flex items-center justify-between border-b border-white/[0.08] pb-2">
            <span className="text-xs font-semibold text-white">
              MIRA Quick Voice
            </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-[#B9B0D0] hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {connected ? (
            <ConnectedPopupBody
              onOpenFullView={() => {
                setOpen(false);
                onOpenFullView();
              }}
            />
          ) : (
            <div className="space-y-3 text-xs">
              <p className="text-[#B9B0D0]">
                Start a live voice session without leaving your current workspace.
              </p>
              {error && <p className="text-rose-300">{error}</p>}
              {tokenInfo && !tokenInfo.configured && (
                <p className="text-amber-300">{tokenInfo.message}</p>
              )}
              <button
                type="button"
                disabled={connecting}
                onClick={() => void connect()}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg glass-btn-primary disabled:opacity-50 py-2 text-xs font-semibold"
              >
                <Mic className="h-3.5 w-3.5" />
                {connecting ? "Connecting..." : "Connect Voice"}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

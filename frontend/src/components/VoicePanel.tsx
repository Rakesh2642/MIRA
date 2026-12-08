"use client";

import { useCallback, useEffect, useState } from "react";
import {
  VideoTrack,
  isTrackReference,
  useConnectionState,
  useDataChannel,
  useTracks,
  useVoiceAssistant,
} from "@livekit/components-react";
import { ConnectionState, Track } from "livekit-client";
import { AlertCircle, Camera, Languages, Mic, MicOff, Monitor } from "lucide-react";
import { miraApi } from "@/lib/api";
import { useWakeWordListener } from "@/hooks/useWakeWord";
import {
  AgentAudioVisualizerAura,
  AgentAudioVisualizerBar,
  AgentAudioVisualizerGrid,
  AgentAudioVisualizerRadial,
  AgentAudioVisualizerWave,
  AgentChatIndicator,
  AgentChatTranscript,
  AgentControlBar,
  StartAudioButton,
  useMiraVoiceSession,
} from "@/components/agents-ui";

export type VisualizerStyle = "bar" | "wave" | "radial" | "grid" | "aura";

const IDLE_BAR_HEIGHTS = [
  24, 38, 54, 72, 46, 86, 60, 42, 68, 92, 52, 74, 48, 82, 58, 40, 64, 76, 44,
  56, 36, 48, 30, 22,
];

type LangMode = "auto" | "en" | "ta" | "te" | "hi";

const LANG_OPTIONS: { id: LangMode; label: string }[] = [
  { id: "auto", label: "Auto" },
  { id: "en", label: "EN" },
  { id: "ta", label: "தமிழ்" },
  { id: "te", label: "తెలుగు" },
  { id: "hi", label: "हिंदी" },
];

function ActiveVoiceStage({
  visualizerStyle,
  compact,
  languageMode,
  onSyncPreferences,
}: {
  visualizerStyle: VisualizerStyle;
  compact: boolean;
  languageMode: LangMode;
  onSyncPreferences: () => void;
}) {
  const { state, audioTrack } = useVoiceAssistant();
  const connectionState = useConnectionState();
  const { disconnect } = useMiraVoiceSession();
  const [showTranscript, setShowTranscript] = useState(!compact);
  const { send: sendLanguage } = useDataChannel("mira.language");
  useDataChannel("mira.refresh", () => {
    onSyncPreferences();
  });

  useEffect(() => {
    if (connectionState !== ConnectionState.Connected) return;
    let cancelled = false;
    const syncLang = async () => {
      try {
        const payload = new TextEncoder().encode(JSON.stringify({ mode: languageMode }));
        if (!cancelled) {
          await sendLanguage(payload, { reliable: true, topic: "mira.language" });
        }
      } catch {
        // Ignore transient PeerConnection close while room disconnects/reconnects
      }
    };
    void syncLang();
    return () => {
      cancelled = true;
    };
  }, [connectionState, languageMode, sendLanguage]);

  const videoTracks = useTracks([
    { source: Track.Source.Camera, withPlaceholder: false },
    { source: Track.Source.ScreenShare, withPlaceholder: false },
  ]).filter(isTrackReference);

  return (
    <div data-lk-theme="default" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <AgentChatIndicator state={state} />
        <StartAudioButton label="Enable Audio" />
      </div>

      <div
        className={`${
          compact ? "h-24" : "h-36"
        } flex items-center justify-center rounded-lg glass-well px-4 overflow-hidden`}
      >
        {visualizerStyle === "bar" && (
          <AgentAudioVisualizerBar
            state={state}
            audioTrack={audioTrack}
            barCount={15}
            size={compact ? "md" : "lg"}
          />
        )}
        {visualizerStyle === "wave" && (
          <AgentAudioVisualizerWave
            state={state}
            audioTrack={audioTrack}
            size={compact ? "md" : "lg"}
          />
        )}
        {visualizerStyle === "radial" && (
          <AgentAudioVisualizerRadial
            state={state}
            audioTrack={audioTrack}
            size={compact ? "md" : "lg"}
          />
        )}
        {visualizerStyle === "grid" && (
          <AgentAudioVisualizerGrid
            state={state}
            audioTrack={audioTrack}
            size={compact ? "md" : "lg"}
          />
        )}
        {visualizerStyle === "aura" && (
          <AgentAudioVisualizerAura
            state={state}
            audioTrack={audioTrack}
            size={compact ? "md" : "lg"}
          />
        )}
      </div>

      {videoTracks.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {videoTracks.map((trackRef) => (
            <div
              key={`${trackRef.participant.identity}-${trackRef.source}`}
              className="rounded-lg glass-well overflow-hidden"
            >
              <div className="px-2.5 py-1 text-[10px] uppercase tracking-wide text-[#B9B0D0] border-b border-white/[0.08] flex justify-between">
                <span>
                  {trackRef.source === Track.Source.ScreenShare
                    ? "Screen Share Vision"
                    : "Camera Vision"}
                </span>
                <span className="text-emerald-400">Live</span>
              </div>
              <VideoTrack
                trackRef={trackRef}
                className="w-full h-36 object-cover"
              />
            </div>
          ))}
        </div>
      )}

      {showTranscript && <AgentChatTranscript compact={compact} />}

      <AgentControlBar
        compact={compact}
        showChatToggle
        chatOpen={showTranscript}
        onToggleChat={() => setShowTranscript((v) => !v)}
        onDisconnect={disconnect}
      />
    </div>
  );
}

export function VoicePanel({ compact = false }: { compact?: boolean }) {
  const { tokenInfo, connected, connecting, error, connect } =
    useMiraVoiceSession();
  const localVoice = useWakeWordListener({});
  const [visualizerStyle, setVisualizerStyle] =
    useState<VisualizerStyle>("bar");
  const [languageMode, setLanguageMode] = useState<LangMode>("auto");

  const loadLanguageMode = useCallback(async () => {
    try {
      const pref = await miraApi.getVoicePreferences();
      setLanguageMode(
        pref.input_mode === "auto" ? "auto" : pref.preferred_response_language
      );
    } catch {
      // Keep UI responsive while offline
    }
  }, []);

  useEffect(() => {
    void loadLanguageMode();
  }, [loadLanguageMode]);

  const handleSelectLanguage = async (mode: LangMode) => {
    setLanguageMode(mode);
    try {
      if (mode === "auto") {
        await miraApi.updateVoicePreferences({ input_mode: "auto" });
      } else {
        await miraApi.updateVoicePreferences({
          input_mode: "preferred",
          preferred_response_language: mode,
        });
      }
    } catch {
      // Non-fatal if API is temporarily unreachable
    }
  };

  return (
    <section className="rounded-xl glass-panel p-4 space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-[#F7F4FF]">
            Voice &amp; Vision
          </h2>
          <span className="text-[10px] rounded-full border border-white/[0.08] bg-white/[0.04] px-2 py-0.5 text-[#B9B0D0]">
            {languageMode === "auto"
              ? "Auto-mirror"
              : `Locked: ${languageMode.toUpperCase()}`}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div
            className="flex items-center rounded-lg glass-well p-0.5 text-[11px]"
            title="Switch between automatic language detection and manual language lock"
          >
            <Languages className="h-3 w-3 text-violet-400 ml-1.5 mr-1 shrink-0" />
            {LANG_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => void handleSelectLanguage(opt.id)}
                className={`px-2 py-1 rounded-md transition-colors ${
                  languageMode === opt.id
                    ? "bg-white/[0.12] text-violet-300 font-medium"
                    : "text-[#B9B0D0] hover:text-[#F7F4FF]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div className="flex rounded-lg glass-well p-0.5 text-[11px]">
            {(["bar", "wave", "radial", "grid", "aura"] as VisualizerStyle[]).map(
              (style) => (
                <button
                  key={style}
                  type="button"
                  onClick={() => setVisualizerStyle(style)}
                  className={`px-2 py-1 rounded-md capitalize transition-colors ${
                    visualizerStyle === style
                      ? "bg-white/[0.12] text-violet-300 font-medium"
                      : "text-[#B9B0D0] hover:text-[#F7F4FF]"
                  }`}
                >
                  {style}
                </button>
              )
            )}
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {tokenInfo && !tokenInfo.configured && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200 flex items-start gap-2">
          <MicOff className="h-4 w-4 shrink-0 mt-0.5" />
          <div>
            <p className="font-medium">LiveKit credentials required</p>
            <p className="mt-0.5 text-amber-200/80">{tokenInfo.message}</p>
          </div>
        </div>
      )}

      {connected ? (
        <ActiveVoiceStage
          visualizerStyle={visualizerStyle}
          compact={compact}
          languageMode={languageMode}
          onSyncPreferences={() => void loadLanguageMode()}
        />
      ) : (
        <div className="space-y-3">
          <div className="h-24 flex items-center justify-center gap-1.5 rounded-lg glass-well px-4">
            {IDLE_BAR_HEIGHTS.map((pct, idx) => (
              <span
                key={idx}
                className="w-1.5 rounded-full bg-violet-400/30"
                style={{ height: `${pct}%` }}
              />
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={connecting}
              onClick={() => void connect()}
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-lg glass-btn-primary disabled:opacity-50 py-2.5 px-4 text-[13px] font-semibold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-300"
            >
              <Mic className="h-4 w-4" />
              {connecting ? "Connecting..." : "Start Voice"}
            </button>
            <button
              type="button"
              onClick={() => void localVoice.toggleLocalMic()}
              title="Talk directly using local Whisper ASR (works offline in ego lite)"
              className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-2.5 px-3 text-xs font-medium transition-colors ${
                localVoice.recordingClip
                  ? "bg-rose-500/80 text-white border border-rose-300/50 animate-pulse"
                  : "glass-btn-secondary text-[#C4B5FD]"
              }`}
            >
              <Mic className="h-3.5 w-3.5" />
              <span>{localVoice.recordingClip ? "Send Clip" : "Local Whisper Mic"}</span>
            </button>
            <button
              type="button"
              disabled={connecting}
              onClick={() => void connect()}
              title="Start voice session to enable camera"
              aria-label="Enable camera after connecting"
              className="rounded-lg glass-btn-secondary p-2.5 transition-colors"
            >
              <Camera className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={connecting}
              onClick={() => void connect()}
              title="Start voice session to share screen"
              aria-label="Enable screen share after connecting"
              className="rounded-lg glass-btn-secondary p-2.5 transition-colors"
            >
              <Monitor className="h-4 w-4" />
            </button>
          </div>
          {localVoice.lastError && (
            <p className="text-[11px] text-amber-300">{localVoice.lastError}</p>
          )}
          {localVoice.logs[0] && (
            <div className="rounded-lg glass-well p-2.5 text-xs space-y-1">
              <div className="text-[10px] text-[#82799F]">
                Local Whisper &ldquo;{localVoice.logs[0].transcript}&rdquo;
              </div>
              <p className="text-[#F7F4FF]">{localVoice.logs[0].reply}</p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

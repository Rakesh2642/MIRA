"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { miraApi, ToolCallRecord } from "@/lib/api";

export type WakeStatus = "off" | "standby" | "listening" | "processing" | "speaking";

export interface VoiceCommandLog {
  id: string;
  heardAt: string;
  transcript: string;
  reply: string;
  tools: ToolCallRecord[];
}

interface SpeechRecognitionAlt {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlt;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionInstance;

const WAKE_REGEX =
  /\b(?:hey|hi|ok|okay)\s+(?:mira|meera|myra|miro|mirror)\b[,:\s]*(.*)/i;

function playGentleChime() {
  if (typeof window === "undefined") return;
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(523.25, now);
    osc.frequency.exponentialRampToValueAtTime(783.99, now + 0.14);
    gain.gain.setValueAtTime(0.08, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.26);
  } catch {
    // Audio playback may be blocked prior to gesture
  }
}

export function useWakeWordListener({
  onDataChanged,
  speakReplies = true,
}: {
  onDataChanged?: () => void;
  speakReplies?: boolean;
}) {
  const [enabled, setEnabled] = useState(false);
  const [supported, setSupported] = useState(true);
  const [status, setStatus] = useState<WakeStatus>("off");
  const [liveTranscript, setLiveTranscript] = useState("");
  const [lastError, setLastError] = useState<string | null>(null);
  const [logs, setLogs] = useState<VoiceCommandLog[]>([]);

  const enabledRef = useRef(false);
  const awaitingCommandRef = useRef(false);
  const convoIdRef = useRef<string | null>(null);
  const recRef = useRef<SpeechRecognitionInstance | null>(null);
  const busyRef = useRef(false);

  const getRecognitionCtor = (): SpeechRecognitionCtor | null => {
    if (typeof window === "undefined") return null;
    const w = window as unknown as {
      SpeechRecognition?: SpeechRecognitionCtor;
      webkitSpeechRecognition?: SpeechRecognitionCtor;
    };
    return w.SpeechRecognition || w.webkitSpeechRecognition || null;
  };

  useEffect(() => {
    setSupported(getRecognitionCtor() !== null);
  }, []);

  const speakText = useCallback(
    (text: string, lang = "en") => {
      if (!speakReplies || typeof window === "undefined" || !("speechSynthesis" in window)) {
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        const langMap: Record<string, string> = {
          en: "en-US",
          ta: "ta-IN",
          te: "te-IN",
          hi: "hi-IN",
        };
        utter.lang = langMap[lang] || "en-US";
        utter.rate = 1.02;
        utter.onstart = () => setStatus("speaking");
        utter.onend = () => {
          setStatus(enabledRef.current ? "standby" : "off");
        };
        window.speechSynthesis.speak(utter);
        setTimeout(() => {
          setStatus((cur) =>
            cur === "speaking" ? (enabledRef.current ? "standby" : "off") : cur
          );
        }, 6000);
      } catch {
        setStatus(enabledRef.current ? "standby" : "off");
      }
    },
    [speakReplies]
  );

  const dispatchCommand = useCallback(
    async (commandText: string) => {
      const cleaned = commandText.trim();
      if (!cleaned || busyRef.current) return;
      busyRef.current = true;
      awaitingCommandRef.current = false;
      setStatus("processing");
      setLiveTranscript(cleaned);
      setLastError(null);

      try {
        const res = await miraApi.chat(cleaned, convoIdRef.current);
        convoIdRef.current = res.conversation_id;
        const entry: VoiceCommandLog = {
          id: `${Date.now()}`,
          heardAt: new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          }),
          transcript: cleaned,
          reply: res.reply,
          tools: res.tool_calls || [],
        };
        setLogs((prev) => [entry, ...prev].slice(0, 12));
        if ((res.tool_calls || []).length > 0) {
          onDataChanged?.();
        }
        if (
          typeof document !== "undefined" &&
          document.hidden &&
          "Notification" in window &&
          Notification.permission === "granted"
        ) {
          new Notification("MIRA Voice", { body: res.reply.slice(0, 140) });
        }
        speakText(res.reply, res.response_language || "en");
      } catch (err) {
        setLastError(err instanceof Error ? err.message : "Voice command failed");
      } finally {
        busyRef.current = false;
        setStatus((cur) =>
          cur === "speaking" ? cur : enabledRef.current ? "standby" : "off"
        );
      }
    },
    [onDataChanged, speakReplies, speakText]
  );

  const stopListening = useCallback(() => {
    enabledRef.current = false;
    awaitingCommandRef.current = false;
    setEnabled(false);
    setStatus("off");
    if (recRef.current) {
      try {
        recRef.current.stop();
      } catch {
        // already stopped
      }
      recRef.current = null;
    }
  }, []);

  const startListening = useCallback(() => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) {
      setSupported(false);
      setLastError("Browser SpeechRecognition unavailable; use Studio mic or text test below.");
      return;
    }
    setLastError(null);
    enabledRef.current = true;
    setEnabled(true);
    setStatus("standby");

    if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
      void Notification.requestPermission().catch(() => undefined);
    }

    const startEngine = () => {
      if (!enabledRef.current) return;
      const rec = new Ctor();
      rec.continuous = true;
      rec.interimResults = true;
      rec.lang = "en-US";
      recRef.current = rec;

      rec.onresult = (event) => {
        if (busyRef.current) return;
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i];
          const chunk = result[0]?.transcript?.trim() || "";
          if (!chunk) continue;

          if (awaitingCommandRef.current) {
            setLiveTranscript(chunk);
            if (result.isFinal) {
              void dispatchCommand(chunk);
            }
            continue;
          }

          const wakeMatch = WAKE_REGEX.exec(chunk);
          if (wakeMatch) {
            const remainder = (wakeMatch[1] || "").trim();
            if (result.isFinal && remainder.length >= 3) {
              playGentleChime();
              void dispatchCommand(remainder);
            } else if (!awaitingCommandRef.current) {
              playGentleChime();
              awaitingCommandRef.current = true;
              setStatus("listening");
              setLiveTranscript("Listening for your command...");
            }
          }
        }
      };

      rec.onerror = (ev) => {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          setLastError("Microphone permission required for hands-free 'Hey MIRA'.");
          stopListening();
        }
      };

      rec.onend = () => {
        if (enabledRef.current) {
          setTimeout(() => startEngine(), 250);
        }
      };

      try {
        rec.start();
      } catch {
        // Ignore transient start conflict
      }
    };

    startEngine();
  }, [dispatchCommand, stopListening]);

  const toggleListening = useCallback(() => {
    if (enabledRef.current) {
      stopListening();
    } else {
      startListening();
    }
  }, [startListening, stopListening]);

  useEffect(() => {
    return () => {
      enabledRef.current = false;
      if (recRef.current) {
        try {
          recRef.current.stop();
        } catch {
          // ignore cleanup
        }
      }
    };
  }, []);

  return {
    enabled,
    supported,
    status,
    liveTranscript,
    lastError,
    logs,
    toggleListening,
    triggerManualCommand: dispatchCommand,
  };
}

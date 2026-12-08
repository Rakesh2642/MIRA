"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { miraApi, ToolCallRecord } from "@/lib/api";

export type WakeStatus = "off" | "standby" | "listening" | "processing" | "speaking";
export type WakeEngineMode = "webspeech" | "whisper_mic";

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
  const [engineMode, setEngineMode] = useState<WakeEngineMode>("webspeech");
  const [recordingClip, setRecordingClip] = useState(false);
  const [status, setStatus] = useState<WakeStatus>("off");
  const [liveTranscript, setLiveTranscript] = useState("");
  const [lastError, setLastError] = useState<string | null>(null);
  const [logs, setLogs] = useState<VoiceCommandLog[]>([]);

  const enabledRef = useRef(false);
  const awaitingCommandRef = useRef(false);
  const convoIdRef = useRef<string | null>(null);
  const recRef = useRef<SpeechRecognitionInstance | null>(null);
  const busyRef = useRef(false);

  // Whisper VAD & Push-to-Talk fallback refs (used automatically in ego lite when Web Speech throws "network")
  const vadTimerRef = useRef<number | null>(null);
  const vadStreamRef = useRef<MediaStream | null>(null);
  const clipRecorderRef = useRef<MediaRecorder | null>(null);
  const clipStreamRef = useRef<MediaStream | null>(null);

  const getRecognitionCtor = (): SpeechRecognitionCtor | null => {
    if (typeof window === "undefined") return null;
    const w = window as unknown as {
      SpeechRecognition?: SpeechRecognitionCtor;
      webkitSpeechRecognition?: SpeechRecognitionCtor;
    };
    return w.SpeechRecognition || w.webkitSpeechRecognition || null;
  };

  useEffect(() => {
    const hasWebSpeech = getRecognitionCtor() !== null;
    const hasMic =
      typeof navigator !== "undefined" &&
      Boolean(navigator.mediaDevices?.getUserMedia) &&
      typeof MediaRecorder !== "undefined";
    setSupported(hasWebSpeech || hasMic);
    if (!hasWebSpeech && hasMic) {
      setEngineMode("whisper_mic");
    }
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
    [onDataChanged, speakText]
  );

  const stopWhisperVad = useCallback(() => {
    if (vadTimerRef.current !== null) {
      window.clearTimeout(vadTimerRef.current);
      vadTimerRef.current = null;
    }
    if (vadStreamRef.current) {
      vadStreamRef.current.getTracks().forEach((t) => t.stop());
      vadStreamRef.current = null;
    }
  }, []);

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
    stopWhisperVad();
  }, [stopWhisperVad]);

  const startWhisperVadLoop = useCallback(async () => {
    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setSupported(false);
      setLastError(
        "Microphone capture unavailable; use the text command bar or LiveKit Voice Studio."
      );
      stopListening();
      return;
    }

    setEngineMode("whisper_mic");
    setLastError(
      'Web Speech offline in this browser — switched automatically to MIRA Local Whisper Mic ("Hey MIRA...").'
    );

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!enabledRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      vadStreamRef.current = stream;

      const recordNextWindow = () => {
        if (!enabledRef.current || !vadStreamRef.current) return;
        const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : MediaRecorder.isTypeSupported("audio/webm")
          ? "audio/webm"
          : "";
        const recorder = mime
          ? new MediaRecorder(vadStreamRef.current, { mimeType: mime })
          : new MediaRecorder(vadStreamRef.current);
        const chunks: BlobPart[] = [];
        recorder.ondataavailable = (ev) => {
          if (ev.data.size > 0) chunks.push(ev.data);
        };
        recorder.onstop = async () => {
          if (!enabledRef.current) return;
          if (!busyRef.current && chunks.length > 0) {
            const blob = new Blob(chunks, { type: mime || "audio/webm" });
            if (blob.size > 2048) {
              try {
                const tr = await miraApi.transcribeVoice(blob);
                const text = (tr.text_normalized || tr.text_raw || "").trim();
                if (text) {
                  setLiveTranscript(text);
                  const wakeMatch = WAKE_REGEX.exec(text);
                  if (wakeMatch) {
                    const remainder = (wakeMatch[1] || "").trim();
                    playGentleChime();
                    if (remainder.length >= 2) {
                      await dispatchCommand(remainder);
                    } else {
                      awaitingCommandRef.current = true;
                      setStatus("listening");
                    }
                  } else if (awaitingCommandRef.current && text.length >= 2) {
                    await dispatchCommand(text);
                  }
                }
              } catch {
                // Keep listening quietly across silent windows
              }
            }
          }
          if (enabledRef.current) {
            vadTimerRef.current = window.setTimeout(recordNextWindow, 120);
          }
        };
        try {
          recorder.start();
          vadTimerRef.current = window.setTimeout(() => {
            if (recorder.state === "recording") {
              recorder.stop();
            }
          }, 3600);
        } catch {
          // Ignore transient recorder start error
        }
      };

      recordNextWindow();
    } catch {
      setLastError("Microphone permission denied; allow mic access in ego lite or use text input.");
      stopListening();
    }
  }, [dispatchCommand, stopListening]);

  const startListening = useCallback(() => {
    const Ctor = getRecognitionCtor();
    setLastError(null);
    enabledRef.current = true;
    setEnabled(true);
    setStatus("standby");

    if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
      void Notification.requestPermission().catch(() => undefined);
    }

    if (!Ctor) {
      void startWhisperVadLoop();
      return;
    }

    setEngineMode("webspeech");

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
        if (ev.error === "not-allowed") {
          setLastError("Microphone permission required for hands-free 'Hey MIRA'.");
          stopListening();
          return;
        }
        // Citro Labs ego lite & unbranded Chromium browsers return "network" / "service-not-allowed"
        // because Google's proprietary Web Speech key is absent -> fall back to Local Whisper ASR.
        if (ev.error === "network" || ev.error === "service-not-allowed") {
          recRef.current = null;
          try {
            rec.stop();
          } catch {
            // ignore
          }
          void startWhisperVadLoop();
        }
      };

      rec.onend = () => {
        if (enabledRef.current && recRef.current === rec) {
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
  }, [dispatchCommand, startWhisperVadLoop, stopListening]);

  const toggleListening = useCallback(() => {
    if (enabledRef.current) {
      stopListening();
    } else {
      startListening();
    }
  }, [startListening, stopListening]);

  const toggleLocalMic = useCallback(async () => {
    // 1-click direct Whisper Push-to-Talk turn (no wake word required — works natively in ego lite)
    if (clipRecorderRef.current && clipRecorderRef.current.state === "recording") {
      clipRecorderRef.current.stop();
      setRecordingClip(false);
      return;
    }

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setLastError("Microphone recording is unavailable in this browser context.");
      return;
    }

    setLastError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      clipStreamRef.current = stream;
      const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
      const recorder = mime
        ? new MediaRecorder(stream, { mimeType: mime })
        : new MediaRecorder(stream);
      clipRecorderRef.current = recorder;
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onstop = async () => {
        setRecordingClip(false);
        clipStreamRef.current?.getTracks().forEach((t) => t.stop());
        clipStreamRef.current = null;
        clipRecorderRef.current = null;
        if (chunks.length === 0) return;
        setStatus("processing");
        try {
          const blob = new Blob(chunks, { type: mime || "audio/webm" });
          const tr = await miraApi.transcribeVoice(blob);
          const text = (tr.text_normalized || tr.text_raw || "").trim();
          if (!text) {
            setLastError("No speech detected in recording — please try again.");
            setStatus(enabledRef.current ? "standby" : "off");
            return;
          }
          const stripped = text.replace(/^(?:hey|hi|ok|okay)\s+mira[,:\s]*/i, "").trim();
          await dispatchCommand(stripped || text);
        } catch (err) {
          setLastError(
            err instanceof Error ? err.message : "Local Whisper transcription failed."
          );
          setStatus(enabledRef.current ? "standby" : "off");
        }
      };

      setRecordingClip(true);
      setStatus("listening");
      setLiveTranscript("Recording via Local Whisper — click again to send...");
      recorder.start();
    } catch {
      setRecordingClip(false);
      setLastError("Microphone access denied in browser.");
    }
  }, [dispatchCommand]);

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
      stopWhisperVad();
      clipStreamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, [stopWhisperVad]);

  return {
    enabled,
    supported,
    engineMode,
    recordingClip,
    status,
    liveTranscript,
    lastError,
    logs,
    toggleListening,
    toggleLocalMic,
    triggerManualCommand: dispatchCommand,
  };
}

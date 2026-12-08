"use client";

import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useState,
} from "react";
import {
  LiveKitRoom,
  RoomAudioRenderer,
  useDataChannel,
} from "@livekit/components-react";
import { miraApi, VoiceTokenResponse } from "@/lib/api";

interface MiraVoiceContextValue {
  tokenInfo: VoiceTokenResponse | null;
  connected: boolean;
  connecting: boolean;
  error: string | null;
  connect: () => Promise<void>;
  disconnect: () => void;
}

const MiraVoiceContext = createContext<MiraVoiceContextValue | null>(null);

export function useMiraVoiceSession() {
  const ctx = useContext(MiraVoiceContext);
  if (!ctx) {
    throw new Error(
      "useMiraVoiceSession must be used within AgentSessionProvider"
    );
  }
  return ctx;
}

function SessionDataSync({
  onDataChanged,
  children,
}: {
  onDataChanged?: () => void;
  children: ReactNode;
}) {
  useDataChannel("mira.refresh", () => {
    onDataChanged?.();
  });

  return (
    <>
      {children}
      <RoomAudioRenderer />
    </>
  );
}

export interface AgentSessionProviderProps {
  children: ReactNode;
  participantName?: string;
  roomName?: string;
  onDataChanged?: () => void;
}

export function AgentSessionProvider({
  children,
  participantName = "mira-user",
  roomName,
  onDataChanged,
}: AgentSessionProviderProps) {
  const [tokenInfo, setTokenInfo] = useState<VoiceTokenResponse | null>(null);
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const connect = useCallback(async () => {
    setConnecting(true);
    setError(null);
    try {
      const res = await miraApi.voiceToken(roomName, participantName);
      setTokenInfo(res);
      if (res.configured && res.token) {
        setConnected(true);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to connect to LiveKit."
      );
    } finally {
      setConnecting(false);
    }
  }, [participantName, roomName]);

  const disconnect = useCallback(() => {
    setConnected(false);
  }, []);

  return (
    <MiraVoiceContext.Provider
      value={{
        tokenInfo,
        connected,
        connecting,
        error,
        connect,
        disconnect,
      }}
    >
      {connected && tokenInfo?.token && tokenInfo.livekit_url ? (
        <LiveKitRoom
          token={tokenInfo.token}
          serverUrl={tokenInfo.livekit_url}
          connect={true}
          audio={true}
          video={false}
          options={{
            audioCaptureDefaults: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          }}
          onError={(err) => {
            setError(err.message);
            setConnected(false);
          }}
          onDisconnected={disconnect}
        >
          <SessionDataSync onDataChanged={onDataChanged}>
            {children}
          </SessionDataSync>
        </LiveKitRoom>
      ) : (
        children
      )}
    </MiraVoiceContext.Provider>
  );
}

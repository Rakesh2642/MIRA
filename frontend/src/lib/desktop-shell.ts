export type OverlayState =
  | "IDLE"
  | "LISTENING"
  | "THINKING"
  | "TOOL_EXECUTION"
  | "SPEAKING"
  | "WAITING_FOR_APPROVAL"
  | "INTERRUPTED"
  | "ERROR"
  | "OFFLINE";

export interface ManagedService {
  service_name: string;
  status: "STOPPED" | "STARTING" | "RUNNING" | "DEGRADED" | "STOPPING" | "FAILED";
  process_id: number | null;
  health: string;
  last_heartbeat: string | null;
  restart_count: number;
  last_error: string | null;
}

export interface ShellSettings {
  api_base: string;
  start_hidden: boolean;
  background_mode: boolean;
  overlay_always_on_top: boolean;
  overlay_x: number | null;
  overlay_y: number | null;
  listen_on_launch: boolean;
}

export interface ShellSnapshot {
  overlay_state: OverlayState;
  listening: boolean;
  emergency_stopped: boolean;
  backend: ManagedService;
  platform: string;
  display_backend: string;
  background_mode: boolean;
  settings: ShellSettings;
}

export interface NativeWindowInfo {
  hwnd: number;
  pid: number;
  process_name: string;
  title: string;
  bounds: number[];
  is_foreground: boolean;
  protected: boolean;
}

export interface PermissionRecord {
  id: string;
  mode: "enabled" | "disabled" | "ask";
  approval_required: boolean;
  explanation: string;
  allowed_applications: string[];
  expires_at: string | null;
}

export interface PermissionStore {
  permissions: Record<string, PermissionRecord>;
  audit: string[];
}

type TauriWindow = Window & {
  __TAURI__?: {
    core: { invoke: (cmd: string, args?: Record<string, unknown>) => Promise<unknown> };
    event: {
      listen: (
        event: string,
        handler: (event: { payload: unknown }) => void
      ) => Promise<() => void>;
    };
    webviewWindow: {
      getCurrentWebviewWindow: () => { startDragging: () => Promise<void> };
    };
  };
};

export function isTauriShell(): boolean {
  if (typeof window === "undefined") return false;
  return Boolean((window as TauriWindow).__TAURI__);
}

export async function invokeShell<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  const tauri = (window as TauriWindow).__TAURI__;
  if (!tauri) {
    throw new Error("MIRA desktop commands are only available inside the Tauri shell.");
  }
  return (await tauri.core.invoke(cmd, args)) as T;
}

export async function listenShell(
  topic: string,
  handler: (payload: unknown) => void
): Promise<() => void> {
  const tauri = (window as TauriWindow).__TAURI__;
  if (!tauri) return () => undefined;
  return tauri.event.listen(topic, (event) => handler(event.payload));
}

export async function startOverlayDrag(): Promise<void> {
  const tauri = (window as TauriWindow).__TAURI__;
  if (!tauri) return;
  await tauri.webviewWindow.getCurrentWebviewWindow().startDragging();
}

export function overlayLabel(state: OverlayState): string {
  switch (state) {
    case "LISTENING":
      return "Listening";
    case "THINKING":
      return "Thinking";
    case "TOOL_EXECUTION":
      return "Working on desktop";
    case "SPEAKING":
      return "Speaking";
    case "WAITING_FOR_APPROVAL":
      return "Needs approval";
    case "INTERRUPTED":
      return "Stopped";
    case "ERROR":
      return "Error";
    case "OFFLINE":
      return "Backend offline";
    default:
      return "Ready";
  }
}

export function overlayTone(state: OverlayState): string {
  if (state === "OFFLINE" || state === "ERROR") return "bg-rose-400";
  if (state === "INTERRUPTED") return "bg-amber-400";
  if (state === "LISTENING") return "bg-emerald-400";
  if (state === "THINKING" || state === "TOOL_EXECUTION") return "bg-violet-400";
  if (state === "WAITING_FOR_APPROVAL") return "bg-amber-300";
  return "bg-violet-300";
}

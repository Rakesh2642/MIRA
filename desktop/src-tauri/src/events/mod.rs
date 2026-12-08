use serde::Serialize;
use tauri::{AppHandle, Emitter};

pub const VOICE_LISTENING: &str = "mira://voice/listening";
pub const VOICE_TRANSCRIPT: &str = "mira://voice/transcript";
pub const AGENT_THINKING: &str = "mira://agent/thinking";
pub const AGENT_TOOL_STARTED: &str = "mira://agent/tool-started";
pub const AGENT_TOOL_FINISHED: &str = "mira://agent/tool-finished";
pub const DESKTOP_WINDOW_CHANGED: &str = "mira://desktop/window-changed";
pub const SECURITY_APPROVAL_REQUIRED: &str = "mira://security/approval-required";
pub const SECURITY_EMERGENCY_STOP: &str = "mira://security/emergency-stop";
pub const BACKEND_DISCONNECTED: &str = "mira://backend/disconnected";
pub const BACKEND_READY: &str = "mira://backend/ready";
pub const OVERLAY_STATE: &str = "mira://overlay/state";

pub fn emit_typed<T: Serialize + Clone>(app: &AppHandle, topic: &str, payload: T) {
    let _ = app.emit(topic, payload);
}

use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum PermissionMode {
    Enabled,
    Disabled,
    Ask,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PermissionRecord {
    pub id: String,
    pub mode: PermissionMode,
    pub approval_required: bool,
    pub explanation: String,
    pub allowed_applications: Vec<String>,
    pub expires_at: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PermissionStore {
    pub permissions: HashMap<String, PermissionRecord>,
    pub audit: Vec<String>,
}

impl Default for PermissionStore {
    fn default() -> Self {
        let mut permissions = HashMap::new();
        for (id, mode, approval, explanation) in [
            ("window_read", PermissionMode::Enabled, false, "See the title of the active window so MIRA can stay context-aware."),
            ("screen_read", PermissionMode::Disabled, true, "Capture the screen only when you ask MIRA to understand what is on it."),
            ("file_read", PermissionMode::Ask, true, "Read ordinary files you explicitly reference."),
            ("file_write", PermissionMode::Ask, true, "Create or edit files after you approve the exact path."),
            ("mouse_control", PermissionMode::Ask, true, "Click UI controls after you confirm the target."),
            ("keyboard_control", PermissionMode::Ask, true, "Type or send shortcuts after you confirm the target."),
            ("browser_control", PermissionMode::Ask, true, "Control browser tabs through the MIRA extension bridge."),
            ("shell_execution", PermissionMode::Disabled, true, "Arbitrary shell execution is blocked by default."),
            ("application_launch", PermissionMode::Ask, true, "Launch applications. Allowlisted productivity apps may skip extra prompts."),
            ("microphone_access", PermissionMode::Enabled, false, "Listen when you start voice or press the listen shortcut."),
        ] {
            permissions.insert(
                id.to_string(),
                PermissionRecord {
                    id: id.to_string(),
                    mode,
                    approval_required: approval,
                    explanation: explanation.to_string(),
                    allowed_applications: Vec::new(),
                    expires_at: None,
                },
            );
        }
        Self {
            permissions,
            audit: Vec::new(),
        }
    }
}

impl PermissionStore {
    pub fn load_or_default(path: &PathBuf) -> Self {
        fs::read_to_string(path)
            .ok()
            .and_then(|raw| serde_json::from_str(&raw).ok())
            .unwrap_or_default()
    }

    pub fn save(&self, path: &PathBuf) -> Result<(), String> {
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        let raw = serde_json::to_string_pretty(self).map_err(|e| e.to_string())?;
        fs::write(path, raw).map_err(|e| e.to_string())
    }

    pub fn is_enabled(&self, id: &str) -> bool {
        self.permissions
            .get(id)
            .map(|p| p.mode == PermissionMode::Enabled)
            .unwrap_or(false)
    }

    pub fn set_mode(&mut self, id: &str, mode: PermissionMode) -> Result<(), String> {
        let rec = self
            .permissions
            .get_mut(id)
            .ok_or_else(|| format!("Unknown permission '{id}'"))?;
        rec.mode = mode.clone();
        rec.approval_required = mode != PermissionMode::Enabled;
        self.audit.push(format!(
            "{} permission {id} set to {:?}",
            chrono::Utc::now().to_rfc3339(),
            mode
        ));
        if self.audit.len() > 200 {
            let extra = self.audit.len() - 200;
            self.audit.drain(0..extra);
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum PolicyDecision {
    Allow,
    Ask,
    Block,
}

pub fn classify_native_action(action: &str, target: &str) -> (PolicyDecision, String) {
    let act = action.trim().to_ascii_lowercase();
    let target_l = target.to_ascii_lowercase();
    let blocked = [
        "1password",
        "bitwarden",
        "keepass",
        "lastpass",
        "windows security",
        "user account control",
        "credential manager",
        "regedit",
        "consent.exe",
        "dump_credentials",
        "bypass_uac",
        "disable_defender",
        "read_cookies",
        "read_keychain",
        "shell_exec",
    ];
    if blocked.iter().any(|needle| act.contains(needle) || target_l.contains(needle)) {
        return (
            PolicyDecision::Block,
            "Blocked by MIRA desktop safety policy (credential, UAC, or system surface).".into(),
        );
    }
    match act.as_str() {
        "get_active_window" | "list_windows" | "capabilities" => {
            (PolicyDecision::Allow, "Read-only window metadata.".into())
        }
        "capture_screen" | "capture_and_ocr" => (
            PolicyDecision::Ask,
            "Screen capture requires an explicit user action or enabled screen_read permission.".into(),
        ),
        "open_notepad" | "open_calculator" => (PolicyDecision::Allow, "Allowlisted productivity app.".into()),
        "open_app" | "click" | "type_text" | "hotkey" | "invoke" => {
            (PolicyDecision::Ask, "Modifying the desktop requires confirmation.".into())
        }
        _ => (PolicyDecision::Block, format!("Unrecognized action '{act}' blocked by default.")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn blocks_uac_and_password_managers() {
        let (d, _) = classify_native_action("click", "User Account Control");
        assert_eq!(d, PolicyDecision::Block);
        let (d, _) = classify_native_action("capture_screen", "1Password");
        assert_eq!(d, PolicyDecision::Block);
    }

    #[test]
    fn allows_window_read() {
        let (d, _) = classify_native_action("get_active_window", "Notepad");
        assert_eq!(d, PolicyDecision::Allow);
    }
}

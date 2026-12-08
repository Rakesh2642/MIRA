const INTERNAL_PREFIXES = ["chrome://", "edge://", "ego://", "about:", "chrome-extension://", "moz-extension://"];

function isAllowedTab(tab) {
  if (!tab || tab.incognito || !tab.url) return false;
  const low = tab.url.toLowerCase();
  return !INTERNAL_PREFIXES.some((p) => low.startsWith(p));
}

async function getConfig() {
  const res = await chrome.storage.local.get(["miraApiUrl", "miraAutoSync", "miraApiToken"]);
  return {
    baseUrl: (res.miraApiUrl || "http://localhost:8000").replace(/\/+$/, ""),
    autoSync: res.miraAutoSync !== false,
    token: res.miraApiToken || "",
  };
}

function buildHeaders(token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

async function extractSafeTabContent(tabId) {
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => {
        const selectedText = (window.getSelection()?.toString() || "").slice(0, 2000);
        const bodySnippet = (document.body?.innerText || "").replace(/\s+/g, " ").trim().slice(0, 1800);
        const controls = Array.from(document.querySelectorAll("button, a, input[type='submit'], [role='button']"))
          .slice(0, 20)
          .map((el) => ({
            role: el.getAttribute("role") || el.tagName.toLowerCase(),
            name: (el.innerText || el.getAttribute("aria-label") || el.getAttribute("name") || "").trim().slice(0, 80),
          }))
          .filter((x) => x.name);
        return { selectedText: selectedText || bodySnippet, controls };
      },
    });
    return result || { selectedText: "", controls: [] };
  } catch {
    return { selectedText: "", controls: [] };
  }
}

async function syncAllOpenTabs(force = false) {
  const cfg = await getConfig();
  if (!force && !cfg.autoSync) return { skipped: true };

  const allTabs = await chrome.tabs.query({});
  const safeTabs = allTabs.filter(isAllowedTab).slice(0, 60);
  const [activeTab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });

  let activeContent = { selectedText: "", controls: [] };
  if (isAllowedTab(activeTab) && activeTab.id) {
    activeContent = await extractSafeTabContent(activeTab.id);
  }

  const payload = {
    browser_name: "ego_lite",
    active_tab_url: isAllowedTab(activeTab) ? activeTab.url : "",
    active_title: isAllowedTab(activeTab) ? activeTab.title || "" : "",
    selected_text: activeContent.selectedText || "",
    controls: activeContent.controls || [],
    tabs: safeTabs.map((t) => ({
      tab_id: t.id,
      window_id: t.windowId,
      url: t.url,
      title: t.title || "",
      active: Boolean(t.active && (!activeTab || t.id === activeTab.id)),
      incognito: Boolean(t.incognito),
    })),
  };

  try {
    const resp = await fetch(`${cfg.baseUrl}/api/v1/automation/extension/tabs-sync`, {
      method: "POST",
      headers: buildHeaders(cfg.token),
      body: JSON.stringify(payload),
    });
    return { ok: resp.ok, status: resp.status, count: safeTabs.length };
  } catch {
    return { ok: false, count: safeTabs.length };
  }
}

async function pollAndExecuteCommand() {
  const cfg = await getConfig();
  if (!cfg.autoSync) return;

  try {
    const resp = await fetch(`${cfg.baseUrl}/api/v1/automation/extension/commands/next`, {
      method: "GET",
      headers: buildHeaders(cfg.token),
    });
    if (!resp.ok) return;
    const cmd = await resp.json();
    if (!cmd || !cmd.id) return;

    let ok = false;
    let result = {};
    const payload = typeof cmd.payload === "object" && cmd.payload ? cmd.payload : {};

    if (cmd.command_type === "open_url" && payload.url) {
      const created = await chrome.tabs.create({ url: String(payload.url), active: true });
      if (created.windowId) await chrome.windows.update(created.windowId, { focused: true });
      ok = true;
      result = { tab_id: created.id, url: created.url || payload.url };
    } else if (cmd.command_type === "switch_tab") {
      const tabs = (await chrome.tabs.query({})).filter(isAllowedTab);
      const q = String(payload.query || payload.url || "").toLowerCase();
      const target =
        tabs.find((t) => payload.tab_id && t.id === payload.tab_id) ||
        tabs.find((t) => q && ((t.title || "").toLowerCase().includes(q) || (t.url || "").toLowerCase().includes(q)));
      if (target && target.id) {
        await chrome.tabs.update(target.id, { active: true });
        if (target.windowId) await chrome.windows.update(target.windowId, { focused: true });
        ok = true;
        result = { tab_id: target.id, title: target.title, url: target.url };
      } else {
        result = { error: "Matching non-incognito tab not found" };
      }
    } else if (cmd.command_type === "read_tab") {
      const tabs = (await chrome.tabs.query({})).filter(isAllowedTab);
      const q = String(payload.query || "").toLowerCase();
      const target =
        (q && tabs.find((t) => (t.title || "").toLowerCase().includes(q) || (t.url || "").toLowerCase().includes(q))) ||
        tabs.find((t) => t.active) ||
        tabs[0];
      if (target && target.id) {
        const extracted = await extractSafeTabContent(target.id);
        ok = true;
        result = { tab_id: target.id, title: target.title, url: target.url, ...extracted };
      } else {
        result = { error: "No readable non-incognito tab open" };
      }
    }

    await fetch(`${cfg.baseUrl}/api/v1/automation/extension/commands/${cmd.id}/complete`, {
      method: "POST",
      headers: buildHeaders(cfg.token),
      body: JSON.stringify({ ok, result }),
    });
    await syncAllOpenTabs(true);
  } catch {
    // Backend may be offline cleanly; retry next event/alarm
  }
}

let syncTimer = null;
function scheduleSync() {
  if (syncTimer) clearTimeout(syncTimer);
  syncTimer = setTimeout(() => {
    void syncAllOpenTabs(false);
    void pollAndExecuteCommand();
  }, 500);
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("miraBridgeTick", { periodInMinutes: 0.5 });
  void syncAllOpenTabs(true);
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "miraBridgeTick") {
    void syncAllOpenTabs(false);
    void pollAndExecuteCommand();
  }
});

chrome.tabs.onActivated.addListener(scheduleSync);
chrome.tabs.onRemoved.addListener(scheduleSync);
chrome.tabs.onUpdated.addListener((_id, changeInfo) => {
  if (changeInfo.status === "complete" || changeInfo.title) scheduleSync();
});
chrome.windows.onFocusChanged.addListener(scheduleSync);

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "miraSyncNow") {
    syncAllOpenTabs(true).then(sendResponse);
    return true;
  }
  return false;
});

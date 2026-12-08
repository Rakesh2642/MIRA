const statusEl = document.getElementById("status");
const apiInput = document.getElementById("apiUrl");
const autoSyncEl = document.getElementById("autoSync");
const shareBtn = document.getElementById("shareBtn");

chrome.storage.local.get(["miraApiUrl", "miraAutoSync"], (res) => {
  if (res.miraApiUrl) apiInput.value = res.miraApiUrl;
  autoSyncEl.checked = res.miraAutoSync !== false;
});

autoSyncEl.addEventListener("change", () => {
  chrome.storage.local.set({ miraAutoSync: autoSyncEl.checked });
  statusEl.textContent = autoSyncEl.checked ? "Auto multi-tab sync enabled." : "Auto multi-tab sync paused.";
});

shareBtn.addEventListener("click", async () => {
  statusEl.textContent = "Syncing open tabs...";
  const baseUrl = (apiInput.value || "http://localhost:8000").replace(/\/+$/, "");
  await chrome.storage.local.set({ miraApiUrl: baseUrl, miraAutoSync: autoSyncEl.checked });

  try {
    const res = await chrome.runtime.sendMessage({ type: "miraSyncNow" });
    if (res?.ok) {
      statusEl.textContent = `Synced ${res.count ?? 1} open tab(s) with MIRA.`;
    } else {
      statusEl.textContent = `Backend returned ${res?.status || "unreachable"}.`;
    }
  } catch (err) {
    statusEl.textContent = `Error: ${err instanceof Error ? err.message : String(err)}`;
  }
});

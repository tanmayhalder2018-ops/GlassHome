/* ChordSathi YouTube Live – MV3 service worker */
const OFFSCREEN_URL = 'offscreen.html';
let creatingOffscreen = null;
let captureState = { active: false, tabId: null, tabTitle: '', tabUrl: '' };

chrome.sidePanel?.setPanelBehavior?.({ openPanelOnActionClick: true }).catch(() => {});

async function ensureOffscreen() {
  if (chrome.runtime.getContexts) {
    const existing = await chrome.runtime.getContexts({
      contextTypes: ['OFFSCREEN_DOCUMENT'],
      documentUrls: [chrome.runtime.getURL(OFFSCREEN_URL)]
    });
    if (existing.length > 0) return;
  }
  if (creatingOffscreen) {
    await creatingOffscreen;
    return;
  }
  creatingOffscreen = chrome.offscreen.createDocument({
    url: OFFSCREEN_URL,
    reasons: ['USER_MEDIA'],
    justification: 'Capture active tab audio for real-time chord detection inside the side panel.'
  });
  try {
    await creatingOffscreen;
  } finally {
    creatingOffscreen = null;
  }
}

async function stopCapture() {
  captureState = { active: false, tabId: null, tabTitle: '', tabUrl: '' };
  try {
    await chrome.runtime.sendMessage({ type: 'OFFSCREEN_STOP' });
  } catch (_) {}
  try {
    chrome.runtime.sendMessage({ type: 'CAPTURE_STATE', state: captureState }).catch(() => {});
  } catch (_) {}
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.type) return;

  if (msg.type === 'GET_STATE') {
    sendResponse({ ok: true, state: captureState });
    return true;
  }

  if (msg.type === 'START_CAPTURE') {
    (async () => {
      try {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!tab || typeof tab.id !== 'number') {
          throw new Error('Open a YouTube video tab first, then try again.');
        }
        if (tab.url && /^(chrome|edge|about|chrome-extension):/i.test(tab.url)) {
          throw new Error('Browser system pages cannot be captured. Switch to a YouTube tab.');
        }
        await ensureOffscreen();
        const streamId = await chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id });
        const resp = await chrome.runtime.sendMessage({
          type: 'OFFSCREEN_START',
          streamId,
          tabId: tab.id,
          simple: !!msg.simple,
          sensitivity: typeof msg.sensitivity === 'number' ? msg.sensitivity : 0.55
        });
        if (!resp || !resp.ok) {
          throw new Error(resp?.error || 'Could not start tab audio capture.');
        }
        captureState = {
          active: true,
          tabId: tab.id,
          tabTitle: tab.title || 'Active tab',
          tabUrl: tab.url || ''
        };
        chrome.runtime.sendMessage({ type: 'CAPTURE_STATE', state: captureState }).catch(() => {});
        sendResponse({ ok: true, state: captureState });
      } catch (e) {
        const raw = e?.message || String(e);
        const friendly = /activeTab|invoked/i.test(raw)
          ? 'Click the ChordSathi extension icon once while on the YouTube tab, then press Listen.'
          : raw;
        sendResponse({ ok: false, error: friendly });
      }
    })();
    return true;
  }

  if (msg.type === 'STOP_CAPTURE') {
    stopCapture().then(() => sendResponse({ ok: true, state: captureState }));
    return true;
  }

  if (msg.type === 'UPDATE_SETTINGS') {
    chrome.runtime.sendMessage({
      type: 'OFFSCREEN_SETTINGS',
      simple: msg.simple,
      sensitivity: msg.sensitivity
    }).catch(() => {});
    sendResponse({ ok: true });
    return true;
  }

  if (msg.type === 'OFFSCREEN_ENDED') {
    stopCapture();
    return false;
  }
});

chrome.tabs.onRemoved.addListener((tabId) => {
  if (captureState.active && captureState.tabId === tabId) stopCapture();
});

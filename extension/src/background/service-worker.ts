import type { BoundingBox, ExtractedPost } from "../shared/types";

const MENU_ASK_SELECTION = "jarvis-ask-selection";
const MENU_CHECK_IMAGE = "jarvis-check-image";

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ASK_SELECTION,
      title: "Hỏi / Kiểm chứng đoạn này bằng J.A.R.V.I.S.",
      contexts: ["selection"],
    });
    chrome.contextMenus.create({
      id: MENU_CHECK_IMAGE,
      title: "Soi Deepfake ảnh này bằng J.A.R.V.I.S.",
      contexts: ["image"],
    });
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab?.id || !tab.windowId) return;
  try {
    await chrome.sidePanel.open({ windowId: tab.windowId });
  } catch {
    // Side panel may already be open
  }

  const pending =
    info.menuItemId === MENU_CHECK_IMAGE
      ? {
          kind: "deepfake_image",
          imageUrl: info.srcUrl || "",
          pageUrl: info.pageUrl || tab.url || "",
        }
      : {
          kind: "selection_text",
          text: info.selectionText || "",
          pageUrl: info.pageUrl || tab.url || "",
        };

  await chrome.storage.session.set({ jarvisPendingAction: pending });
  chrome.runtime.sendMessage({ type: "JARVIS_PENDING_ACTION", pending }).catch(() => {});
});

async function ensureContentScript(tabId: number): Promise<void> {
  try {
    const res = await chrome.tabs.sendMessage(tabId, { type: "JARVIS_PING" });
    if (res?.ok) return;
  } catch {
    // Inject dynamically for generic web pages or freshly loaded tabs
  }
  await chrome.scripting.executeScript({
    target: { tabId },
    files: ["content.js"],
  });
}

async function cropDataUrl(fullDataUrl: string, bbox: BoundingBox): Promise<string> {
  const resp = await fetch(fullDataUrl);
  const blob = await resp.blob();
  const bitmap = await createImageBitmap(blob);
  const dpr = bbox.dpr || 1;
  const sx = Math.max(0, Math.round(bbox.x * dpr));
  const sy = Math.max(0, Math.round(bbox.y * dpr));
  const sw = Math.min(bitmap.width - sx, Math.max(16, Math.round(bbox.width * dpr)));
  const sh = Math.min(bitmap.height - sy, Math.max(16, Math.round(bbox.height * dpr)));

  if (sw <= 16 || sh <= 16) {
    bitmap.close();
    return fullDataUrl;
  }

  const maxDim = 960;
  const scale = Math.min(1, maxDim / Math.max(sw, sh));
  const dw = Math.max(16, Math.round(sw * scale));
  const dh = Math.max(16, Math.round(sh * scale));

  const canvas = new OffscreenCanvas(dw, dh);
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    bitmap.close();
    return fullDataUrl;
  }
  ctx.drawImage(bitmap, sx, sy, sw, sh, 0, 0, dw, dh);
  bitmap.close();
  const outBlob = await canvas.convertToBlob({ type: "image/jpeg", quality: 0.9 });
  const buf = await outBlob.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return `data:image/jpeg;base64,${btoa(binary)}`;
}

async function enrichPostMedia(windowId: number, post: ExtractedPost): Promise<ExtractedPost> {
  const needsCrop = post.media_items.some((m) => !m.data_url && m.bbox);
  if (!needsCrop) return post;
  try {
    const shot = await chrome.tabs.captureVisibleTab(windowId, { format: "png" });
    const updated = await Promise.all(
      post.media_items.slice(0, 3).map(async (item) => {
        if (item.data_url || !item.bbox) return item;
        try {
          const cropped = await cropDataUrl(shot, item.bbox);
          return { ...item, data_url: cropped };
        } catch {
          return item;
        }
      })
    );
    return { ...post, media_items: updated };
  } catch {
    return post;
  }
}

async function ensureOffscreenDocument(): Promise<void> {
  const existing = await chrome.runtime.getContexts({
    contextTypes: [chrome.runtime.ContextType.OFFSCREEN_DOCUMENT],
  });
  if (existing.length > 0) return;
  await chrome.offscreen.createDocument({
    url: "offscreen.html",
    reasons: [chrome.offscreen.Reason.USER_MEDIA],
    justification: "Thu âm luồng phát video của tab hiện tại cho kỹ năng /listen của J.A.R.V.I.S.",
  });
}

async function getActiveTab(): Promise<chrome.tabs.Tab | null> {
  const tabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tabs[0] || null;
}

async function broadcastTabPost(tabId: number): Promise<void> {
  try {
    const tab = await chrome.tabs.get(tabId);
    if (!tab.url || tab.url.startsWith("chrome://") || tab.url.startsWith("edge://")) return;
    await ensureContentScript(tabId);
    const res = await chrome.tabs.sendMessage(tabId, { type: "EXTRACT_POST" });
    if (res?.ok && res.post) {
      chrome.runtime.sendMessage({ type: "JARVIS_ACTIVE_POST_CHANGED", post: res.post }).catch(() => {});
    }
  } catch {
    // Ignore tabs where content script cannot run
  }
}

chrome.tabs.onActivated.addListener(({ tabId }) => {
  broadcastTabPost(tabId).catch(() => {});
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === "complete" && tab.active) {
    broadcastTabPost(tabId).catch(() => {});
  }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === "CONTENT_ACTIVE_POST_CHANGED" && msg.post) {
    if (sender.tab?.active) {
      chrome.runtime
        .sendMessage({ type: "JARVIS_ACTIVE_POST_CHANGED", post: msg.post })
        .catch(() => {});
    }
    sendResponse({ ok: true });
    return false;
  }

  if (msg?.type === "EXTRACT_ACTIVE_TAB") {
    (async () => {
      const tab = await getActiveTab();
      if (!tab?.id || !tab.windowId || !tab.url || tab.url.startsWith("chrome://")) {
        sendResponse({ ok: false, error: "Trang hiện tại không hỗ trợ trích xuất ngữ cảnh." });
        return;
      }
      try {
        await ensureContentScript(tab.id);
        const res = await chrome.tabs.sendMessage(tab.id, { type: "EXTRACT_POST" });
        if (!res?.ok || !res.post) {
          sendResponse({ ok: false, error: res?.error || "Không đọc được nội dung trang." });
          return;
        }
        const enriched = await enrichPostMedia(tab.windowId, res.post as ExtractedPost);
        sendResponse({ ok: true, post: enriched });
      } catch (err) {
        sendResponse({ ok: false, error: `Không thể kết nối trang: ${String(err)}` });
      }
    })();
    return true;
  }

  if (msg?.type === "START_TARGET_PICKER") {
    (async () => {
      const tab = await getActiveTab();
      if (!tab?.id || !tab.url || tab.url.startsWith("chrome://")) {
        sendResponse({ ok: false, error: "Không thể chọn mục tiêu trên trang hệ thống Chrome." });
        return;
      }
      try {
        await ensureContentScript(tab.id);
        await chrome.tabs.sendMessage(tab.id, { type: "START_PICKER" });
        sendResponse({ ok: true });
      } catch (err) {
        sendResponse({ ok: false, error: String(err) });
      }
    })();
    return true;
  }

  if (msg?.type === "PICKER_RESULT") {
    (async () => {
      const windowId = sender.tab?.windowId;
      let post = msg.post as ExtractedPost;
      if (windowId && post) {
        post = await enrichPostMedia(windowId, post);
      }
      chrome.runtime.sendMessage({ type: "JARVIS_PICKED_POST", post }).catch(() => {});
      sendResponse({ ok: true });
    })();
    return true;
  }

  if (msg?.type === "CAPTURE_BURST_FRAMES") {
    (async () => {
      const tab = await getActiveTab();
      if (!tab?.id || !tab.windowId) {
        sendResponse({ ok: false, error: "Không tìm thấy tab đang mở." });
        return;
      }
      try {
        let bbox: BoundingBox | null = null;
        try {
          await ensureContentScript(tab.id);
          const boxRes = await chrome.tabs.sendMessage(tab.id, { type: "GET_PRIMARY_MEDIA_BBOX" });
          if (boxRes?.bbox) bbox = boxRes.bbox;
        } catch {
          bbox = null;
        }
        const count = Math.min(Math.max(Number(msg.count) || 1, 1), 4);
        const frames: string[] = [];
        for (let i = 0; i < count; i++) {
          const shot = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" });
          const cropped = bbox ? await cropDataUrl(shot, bbox) : shot;
          frames.push(cropped);
          if (i < count - 1) {
            await new Promise((r) => setTimeout(r, 700));
          }
        }
        sendResponse({ ok: true, frames });
      } catch (err) {
        sendResponse({ ok: false, error: String(err) });
      }
    })();
    return true;
  }

  if (msg?.type === "RECORD_TAB_AUDIO") {
    (async () => {
      const tab = await getActiveTab();
      if (!tab?.id) {
        sendResponse({ ok: false, error: "Không tìm thấy tab đang phát video." });
        return;
      }
      try {
        const streamId = await new Promise<string>((resolve, reject) => {
          chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id }, (id) => {
            if (chrome.runtime.lastError || !id) {
              reject(chrome.runtime.lastError?.message || "Không lấy được luồng âm thanh tab.");
            } else {
              resolve(id);
            }
          });
        });
        await ensureOffscreenDocument();
        const result = await chrome.runtime.sendMessage({
          target: "offscreen",
          type: "START_TAB_AUDIO",
          streamId,
          durationMs: msg.durationMs || 15000,
        });
        sendResponse(result);
      } catch (err) {
        sendResponse({ ok: false, error: String(err) });
      }
    })();
    return true;
  }

  if (msg?.type === "STOP_TAB_AUDIO") {
    chrome.runtime.sendMessage({ target: "offscreen", type: "STOP_TAB_AUDIO" }).catch(() => {});
    sendResponse({ ok: true });
    return false;
  }

  return false;
});

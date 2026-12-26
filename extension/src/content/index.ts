import type { ExtractedPost } from "../shared/types";
import { extractFacebook } from "./extractors/facebook";
import { extractGeneric } from "./extractors/generic";
import { extractTikTok } from "./extractors/tiktok";
import { detectPlatform, getVisibleBBox } from "./extractors/utils";
import { extractXOrThreads } from "./extractors/x_threads";
import { extractYouTube } from "./extractors/youtube";
import { startTargetPicker, stopTargetPicker } from "./picker";

declare global {
  interface Window {
    __JARVIS_CONTENT_LOADED__?: boolean;
  }
}

function extractCurrentPost(rootOverride?: Element | null): ExtractedPost {
  const platform = detectPlatform(window.location.href);
  if (platform === "facebook") return extractFacebook(rootOverride);
  if (platform === "youtube") return extractYouTube(rootOverride);
  if (platform === "tiktok") return extractTikTok(rootOverride);
  if (platform === "x" || platform === "threads") return extractXOrThreads(platform, rootOverride);
  return extractGeneric(rootOverride);
}

function findPrimaryMediaBBox() {
  const videos = Array.from(document.querySelectorAll("video"));
  for (const v of videos) {
    const box = getVisibleBBox(v);
    if (box && box.width >= 180) return box;
  }
  const imgs = Array.from(document.querySelectorAll("img"));
  let best = null as ReturnType<typeof getVisibleBBox> | null;
  let bestArea = 0;
  for (const img of imgs) {
    const box = getVisibleBBox(img);
    if (!box) continue;
    const area = box.width * box.height;
    if (area > bestArea && box.width >= 180) {
      bestArea = area;
      best = box;
    }
  }
  return best;
}

function fingerprintPost(post: ExtractedPost): string {
  return [
    post.platform,
    post.url,
    post.author,
    post.title.slice(0, 60),
    post.text.slice(0, 120),
    post.media_items.length,
  ].join("|");
}

function setupAutoScrollTracker() {
  let lastSig = "";
  let timer: number | null = null;

  const pushIfChanged = () => {
    try {
      const post = extractCurrentPost();
      const sig = fingerprintPost(post);
      if (sig === lastSig) return;
      lastSig = sig;
      chrome.runtime
        .sendMessage({ type: "CONTENT_ACTIVE_POST_CHANGED", post })
        .catch(() => {});
    } catch {
      // Ignore transient DOM errors during scroll
    }
  };

  const scheduleCheck = (delay = 450) => {
    if (timer !== null) window.clearTimeout(timer);
    timer = window.setTimeout(pushIfChanged, delay);
  };

  window.addEventListener("scroll", () => scheduleCheck(420), { passive: true, capture: true });
  window.addEventListener("wheel", () => scheduleCheck(500), { passive: true });
  window.addEventListener("keyup", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "PageDown" || e.key === "PageUp") {
      scheduleCheck(450);
    }
  });
  window.addEventListener("popstate", () => scheduleCheck(500));

  // Track SPA URL transitions (TikTok / YouTube / X / Facebook)
  let lastHref = window.location.href;
  window.setInterval(() => {
    if (window.location.href !== lastHref) {
      lastHref = window.location.href;
      scheduleCheck(650);
    }
  }, 900);

  // Initial push once page settles
  scheduleCheck(800);
}

if (!window.__JARVIS_CONTENT_LOADED__) {
  window.__JARVIS_CONTENT_LOADED__ = true;
  setupAutoScrollTracker();

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.type === "JARVIS_PING") {
      sendResponse({ ok: true });
      return false;
    }
    if (msg?.type === "EXTRACT_POST") {
      try {
        const post = extractCurrentPost();
        sendResponse({ ok: true, post });
      } catch (err) {
        sendResponse({ ok: false, error: String(err) });
      }
      return false;
    }
    if (msg?.type === "GET_PRIMARY_MEDIA_BBOX") {
      sendResponse({ ok: true, bbox: findPrimaryMediaBBox() });
      return false;
    }
    if (msg?.type === "START_PICKER") {
      startTargetPicker((el) => extractCurrentPost(el));
      sendResponse({ ok: true });
      return false;
    }
    if (msg?.type === "CANCEL_PICKER") {
      stopTargetPicker();
      sendResponse({ ok: true });
      return false;
    }
    return false;
  });
}

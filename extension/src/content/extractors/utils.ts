import type { BoundingBox, MediaItem, PlatformName } from "../../shared/types";

export function detectPlatform(url: string): PlatformName {
  const lower = url.toLowerCase();
  if (lower.includes("facebook.com")) return "facebook";
  if (lower.includes("youtube.com") || lower.includes("youtu.be")) return "youtube";
  if (lower.includes("tiktok.com")) return "tiktok";
  if (lower.includes("x.com") || lower.includes("twitter.com")) return "x";
  if (lower.includes("threads.net") || lower.includes("threads.com")) return "threads";
  return "web";
}

export function cleanText(raw: string | null | undefined, maxLen = 3500): string {
  if (!raw) return "";
  return raw.replace(/\s+/g, " ").trim().slice(0, maxLen);
}

export function getVisibleBBox(el: Element): BoundingBox | undefined {
  const rect = el.getBoundingClientRect();
  if (rect.width < 40 || rect.height < 40) return undefined;
  if (rect.bottom < 0 || rect.top > window.innerHeight) return undefined;
  const x = Math.max(0, rect.left);
  const y = Math.max(0, rect.top);
  const right = Math.min(window.innerWidth, rect.right);
  const bottom = Math.min(window.innerHeight, rect.bottom);
  const width = right - x;
  const height = bottom - y;
  if (width < 40 || height < 40) return undefined;
  return {
    x,
    y,
    width,
    height,
    dpr: window.devicePixelRatio || 1,
  };
}

export function pickCenterElement(elements: Element[]): Element | null {
  const midY = window.innerHeight / 2;
  let best: Element | null = null;
  let bestScore = Infinity;
  for (const el of elements) {
    const rect = el.getBoundingClientRect();
    if (rect.width < 180 || rect.height < 80) continue;
    if (rect.bottom < 40 || rect.top > window.innerHeight - 40) continue;
    const center = rect.top + rect.height / 2;
    const dist = Math.abs(center - midY);
    if (dist < bestScore) {
      bestScore = dist;
      best = el;
    }
  }
  return best;
}

export function collectMediaFromRoot(root: ParentNode, maxItems = 3): MediaItem[] {
  const items: MediaItem[] = [];
  const seen = new Set<string>();

  const videos = Array.from(root.querySelectorAll("video"));
  for (const vid of videos) {
    const bbox = getVisibleBBox(vid);
    if (!bbox) continue;
    items.push({
      type: "video_frame",
      src_url: vid.poster || "",
      data_url: "",
      alt_text: "Khung hình video đang phát",
      frame_index: items.length,
      timestamp_sec: Number.isFinite(vid.currentTime) ? Math.round(vid.currentTime) : null,
      bbox,
    });
    if (items.length >= maxItems) return items;
  }

  const imgs = Array.from(root.querySelectorAll("img"));
  for (const img of imgs) {
    const rect = img.getBoundingClientRect();
    if (rect.width < 120 || rect.height < 90) continue;
    const src = img.currentSrc || img.src || "";
    if (!src || src.startsWith("data:image/svg") || seen.has(src)) continue;
    seen.add(src);
    items.push({
      type: "image",
      src_url: src,
      data_url: "",
      alt_text: cleanText(img.alt, 180),
      frame_index: items.length,
      bbox: getVisibleBBox(img),
    });
    if (items.length >= maxItems) break;
  }

  return items;
}

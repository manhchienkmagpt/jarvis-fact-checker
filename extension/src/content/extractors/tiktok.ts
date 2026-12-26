import type { ExtractedPost } from "../../shared/types";
import { cleanText, collectMediaFromRoot, getVisibleBBox, pickCenterElement } from "./utils";

function findActiveTikTokContainer(): Element {
  // 1) Prefer currently playing visible video's semantic card ancestor
  const videos = Array.from(document.querySelectorAll("video")) as HTMLVideoElement[];
  const playing = videos.find((v) => !v.paused && Boolean(getVisibleBBox(v))) ||
    videos.find((v) => Boolean(getVisibleBBox(v)));
  if (playing) {
    const card = playing.closest(
      'article, [data-e2e="recommend-list-item-container"], [class*="DivItemContainer"], [class*="DivVideoWrapper"]'
    );
    if (card) return card;
  }
  const cards = Array.from(
    document.querySelectorAll('article, [data-e2e="recommend-list-item-container"], [class*="DivItemContainer"]')
  );
  return pickCenterElement(cards) || document.body;
}

export function extractTikTok(rootOverride?: Element | null): ExtractedPost {
  const target = rootOverride || findActiveTikTokContainer();

  const authorEl =
    target.querySelector(
      '[data-e2e="video-author-uniqueid"], [data-e2e="browse-username"], [data-e2e="video-author-nickname"], a[href*="/@"] h3, a[href*="/@"]'
    ) ||
    document.querySelector('[data-e2e="browse-username"], [data-e2e="video-author-uniqueid"]');

  const descEl =
    target.querySelector(
      '[data-e2e="video-desc"], [data-e2e="browse-video-desc"], [class*="DivContainer"] h1, [class*="SpanText"]'
    ) ||
    document.querySelector('[data-e2e="browse-video-desc"], [data-e2e="video-desc"]');

  const musicEl =
    target.querySelector('[data-e2e="video-music"], [data-e2e="browse-music"]') ||
    document.querySelector('[data-e2e="browse-music"]');

  const commentNodes = Array.from(document.querySelectorAll('[data-e2e="comment-level-1"]'));
  const comments = commentNodes
    .slice(0, 5)
    .map((n) => cleanText(n.textContent, 220))
    .filter(Boolean);

  const rawAuthor = cleanText(authorEl?.textContent, 80).replace(/^@/, "");
  const caption = cleanText(descEl?.textContent, 2000);
  const music = cleanText(musicEl?.textContent, 120);

  const videoLink = target.querySelector('a[href*="/video/"]') as HTMLAnchorElement | null;
  const postUrl = videoLink?.href || window.location.href;

  const shortCap = caption ? caption.slice(0, 52) : "";
  const title = rawAuthor
    ? `@${rawAuthor}${shortCap ? ` · ${shortCap}` : ""}`
    : shortCap || "Video TikTok đang xem";

  return {
    platform: "tiktok",
    url: postUrl,
    title,
    author: rawAuthor ? `@${rawAuthor}` : "",
    published_text: music ? `Âm thanh: ${music}` : "",
    text: caption || cleanText(target.textContent, 1400),
    quoted_text: "",
    comments,
    transcript: "",
    video_id: "",
    media_items: collectMediaFromRoot(target, 2),
  };
}

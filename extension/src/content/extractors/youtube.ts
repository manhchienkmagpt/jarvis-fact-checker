import type { ExtractedPost } from "../../shared/types";
import { cleanText, collectMediaFromRoot } from "./utils";

function parseYouTubeId(url: string): string {
  const m = url.match(/(?:v=|\/shorts\/|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : "";
}

export function extractYouTube(rootOverride?: Element | null): ExtractedPost {
  const root = rootOverride || document;
  const videoId = parseYouTubeId(window.location.href);
  const titleEl =
    document.querySelector("h1.ytd-watch-metadata yt-formatted-string") ||
    document.querySelector("ytd-reel-video-renderer[is-active] h2") ||
    document.querySelector("h1");
  const channelEl =
    document.querySelector("ytd-channel-name a") ||
    document.querySelector("ytd-reel-video-renderer[is-active] #channel-name a");
  const descEl =
    document.querySelector("#description-inline-expander") ||
    document.querySelector("ytd-text-inline-expander");

  const videoEl = document.querySelector("video.html5-main-video, video") as HTMLVideoElement | null;
  const currentTimeSec = videoEl && Number.isFinite(videoEl.currentTime) ? Math.round(videoEl.currentTime) : null;

  const commentNodes = Array.from(document.querySelectorAll("ytd-comment-thread-renderer #content-text"));
  const comments = commentNodes
    .slice(0, 5)
    .map((n) => cleanText(n.textContent, 240))
    .filter(Boolean);

  return {
    platform: "youtube",
    url: window.location.href,
    title: cleanText(titleEl?.textContent || document.title, 200),
    author: cleanText(channelEl?.textContent, 120),
    published_text: "",
    text: cleanText(descEl?.textContent, 2200),
    quoted_text: "",
    comments,
    transcript: "",
    video_id: videoId,
    current_time_sec: currentTimeSec,
    media_items: collectMediaFromRoot(root, 2),
  };
}

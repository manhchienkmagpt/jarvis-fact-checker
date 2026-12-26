import type { ExtractedPost, PlatformName } from "../../shared/types";
import { cleanText, collectMediaFromRoot, pickCenterElement } from "./utils";

export function extractXOrThreads(platform: PlatformName, rootOverride?: Element | null): ExtractedPost {
  if (platform === "x") {
    const tweets = Array.from(document.querySelectorAll('article[data-testid="tweet"]'));
    const target = rootOverride || pickCenterElement(tweets) || document.body;
    const userEl = target.querySelector('[data-testid="User-Name"]');
    const timeEl = target.querySelector("time");
    const textEls = Array.from(target.querySelectorAll('[data-testid="tweetText"]'));
    const mainText = cleanText(textEls[0]?.textContent, 2400);
    const quotedText = textEls.length > 1 ? cleanText(textEls[1]?.textContent, 1200) : "";
    const statusLink = timeEl?.closest("a") as HTMLAnchorElement | null;

    return {
      platform: "x",
      url: statusLink?.href || window.location.href,
      title: cleanText(userEl?.textContent, 100) || cleanText(document.title, 120),
      author: cleanText(userEl?.textContent, 100),
      published_text: cleanText(timeEl?.getAttribute("datetime") || timeEl?.textContent, 40),
      text: mainText || cleanText(target.textContent, 2000),
      quoted_text: quotedText,
      comments: [],
      transcript: "",
      video_id: "",
      media_items: collectMediaFromRoot(target, 3),
    };
  }

  // Threads
  const posts = Array.from(document.querySelectorAll('[data-pressable-container="true"], article'));
  const target = rootOverride || pickCenterElement(posts) || document.body;
  const authorEl = target.querySelector('a[href^="/@"]');
  const timeEl = target.querySelector("time");
  const text = cleanText(target.textContent, 2400);

  return {
    platform: "threads",
    url: window.location.href,
    title: authorEl ? `Threads · ${cleanText(authorEl.textContent, 60)}` : cleanText(document.title, 120),
    author: cleanText(authorEl?.textContent, 80),
    published_text: cleanText(timeEl?.getAttribute("datetime") || timeEl?.textContent, 40),
    text,
    quoted_text: "",
    comments: [],
    transcript: "",
    video_id: "",
    media_items: collectMediaFromRoot(target, 3),
  };
}

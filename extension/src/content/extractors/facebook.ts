import type { ExtractedPost } from "../../shared/types";
import { cleanText, collectMediaFromRoot, pickCenterElement } from "./utils";

export function extractFacebook(rootOverride?: Element | null): ExtractedPost {
  const articles = Array.from(document.querySelectorAll('[role="article"]'));
  const target = rootOverride || pickCenterElement(articles) || document.body;

  const authorEl =
    target.querySelector("h2 a, h3 a, h4 a, strong a, [data-ad-rendering-role='profile_name']") ||
    target.querySelector("strong");
  const author = cleanText(authorEl?.textContent, 120);

  const timeLink = target.querySelector('a[href*="/posts/"], a[href*="/videos/"], a[href*="/reel/"], a[href*="permalink"]') as HTMLAnchorElement | null;
  const publishedText = cleanText(timeLink?.textContent, 60);
  const permalink = timeLink?.href || window.location.href;

  const msgNodes = Array.from(
    target.querySelectorAll('[data-ad-preview="message"], [data-ad-comet-preview="message"], [dir="auto"]')
  );
  const textChunks: string[] = [];
  const seen = new Set<string>();
  for (const node of msgNodes) {
    if (node.closest('[role="button"]')) continue;
    const t = cleanText(node.textContent, 1200);
    if (t.length < 18 || t === author || seen.has(t)) continue;
    seen.add(t);
    textChunks.push(t);
    if (textChunks.join("\n").length > 2600) break;
  }

  const mainText = textChunks.join("\n") || cleanText(target.textContent, 2400);
  const comments = textChunks.slice(3, 8).map((c) => c.slice(0, 220));

  return {
    platform: "facebook",
    url: permalink,
    title: author ? `Bài viết của ${author}` : cleanText(document.title, 120),
    author,
    published_text: publishedText,
    text: mainText,
    quoted_text: "",
    comments,
    transcript: "",
    video_id: "",
    media_items: collectMediaFromRoot(target, 3),
  };
}

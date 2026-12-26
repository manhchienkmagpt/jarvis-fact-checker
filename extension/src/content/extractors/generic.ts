import type { ExtractedPost } from "../../shared/types";
import { cleanText, collectMediaFromRoot } from "./utils";

export function extractGeneric(rootOverride?: Element | null): ExtractedPost {
  const root =
    rootOverride ||
    document.querySelector("article") ||
    document.querySelector("main") ||
    document.body;

  const title = cleanText(
    document.querySelector("h1")?.textContent || document.title,
    200
  );
  const authorMeta = document
    .querySelector('meta[name="author"], meta[property="article:author"]')
    ?.getAttribute("content");
  const dateMeta = document
    .querySelector('meta[property="article:published_time"], time[datetime]')
    ?.getAttribute("content") || document.querySelector("time")?.getAttribute("datetime") || "";

  const paras = Array.from(root.querySelectorAll("p, h2, h3, li"))
    .map((p) => cleanText(p.textContent, 800))
    .filter((t) => t.length >= 25);

  const text = paras.join("\n").slice(0, 3200) || cleanText(root.textContent, 3000);

  return {
    platform: "web",
    url: window.location.href,
    title,
    author: cleanText(authorMeta, 100),
    published_text: cleanText(dateMeta, 40),
    text,
    quoted_text: "",
    comments: [],
    transcript: "",
    video_id: "",
    media_items: collectMediaFromRoot(root, 3),
  };
}

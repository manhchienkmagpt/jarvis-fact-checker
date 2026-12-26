import type { ReactNode } from "react";
import type { Citation } from "../../shared/types";

/**
 * Turns inline citation markers like [1], [2], [1, 3] inside text into real clickable
 * external links while keeping the compact numeric [N] display style.
 */
export function renderTextWithCitations(text: string, citations: Citation[] = []): ReactNode[] {
  if (!text) return [];
  const byIndex = new Map<number, Citation>();
  for (const c of citations) {
    if (c.url && (c.url.startsWith("http://") || c.url.startsWith("https://"))) {
      byIndex.set(c.index, c);
    }
  }

  // Match [1] or [1, 2, 5]
  const parts = text.split(/(\[\d+(?:\s*,\s*\d+)*\])/g);
  return parts.map((part, idx) => {
    const m = part.match(/^\[(\d+(?:\s*,\s*\d+)*)\]$/);
    if (!m) return <span key={idx}>{part}</span>;

    const nums = m[1]
      .split(",")
      .map((n) => Number(n.trim()))
      .filter((n) => Number.isFinite(n));

    const links = nums.map((num, nIdx) => {
      const src = byIndex.get(num);
      if (!src) {
        return <span key={nIdx}>[{num}]</span>;
      }
      return (
        <a
          key={nIdx}
          href={src.url}
          target="_blank"
          rel="noreferrer"
          title={`${src.title || src.domain} (${src.domain})`}
          className="pixel-font mx-0.5 inline-flex items-center rounded border border-cyan-500/35 bg-cyan-500/15 px-1 py-0 text-[11px] font-bold text-cyan-300 no-underline transition hover:border-cyan-300 hover:bg-cyan-500/30 hover:text-white"
        >
          [{num}]
        </a>
      );
    });

    return <span key={idx}>{links}</span>;
  });
}

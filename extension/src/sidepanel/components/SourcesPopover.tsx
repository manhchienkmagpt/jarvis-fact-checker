import { ChevronDown, ChevronUp, ExternalLink, Globe } from "lucide-react";
import { useState } from "react";
import type { Citation } from "../../shared/types";

interface SourcesPopoverProps {
  citations: Citation[];
}

export function SourcesPopover({ citations }: SourcesPopoverProps) {
  const [open, setOpen] = useState(false);

  const valid = citations.filter(
    (c) => c.url && (c.url.startsWith("http://") || c.url.startsWith("https://"))
  );

  if (valid.length === 0) return null;

  const uniqueDomains = Array.from(new Set(valid.map((c) => c.domain))).slice(0, 3);

  return (
    <div className="mt-3 border-t border-cyan-500/15 pt-2.5">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-2 rounded-md border border-cyan-500/30 bg-[#0b192c] px-3 py-1.5 text-xs font-semibold text-cyan-200 transition hover:border-cyan-400/70 hover:bg-cyan-500/15"
      >
        <Globe className="h-3.5 w-3.5 text-cyan-400" />
        <span>Sources ({valid.length})</span>
        <span className="hidden text-[11px] font-normal text-slate-400 sm:inline">
          · {uniqueDomains.join(", ")}
          {valid.length > uniqueDomains.length ? "..." : ""}
        </span>
        {open ? (
          <ChevronUp className="h-3.5 w-3.5 text-cyan-400" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-cyan-400" />
        )}
      </button>

      {open && (
        <div className="pixel-card mt-2 max-h-64 overflow-y-auto rounded-lg bg-[#071220] p-2">
          <div className="space-y-1.5">
            {valid.map((c) => (
              <a
                key={c.index}
                href={c.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-start justify-between gap-2.5 rounded-md border border-transparent bg-[#0b1829]/80 px-2.5 py-2 transition hover:border-cyan-400/45 hover:bg-cyan-950/40"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-xs">
                    <span className="pixel-font font-bold text-cyan-400">[{c.index}]</span>
                    <span className="truncate font-semibold text-slate-100">
                      {c.title || c.domain}
                    </span>
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-2 pl-6 text-xs text-slate-400">
                    <span className="truncate">{c.domain}</span>
                    <span
                      className={`pixel-font rounded px-1.5 py-0.5 text-[10px] font-bold ${
                        c.tier === 1
                          ? "bg-emerald-500/15 text-emerald-300"
                          : c.tier === 2
                            ? "bg-cyan-500/15 text-cyan-300"
                            : "bg-slate-700/70 text-slate-300"
                      }`}
                    >
                      Tier {c.tier}
                    </span>
                    {c.published_at && <span>· {c.published_at}</span>}
                  </div>
                </div>
                <ExternalLink className="mt-1 h-3.5 w-3.5 shrink-0 text-cyan-400/75" />
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

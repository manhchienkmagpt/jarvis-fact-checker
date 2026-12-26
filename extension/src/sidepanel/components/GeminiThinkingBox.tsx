import { ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import type { ThinkingStep } from "../../shared/types";

interface GeminiThinkingBoxProps {
  steps: ThinkingStep[];
  streaming?: boolean;
  startedAt?: number;
  durationSec?: number;
}

export function GeminiThinkingBox({
  steps,
  streaming = false,
  startedAt,
  durationSec,
}: GeminiThinkingBoxProps) {
  const [open, setOpen] = useState(streaming);
  const [liveSec, setLiveSec] = useState(0);

  useEffect(() => {
    if (streaming) {
      setOpen(true);
    } else if (steps.length > 0) {
      setOpen(false);
    }
  }, [streaming, steps.length]);

  useEffect(() => {
    if (!streaming || !startedAt) return;
    const id = window.setInterval(() => {
      setLiveSec(Number(((Date.now() - startedAt) / 1000).toFixed(1)));
    }, 200);
    return () => window.clearInterval(id);
  }, [streaming, startedAt]);

  if (!steps.length) return null;

  const shownSec = streaming ? liveSec : durationSec ?? liveSec;

  return (
    <div className="overflow-hidden rounded-xl border border-cyan-500/20 bg-[#081322]/95 text-[13px]">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between gap-2 px-3.5 py-2.5 text-left transition hover:bg-cyan-500/5"
      >
        <span className="flex items-center gap-2 min-w-0">
          <Sparkles
            className={`h-4 w-4 shrink-0 ${
              streaming ? "animate-spin text-cyan-400" : "text-cyan-400/85"
            }`}
          />
          {streaming ? (
            <span className="think-shimmer font-semibold">
              Đang suy luận{shownSec > 0 ? ` (${shownSec}s)` : "..."}
            </span>
          ) : (
            <span className="font-medium text-slate-200">
              Hiển thị quá trình suy luận{shownSec > 0 ? ` · ${shownSec}s` : ""}
            </span>
          )}
        </span>
        {open ? (
          <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
        ) : (
          <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
        )}
      </button>

      {open && (
        <div className="border-t border-cyan-500/15 px-3.5 py-3">
          <div className="space-y-2.5 border-l-2 border-cyan-500/35 pl-3">
            {steps.map((step) => (
              <div key={step.step_id} className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2 w-2 shrink-0 ${
                      step.status === "running"
                        ? "scan-blink bg-amber-400"
                        : "bg-cyan-400"
                    }`}
                  />
                  <span className="text-[13px] font-semibold text-cyan-200">
                    {step.title}
                  </span>
                </div>
                {step.detail && (
                  <p className="pl-4 text-[13px] leading-relaxed text-slate-300">
                    {step.detail}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

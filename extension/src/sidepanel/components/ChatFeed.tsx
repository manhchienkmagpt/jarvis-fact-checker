import { useEffect, useRef } from "react";
import type {
  ChatMessage,
  Citation,
  JarvisSettings,
  MediaForensicsReport,
  VerdictCard as VerdictCardType,
} from "../../shared/types";
import { renderTextWithCitations } from "./CitationsText";
import { GeminiThinkingBox } from "./GeminiThinkingBox";
import { JarvisPixelCore } from "./JarvisPixelCore";
import { SourcesPopover } from "./SourcesPopover";
import { VerdictCard } from "./VerdictCard";

interface ChatFeedProps {
  messages: ChatMessage[];
  settings: JarvisSettings;
  coreState: "standby" | "thinking" | "listening" | "offline";
  onInspectMedia: (report: MediaForensicsReport) => void;
}

function renderSimpleMarkdown(text: string, citations: Citation[] = []) {
  const lines = text.split("\n");
  return lines.map((line, i) => {
    const trimmed = line.trim();
    if (!trimmed) return <div key={i} className="h-2" />;
    const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
    const rendered = parts.map((part, idx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={idx} className="font-semibold text-white">
            {renderTextWithCitations(part.slice(2, -2), citations)}
          </strong>
        );
      }
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code
            key={idx}
            className="pixel-font rounded border border-cyan-500/25 bg-cyan-950/60 px-1.5 py-0.5 text-xs text-cyan-200"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return <span key={idx}>{renderTextWithCitations(part, citations)}</span>;
    });
    if (trimmed.startsWith("- ") || trimmed.startsWith("• ") || trimmed.startsWith("* ")) {
      return (
        <div key={i} className="flex gap-2 pl-1">
          <span className="mt-0.5 text-cyan-400">▸</span>
          <span className="flex-1">{rendered}</span>
        </div>
      );
    }
    return <p key={i}>{rendered}</p>;
  });
}

export function ChatFeed({
  messages,
  settings,
  coreState,
  onInspectMedia,
}: ChatFeedProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  if (messages.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center overflow-hidden px-6 text-center">
        <JarvisPixelCore size={224} state={coreState} showTitle />
        <p className="mt-5 text-[13px] font-medium text-cyan-200/85">
          Cuộn tới bài viết để hỏi · Gõ{" "}
          <span className="pixel-font rounded bg-cyan-950 px-1.5 py-0.5 font-bold text-amber-300">
            /
          </span>{" "}
          để chọn skill
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto px-3.5 py-3.5">
      {messages.map((msg) => {
        if (msg.role === "user") {
          return (
            <div key={msg.id} className="flex justify-end">
              <div className="max-w-[88%] rounded-xl rounded-br-sm border border-cyan-400/40 bg-cyan-500/18 px-3.5 py-2.5 text-sm leading-relaxed text-white">
                {msg.content}
              </div>
            </div>
          );
        }

        const hasCard = msg.message_type === "verdict_card" && Boolean(msg.payload);

        return (
          <div key={msg.id} className="space-y-2">
            {msg.thinking && msg.thinking.length > 0 && (
              <GeminiThinkingBox
                steps={msg.thinking}
                streaming={Boolean(msg.streaming)}
                startedAt={msg.thinkingStartedAt}
                durationSec={msg.thinkingDurationSec}
              />
            )}

            {hasCard ? (
              <VerdictCard
                verdict={msg.payload as unknown as VerdictCardType}
                settings={settings}
                onInspectMedia={onInspectMedia}
              />
            ) : msg.content || msg.streaming ? (
              <div className="pixel-card rounded-xl rounded-bl-sm bg-[#0a1626] px-4 py-3 text-sm leading-6 text-slate-100">
                <div className="space-y-1.5">
                  {msg.content ? (
                    renderSimpleMarkdown(msg.content, msg.citations || [])
                  ) : (
                    <span className="text-[13px] text-cyan-300/80">Đang xử lý...</span>
                  )}
                </div>
                {msg.streaming && msg.content && (
                  <span className="ml-1 inline-block h-3.5 w-1.5 scan-blink bg-cyan-400" />
                )}

                {msg.citations && msg.citations.length > 0 && (
                  <SourcesPopover citations={msg.citations} />
                )}
              </div>
            ) : null}
          </div>
        );
      })}
      <div ref={bottomRef} />
    </div>
  );
}

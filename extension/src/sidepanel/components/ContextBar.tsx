import type { ExtractedPost } from "../../shared/types";

interface ContextBarProps {
  contextEnabled: boolean;
  onToggleContext: () => void;
  activeContext: ExtractedPost | null;
}

const PLATFORM_TAG: Record<string, string> = {
  facebook: "FB",
  youtube: "YT",
  tiktok: "TT",
  x: "X",
  threads: "TH",
  web: "WEB",
  manual: "TXT",
};

export function ContextBar({
  contextEnabled,
  onToggleContext,
  activeContext,
}: ContextBarProps) {
  const tag = PLATFORM_TAG[activeContext?.platform || "web"] || "WEB";
  const snippet = activeContext
    ? activeContext.title || activeContext.author || activeContext.text.slice(0, 64) || "Đang theo dõi trang..."
    : "Cuộn tới bài viết bất kỳ để J.A.R.V.I.S. tự nhận diện";

  const hasVideo = Boolean(
    activeContext &&
      (activeContext.platform === "tiktok" ||
        activeContext.platform === "youtube" ||
        activeContext.media_items.some((m) => m.type === "video_frame"))
  );
  const imgCount = activeContext?.media_items.filter((m) => m.type === "image").length || 0;

  return (
    <div className="border-b border-cyan-500/15 bg-[#081322]/95 px-3.5 py-2">
      <div className="flex items-center justify-between gap-2.5">
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <span
            className={`h-2 w-2 shrink-0 ${
              contextEnabled && activeContext ? "scan-blink bg-cyan-400" : "bg-slate-600"
            }`}
            title="Tự động đồng bộ theo bài đang cuộn"
          />
          <span className="pixel-font shrink-0 rounded border border-cyan-500/40 bg-cyan-950/75 px-1.5 py-0.5 text-[11px] font-bold text-cyan-300">
            {tag}
          </span>
          <span className="truncate text-[13px] font-medium text-slate-100" title={snippet}>
            {snippet}
          </span>
          {hasVideo && (
            <span className="pixel-font shrink-0 rounded bg-amber-500/15 px-1.5 py-0.5 text-[11px] font-bold text-amber-300">
              VID
            </span>
          )}
          {imgCount > 0 && (
            <span className="pixel-font shrink-0 rounded bg-cyan-500/15 px-1.5 py-0.5 text-[11px] font-bold text-cyan-300">
              {imgCount} IMG
            </span>
          )}
        </div>

        <button
          onClick={onToggleContext}
          className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded border transition-colors ${
            contextEnabled
              ? "border-cyan-400/70 bg-cyan-500/30"
              : "border-slate-700 bg-slate-900"
          }`}
          title="Bật/tắt tự động đọc bài đang xem"
        >
          <span
            className={`inline-block h-3.5 w-3.5 rounded-xs transition-transform ${
              contextEnabled ? "translate-x-4.5 bg-cyan-300" : "translate-x-0.5 bg-slate-500"
            }`}
          />
        </button>
      </div>
    </div>
  );
}

import { History, Plus, Settings } from "lucide-react";
import type { HealthInfo } from "../../shared/types";
import { JarvisPixelCore } from "./JarvisPixelCore";

interface HeaderBarProps {
  status: "standby" | "busy" | "recording" | "offline";
  health: HealthInfo | null;
  onNewThread: () => void;
  onOpenHistory: () => void;
  onOpenSettings: () => void;
}

export function HeaderBar({
  status,
  health,
  onNewThread,
  onOpenHistory,
  onOpenSettings,
}: HeaderBarProps) {
  const coreState =
    status === "offline"
      ? "offline"
      : status === "recording"
        ? "listening"
        : status === "busy"
          ? "thinking"
          : "standby";

  const statusText =
    status === "recording"
      ? "AUDIO SCAN..."
      : status === "busy"
        ? "ANALYZING..."
        : status === "offline"
          ? "BACKEND OFFLINE"
          : health?.agy_enabled
            ? "ONLINE · AUTO-TRACK"
            : "STANDBY";

  return (
    <header className="flex items-center justify-between border-b border-cyan-500/20 bg-[#07111e]/95 px-3.5 py-2.5 backdrop-blur">
      <div className="flex items-center gap-2.5 min-w-0">
        <JarvisPixelCore size={36} state={coreState} showTitle={false} />
        <div className="min-w-0">
          <h1 className="pixel-font pixel-glow-text truncate text-sm font-bold text-cyan-100">
            J.A.R.V.I.S.
          </h1>
          <p className="pixel-font truncate text-[11px] text-cyan-300/80">{statusText}</p>
        </div>
      </div>

      <div className="flex items-center gap-1.5">
        <button
          onClick={onNewThread}
          className="flex items-center gap-1 rounded-md border border-cyan-500/25 bg-[#0b1a2d] px-2.5 py-1.5 text-xs font-medium text-cyan-200 transition hover:border-cyan-400/60 hover:bg-cyan-500/10"
          title="Phiên mới"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Mới</span>
        </button>
        <button
          onClick={onOpenHistory}
          className="rounded-md border border-transparent p-1.5 text-slate-300 transition hover:border-cyan-500/30 hover:bg-[#0b1a2d] hover:text-cyan-200"
          title="Lịch sử"
        >
          <History className="h-4 w-4" />
        </button>
        <button
          onClick={onOpenSettings}
          className="rounded-md border border-transparent p-1.5 text-slate-300 transition hover:border-cyan-500/30 hover:bg-[#0b1a2d] hover:text-cyan-200"
          title="Cài đặt"
        >
          <Settings className="h-4 w-4" />
        </button>
      </div>
    </header>
  );
}

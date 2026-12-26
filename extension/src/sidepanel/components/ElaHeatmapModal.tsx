import { AlertTriangle, ExternalLink, ShieldAlert, SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import type { JarvisSettings, MediaForensicsReport } from "../../shared/types";
import { buildMediaUrl } from "../lib/api";

interface ElaHeatmapModalProps {
  report: MediaForensicsReport | null;
  settings: JarvisSettings;
  onClose: () => void;
}

export function ElaHeatmapModal({ report, settings, onClose }: ElaHeatmapModalProps) {
  const [split, setSplit] = useState(50);
  if (!report) return null;

  const origSrc = buildMediaUrl(settings, report.original_url);
  const elaSrc = buildMediaUrl(settings, report.ela_heatmap_url);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm">
      <div className="flex max-h-[90vh] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-[#0D1628]">
        <div className="flex items-center justify-between border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Soi Pháp y · {report.media_label}
            </h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="overflow-y-auto p-3.5 space-y-3">
          {/* Interactive Before/After Slider */}
          {origSrc && elaSrc && (
            <div>
              <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-950 dark:border-slate-700">
                <img
                  src={origSrc}
                  alt="Ảnh gốc"
                  className="h-full w-full object-contain select-none"
                />
                <div
                  className="absolute inset-0 overflow-hidden"
                  style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}
                >
                  <img
                    src={elaSrc}
                    alt="Bản đồ nhiệt ELA"
                    className="h-full w-full object-contain select-none"
                  />
                </div>
                <div
                  className="pointer-events-none absolute top-0 bottom-0 w-0.5 bg-cyan-400 shadow-[0_0_8px_#06b6d4]"
                  style={{ left: `${split}%` }}
                />
                <span className="absolute top-2 left-2 rounded bg-slate-950/75 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-300">
                  ELA Heatmap
                </span>
                <span className="absolute top-2 right-2 rounded bg-slate-950/75 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                  Ảnh gốc
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={split}
                onChange={(e) => setSplit(Number(e.target.value))}
                className="mt-2 w-full accent-cyan-500"
              />
            </div>
          )}

          {/* Metrics Row */}
          <div className="grid grid-cols-2 gap-2">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] font-medium text-slate-500">Chỉ báo tạo sinh AI</div>
              <div className="mt-0.5 text-base font-bold text-slate-900 dark:text-white">
                {report.ai_likelihood}/100
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] font-medium text-slate-500">Chỉ báo cắt ghép / ELA</div>
              <div className="mt-0.5 text-base font-bold text-slate-900 dark:text-white">
                {report.manipulation_likelihood}/100
              </div>
            </div>
          </div>

          {report.hard_evidence.length > 0 && (
            <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-2.5 dark:border-rose-900/60 dark:bg-rose-950/30">
              <div className="mb-1 flex items-center gap-1.5 text-[11px] font-bold text-rose-700 dark:text-rose-300">
                <ShieldAlert className="h-3.5 w-3.5" />
                Bằng chứng xác định cao
              </div>
              <ul className="space-y-1.5 text-[13px] leading-relaxed text-rose-900 dark:text-rose-200">
                {report.hard_evidence.map((s, i) => (
                  <li key={i}>
                    <strong>{s.name}:</strong> {s.detail}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-900/70">
            <div className="mb-1 flex items-center gap-1.5 text-[11px] font-bold text-slate-700 dark:text-slate-200">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
              Chỉ báo tín hiệu tham khảo
            </div>
            <ul className="space-y-1.5 text-[13px] leading-relaxed text-slate-600 dark:text-slate-200">
              {report.heuristic_signals.map((s, i) => (
                <li key={i}>
                  <strong>{s.name}:</strong> {s.detail}
                </li>
              ))}
            </ul>
          </div>

          {report.vision_summary && (
            <p className="rounded-lg bg-cyan-50/70 p-3 text-[13px] leading-relaxed text-slate-700 dark:bg-cyan-950/30 dark:text-cyan-100">
              <strong>Nhận xét thị giác:</strong> {report.vision_summary}
            </p>
          )}

          {Object.keys(report.reverse_search_links).length > 0 && (
            <div className="flex flex-wrap gap-2">
              {report.reverse_search_links.google_lens && (
                <a
                  href={report.reverse_search_links.google_lens}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-medium text-blue-700 hover:bg-blue-100 dark:border-cyan-800 dark:bg-cyan-950/50 dark:text-cyan-300"
                >
                  <ExternalLink className="h-3 w-3" /> Tra ảnh gốc (Google Lens)
                </a>
              )}
              {report.reverse_search_links.tineye && (
                <a
                  href={report.reverse_search_links.tineye}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <ExternalLink className="h-3 w-3" /> TinEye
                </a>
              )}
            </div>
          )}

          <p className="text-[10px] italic text-slate-500 dark:text-slate-400">
            Lưu ý: {report.limitations_note}
          </p>
        </div>
      </div>
    </div>
  );
}

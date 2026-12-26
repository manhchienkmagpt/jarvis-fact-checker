import {
  AlertTriangle,
  AudioWaveform,
  CheckCircle2,
  Eye,
  Globe2,
  HelpCircle,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import type {
  JarvisSettings,
  MediaForensicsReport,
  VerdictCard as VerdictCardType,
} from "../../shared/types";
import { buildMediaUrl } from "../lib/api";
import { renderTextWithCitations } from "./CitationsText";
import { SourcesPopover } from "./SourcesPopover";

interface VerdictCardProps {
  verdict: VerdictCardType;
  settings: JarvisSettings;
  onInspectMedia: (report: MediaForensicsReport) => void;
}

const VERDICT_META: Record<
  VerdictCardType["verdict_label"],
  { title: string; badgeCls: string; borderCls: string; scoreCls: string }
> = {
  verified: {
    title: "ĐÃ XÁC THỰC",
    badgeCls: "border-emerald-400/50 bg-emerald-500/15 text-emerald-300",
    borderCls: "border-emerald-500/40",
    scoreCls: "text-emerald-400",
  },
  unverified: {
    title: "CHƯA ĐỦ DỮ LIỆU",
    badgeCls: "border-slate-500/50 bg-slate-500/15 text-slate-200",
    borderCls: "border-cyan-500/30",
    scoreCls: "text-slate-100",
  },
  misleading: {
    title: "GÂY HIỂU LẦM / SAI NGỮ CẢNH",
    badgeCls: "border-amber-400/50 bg-amber-500/15 text-amber-200",
    borderCls: "border-amber-500/40",
    scoreCls: "text-amber-400",
  },
  false: {
    title: "SAI SỰ THẬT",
    badgeCls: "border-rose-400/50 bg-rose-500/15 text-rose-200",
    borderCls: "border-rose-500/45",
    scoreCls: "text-rose-400",
  },
  deepfake_suspected: {
    title: "NGHI VẤN DEEPFAKE / AI",
    badgeCls: "border-rose-400/60 bg-rose-600/20 text-rose-200",
    borderCls: "border-rose-500/50",
    scoreCls: "text-rose-400",
  },
};

export function VerdictCard({ verdict, settings, onInspectMedia }: VerdictCardProps) {
  const meta = VERDICT_META[verdict.verdict_label] || VERDICT_META.unverified;

  const claimIcon = (status: string) => {
    if (status === "supported") return <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-emerald-400" />;
    if (status === "refuted") return <XCircle className="mt-1 h-4 w-4 shrink-0 text-rose-400" />;
    if (status === "misleading") return <AlertTriangle className="mt-1 h-4 w-4 shrink-0 text-amber-400" />;
    return <HelpCircle className="mt-1 h-4 w-4 shrink-0 text-slate-400" />;
  };

  return (
    <div className={`pixel-card overflow-hidden rounded-xl bg-[#0a1626] ${meta.borderCls}`}>
      {/* Header */}
      <div className="flex items-start justify-between gap-3 border-b border-cyan-500/15 bg-[#07111e] px-4 py-3">
        <div>
          <span className={`pixel-font inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-bold ${meta.badgeCls}`}>
            <ShieldAlert className="h-3.5 w-3.5" />
            {meta.title}
          </span>
          {verdict.modalities_checked && verdict.modalities_checked.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {verdict.modalities_checked.map((m) => (
                <span
                  key={m}
                  className="rounded bg-cyan-500/12 px-2 py-0.5 text-[11px] font-medium text-cyan-200"
                >
                  ✓ {m}
                </span>
              ))}
            </div>
          )}
        </div>
        <div className="text-right shrink-0">
          <div className={`pixel-font text-2xl font-black leading-none ${meta.scoreCls}`}>
            {verdict.trust_score}
            <span className="text-xs font-normal text-slate-400">/100</span>
          </div>
          <div className="mt-1 text-xs text-slate-400">{verdict.elapsed_seconds}s</div>
        </div>
      </div>

      {/* Unified Adaptive Body */}
      <div className="space-y-4 p-4 text-sm">
        <p className="leading-6 text-slate-100">
          {renderTextWithCitations(verdict.summary, verdict.citations)}
        </p>

        {/* 1. Claims */}
        {verdict.claims.length > 0 && (
          <div className="space-y-2">
            <div className="pixel-font text-xs font-bold uppercase text-cyan-300">
              Đối chiếu nội dung ({verdict.claims.length})
            </div>
            {verdict.claims.map((c, idx) => (
              <div
                key={idx}
                className="flex items-start gap-2.5 rounded-lg border border-cyan-500/15 bg-[#060f1b] p-3"
              >
                {claimIcon(c.status)}
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-semibold leading-snug text-slate-50">
                    {c.claim}
                  </div>
                  <p className="mt-1 text-[13px] leading-relaxed text-slate-300">
                    {renderTextWithCitations(c.explanation, verdict.citations)}
                    {c.citation_indices.length > 0 && (
                      <span className="ml-1 inline-flex gap-0.5">
                        {c.citation_indices
                          .filter((ci) => !c.explanation.includes(`[${ci}]`))
                          .map((ci) => {
                            const src = verdict.citations.find((x) => x.index === ci);
                            return src && src.url.startsWith("http") ? (
                              <a
                                key={ci}
                                href={src.url}
                                target="_blank"
                                rel="noreferrer"
                                title={`${src.title || src.domain} (${src.domain})`}
                                className="pixel-font mx-0.5 inline-flex items-center rounded border border-cyan-500/35 bg-cyan-500/15 px-1 py-0 text-[11px] font-bold text-cyan-300 transition hover:border-cyan-300 hover:bg-cyan-500/30 hover:text-white"
                              >
                                [{ci}]
                              </a>
                            ) : null;
                          })}
                      </span>
                    )}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 2. Media / Deepfake Forensics */}
        {verdict.media_reports.length > 0 && (
          <div className="space-y-2">
            <div className="pixel-font text-xs font-bold uppercase text-cyan-300">
              Pháp y Hình ảnh & Video ({verdict.media_reports.length})
            </div>
            {verdict.media_reports.map((m, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-cyan-500/15 bg-[#060f1b] p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-100">{m.media_label}</span>
                  <button
                    onClick={() => onInspectMedia(m)}
                    className="inline-flex items-center gap-1.5 rounded border border-cyan-400/50 bg-cyan-500/15 px-2.5 py-1 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25"
                  >
                    <Eye className="h-3.5 w-3.5" /> Soi ELA
                  </button>
                </div>
                <div className="mt-1.5 flex flex-wrap gap-4 text-[13px] text-slate-200">
                  <span>AI: <strong className="text-cyan-300">{m.ai_likelihood}/100</strong></span>
                  <span>ELA/Ghép: <strong className="text-amber-300">{m.manipulation_likelihood}/100</strong></span>
                  <span>Rủi ro: <strong className="uppercase">{m.risk_label}</strong></span>
                </div>
                {m.vision_summary && (
                  <p className="mt-1.5 text-[13px] leading-relaxed text-slate-300">
                    {m.vision_summary}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}

        {/* 3. Audio / Voice-Clone */}
        {verdict.audio_report && (
          <div className="space-y-2 rounded-lg border border-amber-500/25 bg-[#0a1320] p-3">
            <div className="flex items-center justify-between">
              <span className="pixel-font flex items-center gap-1.5 text-xs font-bold text-amber-300">
                <AudioWaveform className="h-4 w-4" />
                ÂM THANH VIDEO ({verdict.audio_report.duration_sec}s)
              </span>
              <span className="text-xs font-semibold text-amber-200">
                Voice AI: {verdict.audio_report.voice_clone_score}/100
              </span>
            </div>
            {verdict.audio_report.transcript && (
              <p className="text-[13px] italic leading-relaxed text-slate-200">
                "{verdict.audio_report.transcript.slice(0, 300)}"
              </p>
            )}
            {verdict.audio_report.spectrogram_url && (
              <img
                src={buildMediaUrl(settings, verdict.audio_report.spectrogram_url)}
                alt="Audio Spectrogram"
                className="h-18 w-full rounded border border-amber-500/20 object-cover"
              />
            )}
          </div>
        )}

        {/* 4. Cross-Platform / Timeline Sightings */}
        {verdict.cross_platform.length > 0 && (
          <div className="space-y-2">
            <div className="pixel-font text-xs font-bold uppercase text-amber-300">
              Dấu vết Đa nền tảng ({verdict.cross_platform.length})
            </div>
            {verdict.cross_platform.map((s, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-amber-500/20 bg-[#060f1b] p-3 text-[13px]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-slate-100">
                    <Globe2 className="h-3.5 w-3.5 text-cyan-400" />
                    {s.platform_or_source}
                  </span>
                  {s.date_hint && (
                    <span className="pixel-font rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-300">
                      {s.date_hint}
                    </span>
                  )}
                </div>
                <div className="mt-1 text-slate-100">
                  {s.url && s.url.startsWith("http") ? (
                    <a href={s.url} target="_blank" rel="noreferrer" className="hover:text-cyan-300 hover:underline">
                      {s.title}
                    </a>
                  ) : (
                    s.title
                  )}
                </div>
                {s.note && <p className="mt-1 text-slate-300">{s.note}</p>}
              </div>
            ))}
          </div>
        )}

        {/* Skeptic Note */}
        {verdict.skeptic_notes && (
          <div className="rounded-lg border border-slate-700/80 bg-[#060e18] px-3 py-2.5 text-[13px] leading-relaxed text-slate-200">
            <strong className="text-cyan-300">Lưu ý phản biện:</strong>{" "}
            {renderTextWithCitations(verdict.skeptic_notes, verdict.citations)}
          </div>
        )}

        {/* Compact Hover/Click Sources Popover */}
        <SourcesPopover citations={verdict.citations} />
      </div>
    </div>
  );
}

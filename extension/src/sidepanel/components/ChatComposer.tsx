import {
  Brain,
  FileText,
  MessageCircleQuestion,
  Paperclip,
  Send,
  ShieldCheck,
  Square,
  X,
  Zap,
} from "lucide-react";
import type { ComponentType } from "react";
import { useEffect, useRef, useState } from "react";
import type { ThinkMode } from "../../shared/types";

interface SkillDef {
  cmd: string;
  label: string;
  desc: string;
  needsArg?: boolean;
  icon: ComponentType<{ className?: string }>;
  iconCls: string;
}

const SKILLS: SkillDef[] = [
  {
    cmd: "/checking",
    label: "Kiểm chứng đa phương tiện",
    desc: "Tự động xác minh văn bản, hình ảnh, video & âm thanh",
    icon: ShieldCheck,
    iconCls: "border-emerald-400/40 bg-emerald-500/15 text-emerald-300",
  },
  {
    cmd: "/questioning",
    label: "Hỏi đáp & Làm rõ",
    desc: "Hỏi sâu về bài đăng hoặc thông tin liên quan",
    needsArg: true,
    icon: MessageCircleQuestion,
    iconCls: "border-cyan-400/40 bg-cyan-500/15 text-cyan-300",
  },
  {
    cmd: "/summarize",
    label: "Tổng hợp thông tin chính",
    desc: "Tóm tắt các ý cốt lõi, số liệu và bối cảnh quan trọng",
    icon: FileText,
    iconCls: "border-amber-400/40 bg-amber-500/15 text-amber-300",
  },
];

interface ChatComposerProps {
  value: string;
  onChange: (v: string) => void;
  mode: ThinkMode;
  onChangeMode: (m: ThinkMode) => void;
  busy: boolean;
  attachedImages: string[];
  onAddImage: (dataUrl: string) => void;
  onRemoveImage: (idx: number) => void;
  onSend: (overrideText?: string) => void;
  onStop: () => void;
}

export function ChatComposer({
  value,
  onChange,
  mode,
  onChangeMode,
  busy,
  attachedImages,
  onAddImage,
  onRemoveImage,
  onSend,
  onStop,
}: ChatComposerProps) {
  const [activeIndex, setActiveIndex] = useState(0);
  const [dismissed, setDismissed] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const isTypingSlash = value.startsWith("/") && !value.includes(" ");
  const slashQuery = isTypingSlash ? value.slice(1).toLowerCase() : "";
  const filteredSkills = SKILLS.filter(
    (s) =>
      !slashQuery ||
      s.cmd.slice(1).includes(slashQuery) ||
      s.label.toLowerCase().includes(slashQuery)
  );
  const popupVisible = isTypingSlash && !dismissed && filteredSkills.length > 0;

  useEffect(() => {
    setActiveIndex(0);
    if (!value.startsWith("/")) {
      setDismissed(false);
    }
  }, [value]);

  const applySkill = (skill: SkillDef, runImmediately: boolean) => {
    if (!runImmediately || skill.needsArg) {
      onChange(`${skill.cmd} `);
      textareaRef.current?.focus();
      return;
    }
    onChange("");
    onSend(skill.cmd);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        onAddImage(reader.result);
      }
    };
    reader.readAsDataURL(file);
    e.target.value = "";
  };

  return (
    <div className="relative border-t border-cyan-500/20 bg-[#07111e] px-3.5 pt-2.5 pb-3">
      {/* Dynamic 3-Skill Autocomplete Popover */}
      {popupVisible && (
        <div className="pixel-card absolute right-3.5 bottom-full left-3.5 z-30 mb-2 overflow-hidden rounded-xl bg-[#081423]">
          <div className="border-b border-cyan-500/15 px-3 py-2 text-[11px] text-cyan-300/85">
            <span className="pixel-font font-bold">↑↓ CHỌN · TAB GÕ TIẾP · ENTER CHẠY</span>
          </div>
          <div className="p-1.5">
            {filteredSkills.map((s, idx) => {
              const selected = idx === activeIndex;
              const Icon = s.icon;
              return (
                <button
                  key={s.cmd}
                  type="button"
                  onMouseEnter={() => setActiveIndex(idx)}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    applySkill(s, true);
                  }}
                  className={`flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left transition ${
                    selected
                      ? "border border-cyan-400/50 bg-cyan-500/15 text-white"
                      : "border border-transparent text-slate-200 hover:bg-cyan-500/10"
                  }`}
                >
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-md border ${s.iconCls}`}
                  >
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 text-[13px]">
                      <code className="pixel-font font-bold text-cyan-300">{s.cmd}</code>
                      <span className="font-semibold text-white">{s.label}</span>
                    </div>
                    <div className="mt-0.5 text-xs text-slate-300">{s.desc}</div>
                  </div>
                  {selected && (
                    <span className="pixel-font shrink-0 text-xs font-bold text-cyan-400">▸</span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {attachedImages.length > 0 && (
        <div className="mb-2 flex flex-wrap gap-2">
          {attachedImages.map((src, idx) => (
            <div key={idx} className="relative h-12 w-12 overflow-hidden rounded border border-cyan-500/40">
              <img src={src} alt="Đính kèm" className="h-full w-full object-cover" />
              <button
                onClick={() => onRemoveImage(idx)}
                className="absolute top-0.5 right-0.5 bg-slate-950/85 p-0.5 text-cyan-200"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-cyan-500/25 bg-[#0b192c] px-3.5 py-2.5 transition focus-within:border-cyan-400/75">
        <textarea
          ref={textareaRef}
          rows={2}
          value={value}
          onChange={(e) => {
            setDismissed(false);
            onChange(e.target.value);
          }}
          onKeyDown={(e) => {
            if (popupVisible) {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActiveIndex((i) => (i + 1) % filteredSkills.length);
                return;
              }
              if (e.key === "ArrowUp") {
                e.preventDefault();
                setActiveIndex((i) => (i - 1 + filteredSkills.length) % filteredSkills.length);
                return;
              }
              if (e.key === "Tab") {
                e.preventDefault();
                applySkill(filteredSkills[activeIndex], false);
                return;
              }
              if (e.key === "Escape") {
                e.preventDefault();
                setDismissed(true);
                return;
              }
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                applySkill(filteredSkills[activeIndex], true);
                return;
              }
            }

            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (!busy && (value.trim() || attachedImages.length > 0)) {
                onSend();
              }
            }
          }}
          placeholder="Hỏi J.A.R.V.I.S. hoặc gõ / để chọn skill..."
          className="w-full resize-none bg-transparent text-sm leading-relaxed text-white placeholder:text-slate-400 focus:outline-none"
        />

        <div className="mt-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1">
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={handleFileChange}
            />
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="rounded-md p-1.5 text-slate-300 transition hover:bg-cyan-500/15 hover:text-cyan-200"
              title="Đính kèm ảnh"
            >
              <Paperclip className="h-4 w-4" />
            </button>
          </div>

          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-md border border-cyan-500/25 bg-[#060f1a] p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => onChangeMode("fast")}
                className={`inline-flex items-center gap-1 rounded px-2.5 py-1 transition ${
                  mode === "fast"
                    ? "bg-cyan-500/20 text-cyan-200"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Zap className="h-3.5 w-3.5" />
                Nhanh
              </button>
              <button
                type="button"
                onClick={() => onChangeMode("deep")}
                className={`inline-flex items-center gap-1 rounded px-2.5 py-1 transition ${
                  mode === "deep"
                    ? "bg-amber-500/20 text-amber-200"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Brain className="h-3.5 w-3.5" />
                Sâu
              </button>
            </div>

            {busy ? (
              <button
                type="button"
                onClick={onStop}
                className="flex h-8 w-8 items-center justify-center rounded-md border border-rose-400/50 bg-rose-500/20 text-rose-200 hover:bg-rose-500/35"
                title="Dừng"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => onSend()}
                disabled={!value.trim() && attachedImages.length === 0}
                className="flex h-8 w-8 items-center justify-center rounded-md border border-cyan-400/60 bg-cyan-500/20 text-cyan-200 transition hover:bg-cyan-500/35 disabled:opacity-35"
                title="Gửi"
              >
                <Send className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

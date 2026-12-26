import { MessageSquare, Trash2, X } from "lucide-react";
import type { HealthInfo, JarvisSettings, ThreadSummary } from "../../shared/types";
import { useState } from "react";

export function ThreadDrawer({
  open,
  threads,
  activeThreadId,
  onClose,
  onSelect,
  onDelete,
}: {
  open: boolean;
  threads: ThreadSummary[];
  activeThreadId: string | null;
  onClose: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 flex bg-slate-950/50 backdrop-blur-xs">
      <div className="flex h-full w-72 flex-col border-r border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-[#0B1222]">
        <div className="flex items-center justify-between border-b border-slate-200 px-3.5 py-3 dark:border-slate-800">
          <span className="text-sm font-bold text-slate-900 dark:text-white">
            Lịch sử phiên J.A.R.V.I.S.
          </span>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {threads.length === 0 ? (
            <p className="p-3 text-center text-xs text-slate-400">Chưa có lịch sử trò chuyện.</p>
          ) : (
            threads.map((t) => (
              <div
                key={t.id}
                className={`group flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-[13px] transition ${
                  t.id === activeThreadId
                    ? "bg-blue-50 text-blue-800 dark:bg-cyan-950/60 dark:text-cyan-200"
                    : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/70"
                }`}
              >
                <button
                  onClick={() => {
                    onSelect(t.id);
                    onClose();
                  }}
                  className="flex min-w-0 flex-1 items-start gap-2 text-left"
                >
                  <MessageSquare className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-60" />
                  <div className="min-w-0">
                    <div className="truncate font-medium">{t.title}</div>
                    <div className="text-xs opacity-70">
                      {t.message_count} tin nhắn
                    </div>
                  </div>
                </button>
                <button
                  onClick={() => onDelete(t.id)}
                  className="rounded p-1 text-slate-400 opacity-0 hover:bg-rose-100 hover:text-rose-600 group-hover:opacity-100 dark:hover:bg-rose-950"
                  title="Xóa phiên"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
      <div className="flex-1" onClick={onClose} />
    </div>
  );
}

export function SettingsModal({
  open,
  settings,
  health,
  onSave,
  onClose,
}: {
  open: boolean;
  settings: JarvisSettings;
  health: HealthInfo | null;
  onSave: (next: JarvisSettings) => void;
  onClose: () => void;
}) {
  const [url, setUrl] = useState(settings.backendUrl);
  const [token, setToken] = useState(settings.token);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-4 shadow-2xl dark:border-slate-700 dark:bg-[#0D1628]">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-xs font-bold text-slate-900 dark:text-white">
            Cài đặt J.A.R.V.I.S. Local Backend
          </h3>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
              Backend URL
            </label>
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
              X-Jarvis-Token (khớp JARVIS_TOKEN trong .env)
            </label>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            <div className="font-semibold text-slate-800 dark:text-slate-100">
              Trạng thái hệ thống cục bộ
            </div>
            {health ? (
              <ul className="mt-1 space-y-0.5">
                <li>• agy Fast: {health.agy_fast_model}</li>
                <li>• agy Deep: {health.agy_deep_model}</li>
                <li>• Vision: {health.agy_vision_state}</li>
                <li>• Whisper STT: {health.whisper_model}</li>
                <li>• ONNX Deepfake: {health.onnx_status}</li>
              </ul>
            ) : (
              <p className="mt-1 text-rose-600 dark:text-rose-400">
                Chưa kết nối được Backend. Chạy <code>python run.py</code> trên máy.
              </p>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <button
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
            >
              Hủy
            </button>
            <button
              onClick={() => {
                onSave({ ...settings, backendUrl: url.trim(), token: token.trim() });
                onClose();
              }}
              className="rounded-lg bg-blue-600 px-3 py-1.5 font-semibold text-white hover:bg-blue-700 dark:bg-cyan-600"
            >
              Lưu cấu hình
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

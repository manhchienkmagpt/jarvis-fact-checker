import { useCallback, useEffect, useRef, useState } from "react";
import type {
  ChatMessage,
  Citation,
  ExtractedPost,
  HealthInfo,
  JarvisSettings,
  MediaForensicsReport,
  ThinkMode,
  ThinkingStep,
  ThreadSummary,
} from "../shared/types";
import { ChatComposer } from "./components/ChatComposer";
import { ChatFeed } from "./components/ChatFeed";
import { ContextBar } from "./components/ContextBar";
import { SettingsModal, ThreadDrawer } from "./components/Drawers";
import { ElaHeatmapModal } from "./components/ElaHeatmapModal";
import { HeaderBar } from "./components/HeaderBar";
import {
  DEFAULT_SETTINGS,
  deleteThreadApi,
  fetchHealth,
  getThreadDetail,
  listThreads,
  loadSettings,
  saveSettings,
  streamChat,
} from "./lib/api";
import {
  captureBurstFrames,
  extractActiveTab,
  recordTabAudio,
} from "./lib/chrome-bridge";

const CLIENT_CHECKING_HINT =
  /^\/(checking|check|verify|factcheck|deepfake)\b|(có thật không|thật hay giả|tin giả|tin thật|fake|deepfake|xác minh|kiểm chứng|kiểm tra|ảnh ghép|cắt ghép|chỉnh sửa|ai tạo|giọng ai|lừa đảo|scam|đúng sự thật|sai sự thật|chính xác không|đáng tin không)/i;

export default function App() {
  const [settings, setSettings] = useState<JarvisSettings>(DEFAULT_SETTINGS);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const [contextEnabled, setContextEnabled] = useState(true);
  const [activeContext, setActiveContext] = useState<ExtractedPost | null>(null);

  const [input, setInput] = useState("");
  const [mode, setMode] = useState<ThinkMode>("fast");
  const [busy, setBusy] = useState(false);
  const [attachedImages, setAttachedImages] = useState<string[]>([]);
  const [isRecording, setIsRecording] = useState(false);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [inspectedMedia, setInspectedMedia] = useState<MediaForensicsReport | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 3000);
  }, []);

  const refreshHealth = useCallback(async (cfg: JarvisSettings) => {
    const h = await fetchHealth(cfg);
    setHealth(h);
  }, []);

  const refreshContext = useCallback(async () => {
    const res = await extractActiveTab();
    if (res.ok && res.post) {
      setActiveContext(res.post);
    }
  }, []);

  useEffect(() => {
    document.documentElement.classList.add("dark");
    (async () => {
      const loaded = await loadSettings();
      const darkCfg: JarvisSettings = { ...loaded, theme: "dark" };
      setSettings(darkCfg);
      await refreshHealth(darkCfg);
      await refreshContext();
    })();
  }, [refreshHealth, refreshContext]);

  useEffect(() => {
    if (typeof chrome === "undefined" || !chrome.runtime?.onMessage) return;

    const handlePending = (pending: {
      kind: string;
      text?: string;
      imageUrl?: string;
      pageUrl?: string;
    }) => {
      if (pending.kind === "selection_text" && pending.text) {
        setInput(`/questioning Giải thích và kiểm tra giúp tôi đoạn này: "${pending.text.slice(0, 400)}"`);
      } else if (pending.kind === "deepfake_image" && pending.imageUrl) {
        setActiveContext((prev) => ({
          platform: prev?.platform || "web",
          url: pending.pageUrl || prev?.url || "",
          title: prev?.title || "Ảnh chọn từ chuột phải",
          author: prev?.author || "",
          published_text: prev?.published_text || "",
          text: prev?.text || "",
          quoted_text: "",
          comments: [],
          transcript: "",
          video_id: "",
          media_items: [
            {
              type: "image",
              src_url: pending.imageUrl || "",
              data_url: "",
              alt_text: "Ảnh chọn từ menu chuột phải",
              frame_index: 0,
            },
          ],
        }));
        setInput("/checking");
      }
    };

    chrome.storage?.session?.get(["jarvisPendingAction"]).then((res) => {
      if (res?.jarvisPendingAction) {
        handlePending(res.jarvisPendingAction);
        chrome.storage.session.remove("jarvisPendingAction").catch(() => {});
      }
    });

    const listener = (msg: {
      type?: string;
      post?: ExtractedPost;
      pending?: { kind: string; text?: string; imageUrl?: string; pageUrl?: string };
    }) => {
      if ((msg?.type === "JARVIS_ACTIVE_POST_CHANGED" || msg?.type === "JARVIS_PICKED_POST") && msg.post) {
        setActiveContext((prev) => {
          if (prev && prev.url && prev.url === msg.post!.url && prev.transcript && !msg.post!.transcript) {
            return { ...msg.post!, transcript: prev.transcript };
          }
          return msg.post!;
        });
      } else if (msg?.type === "JARVIS_PENDING_ACTION" && msg.pending) {
        handlePending(msg.pending);
        chrome.storage?.session?.remove("jarvisPendingAction").catch(() => {});
      }
    };

    chrome.runtime.onMessage.addListener(listener);
    return () => chrome.runtime.onMessage.removeListener(listener);
  }, []);

  const handleSaveSettings = async (next: JarvisSettings) => {
    const darkNext: JarvisSettings = { ...next, theme: "dark" };
    setSettings(darkNext);
    await saveSettings(darkNext);
    await refreshHealth(darkNext);
    showToast("Đã lưu cấu hình Backend.");
  };

  const handleOpenHistory = async () => {
    setDrawerOpen(true);
    try {
      const list = await listThreads(settings);
      setThreads(list);
    } catch {
      showToast("Không tải được lịch sử — kiểm tra Backend.");
    }
  };

  const handleSelectThread = async (tid: string) => {
    try {
      const detail = await getThreadDetail(settings, tid);
      setThreadId(tid);
      setMessages(detail.messages || []);
      if (detail.context) setActiveContext(detail.context);
    } catch {
      showToast("Không thể mở phiên trò chuyện này.");
    }
  };

  const handleDeleteThread = async (tid: string) => {
    await deleteThreadApi(settings, tid);
    setThreads((prev) => prev.filter((t) => t.id !== tid));
    if (tid === threadId) {
      setThreadId(null);
      setMessages([]);
    }
  };

  const handleNewThread = () => {
    abortRef.current?.abort();
    setBusy(false);
    setThreadId(null);
    setMessages([]);
    setAttachedImages([]);
    setInput("");
  };

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text && attachedImages.length === 0) return;

    const wantsChecking = !text || CLIENT_CHECKING_HINT.test(text);

    const imgsToSend = [...attachedImages];
    if (!overrideText) setInput("");
    setAttachedImages([]);
    setBusy(true);

    const startedAt = Date.now();
    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: "user",
      content: text || "/checking",
      message_type: "text",
    };
    const asstId = `a_${Date.now() + 1}`;
    const placeholder: ChatMessage = {
      id: asstId,
      role: "assistant",
      content: "",
      message_type: "text",
      thinking: [],
      thinkingStartedAt: startedAt,
      citations: [],
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, placeholder]);

    const updateAssistant = (updater: (m: ChatMessage) => ChatMessage) => {
      setMessages((prev) => prev.map((m) => (m.id === asstId ? updater(m) : m)));
    };

    const upsertStep = (step: ThinkingStep) => {
      updateAssistant((m) => {
        const list = [...(m.thinking || [])];
        const idx = list.findIndex((s) => s.step_id === step.step_id);
        if (idx >= 0) list[idx] = step;
        else list.push(step);
        return { ...m, thinking: list };
      });
    };

    let ctxToSend = activeContext;
    let audioBase64 = "";
    let audioMime = "audio/webm";

    if (contextEnabled) {
      upsertStep({
        step_id: "auto_capture",
        title: "Đồng bộ bài đăng đang xem",
        detail: "Đang đọc văn bản, ảnh và khung hình hiện tại...",
        status: "running",
      });
      const fresh = await extractActiveTab();
      if (fresh.ok && fresh.post) {
        if (ctxToSend?.url === fresh.post.url && ctxToSend.transcript && !fresh.post.transcript) {
          fresh.post.transcript = ctxToSend.transcript;
        }
        ctxToSend = fresh.post;
        setActiveContext(fresh.post);
      }

      const hasVideo = Boolean(
        ctxToSend &&
          (ctxToSend.platform === "tiktok" ||
            ctxToSend.platform === "youtube" ||
            ctxToSend.media_items.some((m) => m.type === "video_frame"))
      );

      if (wantsChecking && hasVideo && imgsToSend.length === 0) {
        const burst = await captureBurstFrames(2);
        if (burst.ok && burst.frames?.length) {
          imgsToSend.push(...burst.frames);
        }
      }

      upsertStep({
        step_id: "auto_capture",
        title: "Đồng bộ bài đăng đang xem",
        detail: ctxToSend
          ? `[${ctxToSend.platform.toUpperCase()}] ${ctxToSend.title || "Bài viết hiện tại"} · ${ctxToSend.media_items.length + imgsToSend.length} media`
          : "Không có bài đăng cụ thể.",
        status: "done",
      });

      if (
        wantsChecking &&
        ctxToSend &&
        !ctxToSend.transcript &&
        (ctxToSend.platform === "tiktok" ||
          (ctxToSend.platform === "facebook" &&
            ctxToSend.media_items.some((m) => m.type === "video_frame")))
      ) {
        setIsRecording(true);
        upsertStep({
          step_id: "auto_audio",
          title: "Tự động nghe âm thanh video (8s)",
          detail: "Đang thu nhanh âm thanh để gỡ băng lời nói và soi giọng AI...",
          status: "running",
        });
        const rec = await recordTabAudio(8000);
        setIsRecording(false);
        if (rec.ok && rec.audioBase64) {
          audioBase64 = rec.audioBase64;
          audioMime = rec.mimeType || "audio/webm";
          upsertStep({
            step_id: "auto_audio",
            title: "Tự động nghe âm thanh video (8s)",
            detail: "Đã thu âm thanh video — chuyển sang phân tích.",
            status: "done",
          });
        } else {
          upsertStep({
            step_id: "auto_audio",
            title: "Tự động nghe âm thanh video (8s)",
            detail: "Video đang tắt tiếng hoặc không thu được audio — tiếp tục xác minh văn bản & hình ảnh.",
            status: "done",
          });
        }
      }
    }

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat(
        settings,
        {
          thread_id: threadId,
          message: text || "/checking",
          mode,
          context_enabled: contextEnabled,
          active_context: contextEnabled ? ctxToSend : null,
          attached_images: imgsToSend,
          audio_base64: audioBase64,
          audio_mime: audioMime,
        },
        (evt) => {
          const type = String(evt.type || "");
          if (type === "session" && typeof evt.thread_id === "string") {
            setThreadId(evt.thread_id);
          } else if (type === "text_delta" && typeof evt.delta === "string") {
            updateAssistant((m) => ({ ...m, content: m.content + evt.delta }));
          } else if (type === "thinking_step") {
            upsertStep({
              step_id: String(evt.step_id || `s_${Date.now()}`),
              title: String(evt.title || "Đang xử lý"),
              detail: String(evt.detail || ""),
              status: evt.status === "done" ? "done" : "running",
            });
          } else if (type === "quick_sources" && Array.isArray(evt.citations)) {
            updateAssistant((m) => ({ ...m, citations: evt.citations as Citation[] }));
          } else if (type === "rich_card") {
            updateAssistant((m) => ({
              ...m,
              message_type: evt.card_type as ChatMessage["message_type"],
              payload: evt.payload as Record<string, unknown>,
            }));
          } else if (type === "error") {
            updateAssistant((m) => ({
              ...m,
              content: m.content || `Lỗi từ Backend: ${String(evt.message || "Không xác định")}`,
              streaming: false,
            }));
          } else if (type === "done") {
            const dur = Number(((Date.now() - startedAt) / 1000).toFixed(1));
            updateAssistant((m) => ({
              ...m,
              streaming: false,
              thinkingDurationSec: dur,
              thinking: (m.thinking || []).map((s) => ({ ...s, status: "done" })),
            }));
          }
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        updateAssistant((m) => ({
          ...m,
          content:
            m.content ||
            `Thưa bạn, không thể kết nối J.A.R.V.I.S. Backend (${settings.backendUrl}). (${String(err)})`,
          streaming: false,
        }));
      }
    } finally {
      const dur = Number(((Date.now() - startedAt) / 1000).toFixed(1));
      updateAssistant((m) => ({
        ...m,
        streaming: false,
        thinkingDurationSec: m.thinkingDurationSec ?? dur,
      }));
      setBusy(false);
    }
  };

  const headerStatus = isRecording
    ? "recording"
    : busy
      ? "busy"
      : !health
        ? "offline"
        : "standby";

  const coreState =
    headerStatus === "offline"
      ? "offline"
      : headerStatus === "recording"
        ? "listening"
        : headerStatus === "busy"
          ? "thinking"
          : "standby";

  return (
    <div className="pixel-hud-bg flex h-screen w-full flex-col text-slate-100">
      <HeaderBar
        status={headerStatus}
        health={health}
        onNewThread={handleNewThread}
        onOpenHistory={handleOpenHistory}
        onOpenSettings={() => setSettingsOpen(true)}
      />

      <ContextBar
        contextEnabled={contextEnabled}
        onToggleContext={() => setContextEnabled((c) => !c)}
        activeContext={activeContext}
      />

      {toast && (
        <div className="border-b border-cyan-500/30 bg-cyan-950/80 px-3 py-1.5 text-[11px] font-medium text-cyan-200">
          {toast}
        </div>
      )}

      <ChatFeed
        messages={messages}
        settings={settings}
        coreState={coreState}
        onInspectMedia={(report) => setInspectedMedia(report)}
      />

      <ChatComposer
        value={input}
        onChange={setInput}
        mode={mode}
        onChangeMode={setMode}
        busy={busy}
        attachedImages={attachedImages}
        onAddImage={(url) => setAttachedImages((prev) => [...prev, url].slice(0, 4))}
        onRemoveImage={(idx) => setAttachedImages((prev) => prev.filter((_, i) => i !== idx))}
        onSend={handleSend}
        onStop={() => {
          abortRef.current?.abort();
          setBusy(false);
        }}
      />

      <ThreadDrawer
        open={drawerOpen}
        threads={threads}
        activeThreadId={threadId}
        onClose={() => setDrawerOpen(false)}
        onSelect={handleSelectThread}
        onDelete={handleDeleteThread}
      />

      <SettingsModal
        open={settingsOpen}
        settings={settings}
        health={health}
        onSave={handleSaveSettings}
        onClose={() => setSettingsOpen(false)}
      />

      <ElaHeatmapModal
        report={inspectedMedia}
        settings={settings}
        onClose={() => setInspectedMedia(null)}
      />
    </div>
  );
}

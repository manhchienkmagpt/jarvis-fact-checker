import type {
  ExtractedPost,
  HealthInfo,
  JarvisSettings,
  SkillName,
  ThinkMode,
  ThreadSummary,
} from "../../shared/types";

export const DEFAULT_SETTINGS: JarvisSettings = {
  backendUrl: "http://127.0.0.1:8765",
  token: "jarvis-local-dev-token",
  theme: "dark",
};

export async function loadSettings(): Promise<JarvisSettings> {
  if (typeof chrome !== "undefined" && chrome.storage?.local) {
    const res = await chrome.storage.local.get(["jarvisSettings"]);
    if (res.jarvisSettings) {
      return { ...DEFAULT_SETTINGS, ...res.jarvisSettings };
    }
  }
  return DEFAULT_SETTINGS;
}

export async function saveSettings(next: JarvisSettings): Promise<void> {
  if (typeof chrome !== "undefined" && chrome.storage?.local) {
    await chrome.storage.local.set({ jarvisSettings: next });
  }
}

export function buildMediaUrl(settings: JarvisSettings, pathOrUrl: string): string {
  if (!pathOrUrl) return "";
  if (
    pathOrUrl.startsWith("http://") ||
    pathOrUrl.startsWith("https://") ||
    pathOrUrl.startsWith("data:")
  ) {
    return pathOrUrl;
  }
  const base = settings.backendUrl.replace(/\/$/, "");
  const sep = pathOrUrl.includes("?") ? "&" : "?";
  return `${base}${pathOrUrl}${sep}token=${encodeURIComponent(settings.token)}`;
}

export async function fetchHealth(settings: JarvisSettings): Promise<HealthInfo | null> {
  try {
    const resp = await fetch(`${settings.backendUrl.replace(/\/$/, "")}/api/health`);
    if (!resp.ok) return null;
    return (await resp.json()) as HealthInfo;
  } catch {
    return null;
  }
}

export async function listThreads(settings: JarvisSettings): Promise<ThreadSummary[]> {
  const resp = await fetch(`${settings.backendUrl.replace(/\/$/, "")}/api/threads`, {
    headers: { "X-Jarvis-Token": settings.token },
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return data.threads || [];
}

export async function getThreadDetail(settings: JarvisSettings, threadId: string) {
  const resp = await fetch(
    `${settings.backendUrl.replace(/\/$/, "")}/api/threads/${encodeURIComponent(threadId)}`,
    { headers: { "X-Jarvis-Token": settings.token } }
  );
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function deleteThreadApi(settings: JarvisSettings, threadId: string): Promise<void> {
  await fetch(
    `${settings.backendUrl.replace(/\/$/, "")}/api/threads/${encodeURIComponent(threadId)}`,
    {
      method: "DELETE",
      headers: { "X-Jarvis-Token": settings.token },
    }
  );
}

export interface StreamPayload {
  thread_id: string | null;
  message: string;
  mode: ThinkMode;
  skill?: SkillName | null;
  context_enabled: boolean;
  active_context: ExtractedPost | null;
  attached_images: string[];
  audio_base64?: string;
  audio_mime?: string;
}

export async function streamChat(
  settings: JarvisSettings,
  payload: StreamPayload,
  onEvent: (evt: Record<string, unknown>) => void,
  signal?: AbortSignal
): Promise<void> {
  const resp = await fetch(`${settings.backendUrl.replace(/\/$/, "")}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Jarvis-Token": settings.token,
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!resp.ok || !resp.body) {
    const text = await resp.text().catch(() => "");
    throw new Error(text || `Backend trả về lỗi HTTP ${resp.status}`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const chunk = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      for (const line of chunk.split("\n")) {
        if (line.startsWith("data: ")) {
          try {
            const parsed = JSON.parse(line.slice(6));
            onEvent(parsed);
          } catch {
            // Ignore malformed SSE chunk
          }
        }
      }
      boundary = buffer.indexOf("\n\n");
    }
  }
}

import type { ExtractedPost } from "../../shared/types";

export async function extractActiveTab(): Promise<{
  ok: boolean;
  post?: ExtractedPost;
  error?: string;
}> {
  if (typeof chrome === "undefined" || !chrome.runtime?.sendMessage) {
    return { ok: false, error: "Chỉ khả dụng bên trong Chrome Extension." };
  }
  return chrome.runtime.sendMessage({ type: "EXTRACT_ACTIVE_TAB" });
}

export async function startTargetPicker(): Promise<{ ok: boolean; error?: string }> {
  if (typeof chrome === "undefined" || !chrome.runtime?.sendMessage) {
    return { ok: false, error: "Chỉ khả dụng bên trong Chrome Extension." };
  }
  return chrome.runtime.sendMessage({ type: "START_TARGET_PICKER" });
}

export async function captureBurstFrames(
  count = 1
): Promise<{ ok: boolean; frames?: string[]; error?: string }> {
  if (typeof chrome === "undefined" || !chrome.runtime?.sendMessage) {
    return { ok: false, error: "Chỉ khả dụng bên trong Chrome Extension." };
  }
  return chrome.runtime.sendMessage({ type: "CAPTURE_BURST_FRAMES", count });
}

export async function recordTabAudio(
  durationMs = 15000
): Promise<{ ok: boolean; audioBase64?: string; mimeType?: string; error?: string }> {
  if (typeof chrome === "undefined" || !chrome.runtime?.sendMessage) {
    return { ok: false, error: "Chỉ khả dụng bên trong Chrome Extension." };
  }
  return chrome.runtime.sendMessage({ type: "RECORD_TAB_AUDIO", durationMs });
}

export async function stopTabAudio(): Promise<void> {
  if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
    await chrome.runtime.sendMessage({ type: "STOP_TAB_AUDIO" }).catch(() => {});
  }
}

import type { ExtractedPost } from "../shared/types";

let activeOverlay: HTMLDivElement | null = null;
let activeBanner: HTMLDivElement | null = null;
let currentTarget: Element | null = null;
let cleanupFn: (() => void) | null = null;

function resolveSemanticContainer(el: Element | null): Element | null {
  if (!el) return null;
  if (el.tagName === "IMG" || el.tagName === "VIDEO") return el;
  const article = el.closest(
    '[role="article"], article, [data-e2e="recommend-list-item-container"], [data-pressable-container="true"], ytd-comment-thread-renderer'
  );
  return article || el;
}

export function stopTargetPicker(): void {
  if (cleanupFn) {
    cleanupFn();
    cleanupFn = null;
  }
}

export function startTargetPicker(onPick: (el: Element) => ExtractedPost): void {
  stopTargetPicker();

  const overlay = document.createElement("div");
  overlay.style.cssText =
    "position:fixed;pointer-events:none;z-index:2147483646;border:2px solid #06b6d4;background:rgba(6,182,212,0.12);border-radius:10px;box-shadow:0 0 0 2px rgba(6,182,212,0.25);transition:all 80ms ease;display:none;";

  const banner = document.createElement("div");
  banner.textContent = "🎯 J.A.R.V.I.S. Target Picker · Click chọn bài viết / ảnh / video · ESC để hủy";
  banner.style.cssText =
    "position:fixed;top:14px;left:50%;transform:translateX(-50%);z-index:2147483647;background:#0b162c;color:#e0f7ff;border:1px solid #06b6d4;padding:8px 16px;border-radius:999px;font:600 12px/1.4 system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,0.35);pointer-events:none;";

  document.documentElement.appendChild(overlay);
  document.documentElement.appendChild(banner);
  activeOverlay = overlay;
  activeBanner = banner;

  const onMove = (e: MouseEvent) => {
    const raw = document.elementFromPoint(e.clientX, e.clientY);
    const target = resolveSemanticContainer(raw);
    currentTarget = target;
    if (!target || !activeOverlay) return;
    const rect = target.getBoundingClientRect();
    activeOverlay.style.display = "block";
    activeOverlay.style.left = `${rect.left}px`;
    activeOverlay.style.top = `${rect.top}px`;
    activeOverlay.style.width = `${rect.width}px`;
    activeOverlay.style.height = `${rect.height}px`;
  };

  const onClick = (e: MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const chosen = currentTarget || resolveSemanticContainer(e.target as Element);
    stopTargetPicker();
    if (!chosen) return;
    const post = onPick(chosen);
    chrome.runtime.sendMessage({ type: "PICKER_RESULT", post }).catch(() => {});
  };

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      stopTargetPicker();
    }
  };

  document.addEventListener("mousemove", onMove, true);
  document.addEventListener("click", onClick, true);
  document.addEventListener("keydown", onKeyDown, true);

  cleanupFn = () => {
    document.removeEventListener("mousemove", onMove, true);
    document.removeEventListener("click", onClick, true);
    document.removeEventListener("keydown", onKeyDown, true);
    activeOverlay?.remove();
    activeBanner?.remove();
    activeOverlay = null;
    activeBanner = null;
    currentTarget = null;
  };
}

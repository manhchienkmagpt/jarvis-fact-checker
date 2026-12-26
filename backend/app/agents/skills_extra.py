from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from app.agents.council import format_post_context
from app.forensics.ocr import extract_ocr_text
from app.forensics.signal_analysis import load_image_bytes
from app.llm.agy_client import AgyError, agy_client
from app.llm.prompts import SUMMARY_SYSTEM
from app.schemas.models import Citation, ExtractedPost, ThinkMode
from app.tools.youtube_transcript import extract_youtube_id, fetch_youtube_transcript

EmitFn = Callable[[str, dict], Awaitable[None]]


async def run_summarize_skill(
    *,
    post: ExtractedPost | None,
    user_note: str,
    mode: ThinkMode,
    emit: EmitFn,
) -> tuple[str, list[Citation]]:
    ocr_texts: list[str] = []

    if post and post.platform == "youtube" and not post.transcript:
        vid = post.video_id or extract_youtube_id(post.url)
        if vid:
            await emit(
                "thinking_step",
                {
                    "step_id": "yt_sub",
                    "title": "Đọc phụ đề video YouTube",
                    "detail": f"Đang trích xuất phụ đề cho video {vid}...",
                    "status": "running",
                },
            )
            sub = await fetch_youtube_transcript(vid, around_sec=post.current_time_sec)
            if sub:
                post.transcript = sub
            await emit(
                "thinking_step",
                {
                    "step_id": "yt_sub",
                    "title": "Đọc phụ đề video YouTube",
                    "detail": "Đã lấy được phụ đề video." if sub else "Video không có phụ đề sẵn.",
                    "status": "done",
                },
            )

    # Extract OCR from first 2 images if post text is short (e.g. infographic/meme)
    if post and post.media_items and len(post.text.strip()) < 220:
        for item in post.media_items[:2]:
            try:
                raw = await load_image_bytes(data_url=item.data_url, src_url=item.src_url)
                if raw:
                    txt = await asyncio.to_thread(extract_ocr_text, raw)
                    if txt:
                        ocr_texts.append(txt)
            except Exception:
                pass

    await emit(
        "thinking_step",
        {
            "step_id": "summarize",
            "title": "Tổng hợp thông tin quan trọng",
            "detail": "Đang chắt lọc các ý cốt lõi, số liệu và bối cảnh bài đăng...",
            "status": "running",
        },
    )

    effort = agy_client.cfg.agy_deep_effort if mode == "deep" else agy_client.cfg.agy_fast_effort

    async def _on_delta(chunk: str) -> None:
        await emit("text_delta", {"delta": chunk})

    try:
        answer = await agy_client.generate_text(
            format_post_context(post, user_note, ocr_texts),
            SUMMARY_SYSTEM,
            effort=effort,
            timeout=75,
            on_delta=_on_delta,
        )
    except AgyError as exc:
        answer = f"Thưa bạn, chưa thể tổng hợp do lỗi kết nối `agy` CLI ({exc})."
        await emit("text_delta", {"delta": answer})

    await emit(
        "thinking_step",
        {
            "step_id": "summarize",
            "title": "Tổng hợp thông tin quan trọng",
            "detail": "Hoàn tất tổng hợp.",
            "status": "done",
        },
    )
    return answer, []

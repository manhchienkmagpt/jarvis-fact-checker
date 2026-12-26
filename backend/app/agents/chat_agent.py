from __future__ import annotations

import re
from collections.abc import Awaitable, Callable

from app.agents.council import format_post_context
from app.db.database import db
from app.llm.agy_client import AgyError, agy_client
from app.llm.prompts import JARVIS_CHAT_SYSTEM
from app.schemas.models import ChatRequest, Citation, ExtractedPost
from app.tools.search_aggregator import search_multi_engine
from app.tools.youtube_transcript import extract_youtube_id, fetch_youtube_transcript

EmitFn = Callable[[str, dict], Awaitable[None]]

_LOOKUP_TRIGGERS = re.compile(
    r"(là ai|là gì|ở đâu|khi nào|bao nhiêu|thực hư|có thật|đúng không|nguồn gốc|bối cảnh|"
    r"mới nhất|cập nhật|hiện tại|năm 202|luật|quy định|so với|báo nào|chứng minh|tìm thêm|"
    r"nguồn khác|liên quan|chi tiết hơn|xuất xứ|fact|verify)",
    re.IGNORECASE,
)


def _needs_external_lookup(question: str) -> bool:
    return bool(_LOOKUP_TRIGGERS.search(question or ""))


async def run_questioning_skill(
    *,
    req: ChatRequest,
    question: str,
    thread_id: str,
    active_post: ExtractedPost | None,
    emit: EmitFn,
) -> tuple[str, list[Citation]]:
    if active_post and active_post.platform == "youtube" and not active_post.transcript:
        vid = active_post.video_id or extract_youtube_id(active_post.url)
        if vid:
            await emit(
                "thinking_step",
                {
                    "step_id": "yt_sub",
                    "title": "Đọc phụ đề video YouTube",
                    "detail": f"Đang tải phụ đề cho video {vid}...",
                    "status": "running",
                },
            )
            sub = await fetch_youtube_transcript(vid, around_sec=active_post.current_time_sec)
            if sub:
                active_post.transcript = sub
            await emit(
                "thinking_step",
                {
                    "step_id": "yt_sub",
                    "title": "Đọc phụ đề video YouTube",
                    "detail": "Đã nạp phụ đề vào ngữ cảnh." if sub else "Video chưa có phụ đề sẵn.",
                    "status": "done",
                },
            )

    history = db.get_messages(thread_id, limit=12)

    if req.context_enabled and active_post:
        await emit(
            "thinking_step",
            {
                "step_id": "ctx_read",
                "title": "Đọc ngữ cảnh bài đăng",
                "detail": f"[{active_post.platform.upper()}] {(active_post.title or active_post.author or active_post.text[:60] or 'Trang hiện tại')[:85]}",
                "status": "done",
            },
        )

    citations: list[Citation] = []
    if _needs_external_lookup(question) or req.mode == "deep":
        seed_query = question.strip()
        if active_post and (active_post.title or active_post.text):
            topic_hint = (active_post.title or active_post.text[:80]).strip()
            if len(seed_query) < 48 and topic_hint:
                seed_query = f"{seed_query} {topic_hint}"[:150]
        await emit(
            "thinking_step",
            {
                "step_id": "search_info",
                "title": "Tra cứu thông tin liên quan",
                "detail": f"Đang tìm trên Google News, Wikipedia & DuckDuckGo cho \"{seed_query[:70]}\"...",
                "status": "running",
            },
        )
        citations = await search_multi_engine(
            seed_query,
            include_wiki=True,
            include_ddg=(req.mode == "deep" or "tìm" in question.lower() or "mới" in question.lower()),
            max_results=5 if req.mode == "deep" else 4,
        )
        await emit(
            "thinking_step",
            {
                "step_id": "search_info",
                "title": "Tra cứu thông tin liên quan",
                "detail": (
                    f"Thu thập được {len(citations)} nguồn tham khảo."
                    if citations
                    else "Trả lời trực tiếp dựa trên ngữ cảnh bài viết."
                ),
                "status": "done",
            },
        )
        if citations:
            await emit("quick_sources", {"citations": [c.model_dump() for c in citations]})

    await emit(
        "thinking_step",
        {
            "step_id": "synthesize",
            "title": "Tổng hợp câu trả lời J.A.R.V.I.S.",
            "detail": "Đang suy luận câu trả lời rõ ràng, bám sát ngữ cảnh...",
            "status": "running",
        },
    )

    sections: list[str] = []
    if req.context_enabled and active_post:
        sections.append("=== BÀI ĐĂNG / VIDEO ĐANG XEM ===\n" + format_post_context(active_post))

    if history:
        hist_lines: list[str] = []
        for msg in history[-8:]:
            role_tag = "Người dùng" if msg.role == "user" else "J.A.R.V.I.S."
            body = msg.content[:700]
            if msg.message_type == "verdict_card" and msg.payload:
                body = (
                    f"[Kết quả /checking: {msg.payload.get('verdict_label')}, "
                    f"Trust={msg.payload.get('trust_score')}/100] {msg.payload.get('summary', '')}"
                )
            hist_lines.append(f"{role_tag}: {body}")
        sections.append("=== LỊCH SỬ TRAO ĐỔI GẦN ĐÂY ===\n" + "\n".join(hist_lines))

    if citations:
        src_block = "\n".join(
            f"[{c.index}] ({c.domain} · Tier {c.tier} · {c.published_at}) {c.title}: {c.snippet}"
            for c in citations
        )
        sections.append("=== NGUỒN THAM KHẢO BỔ SUNG ===\n" + src_block)

    sections.append(f"=== CÂU HỎI CỦA NGƯỜI DÙNG ===\n{question}")
    full_prompt = "\n\n".join(sections)

    effort = agy_client.cfg.agy_deep_effort if req.mode == "deep" else agy_client.cfg.agy_fast_effort

    async def _on_delta(chunk: str) -> None:
        await emit("text_delta", {"delta": chunk})

    try:
        answer = await agy_client.generate_text(
            full_prompt,
            JARVIS_CHAT_SYSTEM,
            effort=effort,
            timeout=90,
            on_delta=_on_delta,
        )
    except AgyError as exc:
        answer = (
            f"Thưa bạn, kết nối đến lõi suy luận `agy` CLI tạm thời gián đoạn ({exc}). "
            "Vui lòng thử lại sau giây lát."
        )
        await emit("text_delta", {"delta": answer})

    await emit(
        "thinking_step",
        {
            "step_id": "synthesize",
            "title": "Tổng hợp câu trả lời J.A.R.V.I.S.",
            "detail": "Hoàn tất suy luận.",
            "status": "done",
        },
    )
    return answer, citations

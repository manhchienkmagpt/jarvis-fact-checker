from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

from app.agents.chat_agent import run_questioning_skill
from app.agents.council import run_verification_council
from app.agents.router import resolve_skill_intent
from app.agents.skills_extra import run_summarize_skill
from app.db.database import db
from app.schemas.events import sse_event
from app.schemas.models import ChatRequest, ExtractedPost, SkillName

SKILL_DISPLAY: dict[SkillName, str] = {
    "checking": "/checking (Kiểm chứng toàn diện đa phương tiện)",
    "questioning": "/questioning (Hỏi đáp & Làm rõ thông tin)",
    "summarize": "/summarize (Tổng hợp thông tin quan trọng)",
}


def _derive_thread_title(post: ExtractedPost | None, message: str, skill: SkillName) -> str:
    if post and (post.title or post.author):
        base = (post.title or f"{post.author}: {post.text[:48]}").strip()
        return f"[{post.platform.upper()}] {base}"[:80]
    if message:
        return message[:72]
    return f"/{skill}"


async def stream_dispatch(req: ChatRequest) -> AsyncGenerator[str, None]:
    active_post = req.active_context if req.context_enabled else None

    queue: asyncio.Queue[str | None] = asyncio.Queue()

    async def emit(event_type: str, data: dict) -> None:
        await queue.put(sse_event(event_type, data))

    async def _worker() -> None:
        thread_id: str | None = None
        try:
            skill, body, route_reason, was_explicit = await resolve_skill_intent(
                message=req.message,
                explicit_skill=req.skill,
                active_post=active_post,
                has_attached_images=bool(req.attached_images),
                allow_llm_router=True,
            )

            is_new_thread = not req.thread_id
            thread_id = db.ensure_thread(
                req.thread_id,
                title=_derive_thread_title(active_post, req.message, skill),
                platform=active_post.platform if active_post else "web",
                source_url=active_post.url if active_post else "",
                context=active_post,
            )
            post_to_use = active_post
            if post_to_use is None and req.context_enabled:
                post_to_use = db.get_thread_context(thread_id)

            user_display = req.message.strip() or f"/{skill}"
            db.add_message(thread_id, "user", user_display)
            if is_new_thread:
                db.update_thread_title(
                    thread_id, _derive_thread_title(post_to_use, user_display, skill)
                )

            await emit(
                "session",
                {
                    "thread_id": thread_id,
                    "skill": skill,
                    "mode": req.mode,
                    "routed_automatically": not was_explicit,
                },
            )

            await emit(
                "thinking_step",
                {
                    "step_id": "router",
                    "title": (
                        f"Kích hoạt {SKILL_DISPLAY[skill]}"
                        if was_explicit
                        else f"Smart Router → {SKILL_DISPLAY[skill]}"
                    ),
                    "detail": route_reason,
                    "status": "done",
                },
            )

            if skill == "checking":
                verdict = await run_verification_council(
                    post=post_to_use,
                    user_note=body,
                    mode=req.mode,
                    thread_id=thread_id,
                    attached_images=req.attached_images,
                    audio_base64=req.audio_base64,
                    emit=emit,
                )
                db.add_message(
                    thread_id,
                    "assistant",
                    verdict.summary,
                    message_type="verdict_card",
                    payload=verdict.model_dump(),
                    citations=verdict.citations,
                )
                await emit(
                    "rich_card",
                    {"card_type": "verdict_card", "payload": verdict.model_dump()},
                )

            elif skill == "summarize":
                answer, cits = await run_summarize_skill(
                    post=post_to_use,
                    user_note=body,
                    mode=req.mode,
                    emit=emit,
                )
                db.add_message(thread_id, "assistant", answer, citations=cits)

            else:
                answer, cits = await run_questioning_skill(
                    req=req,
                    question=body or req.message,
                    thread_id=thread_id,
                    active_post=post_to_use,
                    emit=emit,
                )
                db.add_message(thread_id, "assistant", answer, citations=cits)

            await emit("done", {"thread_id": thread_id, "skill": skill})
        except Exception as exc:
            await emit("error", {"message": str(exc)})
        finally:
            await queue.put(None)

    worker_task = asyncio.create_task(_worker())
    try:
        while True:
            chunk = await queue.get()
            if chunk is None:
                break
            yield chunk
    finally:
        if not worker_task.done():
            worker_task.cancel()

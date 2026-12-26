from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.db.database import db
from app.forensics.audio_pipeline import analyze_audio_bytes
from app.schemas.models import ExtractedPost
from app.security import verify_token

router = APIRouter(prefix="/api", tags=["audio"])

MAX_AUDIO_BYTES = 15 * 1024 * 1024


@router.post("/audio/analyze", dependencies=[Depends(verify_token)])
async def audio_analyze(
    file: UploadFile = File(...),
    thread_id: str | None = Form(default=None),
    source_url: str = Form(default=""),
    platform: str = Form(default="web"),
    title: str = Form(default=""),
) -> dict:
    raw = await file.read()
    if not raw or len(raw) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=400, detail="Tệp âm thanh trống hoặc vượt quá 15MB.")

    try:
        report = await analyze_audio_bytes(raw, run_stt=True)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Không thể phân tích âm thanh: {exc}") from exc

    tid = db.ensure_thread(
        thread_id,
        title=title or f"[{platform.upper()}] Gỡ băng video",
        platform=platform,
        source_url=source_url,
    )
    existing_ctx = db.get_thread_context(tid) or ExtractedPost(
        platform=platform if platform in {"facebook", "youtube", "tiktok", "x", "threads", "web", "manual"} else "web",  # type: ignore[arg-type]
        url=source_url,
        title=title,
    )
    merged_transcript = (
        (existing_ctx.transcript + "\n" + report.transcript).strip()
        if existing_ctx.transcript and report.transcript not in existing_ctx.transcript
        else (report.transcript or existing_ctx.transcript)
    )
    existing_ctx.transcript = merged_transcript[:5000]
    db.ensure_thread(tid, context=existing_ctx)

    db.add_message(tid, "user", "/listen (Ghi âm & gỡ băng lời nói video)")
    db.add_message(
        tid,
        "assistant",
        report.transcript or "(Không nhận diện được lời thoại rõ ràng trong đoạn ghi âm)",
        message_type="transcript_card",
        payload=report.model_dump(),
    )
    return {
        "thread_id": tid,
        "report": report.model_dump(),
        "updated_transcript": existing_ctx.transcript,
    }

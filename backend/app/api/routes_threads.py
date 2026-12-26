from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.config import settings
from app.db.database import db
from app.security import verify_token

router = APIRouter(prefix="/api", tags=["threads"])

SAFE_MEDIA_NAME = re.compile(r"^[a-zA-Z0-9_-]+\.(png|jpg|jpeg|webp)$")


@router.get("/threads", dependencies=[Depends(verify_token)])
async def list_threads(limit: int = 30) -> dict:
    threads = db.list_threads(limit=min(max(limit, 1), 100))
    return {"threads": [t.model_dump() for t in threads]}


@router.get("/threads/{thread_id}", dependencies=[Depends(verify_token)])
async def get_thread(thread_id: str) -> dict:
    messages = db.get_messages(thread_id, limit=80)
    ctx = db.get_thread_context(thread_id)
    return {
        "thread_id": thread_id,
        "messages": [m.model_dump() for m in messages],
        "context": ctx.model_dump() if ctx else None,
    }


@router.delete("/threads/{thread_id}", dependencies=[Depends(verify_token)])
async def delete_thread(thread_id: str) -> dict:
    deleted = db.delete_thread(thread_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên trò chuyện.")
    return {"deleted": True, "thread_id": thread_id}


@router.get("/media/{filename}", dependencies=[Depends(verify_token)])
async def get_media(filename: str) -> FileResponse:
    if not SAFE_MEDIA_NAME.match(filename):
        raise HTTPException(status_code=400, detail="Tên tệp media không hợp lệ.")
    path = (settings.media_cache_dir / filename).resolve()
    if not str(path).startswith(str(settings.media_cache_dir.resolve())) or not path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh phân tích.")
    return FileResponse(path, media_type="image/png")

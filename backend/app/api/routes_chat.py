from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.agents.dispatcher import stream_dispatch
from app.schemas.models import ChatRequest
from app.security import verify_token

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat/stream", dependencies=[Depends(verify_token)])
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        stream_dispatch(req),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

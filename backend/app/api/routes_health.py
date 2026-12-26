from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.forensics.ml_detector import onnx_detector
from app.forensics.ocr import ocr_available
from app.llm.agy_client import agy_client

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "name": "J.A.R.V.I.S. Multi-Agent Fact Checker",
        "agy_enabled": settings.agy_enabled,
        "agy_state": agy_client.state,
        "agy_fast_model": settings.agy_fast_model,
        "agy_deep_model": settings.agy_deep_model,
        "agy_vision_state": agy_client.vision_state,
        "onnx_status": onnx_detector.status(),
        "ocr_available": ocr_available(),
        "whisper_model": settings.whisper_model,
    }

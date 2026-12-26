from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_audio import router as audio_router
from app.api.routes_chat import router as chat_router
from app.api.routes_health import router as health_router
from app.api.routes_threads import router as threads_router

app = FastAPI(
    title="J.A.R.V.I.S. · Multi-Agent Fact Checker & Deepfake Agent",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(chrome-extension://[a-z]{32}|http://127\.0\.0\.1(:\d+)?|http://localhost(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Jarvis-Token"],
)

app.include_router(health_router)
app.include_router(chat_router)
app.include_router(audio_router)
app.include_router(threads_router)

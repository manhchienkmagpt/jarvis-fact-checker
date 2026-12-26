from __future__ import annotations

import asyncio
import re

from app.db.database import db


def extract_youtube_id(url: str) -> str:
    patterns = [
        r"(?:v=|/v/|youtu\.be/|/shorts/|/embed/)([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        match = re.search(pat, url or "")
        if match:
            return match.group(1)
    return ""


def _fetch_sync(video_id: str) -> list[dict]:
    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=["vi", "en", "en-US", "en-GB"])
        return [
            {
                "start": float(getattr(s, "start", 0.0)),
                "text": str(getattr(s, "text", "")).strip(),
            }
            for s in fetched
        ]
    except Exception:
        transcript_list = api.list(video_id)
        for tr in transcript_list:
            fetched = tr.fetch()
            return [
                {
                    "start": float(getattr(s, "start", 0.0)),
                    "text": str(getattr(s, "text", "")).strip(),
                }
                for s in fetched
            ]
    return []


async def fetch_youtube_transcript(
    video_id: str,
    *,
    around_sec: float | None = None,
    max_chars: int = 4500,
) -> str:
    if not video_id:
        return ""
    cache_key = f"yt_sub:{video_id}"
    segments = db.get_cache(cache_key)
    if segments is None:
        try:
            segments = await asyncio.to_thread(_fetch_sync, video_id)
            if segments:
                db.set_cache(cache_key, segments)
        except Exception:
            segments = []

    if not segments:
        return ""

    if around_sec is not None and around_sec > 0:
        window = [s for s in segments if around_sec - 90 <= s["start"] <= around_sec + 120]
        if window:
            segments = window

    lines: list[str] = []
    total = 0
    for seg in segments:
        text = seg.get("text", "").replace("\n", " ").strip()
        if not text:
            continue
        sec = int(seg.get("start", 0))
        stamp = f"[{sec // 60:02d}:{sec % 60:02d}]"
        line = f"{stamp} {text}"
        if total + len(line) > max_chars:
            break
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)

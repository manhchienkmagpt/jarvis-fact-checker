from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.llm.agy_client import AgyCliClient, VisionUnavailableError


class PingSchema(BaseModel):
    greeting: str
    effort_ok: bool


class VisionProbeSchema(BaseModel):
    dominant_color: str
    contains_red_box: bool
    summary: str


def check_imports() -> dict[str, str]:
    modules = [
        "fastapi",
        "httpx",
        "bs4",
        "ddgs",
        "youtube_transcript_api",
        "PIL",
        "numpy",
        "onnxruntime",
        "tesserocr",
        "av",
        "faster_whisper",
    ]
    report: dict[str, str] = {}
    for mod in modules:
        try:
            __import__(mod)
            report[mod] = "OK"
        except Exception as exc:
            report[mod] = f"MISSING ({exc})"
    return report


async def check_agy() -> None:
    client = AgyCliClient()
    print(f"[AGY] Testing structured JSON (effort={client.cfg.agy_fast_effort})...")
    ping = await client.generate_structured(
        "Đặt greeting đúng bằng 'J.A.R.V.I.S. online' và effort_ok = true.",
        PingSchema,
        effort=client.cfg.agy_fast_effort,
        timeout=60,
    )
    print("[AGY] Structured JSON OK:", ping.model_dump())

    print("[AGY] Testing Isolated Image Vision...")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        img_path = Path(tmp) / "probe.png"
        img = Image.new("RGB", (240, 160), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.rectangle((40, 30, 200, 130), fill=(220, 30, 30))
        img.save(img_path)
        try:
            vision = await client.analyze_media_isolated(
                [img_path],
                "Quan sát ảnh: màu nổi bật của hình chữ nhật ở giữa là gì? Có hộp màu đỏ không?",
                VisionProbeSchema,
                effort=client.cfg.agy_fast_effort,
                timeout=60,
            )
            print("[AGY] Isolated Vision OK:", vision.model_dump())
        except VisionUnavailableError as exc:
            print("[AGY] Isolated Vision fallback (expected if headless read_file blocked):", exc)


async def main() -> None:
    print("=== Phase 0 Environment Verification ===")
    print("Python:", sys.version)
    imports = check_imports()
    for name, status in imports.items():
        print(f"  - {name:24s}: {status}")
    await check_agy()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())

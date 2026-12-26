from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from app.config import PROJECT_ROOT, settings


def _find_tessdata_dir() -> Path | None:
    candidates = [
        settings.models_dir / "tessdata",
        PROJECT_ROOT.parent / "ai-personal-memory" / "backend" / "data" / "models" / "tessdata",
    ]
    for path in candidates:
        if path.exists() and (path / "eng.traineddata").exists():
            return path
    return None


def extract_ocr_text(raw_bytes: bytes) -> str:
    if not raw_bytes:
        return ""
    tessdata = _find_tessdata_dir()
    if tessdata is None:
        return ""
    try:
        import tesserocr

        lang = "vie+eng" if (tessdata / "vie.traineddata").exists() else "eng"
        with Image.open(BytesIO(raw_bytes)) as img:
            rgb = img.convert("RGB")
            if max(rgb.size) > 2200:
                rgb.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
            text = tesserocr.image_to_text(rgb, lang=lang, path=str(tessdata))
            return " ".join(text.split())[:1500]
    except Exception:
        return ""


def ocr_available() -> bool:
    return _find_tessdata_dir() is not None

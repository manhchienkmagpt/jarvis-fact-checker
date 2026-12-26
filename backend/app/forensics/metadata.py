from __future__ import annotations

from io import BytesIO
from urllib.parse import urlsplit

from PIL import ExifTags, Image

from app.schemas.models import ForensicSignal

AI_SIGNATURES = (
    "stable diffusion",
    "comfyui",
    "automatic1111",
    "midjourney",
    "dall-e",
    "adobe firefly",
    "flux",
    "imagen",
    "synthid",
    "c2pa",
    "trainedalgorithmicmedia",
    "generative ai",
    "bing image creator",
    "leonardo.ai",
)

EDIT_TOOLS = (
    "adobe photoshop",
    "gimp",
    "lightroom",
    "capcut",
    "meitu",
    "picsart",
    "snapseed",
    "canva",
)

SOCIAL_CDN_HINTS = (
    "fbcdn.net",
    "fbsbx.com",
    "twimg.com",
    "tiktokcdn",
    "cdninstagram.com",
    "ytimg.com",
)


def inspect_metadata(raw_bytes: bytes, src_url: str = "") -> dict:
    hard_evidence: list[ForensicSignal] = []
    heuristic_signals: list[ForensicSignal] = []
    exif_summary: dict[str, str] = {}

    host = (urlsplit(src_url).hostname or "").lower()
    from_social_cdn = any(hint in host for hint in SOCIAL_CDN_HINTS)

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            info = img.info or {}
            exif = img.getexif()
            for tag_id, val in exif.items():
                name = ExifTags.TAGS.get(tag_id, str(tag_id))
                if name in {"Make", "Model", "Software", "DateTime", "DateTimeOriginal", "Artist", "ImageDescription"}:
                    exif_summary[name] = str(val)[:160]

            text_blob_parts = [f"{k}:{v}" for k, v in info.items() if isinstance(v, (str, bytes))]
            text_blob_parts.extend(f"{k}:{v}" for k, v in exif_summary.items())
            blob_lower = " ".join(
                p.decode("latin-1", errors="ignore") if isinstance(p, bytes) else str(p)
                for p in text_blob_parts
            ).lower()
    except Exception:
        blob_lower = ""

    head_scan = raw_bytes[:131072].decode("latin-1", errors="ignore").lower()
    combined = blob_lower + "\n" + head_scan

    has_c2pa = "c2pa" in combined or "jumb" in head_scan
    if has_c2pa:
        ai_c2pa = "trainedalgorithmicmedia" in combined or "digitalSourceType".lower() in combined
        hard_evidence.append(
            ForensicSignal(
                name="Chữ ký nguồn gốc C2PA / JUMBF",
                category="hard_evidence",
                level="high" if ai_c2pa else "info",
                detail=(
                    "Phát hiện siêu dữ liệu C2PA có dấu hiệu nhãn nội dung tạo bởi AI."
                    if ai_c2pa
                    else "Phát hiện cấu trúc Content Credentials (C2PA/JUMBF) trong tệp ảnh."
                ),
            )
        )

    matched_ai = [sig for sig in AI_SIGNATURES if sig != "c2pa" and sig in combined]
    if matched_ai:
        hard_evidence.append(
            ForensicSignal(
                name="Dấu vết phần mềm tạo ảnh AI trong Metadata",
                category="hard_evidence",
                level="high",
                detail=f"Tìm thấy chuỗi nhận diện trong metadata/chunks: {', '.join(matched_ai[:4])}.",
            )
        )

    matched_edit = [tool for tool in EDIT_TOOLS if tool in combined]
    if matched_edit:
        heuristic_signals.append(
            ForensicSignal(
                name="Dấu vết phần mềm chỉnh sửa ảnh",
                category="heuristic_indicator",
                level="medium",
                detail=f"Metadata ghi nhận công cụ chỉnh sửa: {', '.join(matched_edit[:3])}.",
            )
        )

    metadata_stripped = not exif_summary and not has_c2pa and not matched_ai
    if metadata_stripped:
        note = (
            "Ảnh tải từ CDN mạng xã hội hoặc chụp màn hình nên EXIF gốc đã bị xóa — điều này bình thường, không đủ căn cứ kết luận ảnh giả."
            if from_social_cdn or not src_url
            else "Không tìm thấy siêu dữ liệu EXIF máy ảnh gốc trong tệp."
        )
        heuristic_signals.append(
            ForensicSignal(
                name="Trạng thái EXIF/Metadata",
                category="heuristic_indicator",
                level="info",
                detail=note,
            )
        )
    elif exif_summary:
        parts = ", ".join(f"{k}={v}" for k, v in list(exif_summary.items())[:4])
        heuristic_signals.append(
            ForensicSignal(
                name="Thông tin EXIF ảnh",
                category="heuristic_indicator",
                level="info",
                detail=parts,
            )
        )

    return {
        "hard_evidence": hard_evidence,
        "heuristic_signals": heuristic_signals,
        "metadata_stripped": metadata_stripped,
        "exif_summary": exif_summary,
        "ai_metadata_hit": bool(matched_ai),
    }

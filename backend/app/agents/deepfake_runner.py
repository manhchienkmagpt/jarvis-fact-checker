from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from io import BytesIO
from urllib.parse import quote_plus

from PIL import Image
from pydantic import BaseModel, Field

from app.forensics.metadata import inspect_metadata
from app.forensics.ml_detector import onnx_detector
from app.forensics.ocr import extract_ocr_text
from app.forensics.signal_analysis import (
    compute_dhash,
    compute_ela_heatmap,
    compute_fft_score,
    compute_noise_inconsistency,
    load_image_bytes,
    save_media_artifact,
)
from app.llm.agy_client import VisionUnavailableError, agy_client
from app.llm.prompts import VISION_FORENSICS_SYSTEM
from app.schemas.models import ForensicSignal, MediaForensicsReport, MediaItem

EmitFn = Callable[[str, dict], Awaitable[None]]


class VisionAssessmentSchema(BaseModel):
    ai_artifact_score: int = Field(default=0, ge=0, le=100)
    manipulation_score: int = Field(default=0, ge=0, le=100)
    visual_findings: list[str] = Field(default_factory=list)
    visible_text: str = ""
    summary: str = ""


def _build_reverse_links(src_url: str) -> dict[str, str]:
    if not src_url or not src_url.startswith(("http://", "https://")):
        return {}
    encoded = quote_plus(src_url)
    return {
        "google_lens": f"https://lens.google.com/uploadbyurl?url={encoded}",
        "tineye": f"https://tineye.com/search?url={encoded}",
    }


async def analyze_single_media(
    item: MediaItem,
    label: str,
    *,
    effort: str = "low",
    run_vision: bool = True,
) -> MediaForensicsReport:
    raw = await load_image_bytes(data_url=item.data_url, src_url=item.src_url)
    if not raw:
        return MediaForensicsReport(
            media_label=label,
            original_url=item.src_url,
            risk_label="low",
            heuristic_signals=[
                ForensicSignal(
                    name="Tải phương tiện",
                    category="heuristic_indicator",
                    level="info",
                    detail="Không tải được dữ liệu ảnh trực tiếp (có thể bị chặn quyền truy cập từ nền tảng). Hãy dùng nút Chụp khung hình.",
                )
            ],
            reverse_search_links=_build_reverse_links(item.src_url),
        )

    def _run_local_sync() -> dict:
        meta = inspect_metadata(raw, src_url=item.src_url)
        with Image.open(BytesIO(raw)) as img:
            rgb = img.convert("RGB")
            orig_buf = BytesIO()
            thumb = rgb.copy()
            if max(thumb.size) > 1024:
                thumb.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            thumb.save(orig_buf, format="PNG")
            orig_name, orig_path = save_media_artifact(orig_buf.getvalue(), prefix="orig", ext=".png")

            ela = compute_ela_heatmap(rgb)
            fft = compute_fft_score(rgb)
            noise = compute_noise_inconsistency(rgb)
            dhash = compute_dhash(rgb)
            onnx = onnx_detector.predict(rgb)
        ocr = extract_ocr_text(raw)
        return {
            "meta": meta,
            "orig_name": orig_name,
            "orig_path": orig_path,
            "ela": ela,
            "fft": fft,
            "noise": noise,
            "dhash": dhash,
            "onnx": onnx,
            "ocr": ocr,
        }

    local = await asyncio.to_thread(_run_local_sync)
    meta = local["meta"]
    ela = local["ela"]
    fft = local["fft"]
    noise = local["noise"]
    onnx = local["onnx"]

    hard_evidence: list[ForensicSignal] = list(meta["hard_evidence"])
    heuristic_signals: list[ForensicSignal] = list(meta["heuristic_signals"])

    heuristic_signals.append(
        ForensicSignal(
            name="Error Level Analysis (ELA)",
            category="heuristic_indicator",
            level="high" if ela["ela_score"] >= 65 else "medium" if ela["ela_score"] >= 40 else "low",
            detail=ela["detail"],
        )
    )
    heuristic_signals.append(
        ForensicSignal(
            name="Phổ tần số 2D (FFT)",
            category="heuristic_indicator",
            level="medium" if fft["fft_score"] >= 55 else "low",
            detail=fft["detail"],
        )
    )
    heuristic_signals.append(
        ForensicSignal(
            name="Đồng nhất nhiễu bề mặt",
            category="heuristic_indicator",
            level="medium" if noise["noise_score"] >= 55 else "low",
            detail=noise["detail"],
        )
    )
    if onnx["available"]:
        heuristic_signals.append(
            ForensicSignal(
                name="Model ONNX cục bộ",
                category="heuristic_indicator",
                level="high" if (onnx["score"] or 0) >= 70 else "medium" if (onnx["score"] or 0) >= 45 else "low",
                detail=onnx["detail"],
            )
        )

    vision_summary = ""
    vision_ai = None
    vision_manip = None
    ocr_text = local["ocr"]

    if run_vision and agy_client.cfg.agy_vision_enabled:
        try:
            v_prompt = (
                f"Ảnh 1 là ảnh gốc ({label}), Ảnh 2 là bản đồ nhiệt ELA (ELA score={ela['ela_score']}/100). "
                f"FFT score={fft['fft_score']}/100, Noise score={noise['noise_score']}/100. "
                "Hãy quan sát thật kỹ các dấu hiệu sinh AI hoặc cắt ghép, đồng thời trích chữ nổi bật trên ảnh nếu có."
            )
            vision = await agy_client.analyze_media_isolated(
                [local["orig_path"], ela["ela_path"]],
                VISION_FORENSICS_SYSTEM + "\n" + v_prompt,
                VisionAssessmentSchema,
                effort=effort,
                timeout=75,
            )
            vision_summary = vision.summary
            vision_ai = vision.ai_artifact_score
            vision_manip = vision.manipulation_score
            if vision.visible_text and not ocr_text:
                ocr_text = vision.visible_text[:1200]
            if vision.visual_findings:
                heuristic_signals.append(
                    ForensicSignal(
                        name="Quan sát thị giác (J.A.R.V.I.S. Vision)",
                        category="heuristic_indicator",
                        level="high"
                        if max(vision.ai_artifact_score, vision.manipulation_score) >= 70
                        else "medium"
                        if max(vision.ai_artifact_score, vision.manipulation_score) >= 45
                        else "low",
                        detail="; ".join(vision.visual_findings[:4]),
                    )
                )
        except VisionUnavailableError:
            vision_summary = (
                "Đang sử dụng bộ phân tích tín hiệu cục bộ (Metadata/C2PA + ELA + FFT + Noise + OCR)."
            )

    # Conservative, calibrated aggregation
    ai_components = [fft["fft_score"] * 0.55]
    if onnx["available"] and onnx["score"] is not None:
        ai_components.append(onnx["score"] * 0.85)
    if vision_ai is not None:
        ai_components.append(vision_ai * 0.9)
    ai_likelihood = int(min(100, max(ai_components))) if ai_components else 0
    if meta["ai_metadata_hit"]:
        ai_likelihood = max(ai_likelihood, 88)

    manip_components = [ela["ela_score"] * 0.7 + noise["noise_score"] * 0.3]
    if vision_manip is not None:
        manip_components.append(vision_manip * 0.85)
    manipulation_likelihood = int(min(100, max(manip_components)))

    top_score = max(ai_likelihood, manipulation_likelihood)
    if hard_evidence and any(s.level == "high" for s in hard_evidence):
        risk_label = "high"
    elif top_score >= 72:
        risk_label = "elevated"
    elif top_score >= 45:
        risk_label = "moderate"
    else:
        risk_label = "low"

    return MediaForensicsReport(
        media_label=label,
        original_url=f"/api/media/{local['orig_name']}",
        ela_heatmap_url=f"/api/media/{ela['ela_filename']}",
        ai_likelihood=ai_likelihood,
        manipulation_likelihood=manipulation_likelihood,
        risk_label=risk_label,
        hard_evidence=hard_evidence,
        heuristic_signals=heuristic_signals,
        ocr_text=ocr_text,
        vision_summary=vision_summary,
        metadata_stripped=meta["metadata_stripped"],
        reverse_search_links=_build_reverse_links(item.src_url),
    )


async def analyze_media_batch(
    media_items: list[MediaItem],
    attached_images: list[str],
    *,
    effort: str = "low",
    run_vision: bool = True,
    emit: EmitFn | None = None,
) -> list[MediaForensicsReport]:
    targets: list[tuple[MediaItem, str]] = []
    for idx, data_url in enumerate(attached_images[:3]):
        targets.append(
            (MediaItem(type="image", data_url=data_url, frame_index=idx), f"Ảnh đính kèm #{idx + 1}")
        )
    for idx, item in enumerate(media_items[: max(0, 4 - len(targets))]):
        tag = (
            f"Khung video #{idx + 1}"
            if item.type == "video_frame"
            else f"Ảnh bài đăng #{idx + 1}"
        )
        targets.append((item, tag))

    if not targets:
        return []

    if emit:
        await emit(
            "tool_log",
            {
                "agent": "deepfake_forensics",
                "message": f"Đang phân tích {len(targets)} hình ảnh/khung hình (EXIF/C2PA + ELA + FFT + Noise)...",
            },
        )

    tasks = [
        analyze_single_media(item, label, effort=effort, run_vision=(run_vision and idx < 2))
        for idx, (item, label) in enumerate(targets)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    reports = [r for r in results if isinstance(r, MediaForensicsReport)]

    # Multi-frame consistency note for burst video frames
    video_reports = [r for r in reports if "Khung video" in r.media_label]
    if len(video_reports) >= 2:
        scores = [max(r.ai_likelihood, r.manipulation_likelihood) for r in video_reports]
        spread = max(scores) - min(scores)
        note = (
            f"Phân tích chuỗi {len(video_reports)} khung hình liên tiếp: độ dao động tín hiệu = {spread} điểm "
            f"({'ổn định' if spread < 20 else 'có biến thiên giữa các khung hình'})."
        )
        video_reports[0].heuristic_signals.append(
            ForensicSignal(
                name="Nhất quán chuỗi Keyframes Video",
                category="heuristic_indicator",
                level="medium" if spread >= 25 else "info",
                detail=note,
            )
        )

    return reports

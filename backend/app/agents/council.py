from __future__ import annotations

import asyncio
import base64
import hashlib
import time
import uuid
from collections.abc import Awaitable, Callable

from pydantic import BaseModel, Field

from app.agents.deepfake_runner import analyze_media_batch
from app.db.database import db
from app.forensics.audio_pipeline import analyze_audio_bytes
from app.llm.agy_client import AgyError, agy_client
from app.llm.prompts import CLAIM_DECOMPOSER_SYSTEM, JUDGE_COUNCIL_SYSTEM
from app.schemas.models import (
    AudioAnalysisReport,
    Citation,
    ClaimAssessment,
    CrossPlatformSighting,
    ExtractedPost,
    MediaForensicsReport,
    ThinkMode,
    VerdictCard,
    VerdictLabel,
)
from app.tools.page_fetcher import fetch_article_excerpt
from app.tools.search_aggregator import (
    check_wayback_earliest,
    search_ddg,
    search_multi_engine,
)
from app.tools.youtube_transcript import extract_youtube_id, fetch_youtube_transcript

EmitFn = Callable[[str, dict], Awaitable[None]]


class ClaimPlanSchema(BaseModel):
    claims: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    cross_platform_queries: list[str] = Field(default_factory=list)
    needs_media_forensics: bool = True


class JudgeOutputSchema(BaseModel):
    verdict_label: VerdictLabel = "unverified"
    trust_score: int = Field(default=55, ge=0, le=100)
    confidence_label: str = "medium"
    summary: str = ""
    claims: list[ClaimAssessment] = Field(default_factory=list)
    cross_platform: list[CrossPlatformSighting] = Field(default_factory=list)
    skeptic_notes: str = ""


def format_post_context(post: ExtractedPost | None, user_note: str = "", ocr_texts: list[str] | None = None) -> str:
    parts: list[str] = []
    if post:
        parts.append(f"Nền tảng: {post.platform}")
        if post.url:
            parts.append(f"URL: {post.url}")
        if post.author:
            parts.append(f"Tác giả/Kênh: {post.author}")
        if post.published_text:
            parts.append(f"Thời gian hiển thị: {post.published_text}")
        if post.title:
            parts.append(f"Tiêu đề: {post.title}")
        if post.text:
            parts.append(f"Nội dung bài đăng:\n{post.text[:3500]}")
        if post.quoted_text:
            parts.append(f"Bài trích dẫn/Quote:\n{post.quoted_text[:1200]}")
        if post.transcript:
            parts.append(f"Phụ đề / Lời nói video:\n{post.transcript[:3500]}")
        if post.comments:
            joined = "\n- ".join(c[:260] for c in post.comments[:6])
            parts.append(f"Một số bình luận nổi bật:\n- {joined}")
    if ocr_texts:
        clean_ocr = [t for t in ocr_texts if t.strip()]
        if clean_ocr:
            parts.append("Chữ đọc từ ảnh (OCR):\n" + "\n".join(clean_ocr)[:1500])
    if user_note:
        parts.append(f"Ghi chú / Yêu cầu thêm của người dùng:\n{user_note[:1000]}")
    return "\n\n".join(parts) if parts else "(Không có văn bản ngữ cảnh)"


def _fallback_queries(post: ExtractedPost | None, user_note: str) -> ClaimPlanSchema:
    seed = ""
    if post:
        seed = (post.title or post.text or post.transcript or "").strip()
    if not seed:
        seed = user_note.strip()
    short = " ".join(seed.split()[:14])
    return ClaimPlanSchema(
        claims=[seed[:220]] if seed else [],
        search_queries=[short] if short else [],
        cross_platform_queries=[short] if short else [],
        needs_media_forensics=bool(post and post.media_items),
    )


async def run_verification_council(
    *,
    post: ExtractedPost | None,
    user_note: str,
    mode: ThinkMode,
    thread_id: str,
    attached_images: list[str],
    audio_base64: str = "",
    emit: EmitFn,
) -> VerdictCard:
    t0 = time.perf_counter()
    deep = mode == "deep"

    modalities: list[str] = []
    if post and (post.text or post.title or post.quoted_text):
        modalities.append("Văn bản")
    if (post and any(m.type == "image" for m in post.media_items)) or attached_images:
        modalities.append("Hình ảnh")
    if post and (any(m.type == "video_frame" for m in post.media_items) or post.platform in ("youtube", "tiktok")):
        modalities.append("Video")
    if audio_base64 or (post and post.transcript):
        modalities.append("Âm thanh / Lời nói")
    if not modalities:
        modalities.append("Văn bản")

    await emit(
        "thinking_step",
        {
            "step_id": "intake",
            "title": "Nhận diện định dạng bài đăng",
            "detail": f"Phát hiện các thành phần: {', '.join(modalities)} -> Tự động điều chỉnh luồng xác minh toàn diện.",
            "status": "done",
        },
    )

    # Auto-enrich YouTube transcript OR decode captured tab audio for TikTok/Reels
    audio_report: AudioAnalysisReport | None = None
    if post and post.platform == "youtube" and not post.transcript:
        vid = post.video_id or extract_youtube_id(post.url)
        if vid:
            await emit(
                "thinking_step",
                {
                    "step_id": "audio_sub",
                    "title": "Trích xuất phụ đề YouTube",
                    "detail": f"Đang tải phụ đề tự động cho video {vid}...",
                    "status": "running",
                },
            )
            sub = await fetch_youtube_transcript(vid, around_sec=post.current_time_sec)
            if sub:
                post.transcript = sub
                if "Âm thanh / Lời nói" not in modalities:
                    modalities.append("Âm thanh / Lời nói")
            await emit(
                "thinking_step",
                {
                    "step_id": "audio_sub",
                    "title": "Trích xuất phụ đề YouTube",
                    "detail": "Đã lấy được phụ đề video để đối chiếu lời nói." if sub else "Video không có phụ đề sẵn.",
                    "status": "done",
                },
            )
    elif audio_base64:
        await emit(
            "thinking_step",
            {
                "step_id": "audio_sub",
                "title": "Gỡ băng & Soi giọng nói AI (Audio)",
                "detail": "Đang giải mã âm thanh video bằng PyAV + faster-whisper và kiểm tra dấu vết Voice-Clone...",
                "status": "running",
            },
        )
        try:
            raw_audio = base64.b64decode(audio_base64)
            audio_report = await analyze_audio_bytes(raw_audio, run_stt=True)
            if post is not None and audio_report.transcript:
                post.transcript = (
                    (post.transcript + "\n" + audio_report.transcript).strip()
                    if post.transcript
                    else audio_report.transcript
                )[:4500]
            await emit(
                "thinking_step",
                {
                    "step_id": "audio_sub",
                    "title": "Gỡ băng & Soi giọng nói AI (Audio)",
                    "detail": (
                        f"Nghe được {audio_report.duration_sec}s · Rủi ro giọng AI: {audio_report.voice_clone_score}/100 ({audio_report.voice_clone_risk})."
                    ),
                    "status": "done",
                },
            )
        except Exception as exc:
            await emit(
                "thinking_step",
                {
                    "step_id": "audio_sub",
                    "title": "Gỡ băng & Soi giọng nói AI (Audio)",
                    "detail": f"Bỏ qua phân tích âm thanh ({exc}).",
                    "status": "done",
                },
            )

    # Step 1: Claim Decomposer (fast effort)
    await emit(
        "thinking_step",
        {
            "step_id": "claim_decomposer",
            "title": "Phân tích luận điểm cần xác minh",
            "detail": "Đang tách các khẳng định sự thật cốt lõi từ văn bản, phụ đề và ghi chú...",
            "status": "running",
        },
    )
    context_text = format_post_context(post, user_note)
    try:
        plan = await agy_client.generate_structured(
            context_text,
            ClaimPlanSchema,
            CLAIM_DECOMPOSER_SYSTEM,
            effort=agy_client.cfg.agy_fast_effort,
            timeout=60,
        )
    except AgyError:
        plan = _fallback_queries(post, user_note)

    if not plan.search_queries:
        plan = _fallback_queries(post, user_note)

    claims_preview = " · ".join(c[:80] for c in plan.claims[:2])
    await emit(
        "thinking_step",
        {
            "step_id": "claim_decomposer",
            "title": "Phân tích luận điểm cần xác minh",
            "detail": (
                f"Tách được {len(plan.claims)} luận điểm"
                + (f": {claims_preview}" if claims_preview else "")
            ),
            "status": "done",
        },
    )

    # Step 2: Parallel Execution (Forensics + Evidence Search + Cross-Platform)
    has_media = bool((post and post.media_items) or attached_images)

    async def _run_forensics() -> list[MediaForensicsReport]:
        if not has_media:
            return []
        await emit(
            "thinking_step",
            {
                "step_id": "deepfake_forensics",
                "title": "Pháp y Hình ảnh & Khung hình Video",
                "detail": "Đang quét EXIF/C2PA, dựng bản đồ nhiệt ELA, phổ tần số FFT và quan sát thị giác...",
                "status": "running",
            },
        )
        reports = await analyze_media_batch(
            post.media_items if post else [],
            attached_images,
            effort=agy_client.cfg.agy_fast_effort,
            run_vision=True,
            emit=None,
        )
        top_risk = max((max(r.ai_likelihood, r.manipulation_likelihood) for r in reports), default=0)
        await emit(
            "thinking_step",
            {
                "step_id": "deepfake_forensics",
                "title": "Pháp y Hình ảnh & Khung hình Video",
                "detail": f"Đã phân tích {len(reports)} hình ảnh/khung hình · chỉ báo cao nhất {top_risk}/100.",
                "status": "done",
            },
        )
        return reports

    async def _run_evidence() -> tuple[list[Citation], list[dict]]:
        await emit(
            "thinking_step",
            {
                "step_id": "evidence_verifier",
                "title": "Tra cứu nguồn đối chứng chính thống",
                "detail": f"Đang tìm trên Google News RSS, Wikipedia & DuckDuckGo ({', '.join(plan.search_queries[:2])})...",
                "status": "running",
            },
        )
        queries = plan.search_queries[: (3 if deep else 2)]
        search_batches = await asyncio.gather(
            *[search_multi_engine(q, include_wiki=True, include_ddg=True, max_results=6) for q in queries],
            return_exceptions=True,
        )
        merged: list[Citation] = []
        seen_urls: set[str] = set()
        for batch in search_batches:
            if not isinstance(batch, list):
                continue
            for c in batch:
                if c.url in seen_urls:
                    continue
                seen_urls.add(c.url)
                merged.append(c)
        merged.sort(key=lambda c: (c.tier, c.index))
        merged = merged[: (8 if deep else 5)]
        for idx, c in enumerate(merged, start=1):
            c.index = idx

        excerpts: list[dict] = []
        fetch_targets = [c for c in merged if "news.google.com" not in c.domain][: (3 if deep else 1)]
        if fetch_targets:
            kw = " ".join(plan.claims[:2]).split()[:10]
            fetched = await asyncio.gather(
                *[fetch_article_excerpt(c.url, keywords=kw, max_chars=1600) for c in fetch_targets],
                return_exceptions=True,
            )
            for cit, ex in zip(fetch_targets, fetched, strict=False):
                if isinstance(ex, dict) and ex.get("excerpt"):
                    excerpts.append(
                        {
                            "citation_index": cit.index,
                            "domain": cit.domain,
                            "published_at": ex.get("published_at") or cit.published_at,
                            "excerpt": ex["excerpt"][:1400],
                        }
                    )

        tier1_count = sum(1 for c in merged if c.tier == 1)
        await emit(
            "thinking_step",
            {
                "step_id": "evidence_verifier",
                "title": "Tra cứu nguồn đối chứng chính thống",
                "detail": f"Tìm thấy {len(merged)} nguồn đối chiếu ({tier1_count} nguồn Tier-1 uy tín).",
                "status": "done",
            },
        )
        return merged, excerpts

    async def _run_cross_platform() -> tuple[dict | None, list[dict]]:
        await emit(
            "thinking_step",
            {
                "step_id": "cross_platform",
                "title": "Truy vết mốc thời gian & đa nền tảng",
                "detail": "Đang kiểm tra Wayback Machine và dấu vết đính chính/tin cũ trên các nền tảng khác...",
                "status": "running",
            },
        )
        wb_task = check_wayback_earliest(post.url) if (post and post.url) else asyncio.sleep(0, result=None)
        cp_query = (plan.cross_platform_queries or plan.search_queries)[0]
        factcheck_q = f"{cp_query} fact check OR tin giả OR đính chính"
        wb_info, fc_hits = await asyncio.gather(
            wb_task,
            search_ddg(factcheck_q, max_results=4),
            return_exceptions=True,
        )
        wb_clean = wb_info if isinstance(wb_info, dict) else None
        hits_clean = fc_hits if isinstance(fc_hits, list) else []
        summary_parts = []
        if wb_clean:
            summary_parts.append(f"Wayback sớm nhất: {wb_clean['earliest_date']}")
        summary_parts.append(f"{len(hits_clean)} dấu vết đối chiếu chéo")
        await emit(
            "thinking_step",
            {
                "step_id": "cross_platform",
                "title": "Truy vết mốc thời gian & đa nền tảng",
                "detail": " · ".join(summary_parts),
                "status": "done",
            },
        )
        return wb_clean, hits_clean

    media_reports, (citations, excerpts), (wayback_info, cp_hits) = await asyncio.gather(
        _run_forensics(),
        _run_evidence(),
        _run_cross_platform(),
    )

    existing_urls = {c.url for c in citations}
    for hit in cp_hits:
        if hit["url"] not in existing_urls and len(citations) < 10:
            existing_urls.add(hit["url"])
            citations.append(
                Citation(
                    index=len(citations) + 1,
                    title=hit["title"],
                    url=hit["url"],
                    domain=hit["domain"],
                    tier=hit.get("tier", 3),
                    published_at=hit.get("published_at", ""),
                    snippet=hit.get("snippet", ""),
                    engine="cross_platform",
                )
            )

    # Step 3: Skeptic & Judge Synthesizer
    await emit(
        "thinking_step",
        {
            "step_id": "skeptic_judge",
            "title": "Phản biện chéo & Chốt phán quyết",
            "detail": (
                "Đang đối chiếu mâu thuẫn giữa văn bản, hình ảnh, âm thanh và hiệu chuẩn điểm tin cậy..."
                if deep
                else "Đang tổng hợp toàn bộ bằng chứng và chấm điểm tin cậy..."
            ),
            "status": "running",
        },
    )

    ocr_list = [r.ocr_text for r in media_reports if r.ocr_text]
    sources_block = "\n".join(
        f"[{c.index}] (Tier {c.tier} · {c.domain} · {c.published_at or 'không rõ ngày'}) {c.title}\n    URL: {c.url}\n    Tóm lược: {c.snippet}"
        for c in citations
    ) or "(Không tìm thấy nguồn đối chiếu phù hợp)"

    excerpts_block = "\n".join(
        f"- Nguồn [{e['citation_index']}] ({e['domain']}, ngày {e['published_at']}): {e['excerpt']}"
        for e in excerpts
    )
    forensics_block = "\n".join(
        f"- {r.media_label}: risk={r.risk_label}, ai_likelihood={r.ai_likelihood}/100, manipulation={r.manipulation_likelihood}/100, "
        f"hard_evidence={[s.detail for s in r.hard_evidence]}, heuristics={[s.detail for s in r.heuristic_signals[:4]]}, vision={r.vision_summary}"
        for r in media_reports
    ) or "(Không có hình ảnh/video được phân tích)"

    audio_block = (
        f"Gỡ băng ({audio_report.duration_sec}s): {audio_report.transcript}\n"
        f"Chỉ báo giọng nói AI: {audio_report.voice_clone_score}/100 ({audio_report.voice_clone_risk})"
        if audio_report
        else "(Không có dữ liệu phân tích âm thanh riêng)"
    )

    wayback_block = (
        f"Wayback Machine ghi nhận URL xuất hiện sớm nhất ngày {wayback_info['earliest_date']} ({wayback_info['archive_url']})"
        if wayback_info
        else "Chưa có bản lưu Wayback Machine cho URL này."
    )

    judge_prompt = (
        f"CHẾ ĐỘ: {'SUY NGHĨ SÂU (Hội đồng + Phản biện chéo)' if deep else 'TRẢ LỜI NHANH'}\n"
        f"THÀNH PHẦN ĐÃ KIỂM TRA: {', '.join(modalities)}\n\n"
        f"=== BÀI ĐĂNG GỐC ===\n{format_post_context(post, user_note, ocr_list)}\n\n"
        f"=== CÁC LUẬN ĐIỂM CẦN KIỂM CHỨNG ===\n"
        + ("\n".join(f"- {c}" for c in plan.claims) or "- Kiểm chứng tổng thể bài đăng")
        + f"\n\n=== BẰNG CHỨNG ĐA NGUỒN ===\n{sources_block}\n\n"
        + (f"=== TRÍCH ĐOẠN CHI TIẾT BÀI BÁO ===\n{excerpts_block}\n\n" if excerpts_block else "")
        + f"=== BÁO CÁO PHÁP Y MEDIA / DEEPFAKE ===\n{forensics_block}\n\n"
        + f"=== PHÂN TÍCH ÂM THANH / GIỌNG NÓI ===\n{audio_block}\n\n"
        + f"=== MỐC THỜI GIAN WAYBACK ===\n{wayback_block}\n"
    )

    judge_effort = agy_client.cfg.agy_deep_effort if deep else agy_client.cfg.agy_fast_effort
    try:
        judged = await agy_client.generate_structured(
            judge_prompt,
            JudgeOutputSchema,
            JUDGE_COUNCIL_SYSTEM,
            effort=judge_effort,
            timeout=95,
        )
    except AgyError as exc:
        judged = JudgeOutputSchema(
            verdict_label="unverified",
            trust_score=50,
            confidence_label="low",
            summary=f"Thưa bạn, hệ thống đã thu thập {len(citations)} nguồn đối chiếu nhưng gặp sự cố khi tổng hợp suy luận ({exc}). Vui lòng thử lại.",
            skeptic_notes="Lỗi tạm thời khi gọi agy CLI.",
        )

    trusted_sources = [c for c in citations if c.tier in (1, 2)]
    final_label: VerdictLabel = judged.verdict_label
    final_score = judged.trust_score
    skeptic_notes = judged.skeptic_notes

    if final_label == "verified" and len(trusted_sources) < 1:
        final_label = "unverified"
        final_score = min(final_score, 68)
        skeptic_notes = (
            (skeptic_notes + " ").strip()
            + "Hiệu chuẩn tự động: Hạ mức từ Verified xuống Unverified do chưa đủ nguồn kiểm chứng độc lập Tier 1–2."
        )

    max_cit = len(citations)
    cleaned_claims: list[ClaimAssessment] = []
    for cl in judged.claims:
        valid_ids = [i for i in cl.citation_indices if 1 <= i <= max_cit]
        cleaned_claims.append(cl.model_copy(update={"citation_indices": valid_ids}))

    conf_val = judged.confidence_label if judged.confidence_label in ("high", "medium", "low") else "medium"
    elapsed = round(time.perf_counter() - t0, 1)
    verification_id = uuid.uuid4().hex[:14]

    verdict = VerdictCard(
        verification_id=verification_id,
        verdict_label=final_label,
        trust_score=final_score,
        confidence_label=conf_val,  # type: ignore[arg-type]
        summary=judged.summary or "Đã hoàn tất đối chiếu thông tin theo ngữ cảnh hiện tại.",
        modalities_checked=modalities,
        claims=cleaned_claims,
        media_reports=media_reports,
        audio_report=audio_report,
        cross_platform=judged.cross_platform[:6],
        skeptic_notes=skeptic_notes,
        citations=citations,
        mode=mode,
        elapsed_seconds=elapsed,
    )

    canonical_hash = hashlib.sha256(
        ((post.url if post else "") + "|" + context_text[:400]).encode("utf-8")
    ).hexdigest()[:20]
    db.save_verification(
        verification_id=verification_id,
        thread_id=thread_id,
        canonical_hash=canonical_hash,
        platform=post.platform if post else "manual",
        source_url=post.url if post else "",
        verdict_label=verdict.verdict_label,
        trust_score=verdict.trust_score,
        verdict_payload=verdict.model_dump(),
    )

    await emit(
        "thinking_step",
        {
            "step_id": "skeptic_judge",
            "title": "Phản biện chéo & Chốt phán quyết",
            "detail": f"Hoàn tất sau {elapsed}s · Điểm tin cậy {verdict.trust_score}/100 ({verdict.verdict_label}).",
            "status": "done",
        },
    )
    return verdict

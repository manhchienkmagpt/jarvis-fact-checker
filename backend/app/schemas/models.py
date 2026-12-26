from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SkillName = Literal["checking", "questioning", "summarize"]
ThinkMode = Literal["fast", "deep"]
PlatformName = Literal["facebook", "youtube", "tiktok", "x", "threads", "web", "manual"]
VerdictLabel = Literal[
    "verified",
    "unverified",
    "misleading",
    "false",
    "deepfake_suspected",
]


class MediaItem(BaseModel):
    type: Literal["image", "video_frame"] = "image"
    src_url: str = ""
    data_url: str = ""
    alt_text: str = ""
    frame_index: int = 0
    timestamp_sec: float | None = None


class ExtractedPost(BaseModel):
    platform: PlatformName = "web"
    url: str = ""
    title: str = ""
    author: str = ""
    published_text: str = ""
    text: str = ""
    quoted_text: str = ""
    comments: list[str] = Field(default_factory=list)
    transcript: str = ""
    video_id: str = ""
    current_time_sec: float | None = None
    media_items: list[MediaItem] = Field(default_factory=list)


class Citation(BaseModel):
    index: int
    title: str
    url: str
    domain: str
    tier: int = 3
    published_at: str = ""
    snippet: str = ""
    engine: str = "web"


class ClaimAssessment(BaseModel):
    claim: str
    status: Literal["supported", "refuted", "misleading", "unverified"] = "unverified"
    explanation: str
    citation_indices: list[int] = Field(default_factory=list)


class ForensicSignal(BaseModel):
    name: str
    category: Literal["hard_evidence", "heuristic_indicator"] = "heuristic_indicator"
    level: Literal["low", "medium", "high", "info"] = "info"
    detail: str


class MediaForensicsReport(BaseModel):
    media_label: str
    original_url: str = ""
    ela_heatmap_url: str = ""
    ai_likelihood: int = Field(default=0, ge=0, le=100)
    manipulation_likelihood: int = Field(default=0, ge=0, le=100)
    risk_label: Literal["low", "moderate", "elevated", "high"] = "low"
    hard_evidence: list[ForensicSignal] = Field(default_factory=list)
    heuristic_signals: list[ForensicSignal] = Field(default_factory=list)
    ocr_text: str = ""
    vision_summary: str = ""
    metadata_stripped: bool = False
    reverse_search_links: dict[str, str] = Field(default_factory=dict)
    limitations_note: str = (
        "Các chỉ số ELA/FFT/ONNX chỉ mang tính chỉ báo hỗ trợ; ảnh nén hoặc qua bộ lọc MXH có thể tạo nhiễu."
    )


class AudioAnalysisReport(BaseModel):
    transcript: str
    language: str = "vi"
    duration_sec: float = 0.0
    voice_clone_risk: Literal["low", "moderate", "elevated"] = "low"
    voice_clone_score: int = Field(default=0, ge=0, le=100)
    spectrogram_url: str = ""
    signals: list[ForensicSignal] = Field(default_factory=list)
    limitations_note: str = (
        "Phân tích âm thanh dựa trên đặc trưng phổ/cao độ cục bộ; nhạc nền mạnh trên TikTok/Reels có thể ảnh hưởng độ chính xác."
    )


class CrossPlatformSighting(BaseModel):
    platform_or_source: str
    title: str
    url: str = ""
    date_hint: str = ""
    relation: Literal["earlier_origin", "corroborating", "contradicting", "viral_copy"] = (
        "corroborating"
    )
    note: str = ""


class VerdictCard(BaseModel):
    verification_id: str
    verdict_label: VerdictLabel
    trust_score: int = Field(ge=0, le=100)
    confidence_label: Literal["high", "medium", "low"] = "medium"
    summary: str
    modalities_checked: list[str] = Field(default_factory=list)
    claims: list[ClaimAssessment] = Field(default_factory=list)
    media_reports: list[MediaForensicsReport] = Field(default_factory=list)
    audio_report: AudioAnalysisReport | None = None
    cross_platform: list[CrossPlatformSighting] = Field(default_factory=list)
    skeptic_notes: str = ""
    citations: list[Citation] = Field(default_factory=list)
    mode: ThinkMode = "fast"
    elapsed_seconds: float = 0.0


class ChatRequest(BaseModel):
    thread_id: str | None = None
    message: str = ""
    mode: ThinkMode = "fast"
    skill: SkillName | None = None
    context_enabled: bool = True
    active_context: ExtractedPost | None = None
    attached_images: list[str] = Field(default_factory=list)
    audio_base64: str = ""
    audio_mime: str = "audio/webm"


class ThreadSummary(BaseModel):
    id: str
    title: str
    platform: str
    source_url: str
    updated_at: str
    message_count: int = 0


class StoredMessage(BaseModel):
    id: str
    thread_id: str
    role: Literal["user", "assistant"]
    content: str
    message_type: Literal["text", "verdict_card", "transcript_card"] = "text"
    payload: dict[str, Any] = Field(default_factory=dict)
    citations: list[Citation] = Field(default_factory=list)
    created_at: str

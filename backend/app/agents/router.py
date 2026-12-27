from __future__ import annotations

import re

from pydantic import BaseModel

from app.llm.agy_client import AgyError, agy_client
from app.schemas.models import ExtractedPost, SkillName

SKILL_ALIASES: dict[str, SkillName] = {
    "checking": "checking",
    "check": "checking",
    "verify": "checking",
    "factcheck": "checking",
    "deepfake": "checking",
    "questioning": "questioning",
    "question": "questioning",
    "ask": "questioning",
    "q": "questioning",
    "summarize": "summarize",
    "summary": "summarize",
    "sum": "summarize",
    "tldr": "summarize",
}

_CHECKING_PATTERNS = re.compile(
    r"(có thật không|thật hay giả|xác minh|kiểm chứng|kiểm tra|check\b|soi giúp|"
    r"đúng sự thật|sai sự thật|chính xác không|đáng tin không|fact[\s-]?check|verify|"
    r"thật hay fake|thật hay ai|ai tạo hay thật|ảnh thật hay ai)",
    re.IGNORECASE,
)

_CHECKING_TOPIC_HINTS = re.compile(
    r"(tin giả|tin thật|fake|deepfake|ảnh ghép|cắt ghép|chỉnh sửa|ai tạo|giọng ai|lừa đảo|scam)",
    re.IGNORECASE,
)

_SUMMARIZE_PATTERNS = re.compile(
    r"(tóm tắt|tổng hợp|tldr|tl;dr|nội dung chính|ý chính|nói về gì|nói gì vậy|"
    r"rút gọn|điểm quan trọng|chốt lại|nói ngắn gọn|summarize|summary|bài này nói gì|video này nói gì|clip này nói gì)",
    re.IGNORECASE,
)

_QUESTIONING_PATTERNS = re.compile(
    r"(là ai|là gì|tại sao|vì sao|như thế nào|xử lý thế nào|làm thế nào|làm sao|"
    r"giải thích|nghĩa là gì|bối cảnh|chi tiết|khác nhau|trực thuộc|nhiệm vụ gì|"
    r"nguồn nào|tìm thêm|cập nhật mới|so với|khác gì|hỏi về|cho tôi hỏi|thắc mắc)",
    re.IGNORECASE,
)

ROUTER_SYSTEM = """Bạn là Smart Intent Router của J.A.R.V.I.S.
Hãy phân loại yêu cầu của người dùng vào ĐÚNG 1 trong 3 kỹ năng sau:
- `checking`: Người dùng muốn xác minh tin thật/giả, kiểm tra độ chính xác, kiểm tra ảnh/video/âm thanh có bị chỉnh sửa/AI/deepfake/lừa đảo hay sai ngữ cảnh không.
- `summarize`: Người dùng muốn tổng hợp, tóm tắt các thông tin quan trọng nhất của bài đăng/video.
- `questioning`: Người dùng muốn hỏi đáp, giải thích, làm rõ một chi tiết/thuật ngữ/nhân vật/bối cảnh trong bài hoặc thông tin liên quan, hoặc trao đổi tiếp theo sau câu trả lời trước.
Xuất JSON chuẩn gồm `skill` và `reason` (1 câu ngắn tiếng Việt)."""


class IntentRouteSchema(BaseModel):
    skill: SkillName
    reason: str


def parse_explicit_skill(
    message: str, explicit_skill: SkillName | None = None
) -> tuple[SkillName | None, str]:
    clean = (message or "").strip()
    if explicit_skill:
        return explicit_skill, clean
    match = re.match(r"^/([a-zA-Z0-9_-]+)(?:\s+(.*))?$", clean, flags=re.DOTALL)
    if match:
        cmd = match.group(1).lower()
        rest = (match.group(2) or "").strip()
        if cmd in SKILL_ALIASES:
            return SKILL_ALIASES[cmd], rest
    return None, clean


async def resolve_skill_intent(
    *,
    message: str,
    explicit_skill: SkillName | None = None,
    active_post: ExtractedPost | None = None,
    has_attached_images: bool = False,
    allow_llm_router: bool = True,
) -> tuple[SkillName, str, str, bool]:
    """
    Returns (skill, cleaned_body, route_reason, was_explicit).
    Uses fast deterministic pattern matching first (<1ms), falling back to a
    lightweight agy low-effort classifier only for ambiguous prompts.
    """
    explicit, body = parse_explicit_skill(message, explicit_skill)
    if explicit is not None:
        return explicit, body, f"Người dùng gọi trực tiếp lệnh /{explicit}.", True

    text = body.strip()
    if not text and has_attached_images:
        return "checking", "", "Có ảnh đính kèm không kèm câu hỏi -> định tuyến kiểm chứng đa phương tiện.", False
    if not text:
        return "checking", "", "Không có câu hỏi cụ thể -> mặc định kiểm chứng bài đăng hiện tại.", False

    hit_check = bool(_CHECKING_PATTERNS.search(text))
    hit_topic = bool(_CHECKING_TOPIC_HINTS.search(text))
    hit_sum = bool(_SUMMARIZE_PATTERNS.search(text))
    hit_q = bool(_QUESTIONING_PATTERNS.search(text))

    if hit_check and not hit_sum:
        return "checking", text, "Phát hiện ý định xác minh thật/giả hoặc kiểm tra media.", False
    if hit_sum and not hit_check:
        return "summarize", text, "Phát hiện ý định tổng hợp / tóm tắt nội dung quan trọng.", False
    if hit_q and not hit_check and not hit_sum:
        return "questioning", text, "Phát hiện câu hỏi làm rõ thông tin hoặc bối cảnh liên quan.", False
    if hit_topic and not hit_q and not hit_sum:
        return "checking", text, "Phát hiện dấu hiệu nghi vấn tin giả/deepfake cần xác minh.", False

    # Ambiguous or mixed intent -> use lightweight agy router (effort: low)
    if allow_llm_router and agy_client.cfg.agy_enabled:
        ctx_hint = ""
        if active_post:
            ctx_hint = f"Ngữ cảnh đang xem: [{active_post.platform}] {(active_post.title or active_post.text[:100])}"
        prompt = (
            f"Tin nhắn người dùng: {text}\n"
            f"Có ảnh đính kèm: {has_attached_images}\n"
            f"{ctx_hint}"
        )
        try:
            routed = await agy_client.generate_structured(
                prompt,
                IntentRouteSchema,
                ROUTER_SYSTEM,
                effort=agy_client.cfg.agy_fast_effort,
                timeout=25,
            )
            return routed.skill, text, routed.reason, False
        except AgyError:
            pass

    if hit_check:
        return "checking", text, "Ưu tiên kiểm chứng khi có dấu hiệu nghi vấn thật/giả.", False
    return "questioning", text, "Định tuyến mặc định sang chế độ hỏi đáp theo ngữ cảnh.", False

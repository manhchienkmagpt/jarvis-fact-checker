from __future__ import annotations

import pytest

from app.agents.router import parse_explicit_skill, resolve_skill_intent
from app.db.database import domain_credibility
from app.tools.youtube_transcript import extract_youtube_id


def test_domain_credibility_tiers() -> None:
    _, t1 = domain_credibility.classify("https://vnexpress.net/tin-tuc-123.html")
    _, t1_gov = domain_credibility.classify("https://tingia.gov.vn/canh-bao")
    _, t2 = domain_credibility.classify("https://vi.wikipedia.org/wiki/AI")
    _, t3 = domain_credibility.classify("https://www.facebook.com/somepage/posts/1")
    assert t1 == 1
    assert t1_gov == 1
    assert t2 == 2
    assert t3 == 3


def test_parse_explicit_3_skills_and_aliases() -> None:
    assert parse_explicit_skill("/checking kiểm tra số liệu") == ("checking", "kiểm tra số liệu")
    assert parse_explicit_skill("/verify") == ("checking", "")
    assert parse_explicit_skill("/deepfake") == ("checking", "")
    assert parse_explicit_skill("/questioning nhân vật này là ai?") == (
        "questioning",
        "nhân vật này là ai?",
    )
    assert parse_explicit_skill("/summarize") == ("summarize", "")
    assert parse_explicit_skill("/summary ý chính") == ("summarize", "ý chính")
    assert parse_explicit_skill("Bài này đang nói gì?") == (None, "Bài này đang nói gì?")


@pytest.mark.asyncio
async def test_smart_intent_router_natural_language() -> None:
    s1, _, _, exp1 = await resolve_skill_intent(
        message="Tin này có thật không hay ảnh ghép AI vậy?", allow_llm_router=False
    )
    assert s1 == "checking" and exp1 is False

    s2, _, _, exp2 = await resolve_skill_intent(
        message="Tóm tắt nhanh các ý chính trong video này giúp tôi", allow_llm_router=False
    )
    assert s2 == "summarize" and exp2 is False

    s3, _, _, exp3 = await resolve_skill_intent(
        message="Giải thích giúp tôi thuật ngữ pin thể rắn trong bài là gì?",
        allow_llm_router=False,
    )
    assert s3 == "questioning" and exp3 is False

    s4, _, _, exp4 = await resolve_skill_intent(
        message="", has_attached_images=True, allow_llm_router=False
    )
    assert s4 == "checking" and exp4 is False


def test_youtube_id_extraction() -> None:
    assert extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://youtube.com/shorts/abcDEF12345") == "abcDEF12345"
    assert extract_youtube_id("https://youtu.be/xyz98765432") == "xyz98765432"

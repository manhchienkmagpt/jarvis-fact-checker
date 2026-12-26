from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.agents import chat_agent, council, skills_extra
from app.config import settings
from app.main import app
from app.schemas.models import Citation, ClaimAssessment, CrossPlatformSighting

client = TestClient(app)
HEADERS = {"X-Jarvis-Token": settings.jarvis_token}


def _parse_sse(raw_text: str) -> list[dict]:
    events = []
    for block in raw_text.split("\n\n"):
        for line in block.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


@pytest.mark.asyncio
async def test_auto_router_to_summarize_and_questioning(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_generate_text(prompt, system_prompt="", *, effort=None, timeout=90, on_delta=None):
        reply = "Thưa bạn, bài đăng tổng hợp thông tin về công nghệ pin thể rắn mới."
        if on_delta:
            await on_delta(reply)
        return reply

    monkeypatch.setattr(skills_extra.agy_client, "generate_text", fake_generate_text)
    monkeypatch.setattr(chat_agent.agy_client, "generate_text", fake_generate_text)

    # 1. Natural prompt -> auto-routed to /summarize
    resp_sum = client.post(
        "/api/chat/stream",
        headers=HEADERS,
        json={
            "message": "Tóm tắt ngắn gọn ý chính bài này giúp tôi",
            "mode": "fast",
            "context_enabled": True,
            "active_context": {
                "platform": "facebook",
                "url": "https://www.facebook.com/demo/posts/1",
                "author": "Tech Page",
                "text": "Công nghệ pin thể rắn mới giúp tăng tầm hoạt động xe điện thêm 40%.",
            },
        },
    )
    assert resp_sum.status_code == 200
    events = _parse_sse(resp_sum.text)
    sess = next(e for e in events if e["type"] == "session")
    assert sess["skill"] == "summarize"
    assert sess["routed_automatically"] is True
    tid = sess["thread_id"]

    # 2. Follow-up question in same thread -> auto-routed to /questioning
    resp_q = client.post(
        "/api/chat/stream",
        headers=HEADERS,
        json={
            "thread_id": tid,
            "message": "Pin thể rắn khác pin thường ở điểm nào?",
            "mode": "fast",
            "context_enabled": True,
        },
    )
    assert resp_q.status_code == 200
    q_events = _parse_sse(resp_q.text)
    q_sess = next(e for e in q_events if e["type"] == "session")
    assert q_sess["skill"] == "questioning"

    thread_resp = client.get(f"/api/threads/{tid}", headers=HEADERS)
    assert thread_resp.status_code == 200
    assert len(thread_resp.json()["messages"]) == 4


@pytest.mark.asyncio
async def test_checking_council_skeptic_calibration_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_structured(prompt, schema_model, system_prompt="", *, effort=None, timeout=90):
        if schema_model.__name__ == "ClaimPlanSchema":
            return schema_model(
                claims=["Sự việc xảy ra sáng hôm nay tại Hà Nội"],
                search_queries=["sự việc Hà Nội hôm nay"],
                cross_platform_queries=["sự việc Hà Nội"],
                needs_media_forensics=False,
            )
        return schema_model(
            verdict_label="misleading",
            trust_score=32,
            confidence_label="high",
            summary="Thưa bạn, nội dung đang gắn sai mốc thời gian; ảnh gốc xuất hiện từ 2022 [1].",
            claims=[
                ClaimAssessment(
                    claim="Sự việc xảy ra sáng hôm nay tại Hà Nội",
                    status="misleading",
                    explanation="Ảnh/sự việc thực tế diễn ra năm 2022 theo báo chí [1].",
                    citation_indices=[1],
                )
            ],
            cross_platform=[
                CrossPlatformSighting(
                    platform_or_source="VnExpress",
                    title="Sự việc năm 2022",
                    url="https://vnexpress.net/demo-2022",
                    date_hint="2022-08-14",
                    relation="earlier_origin",
                    note="Xuất hiện sớm hơn 4 năm so với bài đăng.",
                )
            ],
            skeptic_notes="Ảnh không chỉnh sửa nhưng bị tái sử dụng sai thời gian (Cheapfake).",
        )

    async def fake_search(query, *, include_wiki=True, include_ddg=True, max_results=6):
        return [
            Citation(
                index=1,
                title="Sự việc thực tế diễn ra năm 2022",
                url="https://vnexpress.net/demo-2022",
                domain="vnexpress.net",
                tier=1,
                published_at="2022-08-14",
                snippet="Bài báo gốc năm 2022 mô tả đúng hình ảnh này.",
                engine="google_news",
            )
        ]

    async def fake_excerpt(url, *, keywords=None, max_chars=1600):
        return {
            "url": url,
            "title": "VnExpress",
            "published_at": "2022-08-14",
            "excerpt": "Sự việc diễn ra năm 2022.",
            "error": "",
        }

    async def fake_wayback(url):
        return {
            "earliest_date": "2022-08-15",
            "archive_url": "https://web.archive.org/web/20220815/" + url,
            "original_url": url,
        }

    async def fake_ddg(query, max_results=4):
        return []

    monkeypatch.setattr(council.agy_client, "generate_structured", fake_structured)
    monkeypatch.setattr(council, "search_multi_engine", fake_search)
    monkeypatch.setattr(council, "fetch_article_excerpt", fake_excerpt)
    monkeypatch.setattr(council, "check_wayback_earliest", fake_wayback)
    monkeypatch.setattr(council, "search_ddg", fake_ddg)

    resp = client.post(
        "/api/chat/stream",
        headers=HEADERS,
        json={
            "message": "/checking",
            "mode": "deep",
            "context_enabled": True,
            "active_context": {
                "platform": "facebook",
                "url": "https://www.facebook.com/rumor/posts/99",
                "text": "Tin nóng sáng nay tại Hà Nội!",
            },
        },
    )
    assert resp.status_code == 200
    events = _parse_sse(resp.text)
    sess = next(e for e in events if e["type"] == "session")
    assert sess["skill"] == "checking"
    card_evt = next(e for e in events if e["type"] == "rich_card")
    assert card_evt["card_type"] == "verdict_card"
    payload = card_evt["payload"]
    assert payload["verdict_label"] == "misleading"
    assert payload["trust_score"] == 32
    assert "Văn bản" in payload["modalities_checked"]

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security import SSRFError, validate_public_url

client = TestClient(app)


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8765/api/health",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "file:///C:/Windows/win.ini",
        "http://user:pass@example.com/",
        "http://example.com:8080/test",
    ],
)
def test_ssrf_blocks_private_and_invalid_urls(bad_url: str) -> None:
    with pytest.raises(SSRFError):
        validate_public_url(bad_url)


def test_health_is_public_and_api_requires_token() -> None:
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_unauth = client.get("/api/threads")
    assert r_unauth.status_code == 401

    r_bad = client.get("/api/threads", headers={"X-Jarvis-Token": "wrong-token"})
    assert r_bad.status_code == 401

    r_ok = client.get("/api/threads", headers={"X-Jarvis-Token": settings.jarvis_token})
    assert r_ok.status_code == 200
    assert "threads" in r_ok.json()

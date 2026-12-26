from __future__ import annotations

import asyncio
import hmac
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx
from fastapi import Header, HTTPException, Query

from app.config import settings


class SSRFError(ValueError):
    pass


def verify_token(
    x_jarvis_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    expected = settings.jarvis_token
    if not expected:
        return
    provided = x_jarvis_token or token or ""
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Thiếu hoặc sai X-Jarvis-Token.")


def validate_public_url(url: str) -> tuple[str, str, int, list[str]]:
    u = urlsplit(url)
    if (
        u.scheme not in ("http", "https")
        or not u.hostname
        or u.username is not None
        or u.password is not None
        or u.port not in (None, 80, 443)
    ):
        raise SSRFError("URL không hợp lệ hoặc dùng cổng không được phép.")
    host = u.hostname.encode("idna").decode("ascii").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise SSRFError("Chặn truy cập địa chỉ nội bộ.")
    port = u.port or (443 if u.scheme == "https" else 80)
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFError(f"Không phân giải được tên miền {host}.") from exc
    ips: list[str] = []
    for entry in answers:
        ip_obj = ipaddress.ip_address(entry[4][0])
        if (
            not ip_obj.is_global
            or ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
        ):
            raise SSRFError(f"Chặn địa chỉ IP không công khai: {ip_obj}")
        ip_str = str(ip_obj)
        if ip_str not in ips:
            ips.append(ip_str)
    if not ips:
        raise SSRFError("Không tìm thấy địa chỉ IP công khai.")
    return u.scheme, host, port, ips


def fetch_public_bytes(
    url: str,
    *,
    max_bytes: int = 3_500_000,
    allowed_prefixes: tuple[str, ...] = (
        "text/html",
        "text/plain",
        "application/xml",
        "text/xml",
        "application/rss+xml",
        "application/atom+xml",
        "application/json",
    ),
    timeout: float = 12.0,
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 JarvisFactChecker/1.0",
) -> tuple[str, str, bytes]:
    current = url
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        for _ in range(5):
            _, host, _, ips = validate_public_url(current)
            target_ip = ips[0]
            parsed = httpx.URL(current)
            pinned = parsed.copy_with(host=target_ip)
            with client.stream(
                "GET",
                pinned,
                headers={
                    "Host": host,
                    "User-Agent": user_agent,
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                },
                extensions={"sni_hostname": host},
            ) as response:
                if response.is_redirect and "location" in response.headers:
                    current = urljoin(current, response.headers["location"])
                    continue
                response.raise_for_status()
                ctype = response.headers.get("content-type", "").split(";")[0].strip().lower()
                if allowed_prefixes and ctype and not ctype.startswith(allowed_prefixes):
                    raise SSRFError(f"Định dạng nội dung không được phép: {ctype}")
                buf = bytearray()
                for chunk in response.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        raise SSRFError("Tệp/trang vượt giới hạn kích thước an toàn.")
                return current, ctype, bytes(buf)
    raise SSRFError("Quá nhiều lần chuyển hướng HTTP.")


async def async_fetch_public_bytes(
    url: str,
    *,
    max_bytes: int = 3_500_000,
    allowed_prefixes: tuple[str, ...] = (
        "text/html",
        "text/plain",
        "application/xml",
        "text/xml",
        "application/rss+xml",
        "application/atom+xml",
        "application/json",
    ),
    timeout: float = 12.0,
) -> tuple[str, str, bytes]:
    return await asyncio.to_thread(
        fetch_public_bytes,
        url,
        max_bytes=max_bytes,
        allowed_prefixes=allowed_prefixes,
        timeout=timeout,
    )

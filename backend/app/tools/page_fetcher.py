from __future__ import annotations

import hashlib
import re

from bs4 import BeautifulSoup

from app.db.database import db
from app.security import async_fetch_public_bytes


def _extract_published_date(soup: BeautifulSoup) -> str:
    selectors = [
        ("meta", {"property": "article:published_time"}),
        ("meta", {"name": "pubdate"}),
        ("meta", {"name": "publishdate"}),
        ("meta", {"name": "date"}),
    ]
    for tag, attrs in selectors:
        found = soup.find(tag, attrs=attrs)
        if found and found.get("content"):
            return str(found["content"])[:25]
    time_tag = soup.find("time")
    if time_tag and time_tag.get("datetime"):
        return str(time_tag["datetime"])[:25]
    return ""


async def fetch_article_excerpt(
    url: str,
    *,
    keywords: list[str] | None = None,
    max_chars: int = 2400,
) -> dict[str, str]:
    cache_key = "page:" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
    cached = db.get_cache(cache_key)
    if cached is not None:
        return cached

    try:
        final_url, _, raw = await async_fetch_public_bytes(
            url,
            max_bytes=2_500_000,
            allowed_prefixes=("text/html", "text/plain"),
            timeout=10.0,
        )
    except Exception as exc:
        return {"url": url, "title": "", "published_at": "", "excerpt": "", "error": str(exc)}

    soup = BeautifulSoup(raw, "html.parser")
    published = _extract_published_date(soup)
    title = soup.title.get_text(" ", strip=True)[:200] if soup.title else ""

    for tag in soup.select("script,style,header,footer,nav,aside,form,noscript,iframe"):
        tag.decompose()

    container = soup.find("article") or soup.find("main") or soup.body or soup
    paragraphs = [
        re.sub(r"\s+", " ", p.get_text(" ", strip=True))
        for p in container.find_all(["p", "h1", "h2", "h3", "li"])
    ]
    paragraphs = [p for p in paragraphs if len(p) >= 25]

    if keywords and paragraphs:
        lower_kw = [k.lower() for k in keywords if len(k) > 2]
        scored = sorted(
            enumerate(paragraphs),
            key=lambda pair: (
                -sum(1 for kw in lower_kw if kw in pair[1].lower()),
                pair[0],
            ),
        )
        chosen: list[str] = []
        total = 0
        for _, para in scored:
            if total + len(para) > max_chars:
                continue
            chosen.append(para)
            total += len(para) + 2
        excerpt = "\n".join(chosen)
    else:
        excerpt = "\n".join(paragraphs)[:max_chars]

    if not excerpt:
        excerpt = re.sub(r"\s+", " ", container.get_text(" ", strip=True))[:max_chars]

    result = {
        "url": final_url,
        "title": title,
        "published_at": published,
        "excerpt": excerpt,
        "error": "",
    }
    db.set_cache(cache_key, result)
    return result

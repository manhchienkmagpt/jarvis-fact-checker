from __future__ import annotations

import asyncio
import hashlib
import re
from urllib.parse import quote_plus, urlsplit
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup
from defusedxml import ElementTree as DefusedET

from app.db.database import db, domain_credibility
from app.schemas.models import Citation
from app.security import SSRFError, async_fetch_public_bytes

_ddg_sem = asyncio.Semaphore(2)


def _cache_key(prefix: str, text: str) -> str:
    return f"{prefix}:{hashlib.sha256(text.encode('utf-8')).hexdigest()[:24]}"


def _looks_vietnamese(query: str) -> bool:
    return bool(re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", query.lower()))


async def search_google_news_rss(query: str, max_results: int = 5) -> list[dict]:
    clean_q = query.strip()[:200]
    if not clean_q:
        return []
    key = _cache_key("gnews", clean_q)
    cached = db.get_cache(key)
    if cached is not None:
        return cached[:max_results]

    if _looks_vietnamese(clean_q):
        rss_url = f"https://news.google.com/rss/search?q={quote_plus(clean_q)}&hl=vi&gl=VN&ceid=VN:vi"
    else:
        rss_url = f"https://news.google.com/rss/search?q={quote_plus(clean_q)}&hl=en-US&gl=US&ceid=US:en"

    try:
        _, _, raw = await async_fetch_public_bytes(
            rss_url,
            max_bytes=1_500_000,
            allowed_prefixes=("application/xml", "text/xml", "application/rss+xml", "text/html"),
            timeout=10.0,
        )
        root = DefusedET.fromstring(raw)
    except Exception:
        return []

    results: list[dict] = []
    for item in root.findall(".//item")[: max_results + 2]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        desc_html = item.findtext("description") or ""
        snippet = BeautifulSoup(desc_html, "html.parser").get_text(" ", strip=True)[:280]
        source_el = item.find("source")
        source_url = source_el.attrib.get("url", "") if isinstance(source_el, ET.Element) else ""
        domain_target = source_url or link
        domain, tier = domain_credibility.classify(domain_target)
        if not title or not link.startswith(("http://", "https://")) or "." not in domain:
            continue
        results.append(
            {
                "title": title,
                "url": link,
                "domain": domain,
                "tier": tier,
                "published_at": pub_date,
                "snippet": snippet,
                "engine": "google_news",
            }
        )
    db.set_cache(key, results)
    return results[:max_results]


async def search_wikipedia(query: str, max_results: int = 3) -> list[dict]:
    clean_q = query.strip()[:160]
    if not clean_q:
        return []
    lang = "vi" if _looks_vietnamese(clean_q) else "en"
    key = _cache_key(f"wiki_{lang}", clean_q)
    cached = db.get_cache(key)
    if cached is not None:
        return cached[:max_results]

    api_url = (
        f"https://{lang}.wikipedia.org/w/api.php"
        f"?action=query&list=search&srsearch={quote_plus(clean_q)}&format=json&srlimit={max_results}"
    )
    try:
        _, _, raw = await async_fetch_public_bytes(
            api_url,
            max_bytes=500_000,
            allowed_prefixes=("application/json", "text/plain"),
            timeout=8.0,
        )
        import json

        data = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return []

    items = data.get("query", {}).get("search", [])
    results: list[dict] = []
    for item in items[:max_results]:
        title = item.get("title", "").strip()
        if not title:
            continue
        snippet = BeautifulSoup(item.get("snippet", ""), "html.parser").get_text(" ", strip=True)
        page_url = f"https://{lang}.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
        results.append(
            {
                "title": f"{title} — Wikipedia ({lang.upper()})",
                "url": page_url,
                "domain": f"{lang}.wikipedia.org",
                "tier": 2,
                "published_at": item.get("timestamp", "")[:10],
                "snippet": snippet[:280],
                "engine": "wikipedia",
            }
        )
    db.set_cache(key, results)
    return results


def _ddg_sync(query: str, max_results: int) -> list[dict]:
    from ddgs import DDGS

    with DDGS() as ddgs:
        return list(ddgs.text(query, max_results=max_results))


async def search_ddg(query: str, max_results: int = 5) -> list[dict]:
    clean_q = query.strip()[:200]
    if not clean_q:
        return []
    key = _cache_key("ddg", clean_q)
    cached = db.get_cache(key)
    if cached is not None:
        return cached[:max_results]

    results: list[dict] = []
    async with _ddg_sem:
        for attempt in range(2):
            try:
                raw_items = await asyncio.to_thread(_ddg_sync, clean_q, max_results)
                for item in raw_items:
                    href = (item.get("href") or item.get("link") or "").strip()
                    title = (item.get("title") or "").strip()
                    body = (item.get("body") or item.get("snippet") or "").strip()
                    host = urlsplit(href).hostname or ""
                    if not href.startswith(("http://", "https://")) or "." not in host or not title:
                        continue
                    domain, tier = domain_credibility.classify(href)
                    results.append(
                        {
                            "title": title,
                            "url": href,
                            "domain": domain,
                            "tier": tier,
                            "published_at": "",
                            "snippet": body[:300],
                            "engine": "ddg",
                        }
                    )
                break
            except Exception:
                if attempt == 0:
                    await asyncio.sleep(1.0)
    if results:
        db.set_cache(key, results)
    return results[:max_results]


async def check_wayback_earliest(url: str) -> dict | None:
    if not url or not url.startswith(("http://", "https://")):
        return None
    key = _cache_key("wayback", url)
    cached = db.get_cache(key)
    if cached is not None:
        return cached or None

    api_url = (
        "https://web.archive.org/cdx/search/cdx"
        f"?url={quote_plus(url)}&output=json&limit=3&fl=timestamp,original,statuscode&filter=statuscode:200"
    )
    try:
        _, _, raw = await async_fetch_public_bytes(
            api_url,
            max_bytes=200_000,
            allowed_prefixes=("application/json", "text/plain"),
            timeout=8.0,
        )
        import json

        rows = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(rows, list) and len(rows) > 1:
            ts, orig, _ = rows[1]
            date_fmt = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}" if len(ts) >= 8 else ts
            info = {
                "earliest_date": date_fmt,
                "archive_url": f"https://web.archive.org/web/{ts}/{orig}",
                "original_url": orig,
            }
            db.set_cache(key, info)
            return info
    except (SSRFError, Exception):
        pass
    db.set_cache(key, {}, ttl_hours=6)
    return None


async def search_multi_engine(
    query: str,
    *,
    include_wiki: bool = True,
    include_ddg: bool = True,
    max_results: int = 8,
) -> list[Citation]:
    tasks = [search_google_news_rss(query, max_results=5)]
    if include_wiki:
        tasks.append(search_wikipedia(query, max_results=2))
    if include_ddg:
        tasks.append(search_ddg(query, max_results=5))

    batches = await asyncio.gather(*tasks, return_exceptions=True)
    merged: list[dict] = []
    seen: set[str] = set()
    for batch in batches:
        if not isinstance(batch, list):
            continue
        for item in batch:
            norm_key = (
                (urlsplit(item["url"]).hostname or "") + urlsplit(item["url"]).path
            ).lower().rstrip("/")
            title_key = item["title"].lower()[:70]
            if norm_key in seen or title_key in seen:
                continue
            seen.add(norm_key)
            seen.add(title_key)
            merged.append(item)

    merged.sort(key=lambda x: (x.get("tier", 3), 0 if x.get("engine") == "google_news" else 1))
    citations: list[Citation] = []
    for idx, item in enumerate(merged[:max_results], start=1):
        citations.append(
            Citation(
                index=idx,
                title=item["title"],
                url=item["url"],
                domain=item["domain"],
                tier=item.get("tier", 3),
                published_at=item.get("published_at", ""),
                snippet=item.get("snippet", ""),
                engine=item.get("engine", "web"),
            )
        )
    return citations

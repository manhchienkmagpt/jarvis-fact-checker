from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.config import settings
from app.schemas.models import (
    Citation,
    ExtractedPost,
    StoredMessage,
    ThreadSummary,
)

TIERS_PATH = Path(__file__).resolve().parent / "domain_tiers.json"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


class DomainCredibility:
    def __init__(self, path: Path = TIERS_PATH):
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.tier_1 = tuple(raw.get("tier_1", []))
        self.tier_2 = tuple(raw.get("tier_2", []))
        self.tier_3 = tuple(raw.get("tier_3", []))

    def classify(self, url_or_domain: str) -> tuple[str, int]:
        host = urlsplit(url_or_domain).hostname or url_or_domain
        host = host.lower().removeprefix("www.")
        for suffix in self.tier_1:
            if host == suffix or host.endswith("." + suffix):
                return host, 1
        for suffix in self.tier_2:
            if host == suffix or host.endswith("." + suffix):
                return host, 2
        return host, 3


domain_credibility = DomainCredibility()


class JarvisDB:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or settings.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS chat_threads (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    platform TEXT NOT NULL DEFAULT 'web',
                    source_url TEXT NOT NULL DEFAULT '',
                    context_snapshot_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS pinned_contexts (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    post_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (thread_id) REFERENCES chat_threads(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    message_type TEXT NOT NULL DEFAULT 'text',
                    payload_json TEXT NOT NULL DEFAULT '{}',
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (thread_id) REFERENCES chat_threads(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS verifications (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT,
                    canonical_hash TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    verdict_label TEXT NOT NULL,
                    trust_score INTEGER NOT NULL,
                    verdict_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evidence_cache (
                    cache_key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_thread ON chat_messages(thread_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_pins_thread ON pinned_contexts(thread_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_verifications_hash ON verifications(canonical_hash, created_at);
                """
            )

    def ensure_thread(
        self,
        thread_id: str | None,
        *,
        title: str = "Cuộc trò chuyện mới",
        platform: str = "web",
        source_url: str = "",
        context: ExtractedPost | None = None,
    ) -> str:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            if thread_id:
                row = conn.execute(
                    "SELECT id FROM chat_threads WHERE id = ?", (thread_id,)
                ).fetchone()
                if row:
                    if context is not None:
                        conn.execute(
                            "UPDATE chat_threads SET context_snapshot_json = ?, platform = ?, source_url = ?, updated_at = ? WHERE id = ?",
                            (
                                context.model_dump_json(),
                                context.platform,
                                context.url,
                                now,
                                thread_id,
                            ),
                        )
                    else:
                        conn.execute(
                            "UPDATE chat_threads SET updated_at = ? WHERE id = ?",
                            (now, thread_id),
                        )
                    return thread_id
            new_id = thread_id or uuid.uuid4().hex[:16]
            ctx_json = context.model_dump_json() if context else "{}"
            conn.execute(
                """
                INSERT INTO chat_threads (id, title, platform, source_url, context_snapshot_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (new_id, title[:120], platform, source_url[:500], ctx_json, now, now),
            )
            return new_id

    def update_thread_title(self, thread_id: str, title: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE chat_threads SET title = ?, updated_at = ? WHERE id = ?",
                (title[:120], _now_iso(), thread_id),
            )

    def get_thread_context(self, thread_id: str) -> ExtractedPost | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT context_snapshot_json FROM chat_threads WHERE id = ?",
                (thread_id,),
            ).fetchone()
            if not row or not row["context_snapshot_json"] or row["context_snapshot_json"] == "{}":
                return None
            return ExtractedPost.model_validate_json(row["context_snapshot_json"])

    def list_threads(self, limit: int = 30) -> list[ThreadSummary]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT t.id, t.title, t.platform, t.source_url, t.updated_at,
                       (SELECT COUNT(*) FROM chat_messages m WHERE m.thread_id = t.id) AS message_count
                FROM chat_threads t
                ORDER BY t.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [ThreadSummary(**dict(r)) for r in rows]

    def delete_thread(self, thread_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM chat_threads WHERE id = ?", (thread_id,))
            return cur.rowcount > 0

    def add_message(
        self,
        thread_id: str,
        role: str,
        content: str,
        *,
        message_type: str = "text",
        payload: dict[str, Any] | None = None,
        citations: list[Citation] | None = None,
    ) -> StoredMessage:
        msg_id = uuid.uuid4().hex[:16]
        now = _now_iso()
        payload_data = payload or {}
        citations_data = [c.model_dump() for c in (citations or [])]
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, thread_id, role, content, message_type, payload_json, citations_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    thread_id,
                    role,
                    content,
                    message_type,
                    json.dumps(payload_data, ensure_ascii=False),
                    json.dumps(citations_data, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                "UPDATE chat_threads SET updated_at = ? WHERE id = ?", (now, thread_id)
            )
        return StoredMessage(
            id=msg_id,
            thread_id=thread_id,
            role=role,  # type: ignore[arg-type]
            content=content,
            message_type=message_type,  # type: ignore[arg-type]
            payload=payload_data,
            citations=citations or [],
            created_at=now,
        )

    def get_messages(self, thread_id: str, limit: int = 50) -> list[StoredMessage]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, thread_id, role, content, message_type, payload_json, citations_json, created_at
                FROM chat_messages
                WHERE thread_id = ?
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (thread_id, limit),
            ).fetchall()
            result: list[StoredMessage] = []
            for r in rows:
                cits = [Citation.model_validate(c) for c in json.loads(r["citations_json"] or "[]")]
                result.append(
                    StoredMessage(
                        id=r["id"],
                        thread_id=r["thread_id"],
                        role=r["role"],
                        content=r["content"],
                        message_type=r["message_type"],
                        payload=json.loads(r["payload_json"] or "{}"),
                        citations=cits,
                        created_at=r["created_at"],
                    )
                )
            return result

    def save_verification(
        self,
        *,
        verification_id: str,
        thread_id: str | None,
        canonical_hash: str,
        platform: str,
        source_url: str,
        verdict_label: str,
        trust_score: int,
        verdict_payload: dict[str, Any],
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verifications
                (id, thread_id, canonical_hash, platform, source_url, verdict_label, trust_score, verdict_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    verification_id,
                    thread_id,
                    canonical_hash,
                    platform,
                    source_url[:500],
                    verdict_label,
                    trust_score,
                    json.dumps(verdict_payload, ensure_ascii=False),
                    _now_iso(),
                ),
            )

    def get_cache(self, cache_key: str) -> Any | None:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value_json, expires_at FROM evidence_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            if not row:
                return None
            if row["expires_at"] < now:
                conn.execute("DELETE FROM evidence_cache WHERE cache_key = ?", (cache_key,))
                return None
            return json.loads(row["value_json"])

    def set_cache(self, cache_key: str, value: Any, ttl_hours: int | None = None) -> None:
        ttl = ttl_hours if ttl_hours is not None else settings.cache_ttl_hours
        expires = (datetime.now(UTC) + timedelta(hours=ttl)).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO evidence_cache (cache_key, value_json, expires_at)
                VALUES (?, ?, ?)
                """,
                (cache_key, json.dumps(value, ensure_ascii=False), expires),
            )


db = JarvisDB()

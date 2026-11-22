"""內建 Lite 記憶引擎：SQLite 索引 + 本地可審計 Markdown 檔案樹（100% 本地合規、零外部依賴）。"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .. import repo
from .base import MemoryItem


def _safe_segment(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+", "_", raw.strip())
    return cleaned.strip("_") or "default"


class LiteMemoryProvider:
    name = "lite"

    def __init__(self, conn: sqlite3.Connection, memory_dir: str | Path) -> None:
        self.conn = conn
        self.memory_dir = Path(memory_dir)

    def _write_markdown(self, namespace: str, key: str, content: str, metadata: dict[str, Any], updated_at: str) -> None:
        ns_dir = self.memory_dir / _safe_segment(namespace)
        ns_dir.mkdir(parents=True, exist_ok=True)
        md_path = ns_dir / f"{_safe_segment(key)}.md"
        meta_json = json.dumps(metadata, ensure_ascii=False)
        md_path.write_text(
            f"---\nnamespace: {namespace}\nkey: {key}\nupdated_at: {updated_at}\nmetadata: {meta_json}\n---\n\n{content.strip()}\n",
            encoding="utf-8",
        )

    def remember(
        self,
        namespace: str,
        key: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryItem:
        meta = metadata or {}
        now_str = repo.to_db(repo.now_utc())
        with self.conn:
            self.conn.execute(
                """INSERT INTO memory_entry (namespace, key, content, metadata_json, updated_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(namespace, key) DO UPDATE SET
                     content = excluded.content,
                     metadata_json = excluded.metadata_json,
                     updated_at = excluded.updated_at""",
                (namespace, key, content, json.dumps(meta, ensure_ascii=False), now_str),
            )
        self._write_markdown(namespace, key, content, meta, now_str)
        return MemoryItem(
            namespace=namespace,
            key=key,
            content=content,
            metadata=meta,
            updated_at=now_str,
            provider=self.name,
        )

    def _row_to_item(self, row: sqlite3.Row) -> MemoryItem:
        return MemoryItem(
            namespace=row["namespace"],
            key=row["key"],
            content=row["content"],
            metadata=json.loads(row["metadata_json"] or "{}"),
            updated_at=row["updated_at"],
            provider=self.name,
        )

    def list_all(self, namespace: str | None = None, limit: int = 50) -> list[MemoryItem]:
        if namespace:
            rows = self.conn.execute(
                "SELECT * FROM memory_entry WHERE namespace = ? ORDER BY updated_at DESC LIMIT ?",
                (namespace, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM memory_entry ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def recall(self, query: str, namespace: str | None = None, limit: int = 8) -> list[MemoryItem]:
        items = self.list_all(namespace=namespace, limit=200)
        tokens = [t for t in re.split(r"[\s,，。、]+", query.strip().lower()) if t]
        if not tokens:
            return items[:limit]

        scored: list[tuple[int, MemoryItem]] = []
        for item in items:
            haystack = f"{item.namespace} {item.key} {item.content} {json.dumps(item.metadata, ensure_ascii=False)}".lower()
            score = sum(2 if t in item.key.lower() else 1 for t in tokens if t in haystack)
            if score > 0:
                scored.append((score, item))
        scored.sort(key=lambda pair: (pair[0], pair[1].updated_at), reverse=True)
        return [item for _, item in scored[:limit]]

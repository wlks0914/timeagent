"""內建 Lite 記憶引擎：SQLite 索引 + 本地可審計 Markdown 檔案樹（100% 本地合規、零外部依賴）。"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

from .. import repo
from .base import MemoryItem

_BM25_K1 = 1.5
_BM25_B = 0.75
_KEY_NAMESPACE_TF_BOOST = 1.6
_ASCII_TOKEN_WEIGHT = 1.5
_CJK_2GRAM_WEIGHT = 1.0
_CJK_3GRAM_WEIGHT = 1.4
_CJK_1CHAR_WEIGHT = 1.0

_ASCII_RE = re.compile(r"[a-z0-9_.\-/:+]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
_HHMM_RE = re.compile(r"(\d{1,2}):(\d{2})")
_NUM_UNIT_RE = re.compile(r"^(\d+(?:\.\d+)?)([a-z]+)$")
_QUERY_FILLER_RE = re.compile(
    r"(?:今天是|為什麼|可以嗎|是多少|是什麼|有哪些|哪幾個|"
    r"請問|如果|現在|目前|什麼|哪裡|哪些|哪幾|哪種|哪兩項|哪一天|怎麼|如何|是否)"
)


def _expand_ascii_token(tok: str) -> list[str]:
    """Expand an ASCII/number/time token into normalized lookup variants."""
    variants: dict[str, None] = {tok: None}
    if tok.startswith((".", "+")) and len(tok) > 1:
        variants[tok[1:]] = None

    # Expand HH:MM time expressions into padded and unpadded hour variants
    for hm in _HHMM_RE.finditer(tok):
        hh_val = int(hm.group(1))
        mm_val = int(hm.group(2))
        if 0 <= hh_val <= 23 and 0 <= mm_val <= 59:
            for variant in (hm.group(0), hm.group(1), str(hh_val), f"{hh_val:02d}"):
                variants[variant] = None

    # Split underscore keys and hyphenated alphabetic identifiers without fragmenting YYYY-MM-DD dates
    candidates = [tok]
    if "_" in tok:
        candidates.extend(tok.split("_"))
    if "-" in tok and any("a" <= ch <= "z" for ch in tok):
        candidates.extend(tok.split("-"))

    for part in candidates:
        if not part or not any(ch.isalnum() for ch in part):
            continue
        variants[part] = None
        # Split number+unit pairs (e.g., 35ms -> 35ms, 35, ms)
        nu = _NUM_UNIT_RE.fullmatch(part)
        if nu:
            variants[nu.group(1)] = None
            variants[nu.group(2)] = None

    return list(variants)


def _tokenize_hybrid(text: str, *, is_query: bool = False) -> list[tuple[str, float]]:
    """Tokenize text into weighted ASCII/number/time tokens and CJK n-grams."""
    norm = unicodedata.normalize("NFKC", text or "").lower()
    tokens: list[tuple[str, float]] = []

    # Extract ASCII/number/time/identifier tokens while preserving :, ., -, /, +
    for match in _ASCII_RE.finditer(norm):
        tok = match.group(0).rstrip(":.-/+").lstrip(":-/")
        if tok and any(ch.isalnum() for ch in tok):
            for variant in _expand_ascii_token(tok):
                tokens.append((variant, _ASCII_TOKEN_WEIGHT))

    # Strip conversational/interrogative Chinese filler from queries before CJK n-gramming
    cjk_source = _QUERY_FILLER_RE.sub(" ", norm) if is_query else norm
    for match in _CJK_RE.finditer(cjk_source):
        run = match.group(0)
        run_len = len(run)
        if run_len == 1:
            tokens.append((run, _CJK_1CHAR_WEIGHT))
        else:
            for i in range(run_len - 1):
                tokens.append((run[i : i + 2], _CJK_2GRAM_WEIGHT))
            for i in range(run_len - 2):
                tokens.append((run[i : i + 3], _CJK_3GRAM_WEIGHT))

    return tokens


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
        items = self.list_all(namespace=namespace, limit=2000)
        if limit <= 0 or not items:
            return []

        q_tokens = _tokenize_hybrid(query, is_query=True)
        if not q_tokens:
            return items[:limit]

        # Build per-document term frequencies with a 1.6x boost for namespace/key matches
        doc_tfs: list[dict[str, float]] = []
        doc_lens: list[float] = []
        df: dict[str, int] = {}
        for item in items:
            tf: dict[str, float] = {}
            for header_part in (item.namespace, item.key):
                for tok, _ in _tokenize_hybrid(header_part, is_query=False):
                    tf[tok] = tf.get(tok, 0.0) + _KEY_NAMESPACE_TF_BOOST

            meta_text = json.dumps(item.metadata, ensure_ascii=False) if item.metadata else ""
            for body_part in (item.content, meta_text):
                if not body_part:
                    continue
                for tok, _ in _tokenize_hybrid(body_part, is_query=False):
                    tf[tok] = tf.get(tok, 0.0) + 1.0

            for tok in tf:
                df[tok] = df.get(tok, 0) + 1
            doc_tfs.append(tf)
            doc_lens.append(sum(tf.values()))

        n_docs = len(items)
        avgdl = max(sum(doc_lens) / n_docs, 1.0)
        idf_cache = {
            tok: math.log(1.0 + (n_docs - df[tok] + 0.5) / (df[tok] + 0.5))
            for tok, _ in q_tokens
            if tok in df
        }

        scored: list[tuple[float, MemoryItem]] = []
        for idx, item in enumerate(items):
            tf = doc_tfs[idx]
            dl = doc_lens[idx]
            length_norm = 1.0 - _BM25_B + _BM25_B * (dl / avgdl)
            score = 0.0
            for tok, weight in q_tokens:
                freq = tf.get(tok, 0.0)
                if freq <= 0.0:
                    continue
                idf = idf_cache[tok]
                denom = freq + _BM25_K1 * length_norm
                score += weight * idf * (freq * (_BM25_K1 + 1.0)) / denom
            if score > 0.0:
                scored.append((round(score, 6), item))

        scored.sort(key=lambda pair: (pair[0], pair[1].updated_at), reverse=True)
        return [item for _, item in scored[:limit]]

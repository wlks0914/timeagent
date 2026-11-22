"""輸入解析服務：API 與 MCP 共用。只產生草稿與 ingest_job，不寫入行程。"""
import json
import sqlite3
from dataclasses import asdict
from datetime import datetime

from .. import crypto, repo
from ..config import settings
from . import azure_client
from .validate import to_candidates


def create_job(conn: sqlite3.Connection, kind: str, *, text: str | None = None,
               image: bytes | None = None, mime: str = "image/png") -> dict:
    categories = [c.name for c in repo.load_categories(conn).values()]
    drafts, model_id, latency = azure_client.extract(
        conn, crypto.decrypt, today=datetime.now(settings.tz).date(), tz_name=settings.timezone,
        categories=categories, text=text, image=image, mime=mime,
    )
    candidates = to_candidates(drafts, settings.tz)
    status = "draft" if all(c.ready for c in candidates) else "needs_info"
    question = next((c.question for c in candidates if c.question), None)
    with conn:
        job_id = conn.execute(
            """INSERT INTO ingest_job (input_kind, model_id, status, result_json, question, latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (kind, model_id, status, json.dumps(drafts, ensure_ascii=False), question, latency,
             repo.to_db(repo.now_utc())),
        ).lastrowid
    return {
        "job_id": job_id, "status": status, "question": question,
        "candidates": [asdict(c) | {"ready": c.ready, "low_confidence": c.low_confidence} for c in candidates],
    }

"""外部狀態（天氣、公車、路況、健康）：抓不到或資料太舊 → 標 unknown，重排照常、不做假設（驗收 17）。"""
import json
import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta

from . import repo

STALE_AFTER = timedelta(hours=2)
SOURCE_STALE_AFTER = {"health": timedelta(hours=16)}


def record_payload(
    conn: sqlite3.Connection,
    source: str,
    payload: dict,
    now: datetime,
    status: str = "ok",
) -> str:
    with conn:
        conn.execute(
            "INSERT INTO external_status (source, status, payload_json, fetched_at) VALUES (?, ?, ?, ?)",
            (source, status, json.dumps(payload, ensure_ascii=False), repo.to_db(now)),
        )
    return status


def record(conn: sqlite3.Connection, source: str, fetch: Callable[[], dict], now: datetime) -> str:
    try:
        payload, status = fetch(), "ok"
    except Exception as exc:  # 來源掛掉不影響排程
        payload, status = {"error": type(exc).__name__, "detail": str(exc)}, "unknown"
    return record_payload(conn, source, payload, now, status=status)


def latest_context(conn: sqlite3.Connection, now: datetime) -> dict:
    rows = conn.execute(
        """SELECT source, status, payload_json, fetched_at FROM external_status
           WHERE id IN (SELECT MAX(id) FROM external_status GROUP BY source)"""
    )
    context = {}
    for r in rows:
        stale_limit = SOURCE_STALE_AFTER.get(r["source"], STALE_AFTER)
        stale = now - repo.from_db(r["fetched_at"]) > stale_limit
        status = "unknown" if stale else r["status"]
        context[r["source"]] = {**json.loads(r["payload_json"] or "{}"), "status": status, "fetched_at": r["fetched_at"]}
    return context

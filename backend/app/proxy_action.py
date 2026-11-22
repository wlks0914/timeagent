"""代操作（例如掛號）：先建立待確認的動作，使用者確認後才可以執行（驗收 14）。

預設是不執行：時限內沒確認就自動作廢。
"""
import json
import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta

from . import repo


class NotConfirmed(Exception):
    pass


def request(conn: sqlite3.Connection, *, kind: str, target: str, payload: dict,
            now: datetime, confirm_minutes: int = 5) -> int:
    with conn:
        cur = conn.execute(
            """INSERT INTO proxy_action (kind, target, payload_json, expires_at, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (kind, target, json.dumps(payload, ensure_ascii=False),
             repo.to_db(now + timedelta(minutes=confirm_minutes)), repo.to_db(now)),
        )
    return cur.lastrowid


def confirm(conn: sqlite3.Connection, action_id: int, now: datetime) -> str:
    row = conn.execute("SELECT * FROM proxy_action WHERE id = ?", (action_id,)).fetchone()
    if row["status"] != "pending":
        return row["status"]
    with conn:
        if now >= repo.from_db(row["expires_at"]):
            conn.execute("UPDATE proxy_action SET status = 'expired' WHERE id = ?", (action_id,))
            return "expired"
        conn.execute("UPDATE proxy_action SET status = 'confirmed', confirmed_at = ? WHERE id = ?",
                     (repo.to_db(now), action_id))
    return "confirmed"


def execute(conn: sqlite3.Connection, action_id: int, executor: Callable[[dict], None]) -> None:
    row = conn.execute("SELECT * FROM proxy_action WHERE id = ?", (action_id,)).fetchone()
    if row["status"] != "confirmed":
        raise NotConfirmed(f"代操作 #{action_id} 狀態是 {row['status']}，未確認不得執行")
    try:
        executor(json.loads(row["payload_json"]))
    except Exception:
        with conn:
            conn.execute("UPDATE proxy_action SET status = 'failed' WHERE id = ?", (action_id,))
        raise
    with conn:
        conn.execute("UPDATE proxy_action SET status = 'executed' WHERE id = ?", (action_id,))


def expire_pending(conn: sqlite3.Connection, now: datetime) -> int:
    with conn:
        cur = conn.execute(
            "UPDATE proxy_action SET status = 'expired' WHERE status = 'pending' AND expires_at <= ?",
            (repo.to_db(now),),
        )
    return cur.rowcount

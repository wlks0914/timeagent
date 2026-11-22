"""git 式快照：每次重排前存一份；恢復本身也是一筆新快照，所以可以再撤銷（驗收 13、20）。"""
import json
import sqlite3
from datetime import datetime, timedelta

from . import repo

EVENT_COLUMNS = ["id", "category_id", "source_id", "ingest_job_id", "external_uid", "title",
                 "location", "start_at", "end_at", "pinned", "status", "updated_at"]


def take(conn: sqlite3.Connection, kind: str, message: str, restored_from: int | None = None) -> int:
    """不自己 commit，交給呼叫端的交易。"""
    rows = conn.execute(f"SELECT {', '.join(EVENT_COLUMNS)} FROM event ORDER BY id").fetchall()
    payload = json.dumps([dict(r) for r in rows], ensure_ascii=False)
    parent = conn.execute("SELECT MAX(id) FROM snapshot").fetchone()[0]
    cur = conn.execute(
        """INSERT INTO snapshot (parent_id, kind, message, restored_from, payload, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (parent, kind, message, restored_from, payload, repo.to_db(repo.now_utc())),
    )
    return cur.lastrowid


def restore(conn: sqlite3.Connection, snapshot_id: int) -> dict:
    """把快照裡的行程寫回去。快照之後才新增的行程保留不動（系統不刪行程）。"""
    row = conn.execute("SELECT payload FROM snapshot WHERE id = ?", (snapshot_id,)).fetchone()
    if row is None:
        raise KeyError(f"找不到快照 #{snapshot_id}")
    saved = json.loads(row["payload"])
    cols = ", ".join(EVENT_COLUMNS)
    marks = ", ".join("?" for _ in EVENT_COLUMNS)
    updates = ", ".join(f"{c} = excluded.{c}" for c in EVENT_COLUMNS if c != "id")
    with conn:
        undo_to = take(conn, "manual", f"恢復到 #{snapshot_id} 前自動存檔")
        for ev in saved:
            conn.execute(
                f"INSERT INTO event ({cols}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {updates}",
                [ev[c] for c in EVENT_COLUMNS],
            )
        saved_ids = {ev["id"] for ev in saved}
        kept = [r[0] for r in conn.execute("SELECT id FROM event") if r[0] not in saved_ids]
        new_id = take(conn, "restore", f"恢復到 #{snapshot_id}", restored_from=snapshot_id)
    return {"snapshot_id": new_id, "undo_to": undo_to, "kept_newer_event_ids": kept}


def prune(conn: sqlite3.Connection, now: datetime, keep_days: int = 30) -> int:
    """保留最近 keep_days 天；最新一筆永遠保留。"""
    cutoff = repo.to_db(now - timedelta(days=keep_days))
    with conn:
        cur = conn.execute(
            "DELETE FROM snapshot WHERE created_at < ? AND id <> (SELECT MAX(id) FROM snapshot)",
            (cutoff,),
        )
    return cur.rowcount

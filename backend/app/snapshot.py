"""git 式快照：每次重排前存一份；恢復本身也是一筆新快照，所以可以再撤銷（驗收 13、20）。"""
import json
import sqlite3
from datetime import datetime, timedelta

from . import repo

EVENT_COLUMNS = ["id", "category_id", "source_id", "ingest_job_id", "external_uid", "title",
                 "location", "start_at", "end_at", "pinned", "status", "updated_at"]
EVENT_META_COLUMNS = ["event_id", "energy_level", "is_outdoor", "project_task_id"]
PROJECT_TASK_COLUMNS = ["id", "status", "scheduled_event_id"]


def take(conn: sqlite3.Connection, kind: str, message: str, restored_from: int | None = None) -> int:
    """不自己 commit，交給呼叫端的交易。"""
    rows = conn.execute(f"SELECT {', '.join(EVENT_COLUMNS)} FROM event ORDER BY id").fetchall()
    meta_rows = conn.execute(
        f"SELECT {', '.join(EVENT_META_COLUMNS)} FROM event_meta ORDER BY event_id"
    ).fetchall()
    task_rows = conn.execute(
        f"SELECT {', '.join(PROJECT_TASK_COLUMNS)} FROM project_task ORDER BY id"
    ).fetchall()
    payload = json.dumps(
        {
            "version": 2,
            "events": [dict(r) for r in rows],
            "event_meta": [dict(r) for r in meta_rows],
            "project_tasks": [dict(r) for r in task_rows],
        },
        ensure_ascii=False,
    )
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
    raw = json.loads(row["payload"])
    if isinstance(raw, list):
        saved_events = raw
        saved_meta = None
        saved_tasks = None
    elif isinstance(raw, dict):
        saved_events = raw["events"]
        saved_meta = raw.get("event_meta")
        saved_tasks = raw.get("project_tasks")
    else:
        raise ValueError(f"Unsupported snapshot payload format for #{snapshot_id}")

    cols = ", ".join(EVENT_COLUMNS)
    marks = ", ".join("?" for _ in EVENT_COLUMNS)
    updates = ", ".join(f"{c} = excluded.{c}" for c in EVENT_COLUMNS if c != "id")

    meta_cols = ", ".join(EVENT_META_COLUMNS)
    meta_marks = ", ".join("?" for _ in EVENT_META_COLUMNS)
    meta_updates = ", ".join(f"{c} = excluded.{c}" for c in EVENT_META_COLUMNS if c != "event_id")

    with conn:
        # Capture full current events, event_meta, and project_tasks before rollback.
        undo_to = take(conn, "manual", f"恢復到 #{snapshot_id} 前自動存檔")
        for ev in saved_events:
            conn.execute(
                f"INSERT INTO event ({cols}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {updates}",
                [ev[c] for c in EVENT_COLUMNS],
            )
        saved_ids = {ev["id"] for ev in saved_events}

        if saved_meta is not None:
            for meta in saved_meta:
                if meta["event_id"] in saved_ids:
                    conn.execute(
                        f"INSERT INTO event_meta ({meta_cols}) VALUES ({meta_marks}) "
                        f"ON CONFLICT(event_id) DO UPDATE SET {meta_updates}",
                        [meta[c] for c in EVENT_META_COLUMNS],
                    )

        # Delete only unpinned solver-generated project events added after the snapshot
        # so re-running the solver never leaves orphaned or duplicate project events.
        # Keep all user-created, personal, and pinned newer events untouched.
        solver_rows = conn.execute(
            """SELECT e.id
               FROM event e
               JOIN event_meta m ON m.event_id = e.id
               WHERE e.pinned = 0 AND m.project_task_id IS NOT NULL"""
        ).fetchall()
        delete_ids = [r[0] for r in solver_rows if r[0] not in saved_ids]
        if delete_ids:
            placeholders = ", ".join("?" for _ in delete_ids)
            conn.execute(f"DELETE FROM event WHERE id IN ({placeholders})", delete_ids)

        kept = sorted(r[0] for r in conn.execute("SELECT id FROM event") if r[0] not in saved_ids)

        if saved_tasks is not None:
            existing_event_ids = {r[0] for r in conn.execute("SELECT id FROM event")}
            for task in saved_tasks:
                sched_eid = task.get("scheduled_event_id")
                if sched_eid is not None:
                    sched_eid = int(sched_eid)
                    if sched_eid not in existing_event_ids:
                        sched_eid = None
                conn.execute(
                    "UPDATE project_task SET status = ?, scheduled_event_id = ? WHERE id = ?",
                    (task["status"], sched_eid, task["id"]),
                )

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

"""資料存取：資料表列 ↔ 領域模型。寫進資料庫前一律轉成 UTC。"""
import sqlite3
from datetime import datetime, timezone

from .models import Category, Event, Todo


def to_db(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def from_db(value: str) -> datetime:
    return datetime.fromisoformat(value)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _event(row: sqlite3.Row) -> Event:
    return Event(
        id=row["id"], category_id=row["category_id"], title=row["title"],
        start_at=from_db(row["start_at"]), end_at=from_db(row["end_at"]),
        location=row["location"], pinned=bool(row["pinned"]), status=row["status"],
    )


def load_categories(conn: sqlite3.Connection) -> dict[int, Category]:
    rows = conn.execute("SELECT * FROM category").fetchall()
    return {
        r["id"]: Category(id=r["id"], name=r["name"], color=r["color"],
                          pinned=bool(r["pinned"]), allow_reschedule=bool(r["allow_reschedule"]))
        for r in rows
    }


def load_events(conn: sqlite3.Connection, start: datetime | None = None,
                end: datetime | None = None) -> list[Event]:
    sql, args = "SELECT * FROM event", []
    if start is not None and end is not None:
        sql += " WHERE end_at > ? AND start_at < ?"
        args = [to_db(start), to_db(end)]
    return [_event(r) for r in conn.execute(sql + " ORDER BY start_at", args)]


def load_todos(conn: sqlite3.Connection, category_id: int) -> list[Todo]:
    rows = conn.execute("SELECT * FROM todo WHERE category_id = ? ORDER BY remind_at", (category_id,))
    return [
        Todo(id=r["id"], category_id=r["category_id"], title=r["title"],
             remind_at=from_db(r["remind_at"]) if r["remind_at"] else None, done=bool(r["done"]))
        for r in rows
    ]


def insert_category(conn: sqlite3.Connection, name: str, *, color: str = "#4C78A8",
                    pinned: bool = False, allow_reschedule: bool = False) -> int:
    cur = conn.execute(
        "INSERT INTO category (name, color, pinned, allow_reschedule, created_at) VALUES (?, ?, ?, ?, ?)",
        (name, color, int(pinned), int(allow_reschedule), to_db(now_utc())),
    )
    return cur.lastrowid


def insert_event(conn: sqlite3.Connection, *, category_id: int, title: str, start_at: datetime,
                 end_at: datetime, location: str | None = None, pinned: bool = False,
                 source_id: int | None = None, external_uid: str | None = None,
                 ingest_job_id: int | None = None) -> int:
    cur = conn.execute(
        """INSERT INTO event (category_id, source_id, ingest_job_id, external_uid, title, location,
                              start_at, end_at, pinned, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (category_id, source_id, ingest_job_id, external_uid, title, location,
         to_db(start_at), to_db(end_at), int(pinned), to_db(now_utc())),
    )
    return cur.lastrowid


def insert_todo(conn: sqlite3.Connection, *, category_id: int, title: str,
                remind_at: datetime | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO todo (category_id, title, remind_at, created_at) VALUES (?, ?, ?, ?)",
        (category_id, title, to_db(remind_at) if remind_at else None, to_db(now_utc())),
    )
    return cur.lastrowid


def move_event(conn: sqlite3.Connection, event_id: int, start_at: datetime, end_at: datetime) -> None:
    conn.execute(
        "UPDATE event SET start_at = ?, end_at = ?, status = 'active', updated_at = ? WHERE id = ?",
        (to_db(start_at), to_db(end_at), to_db(now_utc()), event_id),
    )


def mark_conflict(conn: sqlite3.Connection, event_id: int) -> None:
    conn.execute("UPDATE event SET status = 'conflict', updated_at = ? WHERE id = ?",
                 (to_db(now_utc()), event_id))

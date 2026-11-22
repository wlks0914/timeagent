"""好友三級共享。好友的實例帶 token 來查，我的實例依權限即時算出能給的內容。

- 家人：分享的類型；被允許的類型可以看細項。
- 好友：分享的類型，只看得到類型。
- 限時好友：預設不分享；到期直接刪掉好友紀錄（驗收 16）。
- todo 永遠不分享：build_view 根本不接收 todo（驗收 15）。
"""
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta

from . import repo
from .models import Category, Event


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def add_friend(conn: sqlite3.Connection, *, display_name: str, tier: str, instance_url: str,
               outbound_token_enc: bytes, now: datetime, expires_at: datetime | None = None) -> tuple[int, str]:
    """回傳 (friend_id, 給對方的 token)。token 只出現這一次（做成 QR code），資料庫只存雜湊。"""
    token = secrets.token_urlsafe(32)
    cur = conn.execute(
        """INSERT INTO friend (display_name, tier, instance_url, inbound_token_hash,
                               outbound_token_enc, expires_at, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (display_name, tier, instance_url, hash_token(token), outbound_token_enc,
         repo.to_db(expires_at) if expires_at else None, repo.to_db(now)),
    )
    return cur.lastrowid, token


def set_rule(conn: sqlite3.Connection, friend_id: int, category_id: int, show_detail: bool = False) -> None:
    tier = conn.execute("SELECT tier FROM friend WHERE id = ?", (friend_id,)).fetchone()["tier"]
    if show_detail and tier != "family":
        raise ValueError("只有家人可以開放細項")
    conn.execute(
        """INSERT INTO share_rule (friend_id, category_id, show_detail) VALUES (?, ?, ?)
           ON CONFLICT(friend_id, category_id) DO UPDATE SET show_detail = excluded.show_detail""",
        (friend_id, category_id, int(show_detail)),
    )


def find_friend(conn: sqlite3.Connection, token: str, now: datetime) -> sqlite3.Row | None:
    row = conn.execute("SELECT * FROM friend WHERE inbound_token_hash = ?", (hash_token(token),)).fetchone()
    if row is None:
        return None
    if row["expires_at"] and repo.from_db(row["expires_at"]) <= now:
        return None
    return row


def load_rules(conn: sqlite3.Connection, friend_id: int) -> dict[int, bool]:
    rows = conn.execute("SELECT category_id, show_detail FROM share_rule WHERE friend_id = ?", (friend_id,))
    return {r["category_id"]: bool(r["show_detail"]) for r in rows}


def build_view(tier: str, rules: dict[int, bool], events: list[Event],
               categories: dict[int, Category]) -> list[dict]:
    view = []
    for e in events:
        if e.category_id not in rules:
            continue
        item = {"start": repo.to_db(e.start_at), "end": repo.to_db(e.end_at),
                "category": categories[e.category_id].name}
        if tier == "family" and rules[e.category_id]:
            item["title"] = e.title
        view.append(item)
    return view


def expire_friends(conn: sqlite3.Connection, now: datetime) -> list[str]:
    """限時好友到期 → 整筆刪除；share_rule、共享行程參與紀錄跟著 CASCADE 刪掉。"""
    with conn:
        rows = conn.execute(
            "SELECT id, display_name FROM friend WHERE tier = 'temporary' AND expires_at <= ?",
            (repo.to_db(now),),
        ).fetchall()
        conn.executemany("DELETE FROM friend WHERE id = ?", [(r["id"],) for r in rows])
    return [r["display_name"] for r in rows]


def expiring_soon(conn: sqlite3.Connection, now: datetime, hours: int = 24) -> list[sqlite3.Row]:
    """到期前 24 小時提醒雙方（待確認第 10 條）；每位好友只提醒一次。"""
    return conn.execute(
        """SELECT * FROM friend WHERE tier = 'temporary' AND expiry_reminded_at IS NULL
           AND expires_at > ? AND expires_at <= ?""",
        (repo.to_db(now), repo.to_db(now + timedelta(hours=hours))),
    ).fetchall()


def mark_expiry_reminded(conn: sqlite3.Connection, friend_id: int, now: datetime) -> None:
    with conn:
        conn.execute("UPDATE friend SET expiry_reminded_at = ? WHERE id = ?", (repo.to_db(now), friend_id))

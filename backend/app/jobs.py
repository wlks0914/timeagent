"""背景排程：每日重排、送出到期通知、限時好友到期、代操作逾時、快照清理。

用 APScheduler 跑在同一個容器裡，不需要另外架 cron。
"""
import json
import sqlite3
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from . import crypto, external, notify, proxy_action, repo, rescheduler, share, snapshot
from .config import settings
from .db import connect


def queue(conn: sqlite3.Connection, kind: str, body: str, send_at: datetime, *,
          event_id: int | None = None, todo_id: int | None = None) -> None:
    """排一則通知到每個啟用中的管道（使用者自選）。"""
    channels = conn.execute("SELECT id FROM notification_channel WHERE enabled = 1").fetchall()
    with conn:
        conn.executemany(
            """INSERT INTO notification (channel_id, todo_id, event_id, kind, body, send_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [(c["id"], todo_id, event_id, kind, body, repo.to_db(send_at)) for c in channels],
        )


def send_due(conn: sqlite3.Connection, now: datetime) -> int:
    rows = conn.execute(
        """SELECT n.id, n.body, c.kind, c.config_enc FROM notification n
           JOIN notification_channel c ON c.id = n.channel_id
           WHERE n.status = 'pending' AND n.send_at <= ?""",
        (repo.to_db(now),),
    ).fetchall()
    for r in rows:
        cfg = json.loads(crypto.decrypt(r["config_enc"]))
        try:
            if r["kind"] == "telegram":
                notify.send_telegram(cfg["bot_token"], cfg["chat_id"], r["body"])
            elif r["kind"] == "webpush":
                notify.send_webpush(cfg["subscription"], "時間管理入口", r["body"],
                                    cfg["vapid_private_key"], cfg["contact"])
            else:
                notify.send_hermes(cfg["webhook_url"], r["body"])
            status = "sent"
        except Exception:
            status = "failed"
        with conn:
            conn.execute("UPDATE notification SET status = ?, sent_at = ? WHERE id = ?",
                         (status, repo.to_db(now), r["id"]))
    return len(rows)


def _with_conn(fn):
    def run():
        conn = connect(settings.db_path)
        try:
            fn(conn, datetime.now(settings.tz))
        finally:
            conn.close()
    return run


def daily_reschedule(conn: sqlite3.Connection, now: datetime) -> None:
    result = rescheduler.run_daily(conn, settings.tz, now, external.latest_context(conn, now))
    for event_id in result["conflicts"]:
        queue(conn, "conflict", "有行程在可用時段內排不下，已標成衝突，請手動處理。", now, event_id=event_id)


def housekeeping(conn: sqlite3.Connection, now: datetime) -> None:
    for f in share.expiring_soon(conn, now):
        queue(conn, "friend_expiry", f"限時好友「{f['display_name']}」24 小時內到期，到期後好友關係會直接解除。", now)
        share.mark_expiry_reminded(conn, f["id"], now)
    share.expire_friends(conn, now)
    proxy_action.expire_pending(conn, now)
    send_due(conn, now)


def start() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone=settings.timezone)
    sched.add_job(_with_conn(daily_reschedule), "cron", hour=settings.reschedule_hour, minute=0)
    sched.add_job(_with_conn(housekeeping), "interval", minutes=1)
    sched.add_job(_with_conn(lambda c, n: snapshot.prune(c, n, settings.snapshot_keep_days)),
                  "cron", hour=3, minute=30)
    sched.start()
    return sched


def todo_reminder(conn: sqlite3.Connection, todo_id: int, title: str, remind_at: datetime) -> None:
    """建立或修改 todo 時呼叫：在提示時間推播（驗收 18）。"""
    queue(conn, "todo_remind", f"提醒：{title}", remind_at, todo_id=todo_id)

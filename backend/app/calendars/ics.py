"""ICS 匯入（檔案或訂閱網址都走這裡；Apple 行事曆、Google 私人 iCal 網址也能用）。

- 重複行程（RRULE）用 recurring_ical_events 展開成單筆。
- 用 (source_id, UID+開始時間) 去重：重複匯入只更新，不重複建立。
- 全天行程沒有明確的開始／結束時刻，先略過並回報數量。
"""
import sqlite3
from datetime import datetime, tzinfo

import recurring_ical_events
from icalendar import Calendar

from .. import repo


def parse(data: bytes, start: datetime, end: datetime, tz: tzinfo) -> tuple[list[dict], int]:
    cal = Calendar.from_ical(data)
    items, skipped_all_day = [], 0
    for comp in recurring_ical_events.of(cal).between(start, end):
        dtstart = comp.get("DTSTART").dt
        dtend = comp.get("DTEND").dt if comp.get("DTEND") else None
        if not isinstance(dtstart, datetime):  # 全天行程（只有日期）
            skipped_all_day += 1
            continue
        if dtend is None:  # 沒有結束時間的行程不符合規格，略過
            continue
        if dtstart.tzinfo is None:  # 浮動時間視為使用者時區
            dtstart, dtend = dtstart.replace(tzinfo=tz), dtend.replace(tzinfo=tz)
        items.append({
            "uid": f"{comp.get('UID')}@{dtstart.isoformat()}",
            "title": str(comp.get("SUMMARY", "（未命名）")),
            "location": str(comp.get("LOCATION")) if comp.get("LOCATION") else None,
            "start_at": dtstart,
            "end_at": dtend,
        })
    return items, skipped_all_day


def upsert(conn: sqlite3.Connection, source_id: int, category_id: int, items: list[dict]) -> int:
    with conn:
        for it in items:
            conn.execute(
                """INSERT INTO event (category_id, source_id, external_uid, title, location,
                                      start_at, end_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(source_id, external_uid) DO UPDATE SET
                     title = excluded.title, location = excluded.location,
                     start_at = excluded.start_at, end_at = excluded.end_at, updated_at = excluded.updated_at""",
                (category_id, source_id, it["uid"], it["title"], it["location"],
                 repo.to_db(it["start_at"]), repo.to_db(it["end_at"]), repo.to_db(repo.now_utc())),
            )
    return len(items)

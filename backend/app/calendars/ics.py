"""ICS 匯入（檔案或訂閱網址都走這裡；Apple 行事曆、Google 私人 iCal 網址也能用）。

- 重複行程（RRULE）用 recurring_ical_events 展開成單筆。
- 用 (source_id, UID+開始時間) 去重：重複匯入只更新，不重複建立。
- 全天行程沒有明確的開始／結束時刻，先略過並回報數量。
"""
import sqlite3
from datetime import datetime, timezone, tzinfo

import recurring_ical_events
from icalendar import Calendar, Event as ICalEvent

from .. import repo
from ..models import Category, Event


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


def export_ics(
    events: list[Event],
    categories: dict[int, Category],
    *,
    privacy_mode: bool = False,
    cal_name: str = "TimeAgent 排程",
) -> bytes:
    """將行程匯出為標準 RFC 5545 .ics（可訂閱進 Apple / Google 行事曆）。

    privacy_mode=True 時結構上不寫入行程名稱與地點，僅輸出類型＋忙。
    """
    cal = Calendar()
    cal.add("version", "2.0")
    cal.add("prodid", "-//TimeAgent//Headless Agent Core//ZH")
    cal.add("x-wr-calname", cal_name)
    now_utc = repo.now_utc()

    for ev in events:
        cat = categories.get(ev.category_id)
        cat_name = cat.name if cat else "未分類"
        ical_ev = ICalEvent()
        ical_ev.add("uid", f"timeagent-ev-{ev.id}@timeagent.local")
        ical_ev.add("dtstamp", now_utc)
        ical_ev.add("dtstart", ev.start_at.astimezone(timezone.utc))
        ical_ev.add("dtend", ev.end_at.astimezone(timezone.utc))
        ical_ev.add("categories", [cat_name])

        if privacy_mode:
            ical_ev.add("summary", f"[{cat_name}] 忙")
        else:
            prefix = ""
            if ev.status == "conflict":
                prefix += "[⚠️衝突] "
            if ev.pinned:
                prefix += "[📌釘選] "
            ical_ev.add("summary", f"{prefix}{ev.title}")
            if ev.location:
                ical_ev.add("location", ev.location)
        cal.add_component(ical_ev)

    return cal.to_ical()


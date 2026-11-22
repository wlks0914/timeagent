"""隱私投影：儀表板與空／忙只拿得到「時間＋類型」，拿不到行程名稱。

重點不是前端把名稱藏起來，而是 API 回傳的資料裡根本沒有名稱。
"""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo

from .models import Category, Event

WEEKDAYS = "一二三四五六日"


@dataclass(frozen=True)
class Block:
    start: datetime
    end: datetime
    category: str
    color: str


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    busy: bool


def dashboard_blocks(events: Iterable[Event], categories: dict[int, Category]) -> list[Block]:
    """7×24 儀表板：只回類型，不回細項（驗收 7）。"""
    return [
        Block(e.start_at, e.end_at, categories[e.category_id].name, categories[e.category_id].color)
        for e in sorted(events, key=lambda e: e.start_at)
    ]


def free_busy(intervals: Iterable[tuple[datetime, datetime]], start: datetime,
              days: int = 7, slot_minutes: int = 30) -> list[Slot]:
    """空／忙清單（驗收 9）。參數只收時間區間，函式本身不可能洩漏名稱。"""
    spans = sorted(intervals)
    step = timedelta(minutes=slot_minutes)
    end = start + timedelta(days=days)
    slots, t = [], start
    while t < end:
        u = t + step
        slots.append(Slot(t, u, any(s < u and e > t for s, e in spans)))
        t = u
    return slots


def merge_slots(slots: list[Slot], tz: tzinfo) -> list[Slot]:
    """把相鄰、同狀態、同一天的格子併成一段，方便用文字回覆。"""
    merged: list[Slot] = []
    for s in slots:
        last = merged[-1] if merged else None
        same_day = last and last.start.astimezone(tz).date() == s.start.astimezone(tz).date()
        if last and same_day and last.busy == s.busy and last.end == s.start:
            merged[-1] = Slot(last.start, s.end, s.busy)
        else:
            merged.append(s)
    return merged


def format_free_busy(slots: list[Slot], tz: tzinfo) -> str:
    """回給別人的文字版：只有日期、時段、空／忙。"""
    lines = []
    for s in merge_slots(slots, tz):
        a, b = s.start.astimezone(tz), s.end.astimezone(tz)
        end_text = "24:00" if b.date() != a.date() else b.strftime("%H:%M")
        lines.append(f"{a:%m/%d}（{WEEKDAYS[a.weekday()]}）{a:%H:%M}–{end_text} {'忙' if s.busy else '空'}")
    return "\n".join(lines)

"""重排守門員：不管排程器算出什麼，違反規則就整份拒絕（驗收 10、11、12、22）。"""
from dataclasses import dataclass
from datetime import datetime

from .models import Category, Event


class GuardViolation(Exception):
    pass


@dataclass(frozen=True)
class Move:
    """重排計畫只有「移動」一種操作，型別上就沒辦法表達新增或刪除。"""
    event_id: int
    new_start: datetime
    new_end: datetime


def is_locked(event: Event, categories: dict[int, Category]) -> bool:
    cat = categories[event.category_id]
    return event.pinned or cat.pinned or not cat.allow_reschedule


def check_plan(before: dict[int, Event], moves: list[Move], categories: dict[int, Category]) -> None:
    seen: set[int] = set()
    for m in moves:
        ev = before.get(m.event_id)
        if ev is None:
            raise GuardViolation(f"計畫裡有不存在的行程 #{m.event_id}（重排不得新增）")
        if m.event_id in seen:
            raise GuardViolation(f"行程 #{m.event_id} 被移動兩次")
        seen.add(m.event_id)
        if is_locked(ev, categories):
            raise GuardViolation(f"行程 #{m.event_id} 已釘選或該類型未授權重排")
        if m.new_end - m.new_start != ev.end_at - ev.start_at:
            raise GuardViolation(f"行程 #{m.event_id} 的長度被改變（只允許移動）")


def check_no_add_or_delete(before_ids: set[int], after_ids: set[int]) -> None:
    if missing := before_ids - after_ids:
        raise GuardViolation(f"重排後少了行程 {sorted(missing)}（系統不得刪除行程）")
    if extra := after_ids - before_ids:
        raise GuardViolation(f"重排後多了行程 {sorted(extra)}（重排不得新增行程）")

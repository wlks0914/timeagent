"""把模型草稿變成候選行程：缺資料就產生要問使用者的問題，不自己猜（驗收 3、待確認 12）。"""
from dataclasses import dataclass
from datetime import date, datetime, time, tzinfo

LOW_CONFIDENCE = 0.6


@dataclass
class Candidate:
    title: str
    start_at: datetime | None
    end_at: datetime | None
    category: str
    location: str | None
    confidence: float
    question: str | None = None  # 不是 None 就要先問使用者

    @property
    def ready(self) -> bool:
        return self.question is None

    @property
    def low_confidence(self) -> bool:  # 確認卡片上標黃
        return self.confidence < LOW_CONFIDENCE


def _at(day: date, hhmm: str, tz: tzinfo) -> datetime:
    return datetime.combine(day, time.fromisoformat(hhmm), tzinfo=tz)


def to_candidate(draft: dict, tz: tzinfo) -> Candidate:
    title = (draft.get("title") or "").strip() or "（未命名）"
    c = Candidate(title=title, start_at=None, end_at=None,
                  category=draft.get("category_guess") or "未分類", location=draft.get("location"),
                  confidence=max(0.0, min(1.0, float(draft.get("confidence", 0)))))
    try:
        day = date.fromisoformat(draft["date"]) if draft.get("date") else None
        if day and draft.get("start_time"):
            c.start_at = _at(day, draft["start_time"], tz)
        if day and draft.get("end_time"):
            c.end_at = _at(day, draft["end_time"], tz)
    except ValueError:
        c.question = f"「{title}」的日期或時間看不懂，可以再說一次嗎？"
        return c

    if day is None:
        c.question = f"「{title}」是哪一天？"
    elif c.start_at is None:
        c.question = f"「{title}」幾點開始？"
    elif c.end_at is None:
        c.question = f"「{title}」幾點結束？"
    elif c.end_at <= c.start_at:
        c.question = f"「{title}」的結束時間比開始早，是跨過午夜嗎？"
    return c


def to_candidates(drafts: list[dict], tz: tzinfo) -> list[Candidate]:
    return [to_candidate(d, tz) for d in drafts]

"""領域模型。程式裡的時間一律是含時區的 datetime。"""
from datetime import datetime

from pydantic import BaseModel, model_validator


class Category(BaseModel):
    id: int
    name: str
    color: str = "#4C78A8"
    pinned: bool = False            # 整類釘選
    allow_reschedule: bool = False  # 未經同意不改


class Event(BaseModel):
    id: int
    category_id: int
    title: str
    start_at: datetime
    end_at: datetime
    location: str | None = None
    pinned: bool = False
    status: str = "active"

    @model_validator(mode="after")
    def _has_range(self) -> "Event":
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("時間必須含時區")
        if self.end_at <= self.start_at:
            raise ValueError("行程一定要有開始與結束時間，且結束晚於開始")
        return self


class Todo(BaseModel):
    id: int
    category_id: int
    title: str
    remind_at: datetime | None = None  # 沒有 end_at：todo 不佔時段
    done: bool = False

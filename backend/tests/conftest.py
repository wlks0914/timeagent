from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app import repo
from app.db import connect, init_db

TZ = ZoneInfo("Asia/Taipei")


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """2026 年 11 月的某一天（11/11 是週三）。"""
    return datetime(2026, 11, day, hour, minute, tzinfo=TZ)


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    yield c
    c.close()


@pytest.fixture
def cats(conn):
    ids = {
        "工作": repo.insert_category(conn, "工作", allow_reschedule=True),
        "上課": repo.insert_category(conn, "上課", pinned=True),
        "休閒": repo.insert_category(conn, "休閒", allow_reschedule=True),
        "醫療": repo.insert_category(conn, "醫療"),  # 沒授權重排
    }
    conn.commit()
    return ids

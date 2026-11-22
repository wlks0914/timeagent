"""驗收 10、11、12、22：守門員擋下所有違規的重排計畫。"""
from datetime import timedelta

import pytest

from app import repo
from app.guard import GuardViolation, Move, check_no_add_or_delete, check_plan
from conftest import at


@pytest.fixture
def world(conn, cats):
    ids = {
        "會議": repo.insert_event(conn, category_id=cats["工作"], title="會議", start_at=at(11, 10), end_at=at(11, 11)),
        "釘選會議": repo.insert_event(conn, category_id=cats["工作"], title="釘選會議", start_at=at(11, 13),
                                     end_at=at(11, 14), pinned=True),
        "微積分": repo.insert_event(conn, category_id=cats["上課"], title="微積分", start_at=at(11, 9), end_at=at(11, 12)),
        "回診": repo.insert_event(conn, category_id=cats["醫療"], title="回診", start_at=at(11, 15), end_at=at(11, 16)),
    }
    return ids, {e.id: e for e in repo.load_events(conn)}, repo.load_categories(conn)


def test_allows_moving_an_unlocked_event(world):
    ids, before, cats = world
    check_plan(before, [Move(ids["會議"], at(11, 17), at(11, 18))], cats)


@pytest.mark.parametrize("name", ["釘選會議", "微積分", "回診"])
def test_rejects_locked_events(world, name):
    ids, before, cats = world
    ev = before[ids[name]]
    with pytest.raises(GuardViolation):
        check_plan(before, [Move(ev.id, ev.start_at + timedelta(hours=1), ev.end_at + timedelta(hours=1))], cats)


def test_rejects_duration_change_and_unknown_event(world):
    ids, before, cats = world
    with pytest.raises(GuardViolation, match="長度"):
        check_plan(before, [Move(ids["會議"], at(11, 17), at(11, 19))], cats)
    with pytest.raises(GuardViolation, match="新增"):
        check_plan(before, [Move(999, at(11, 17), at(11, 18))], cats)


def test_detects_add_or_delete():
    with pytest.raises(GuardViolation, match="刪除"):
        check_no_add_or_delete({1, 2, 3}, {1, 2})
    with pytest.raises(GuardViolation, match="新增"):
        check_no_add_or_delete({1, 2}, {1, 2, 3})

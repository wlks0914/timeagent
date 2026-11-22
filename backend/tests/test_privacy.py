"""驗收 1、7、9：儀表板只看到類型；空／忙清單不含行程名稱。"""
from app import privacy, repo
from conftest import TZ, at


def test_dashboard_shows_category_not_title(conn, cats):
    repo.insert_event(conn, category_id=cats["工作"], title="開會", start_at=at(11, 14), end_at=at(11, 16))
    blocks = privacy.dashboard_blocks(repo.load_events(conn), repo.load_categories(conn))
    assert [(b.start, b.end, b.category) for b in blocks] == [(at(11, 14), at(11, 16), "工作")]
    assert "開會" not in repr(blocks)


def test_free_busy_has_no_titles(conn, cats):
    repo.insert_event(conn, category_id=cats["醫療"], title="看牙醫", start_at=at(12, 10), end_at=at(12, 11))
    events = repo.load_events(conn)
    slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), at(12, 0), days=1)
    assert len(slots) == 48
    assert [(s.start, s.end) for s in slots if s.busy] == [(at(12, 10), at(12, 10, 30)), (at(12, 10, 30), at(12, 11))]
    text = privacy.format_free_busy(slots, TZ)
    assert "看牙醫" not in text
    assert text.splitlines() == [
        "11/12（四）00:00–10:00 空",
        "11/12（四）10:00–11:00 忙",
        "11/12（四）11:00–24:00 空",
    ]

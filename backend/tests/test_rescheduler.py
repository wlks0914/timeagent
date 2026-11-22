"""驗收 10、11、12、17：重排只移動、釘選不動、排不下就標衝突。"""
from app import repo, rescheduler
from conftest import TZ, at


def overlaps(a, b):
    return a.start_at < b.end_at and b.start_at < a.end_at


def test_moves_only_what_conflicts(conn, cats):
    cls = repo.insert_event(conn, category_id=cats["上課"], title="微積分", start_at=at(11, 9), end_at=at(11, 12))
    work = repo.insert_event(conn, category_id=cats["工作"], title="寫報告", start_at=at(11, 10), end_at=at(11, 11))
    fun = repo.insert_event(conn, category_id=cats["休閒"], title="打球", start_at=at(11, 13), end_at=at(11, 14))
    events = repo.load_events(conn)
    plan = rescheduler.reschedule(events, repo.load_categories(conn), TZ)

    assert plan.conflicts == []
    assert [m.event_id for m in plan.moves] == [work]  # 只有撞到的那一筆被移動
    move = plan.moves[0]
    assert move.new_end - move.new_start == at(11, 11) - at(11, 10)
    assert not (move.new_start < at(11, 12) and at(11, 9) < move.new_end)  # 不再撞課
    assert not (move.new_start < at(11, 14) and at(11, 13) < move.new_end)  # 也不撞休閒
    assert cls not in [m.event_id for m in plan.moves] and fun not in [m.event_id for m in plan.moves]


def test_full_day_marks_conflict_instead_of_deleting(conn, cats):
    repo.insert_event(conn, category_id=cats["上課"], title="整天營隊", start_at=at(11, 7), end_at=at(11, 23))
    work = repo.insert_event(conn, category_id=cats["工作"], title="寫報告", start_at=at(11, 10), end_at=at(11, 11))
    plan = rescheduler.reschedule(repo.load_events(conn), repo.load_categories(conn), TZ)
    assert plan.moves == []
    assert plan.conflicts == [work]


def test_run_daily_keeps_every_event_and_takes_snapshot(conn, cats):
    pinned = repo.insert_event(conn, category_id=cats["工作"], title="客戶會議", start_at=at(11, 10),
                               end_at=at(11, 11), pinned=True)
    work = repo.insert_event(conn, category_id=cats["工作"], title="寫報告", start_at=at(11, 10), end_at=at(11, 11))
    conn.commit()
    before_ids = {r[0] for r in conn.execute("SELECT id FROM event")}

    result = rescheduler.run_daily(conn, TZ, at(11, 2), context={"bus": {"status": "unknown"}})

    assert result["status"] == "applied" and result["moved"] == 1
    assert {r[0] for r in conn.execute("SELECT id FROM event")} == before_ids
    events = {e.id: e for e in repo.load_events(conn)}
    assert (events[pinned].start_at, events[pinned].end_at) == (at(11, 10), at(11, 11))
    assert not overlaps(events[pinned], events[work])
    assert conn.execute("SELECT COUNT(*) FROM snapshot WHERE kind = 'reschedule'").fetchone()[0] == 1


def test_unknown_source_adds_no_buffer(conn, cats):
    repo.insert_event(conn, category_id=cats["工作"], title="拜訪客戶", start_at=at(11, 10), end_at=at(11, 11),
                      location="台中")
    events = repo.load_events(conn)
    assert rescheduler.buffers_from_context(events, {"bus": {"status": "unknown"}}) == {}
    assert rescheduler.buffers_from_context(events, {"bus": {"status": "ok", "delay_minutes": 15}}) == {events[0].id: 15}

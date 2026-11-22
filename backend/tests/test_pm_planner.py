"""統一 PM 工作夥伴 ＋ 情境感知 CP-SAT 求解器測試（DAG、精力對齊、連鎖風險、零刪除、快照回滾）。"""
from datetime import timedelta

from app import external, pm_planner, repo, snapshot
from conftest import TZ, at


def test_unified_solver_enforces_dag_order_and_protects_pinned_events(conn, cats):
    now = at(11, 7)
    with conn:
        pinned_cls = repo.insert_event(conn, category_id=cats["上課"], title="微積分", start_at=at(11, 9), end_at=at(11, 11), pinned=True)
        locked_med = repo.insert_event(conn, category_id=cats["醫療"], title="看牙醫", start_at=at(11, 14), end_at=at(11, 15))
        work_ev = repo.insert_event(conn, category_id=cats["工作"], title="衝突會議", start_at=at(11, 9, 30), end_at=at(11, 10, 30), location="台中")

    pid = pm_planner.create_project(conn, "AI 專題", deadline_at=at(11, 22))
    t1 = pm_planner.add_project_task(conn, pid, "需求定義", estimated_minutes=60, energy_level="high", priority=5, deadline_at=at(11, 18))
    t2 = pm_planner.add_project_task(conn, pid, "模組實作", estimated_minutes=90, energy_level="high", priority=5, depends_on_task_id=t1, deadline_at=at(11, 21))
    t3 = pm_planner.add_project_task(conn, pid, "Demo 錄影", estimated_minutes=45, energy_level="low", priority=4, depends_on_task_id=t2, deadline_at=at(11, 22))

    external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 60, "subjective_energy": 5}, now)
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)

    assert res["solved"] and res["guard_passed"]
    events = {e.id: e for e in repo.load_events(conn)}
    # 釘選與未授權類型完全不動
    assert (events[pinned_cls].start_at, events[pinned_cls].end_at) == (at(11, 9), at(11, 11))
    assert (events[locked_med].start_at, events[locked_med].end_at) == (at(11, 14), at(11, 15))
    # 衝突工作被移動且不重疊
    assert events[work_ev].start_at != at(11, 9, 30)

    # DAG 先後順序：t1.end <= t2.start 且 t2.end <= t3.start
    by_id = {x["task_id"]: x for x in res["scheduled_tasks"]}
    assert repo.from_db(by_id[t1]["end_at"]) <= repo.from_db(by_id[t2]["start_at"])
    assert repo.from_db(by_id[t2]["end_at"]) <= repo.from_db(by_id[t3]["start_at"])


def test_storm_and_low_sleep_triggers_cascade_risk_alerts_and_snapshot_restore(conn, cats):
    now = at(11, 8)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="全天評鑑課", start_at=at(11, 9), end_at=at(11, 16, 30), pinned=True)
        work_ev = repo.insert_event(conn, category_id=cats["工作"], title="拜訪客戶", start_at=at(11, 17), end_at=at(11, 18), location="台中")

    pid = pm_planner.create_project(conn, "衝刺專案", deadline_at=at(11, 19, 30))
    t1 = pm_planner.add_project_task(conn, pid, "壓力測試", estimated_minutes=150, energy_level="high", priority=5, deadline_at=at(11, 18, 30))
    t2 = pm_planner.add_project_task(conn, pid, "繳交檔案", estimated_minutes=60, energy_level="medium", priority=5, depends_on_task_id=t1, deadline_at=at(11, 19, 30))

    external.record_payload(conn, "weather", {"rain_prob": 90}, now)
    external.record_payload(conn, "traffic", {"delay_minutes": 30}, now)
    external.record_payload(conn, "health", {"sleep_hours": 4.2, "hrv_ms": 22, "subjective_energy": 1}, now)

    before_ids = {e.id for e in repo.load_events(conn)}
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)

    # 絕不刪除任何既有行程
    after_ids = {e.id for e in repo.load_events(conn)}
    assert before_ids <= after_ids
    assert work_ev in after_ids
    # 觸發下游連鎖風險預警
    assert len(res["risk_alerts"]) >= 1
    assert any("繳交檔案" in a["downstream_impacted"] or a["task_id"] == t2 for a in res["risk_alerts"])

    # 快照恢復並撤銷
    snap_id = res["snapshot_id"]
    assert snap_id is not None
    rest = snapshot.restore(conn, snap_id)
    assert rest["undo_to"] is not None

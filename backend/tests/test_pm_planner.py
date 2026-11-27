"""統一 PM 工作夥伴 ＋ 情境感知 CP-SAT 求解器測試（DAG、精力對齊、連鎖風險、零刪除、快照回滾）。"""
import json
from datetime import timedelta

import pytest

from app import external, pm_planner, repo, snapshot
from app.db import connect, ensure_default_categories, init_db
from app.memory.lite import LiteMemoryProvider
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


def test_odd_minute_ics_gap_fit(conn, cats):
    now = at(11, 7)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="早班交班", start_at=at(11, 7), end_at=at(11, 8, 20), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="晨間查房", start_at=at(11, 8, 20), end_at=at(11, 9, 55), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="上午門診", start_at=at(11, 11, 10), end_at=at(11, 12, 35), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="下午課程", start_at=at(11, 12, 35), end_at=at(11, 23, 0), pinned=True)

    pid = pm_planner.create_project(conn, "門診病歷")
    tid = pm_planner.add_project_task(conn, pid, "出院摘要", estimated_minutes=75, energy_level="high", priority=5, deadline_at=at(11, 11, 30))

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    assert res["solved"] and res["guard_passed"]
    task_out = next(t for t in res["scheduled_tasks"] if t["task_id"] == tid)
    assert task_out["status"] == "scheduled"
    assert repo.from_db(task_out["start_at"]) == at(11, 9, 55)
    assert repo.from_db(task_out["end_at"]) == at(11, 11, 10)


def test_full_span_chronotype_energy_placement(conn, cats, tmp_path):
    now = at(11, 7)
    LiteMemoryProvider(conn, str(tmp_path / "mem")).remember(
        "preferences", "chronotype", "chronotype=night", metadata={"chronotype": "night"}
    )
    external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 62, "subjective_energy": 5}, now)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="上午同步", start_at=at(11, 10), end_at=at(11, 12), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="午後會議", start_at=at(11, 14), end_at=at(11, 15), pinned=True)

    pid = pm_planner.create_project(conn, "夜貓子研發", deadline_at=at(11, 22, 30))
    t_hi = pm_planner.add_project_task(conn, pid, "系統演算法推導", estimated_minutes=150, energy_level="high", priority=4, deadline_at=at(11, 22, 30))
    t_lo = pm_planner.add_project_task(conn, pid, "附件歸檔", estimated_minutes=120, energy_level="low", priority=4, deadline_at=at(11, 22, 30))

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    assert res["solved"] and res["guard_passed"]
    by_id = {t["task_id"]: t for t in res["scheduled_tasks"]}

    # 夜貓子黃金段 19:00-21:30 全區間皆為 E=3，應勝過 15:00-17:30（尾段跌落 E=2）
    hi_start = repo.from_db(by_id[t_hi]["start_at"]).astimezone(TZ)
    assert hi_start >= at(11, 19, 0)
    # 低精力任務應優先配對早晨低谷 08:00-10:00（E=1）
    lo_start = repo.from_db(by_id[t_lo]["start_at"]).astimezone(TZ)
    assert lo_start == at(11, 8, 0)


def test_continuous_tardiness_prefers_smaller_overshoot(conn, cats, tmp_path):
    now = at(11, 7)
    LiteMemoryProvider(conn, str(tmp_path / "mem")).remember(
        "preferences", "chronotype", "chronotype=morning", metadata={"chronotype": "morning"}
    )
    external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 64, "subjective_energy": 5}, now)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="早班全體演訓", start_at=at(11, 7), end_at=at(11, 12), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="下午外賓接待", start_at=at(11, 13, 30), end_at=at(11, 19, 30), pinned=True)

    pid = pm_planner.create_project(conn, "緊急稽核", deadline_at=at(11, 11, 0))
    tid = pm_planner.add_project_task(conn, pid, "缺失說明書", estimated_minutes=90, energy_level="high", priority=4, deadline_at=at(11, 11, 0))

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=2)
    assert res["solved"] and res["guard_passed"]
    task_out = next(t for t in res["scheduled_tasks"] if t["task_id"] == tid)
    # 必須優先排入當日 12:00-13:30（遲交 2.5h），不可為追求隔日早鳥峰值而跨日遲交 22.5h
    assert repo.from_db(task_out["start_at"]) == at(11, 12, 0)
    assert repo.from_db(task_out["end_at"]) == at(11, 13, 30)


def test_permutation_order_invariance(tmp_path):
    now = at(11, 7)

    def _run_instance(reverse_order: bool) -> dict[str, tuple[str | None, str | None]]:
        c = connect(":memory:")
        init_db(c)
        cats_list = ensure_default_categories(c)
        cat_map = {cat["name"]: cat["id"] for cat in cats_list}

        events_spec = [
            ("固定課一", "固定課表與會議", at(11, 9), at(11, 10, 30), True),
            ("固定課二", "醫療與重要事項", at(11, 13, 30), at(11, 15), True),
            ("固定課三", "固定課表與會議", at(12, 9, 30), at(12, 11), True),
            ("彈性外勤", "工作", at(11, 9, 30), at(11, 10, 30), False),
            ("彈性諮詢", "個人與生活", at(11, 17), at(11, 18), False),
        ]
        if reverse_order:
            events_spec = list(reversed(events_spec))
        with c:
            for title, cname, st, en, pin in events_spec:
                repo.insert_event(c, category_id=cat_map[cname], title=title, start_at=st, end_at=en, pinned=pin)

        pid = pm_planner.create_project(c, "遷移專案", deadline_at=at(12, 20))
        tasks_spec = [
            {"title": "盤點設備", "estimated_minutes": 45, "energy_level": "medium", "priority": 5, "deadline_iso": at(11, 11, 30).isoformat()},
            {"title": "資料庫備份", "estimated_minutes": 60, "energy_level": "high", "priority": 5, "depends_on_index": 0, "deadline_iso": at(11, 15, 30).isoformat()},
            {"title": "切換閘道器", "estimated_minutes": 90, "energy_level": "high", "priority": 4, "depends_on_index": 1, "deadline_iso": at(11, 21).isoformat()},
            {"title": "健康驗證", "estimated_minutes": 45, "energy_level": "low", "priority": 4, "depends_on_index": 2, "deadline_iso": at(12, 12).isoformat()},
            {"title": "補齊手冊", "estimated_minutes": 60, "energy_level": "low", "priority": 3, "deadline_iso": at(12, 18).isoformat()},
        ]
        if reverse_order:
            # 反轉任務陣列並同步重映射 depends_on_index
            rev_order = [4, 2, 0, 3, 1]
            old_to_new = {old_i: new_i for new_i, old_i in enumerate(rev_order)}
            tasks_spec = [
                {
                    **tasks_spec[old_i],
                    **({"depends_on_index": old_to_new[tasks_spec[old_i]["depends_on_index"]]} if "depends_on_index" in tasks_spec[old_i] else {}),
                }
                for old_i in rev_order
            ]
        pm_planner.create_structured_wbs(c, pid, tasks_spec, TZ, now)
        res = pm_planner.solve_unified_schedule(c, TZ, now, external.latest_context(c, now), horizon_days=2)
        assert res["solved"] and res["guard_passed"]

        outcomes = {f"task:{t['title']}": (t["start_at"], t["end_at"]) for t in res["scheduled_tasks"]}
        for ev in repo.load_events(c):
            if not ev.title.startswith("[專案]"):
                outcomes[f"ev:{ev.title}"] = (repo.to_db(ev.start_at), repo.to_db(ev.end_at))
        c.close()
        return outcomes

    assert _run_instance(False) == _run_instance(True)


def test_unplaced_task_does_not_distort_energy_alignment(conn, cats, tmp_path):
    now = at(11, 7)
    LiteMemoryProvider(conn, str(tmp_path / "mem")).remember(
        "preferences", "chronotype", "chronotype=morning", metadata={"chronotype": "morning"}
    )
    external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 62, "subjective_energy": 5}, now)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="午後會議", start_at=at(11, 12), end_at=at(11, 21), pinned=True)

    pid = pm_planner.create_project(conn, "受限專案", deadline_at=at(11, 22))
    # 無法排入的 360 分鐘任務（唯一空檔為 07:00-12:00 僅 300 分鐘）
    t_imposs = pm_planner.add_project_task(conn, pid, "超長任務", estimated_minutes=360, energy_level="high", priority=5, deadline_at=at(11, 22))
    # 可排入的 60 分鐘高精力任務，應精準落在早鳥高精力時段 08:00-12:00
    t_feas = pm_planner.add_project_task(conn, pid, "可行任務", estimated_minutes=60, energy_level="high", priority=4, deadline_at=at(11, 22))

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    assert res["solved"] and res["guard_passed"]
    by_id = {t["task_id"]: t for t in res["scheduled_tasks"]}
    assert by_id[t_imposs]["start_at"] is None
    feas_start = repo.from_db(by_id[t_feas]["start_at"]).astimezone(TZ)
    assert at(11, 8, 0) <= feas_start <= at(11, 11, 0)


def test_cpm_forward_backward_pass_and_wpos_contention(conn, cats):
    now = at(11, 7)
    origin = now.replace(hour=0, minute=0, second=0, microsecond=0)

    def to_min(dt):
        return int((dt - origin).total_seconds() // 60)

    # 測試 compute_cpm_metrics 正反向掃描（分支 DAG + 固定區間）
    p_id = pm_planner.create_project(conn, "CPM 測試", deadline_at=at(11, 18))
    a1 = pm_planner.add_project_task(conn, p_id, "根任務", estimated_minutes=60, energy_level="medium", priority=4, deadline_at=at(11, 15, 30))
    a2 = pm_planner.add_project_task(conn, p_id, "中繼任務", estimated_minutes=60, energy_level="medium", priority=4, depends_on_task_id=a1, deadline_at=at(11, 15, 30))
    a3 = pm_planner.add_project_task(conn, p_id, "收尾任務", estimated_minutes=90, energy_level="medium", priority=4, depends_on_task_id=a2, deadline_at=at(11, 15, 30))
    b1 = pm_planner.add_project_task(conn, p_id, "寬裕單體", estimated_minutes=60, energy_level="medium", priority=4, deadline_at=at(11, 18))

    rows = {
        int(r["id"]): dict(r) | {"calibrated_minutes": int(r["estimated_minutes"])}
        for r in conn.execute("SELECT * FROM project_task").fetchall()
    }
    cpm = pm_planner.compute_cpm_metrics(rows, now_min=to_min(now), horizon_end_min=1440, to_min=to_min)
    assert cpm[a1]["positional_weight_min"] == 210
    assert cpm[a1]["downstream_count"] == 2
    assert cpm[a1]["es_min"] == 420 and cpm[a1]["ef_min"] == 480
    assert cpm[a3]["lf_min"] == to_min(at(11, 15, 30))
    assert cpm[a1]["total_float_min"] < cpm[b1]["total_float_min"]

    # 驗證同優先級競爭時，高 W_pos 緊迫鏈優先取得當日僅存空檔
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="早課", start_at=at(11, 7), end_at=at(11, 9), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="短會", start_at=at(11, 10), end_at=at(11, 11), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="午會", start_at=at(11, 12), end_at=at(11, 14), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="晚會", start_at=at(11, 15, 30), end_at=at(11, 23), pinned=True)

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=2)
    assert res["solved"] and res["guard_passed"]
    by_id = {t["task_id"]: t for t in res["scheduled_tasks"]}
    assert repo.from_db(by_id[a3]["end_at"]) <= at(11, 15, 30)
    assert repo.from_db(by_id[b1]["start_at"]) >= at(12, 7)


def test_two_stage_disturbance_stability_anchor(conn, cats):
    now = at(11, 7)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="Day0 上午課", start_at=at(11, 8), end_at=at(11, 11, 30), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="Day0 下午課", start_at=at(11, 13, 30), end_at=at(11, 18), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="Day1 會議", start_at=at(12, 9), end_at=at(12, 12), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="Day2 講座", start_at=at(13, 10), end_at=at(13, 12), pinned=True)

    pid = pm_planner.create_project(conn, "跨日鏈", deadline_at=at(13, 21))
    t1 = pm_planner.add_project_task(conn, pid, "階段一", estimated_minutes=60, energy_level="high", priority=5, deadline_at=at(11, 19))
    t2 = pm_planner.add_project_task(conn, pid, "階段二", estimated_minutes=90, energy_level="high", priority=4, depends_on_task_id=t1, deadline_at=at(12, 18))
    t3 = pm_planner.add_project_task(conn, pid, "階段三", estimated_minutes=90, energy_level="low", priority=3, depends_on_task_id=t2, deadline_at=at(13, 20))

    res1 = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=3)
    assert res1["solved"]
    s1_by_id = {t["task_id"]: (t["start_at"], t["end_at"]) for t in res1["scheduled_tasks"]}

    # Stage 2：僅於 Day 0 中午插入突發固定行程，驗證 Day 1/2 任務完全維持原位
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="突發對齊會", start_at=at(11, 11, 30), end_at=at(11, 12, 15), pinned=True)

    res2 = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=3)
    assert res2["solved"] and res2["guard_passed"]
    s2_by_id = {t["task_id"]: (t["start_at"], t["end_at"]) for t in res2["scheduled_tasks"]}
    assert s2_by_id[t2] == s1_by_id[t2]
    assert s2_by_id[t3] == s1_by_id[t3]


def test_darc_quantitative_alert_diagnostics(conn, cats):
    now = at(11, 7)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="早間訓練", start_at=at(11, 8), end_at=at(11, 12), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="下午評鑑", start_at=at(11, 13), end_at=at(11, 18, 30), pinned=True)
        repo.insert_event(conn, category_id=cats["上課"], title="晚間檢討", start_at=at(11, 19), end_at=at(11, 22), pinned=True)

    external.record_payload(conn, "health", {"sleep_hours": 4.2, "hrv_ms": 22, "subjective_energy": 1}, now)
    pid = pm_planner.create_project(conn, "過載專案", deadline_at=at(11, 20))
    t1 = pm_planner.add_project_task(conn, pid, "壓力測試", estimated_minutes=120, energy_level="high", priority=5, deadline_at=at(11, 17))
    t2 = pm_planner.add_project_task(conn, pid, "瓶頸修補", estimated_minutes=60, energy_level="medium", priority=5, depends_on_task_id=t1, deadline_at=at(11, 19))

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    alerts_by_tid = {a["task_id"]: a for a in res["risk_alerts"]}
    assert t1 in alerts_by_tid and t2 in alerts_by_tid

    a1 = alerts_by_tid[t1]
    assert a1["max_contiguous_free_minutes"] == 60
    assert a1["positional_weight_min"] == 180
    assert isinstance(a1["total_float_min"], int)
    bf = a1["bottleneck_factors"]
    assert bf["calibrated_required_minutes"] == 120
    assert bf["recovery_break_minutes"] == 20
    assert bf["effective_span_minutes"] == 140
    assert bf["slack_deficit_min"] >= 80
    assert a1["diagnostics"]["max_contiguous_free_minutes"] == 60
    assert "60" in a1["suggested_actions"][0]


def test_large_horizon_7day_latency_and_full_placement(conn, cats):
    now = at(11, 7)
    with conn:
        for d in range(7):
            day = 11 + d
            repo.insert_event(conn, category_id=cats["上課"], title=f"D{d}上午課", start_at=at(day, 9, 10), end_at=at(day, 11), pinned=True)
            repo.insert_event(conn, category_id=cats["上課"], title=f"D{d}下午課", start_at=at(day, 14), end_at=at(day, 15, 30), pinned=True)
            repo.insert_event(conn, category_id=cats["工作"], title=f"D{d}維運", start_at=at(day, 16), end_at=at(day, 16, 45))
            repo.insert_event(conn, category_id=cats["休閒"], title=f"D{d}運動", start_at=at(day, 19, 30), end_at=at(day, 20, 30))

    pid = pm_planner.create_project(conn, "七日衝刺", deadline_at=at(17, 21))
    prev = None
    for idx in range(12):
        prev = pm_planner.add_project_task(
            conn,
            pid,
            f"任務-{idx}",
            estimated_minutes=60 if idx % 2 == 0 else 45,
            energy_level="high" if idx < 4 else ("medium" if idx < 8 else "low"),
            priority=5 if idx < 6 else 4,
            depends_on_task_id=prev if (idx % 4 != 0) else None,
            deadline_at=at(11 + min(6, idx // 2 + 1), 21),
        )

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=7)
    assert res["solved"] and res["guard_passed"]
    assert all(t["start_at"] is not None for t in res["scheduled_tasks"])
    assert res["solve_ms"] < 1500


def test_multi_parent_diamond_dag_and_cycle_rejection(conn, cats):
    now = at(11, 7)
    with conn:
        repo.insert_event(conn, category_id=cats["上課"], title="早間必修", start_at=at(11, 9), end_at=at(11, 10, 30), pinned=True)
        repo.insert_event(conn, category_id=cats["醫療"], title="午後門診", start_at=at(11, 14), end_at=at(11, 15))

    pid = pm_planner.create_project(conn, "菱形多前置專案", deadline_at=at(11, 22))

    # 驗證多前置循環依賴、自迴圈與越界索引皆被拒絕且不殘留資料
    for bad_specs in (
        [
            {"title": "P0", "estimated_minutes": 45},
            {"title": "P1", "estimated_minutes": 45, "depends_on_indices": [2]},
            {"title": "M", "estimated_minutes": 45, "depends_on_indices": [0, 1]},
        ],
        [
            {"title": "Self", "estimated_minutes": 30, "depends_on_indices": [0]},
        ],
        [
            {"title": "OutOfRange", "estimated_minutes": 30, "depends_on_indices": [0, 3]},
            {"title": "Other", "estimated_minutes": 30},
        ],
    ):
        with pytest.raises(ValueError):
            pm_planner.create_structured_wbs(conn, pid, bad_specs, TZ, now)
    assert conn.execute("SELECT COUNT(*) FROM project_task").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM project_task_dep").fetchone()[0] == 0

    # 建立菱形 DAG：0, 1 為雙親，2 同時依賴 [0, 1]，3 混用 depends_on_index 與 depends_on_indices 並去重
    created = pm_planner.create_structured_wbs(
        conn,
        pid,
        [
            {"title": "資料管線建置", "estimated_minutes": 60, "energy_level": "high", "priority": 5, "deadline_iso": at(11, 18).isoformat()},
            {"title": "特徵基準驗證", "estimated_minutes": 90, "energy_level": "high", "priority": 4, "deadline_iso": at(11, 18).isoformat()},
            {"title": "雙分支融合訓練", "estimated_minutes": 60, "energy_level": "medium", "priority": 5, "depends_on_indices": [0, 1], "deadline_iso": at(11, 21).isoformat()},
            {"title": "整合驗收釋出", "estimated_minutes": 45, "energy_level": "low", "priority": 4, "depends_on_index": 2, "depends_on_indices": [2, 1], "deadline_iso": at(11, 22).isoformat()},
        ],
        TZ,
        now,
    )
    t0, t1, t2, t3 = [c["task_id"] for c in created]
    assert created[2]["depends_on_task_id"] == t0
    assert created[2]["depends_on_task_ids"] == [t0, t1]
    assert created[3]["depends_on_task_id"] == t2
    assert created[3]["depends_on_task_ids"] == [t2, t1]

    listed = pm_planner.list_projects_with_tasks(conn)
    listed_by_id = {t["id"]: t for t in listed[0]["tasks"]}
    assert set(listed_by_id[t2]["depends_on_task_ids"]) == {t0, t1}
    assert set(listed_by_id[t3]["depends_on_task_ids"]) == {t1, t2}

    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    assert res["solved"] and res["guard_passed"]
    by_id = {t["task_id"]: t for t in res["scheduled_tasks"]}
    assert all(by_id[tid]["start_at"] is not None for tid in (t0, t1, t2, t3))
    end0 = repo.from_db(by_id[t0]["end_at"])
    end1 = repo.from_db(by_id[t1]["end_at"])
    start2 = repo.from_db(by_id[t2]["start_at"])
    end2 = repo.from_db(by_id[t2]["end_at"])
    start3 = repo.from_db(by_id[t3]["start_at"])
    assert start2 >= end0 and start2 >= end1
    assert start3 >= end2 and start3 >= end1

    # 驗證第二父母（非 depends_on_task_id 主欄位）逾期／受阻時，下游連鎖風險仍完整追蹤至融合節點
    c2 = connect(":memory:")
    init_db(c2)
    cats2 = {c["name"]: c["id"] for c in ensure_default_categories(c2)}
    with c2:
        repo.insert_event(c2, category_id=cats2["固定課表與會議"], title="全天封鎖", start_at=at(11, 8), end_at=at(11, 22, 30), pinned=True)
    p2 = pm_planner.create_project(c2, "過載菱形", deadline_at=at(11, 20))
    wbs2 = pm_planner.create_structured_wbs(
        c2,
        p2,
        [
            {"title": "短前置A", "estimated_minutes": 45, "priority": 5, "deadline_iso": at(11, 18).isoformat()},
            {"title": "長前置B", "estimated_minutes": 120, "priority": 5, "deadline_iso": at(11, 18).isoformat()},
            {"title": "匯流節點C", "estimated_minutes": 60, "priority": 5, "depends_on_indices": [0, 1], "deadline_iso": at(11, 20).isoformat()},
        ],
        TZ,
        now,
    )
    res_over = pm_planner.solve_unified_schedule(c2, TZ, now, external.latest_context(c2, now), horizon_days=1)
    alerts_by_tid = {a["task_id"]: a for a in res_over["risk_alerts"]}
    b_tid = wbs2[1]["task_id"]
    assert b_tid in alerts_by_tid
    assert "匯流節點C" in alerts_by_tid[b_tid]["downstream_impacted"]
    c2.close()


def test_7day_16task_determinism_5runs_and_sub400ms_latency():
    now = at(11, 7)

    def _run_once() -> tuple[bytes, int]:
        c = connect(":memory:")
        init_db(c)
        cat_map = {cat["name"]: cat["id"] for cat in ensure_default_categories(c)}
        with c:
            for d in range(7):
                day = 11 + d
                repo.insert_event(c, category_id=cat_map["醫療與重要事項"], title=f"D{d}門診", start_at=at(day, 8, 40), end_at=at(day, 10, 30), pinned=True)
                repo.insert_event(c, category_id=cat_map["固定課表與會議"], title=f"D{d}會報", start_at=at(day, 13, 20), end_at=at(day, 14, 40), pinned=True)
                repo.insert_event(
                    c,
                    category_id=cat_map["工作"],
                    title=f"D{d}外勤校正",
                    start_at=at(day, 15, 0) if d % 2 == 0 else at(day, 11, 0),
                    end_at=at(day, 15, 45) if d % 2 == 0 else at(day, 11, 45),
                    location="台中園區" if d % 2 == 0 else None,
                )
                repo.insert_event(c, category_id=cat_map["個人與生活"], title=f"D{d}運動", start_at=at(day, 19, 30), end_at=at(day, 20, 30))

        external.record_payload(c, "weather", {"rain_prob": 70}, now)
        external.record_payload(c, "traffic", {"delay_minutes": 15}, now)
        external.record_payload(c, "health", {"sleep_hours": 7.6, "hrv_ms": 58, "subjective_energy": 4}, now)

        p1 = pm_planner.create_project(c, "核心系統發佈", deadline_at=at(16, 21))
        p2 = pm_planner.create_project(c, "實驗與論文定稿", deadline_at=at(17, 21))
        pm_planner.create_structured_wbs(
            c,
            p1,
            [
                {"title": "架構規格凍結", "estimated_minutes": 60, "energy_level": "high", "priority": 5, "deadline_iso": at(12, 20).isoformat()},
                {"title": "資料層遷移", "estimated_minutes": 75, "energy_level": "high", "priority": 5, "depends_on_index": 0, "deadline_iso": at(13, 20).isoformat()},
                {"title": "求解器熱啟動", "estimated_minutes": 90, "energy_level": "high", "priority": 5, "depends_on_index": 0, "deadline_iso": at(13, 21).isoformat()},
                {"title": "雙模組整合驗證", "estimated_minutes": 60, "energy_level": "medium", "priority": 5, "depends_on_indices": [1, 2], "deadline_iso": at(14, 20).isoformat()},
                {"title": "壓測基準校準", "estimated_minutes": 60, "energy_level": "medium", "priority": 4, "depends_on_index": 3, "deadline_iso": at(15, 20).isoformat()},
                {"title": "錯誤注入回歸", "estimated_minutes": 45, "energy_level": "medium", "priority": 4, "depends_on_index": 3, "deadline_iso": at(15, 21).isoformat()},
                {"title": "上線檢核簽核", "estimated_minutes": 45, "energy_level": "low", "priority": 4, "depends_on_indices": [4, 5], "deadline_iso": at(16, 19).isoformat()},
                {"title": "發佈紀錄歸檔", "estimated_minutes": 30, "energy_level": "low", "priority": 3, "depends_on_index": 6, "deadline_iso": at(16, 21).isoformat()},
            ],
            TZ,
            now,
        )
        pm_planner.create_structured_wbs(
            c,
            p2,
            [
                {"title": "文獻對照盤點", "estimated_minutes": 45, "energy_level": "medium", "priority": 4, "deadline_iso": at(12, 21).isoformat()},
                {"title": "消融實驗執行", "estimated_minutes": 75, "energy_level": "high", "priority": 5, "depends_on_index": 0, "deadline_iso": at(13, 21).isoformat()},
                {"title": "統計顯著性檢定", "estimated_minutes": 60, "energy_level": "high", "priority": 4, "depends_on_index": 1, "deadline_iso": at(14, 21).isoformat()},
                {"title": "圖表重繪排版", "estimated_minutes": 60, "energy_level": "medium", "priority": 4, "depends_on_index": 1, "deadline_iso": at(15, 20).isoformat()},
                {"title": "結果章節統整", "estimated_minutes": 60, "energy_level": "medium", "priority": 4, "depends_on_indices": [2, 3], "deadline_iso": at(16, 20).isoformat()},
                {"title": "附錄數據核對", "estimated_minutes": 45, "energy_level": "low", "priority": 3, "depends_on_index": 3, "deadline_iso": at(16, 21).isoformat()},
                {"title": "全文內部審閱", "estimated_minutes": 45, "energy_level": "medium", "priority": 4, "depends_on_indices": [4, 5], "deadline_iso": at(17, 18).isoformat()},
                {"title": "完稿打包送出", "estimated_minutes": 30, "energy_level": "low", "priority": 4, "depends_on_index": 6, "deadline_iso": at(17, 21).isoformat()},
            ],
            TZ,
            now,
        )

        res = pm_planner.solve_unified_schedule(c, TZ, now, external.latest_context(c, now), horizon_days=7)
        assert res["solved"] and res["guard_passed"]
        assert len(res["scheduled_tasks"]) == 16
        assert all(t["start_at"] is not None for t in res["scheduled_tasks"])
        payload = json.dumps(
            {
                "scheduled_tasks": res["scheduled_tasks"],
                "moves": res["moves"],
                "risk_alerts": res["risk_alerts"],
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
        c.close()
        return payload, int(res["solve_ms"])

    runs = [_run_once() for _ in range(5)]
    payloads = [p for p, _ in runs]
    latencies = [ms for _, ms in runs]
    assert all(p == payloads[0] for p in payloads[1:])
    assert max(latencies) < 400


def test_60task_multiparent_dag_adaptive_budget_and_determinism():
    """Verify adaptive deterministic budget schedules a 60-task multi-parent DAG bit-identically."""
    now = at(11, 7)

    def _build_60_specs() -> list[dict]:
        specs: list[dict] = []
        energies = ("high", "medium", "low")
        durations = (30, 45, 60, 45, 75, 30)
        for idx in range(60):
            deps: list[int] = []
            if idx >= 6:
                # Multi-parent DAG edges joining two predecessors from earlier waves
                deps.append(idx - 6)
                if idx % 2 == 0 and idx >= 7:
                    deps.append(idx - 7)
                elif idx % 3 == 1 and idx >= 8:
                    deps.append(idx - 8)
            specs.append(
                {
                    "title": f"Task-{idx:02d}",
                    "estimated_minutes": durations[idx % len(durations)],
                    "energy_level": energies[idx % len(energies)],
                    "priority": 5 if idx < 20 else (4 if idx < 40 else 3),
                    "depends_on_indices": deps,
                }
            )
        return specs

    specs = _build_60_specs()

    def _run_once() -> bytes:
        c = connect(":memory:")
        init_db(c)
        ensure_default_categories(c)
        external.record_payload(
            c, "health", {"sleep_hours": 7.8, "hrv_ms": 60, "subjective_energy": 4}, now
        )
        pid = pm_planner.create_project(c, "LargeDAG60")
        created = pm_planner.create_structured_wbs(c, pid, specs, TZ, now)
        tid_by_idx = [int(row["task_id"]) for row in created]

        res = pm_planner.solve_unified_schedule(
            c, TZ, now, external.latest_context(c, now), horizon_days=14
        )
        assert res["solved"] and res["guard_passed"]
        assert len(res["scheduled_tasks"]) == 60

        by_tid = {int(t["task_id"]): t for t in res["scheduled_tasks"]}
        spans: list[tuple] = []
        for idx, tid in enumerate(tid_by_idx):
            t_res = by_tid[tid]
            assert t_res["start_at"] is not None and t_res["end_at"] is not None
            assert t_res["status"] == "scheduled"
            st = repo.from_db(t_res["start_at"])
            en = repo.from_db(t_res["end_at"])
            assert en > st
            spans.append((st, en))
            for p_idx in specs[idx]["depends_on_indices"]:
                p_end = repo.from_db(by_tid[tid_by_idx[p_idx]]["end_at"])
                assert st >= p_end

        # Verify zero overlap across all 60 scheduled intervals
        spans.sort()
        for k in range(1, len(spans)):
            assert spans[k][0] >= spans[k - 1][1]

        payload = json.dumps(
            {
                "scheduled_tasks": res["scheduled_tasks"],
                "moves": res["moves"],
                "risk_alerts": res["risk_alerts"],
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
        c.close()
        return payload

    p1 = _run_once()
    p2 = _run_once()
    assert p1 == p2


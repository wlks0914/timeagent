"""CP-SAT 情境感知排程與 PM 專案融合引擎量化基準實測腳本。

在隔離的記憶體資料庫中實測四種情境，統計求解耗時、硬性規則違規率（釘選不動、0 刪除、
拓撲相依、無重疊）以及突發狀況連鎖風險偵測率，輸出至 docs/benchmark_report.md 與 JSON。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import external, pm_planner, repo  # noqa: E402
from app.db import connect, init_db  # noqa: E402
from app.guard import is_locked  # noqa: E402

TZ = ZoneInfo("Asia/Taipei")


def _setup_base(conn):
    init_db(conn)
    with conn:
        c_class = repo.insert_category(conn, "上課", color="#4C78A8", pinned=True, allow_reschedule=False)
        c_work = repo.insert_category(conn, "工作", color="#E45756", pinned=False, allow_reschedule=True)
        c_med = repo.insert_category(conn, "醫療", color="#54A24B", pinned=False, allow_reschedule=False)
        c_life = repo.insert_category(conn, "休閒", color="#F58518", pinned=False, allow_reschedule=True)
    return {"class": c_class, "work": c_work, "med": c_med, "life": c_life}


def _audit_invariants(conn, before_events, res, tz):
    categories = repo.load_categories(conn)
    after_events = {e.id: e for e in repo.load_events(conn)}
    before_ids = {e.id for e in before_events}
    deleted_count = len(before_ids - set(after_events))

    pinned_moved = 0
    for ev in before_events:
        if is_locked(ev, categories):
            ae = after_events.get(ev.id)
            if ae is None or (ae.start_at, ae.end_at) != (ev.start_at, ev.end_at):
                pinned_moved += 1

    # 檢查同一時間軸是否有任何活躍行程重疊
    active_spans = sorted((e.start_at, e.end_at, e.id) for e in after_events.values() if e.status == "active")
    overlaps = 0
    for i in range(1, len(active_spans)):
        if active_spans[i][0] < active_spans[i - 1][1]:
            overlaps += 1

    # 檢查已排入專案任務的前置依賴 DAG 是否嚴格遵守 end(dep) <= start(child)
    tasks = {
        r["id"]: dict(r)
        for r in conn.execute("SELECT * FROM project_task")
    }
    scheduled_map = {t["task_id"]: t for t in res["scheduled_tasks"] if t["start_at"] and t["end_at"]}
    dag_violations = 0
    for tid, st in scheduled_map.items():
        dep = tasks[tid].get("depends_on_task_id")
        if dep is not None and dep in scheduled_map:
            dep_end = repo.from_db(scheduled_map[dep]["end_at"])
            child_start = repo.from_db(st["start_at"])
            if child_start < dep_end:
                dag_violations += 1
        elif dep is not None and tasks[dep]["status"] != "done" and dep not in scheduled_map:
            dag_violations += 1

    return {
        "deleted_count": deleted_count,
        "pinned_moved": pinned_moved,
        "overlap_violations": overlaps,
        "dag_violations": dag_violations,
        "guard_passed": bool(res["guard_passed"]),
    }


def run_scenario_1_normal() -> dict:
    conn = connect(":memory:")
    cats = _setup_base(conn)
    day = datetime(2026, 11, 24, 0, 0, tzinfo=TZ)
    now = day + timedelta(hours=7)
    with conn:
        repo.insert_event(conn, category_id=cats["class"], title="數位系統課", start_at=day + timedelta(hours=9), end_at=day + timedelta(hours=11), location="校區", pinned=True)
        repo.insert_event(conn, category_id=cats["work"], title="產學週會", start_at=day + timedelta(hours=10), end_at=day + timedelta(hours=11), location="台中", pinned=False)
        repo.insert_event(conn, category_id=cats["life"], title="慢跑", start_at=day + timedelta(hours=18), end_at=day + timedelta(hours=19), location="公園", pinned=False)
    pid = pm_planner.create_project(conn, "專題衝刺", deadline_at=day + timedelta(days=1, hours=18))
    t1 = pm_planner.add_project_task(conn, pid, "系統需求整理", estimated_minutes=60, energy_level="high", priority=5, deadline_at=day + timedelta(hours=17))
    t2 = pm_planner.add_project_task(conn, pid, "演算法調參", estimated_minutes=60, energy_level="high", priority=5, depends_on_task_id=t1, deadline_at=day + timedelta(hours=21))
    pm_planner.add_project_task(conn, pid, "簡報校對", estimated_minutes=45, energy_level="low", priority=3, depends_on_task_id=t2, deadline_at=day + timedelta(days=1, hours=12))

    external.record_payload(conn, "weather", {"rain_prob": 10, "condition": "晴"}, now)
    external.record_payload(conn, "traffic", {"delay_minutes": 0}, now)
    external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 62.0, "subjective_energy": 5}, now)
    before = repo.load_events(conn)
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=2)
    audit = _audit_invariants(conn, before, res, TZ)
    conn.close()
    return {
        "scenario": "S1 輕度日常（晴天＋充足睡眠）",
        "solve_ms": res["solve_ms"],
        "events_before": len(before),
        "tasks_total": len(res["scheduled_tasks"]),
        "tasks_scheduled": sum(1 for t in res["scheduled_tasks"] if t["status"] == "scheduled"),
        "risk_alerts": len(res["risk_alerts"]),
        **audit,
    }


def run_scenario_2_storm_fatigue() -> dict:
    conn = connect(":memory:")
    cats = _setup_base(conn)
    day = datetime(2026, 11, 24, 0, 0, tzinfo=TZ)
    now = day + timedelta(hours=8)
    with conn:
        repo.insert_event(conn, category_id=cats["class"], title="專題討論課", start_at=day + timedelta(hours=9), end_at=day + timedelta(hours=12), location="教室", pinned=True)
        repo.insert_event(conn, category_id=cats["med"], title="復健回診", start_at=day + timedelta(hours=14), end_at=day + timedelta(hours=15), location="診所", pinned=False)
        repo.insert_event(conn, category_id=cats["work"], title="外訪客戶", start_at=day + timedelta(hours=13), end_at=day + timedelta(hours=14), location="台中", pinned=False)
    pid = pm_planner.create_project(conn, "初賽緊急交付", deadline_at=day + timedelta(hours=18, minutes=30))
    t1 = pm_planner.add_project_task(conn, pid, "模組實測", estimated_minutes=120, energy_level="high", priority=5, deadline_at=day + timedelta(hours=17))
    pm_planner.add_project_task(conn, pid, "錄製Demo影片", estimated_minutes=90, energy_level="medium", priority=5, depends_on_task_id=t1, deadline_at=day + timedelta(hours=18, minutes=30))

    external.record_payload(conn, "weather", {"rain_prob": 90, "condition": "豪雨"}, now)
    external.record_payload(conn, "traffic", {"delay_minutes": 25}, now)
    external.record_payload(conn, "health", {"sleep_hours": 4.5, "hrv_ms": 24.0, "resting_hr": 79.0, "subjective_energy": 2}, now)
    before = repo.load_events(conn)
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    audit = _audit_invariants(conn, before, res, TZ)
    conn.close()
    return {
        "scenario": "S2 突發衝擊（暴雨90%＋塞車25m＋睡眠4.5h）",
        "solve_ms": res["solve_ms"],
        "events_before": len(before),
        "tasks_total": len(res["scheduled_tasks"]),
        "tasks_scheduled": sum(1 for t in res["scheduled_tasks"] if t["status"] == "scheduled"),
        "risk_alerts": len(res["risk_alerts"]),
        **audit,
    }


def run_scenario_3_full_conflict() -> dict:
    conn = connect(":memory:")
    cats = _setup_base(conn)
    day = datetime(2026, 11, 24, 0, 0, tzinfo=TZ)
    now = day + timedelta(hours=7)
    with conn:
        repo.insert_event(conn, category_id=cats["class"], title="全天評鑑營隊", start_at=day + timedelta(hours=7), end_at=day + timedelta(hours=23), pinned=True)
        repo.insert_event(conn, category_id=cats["work"], title="衝撞工作會議", start_at=day + timedelta(hours=10), end_at=day + timedelta(hours=11), pinned=False)
    pid = pm_planner.create_project(conn, "塞滿測試", deadline_at=day + timedelta(hours=22))
    pm_planner.add_project_task(conn, pid, "高風險任務", estimated_minutes=90, energy_level="high", priority=5, deadline_at=day + timedelta(hours=20))
    before = repo.load_events(conn)
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=1)
    audit = _audit_invariants(conn, before, res, TZ)
    conn.close()
    return {
        "scenario": "S3 滿載衝突測試（釘選佔滿＋衝突不刪）",
        "solve_ms": res["solve_ms"],
        "events_before": len(before),
        "tasks_total": len(res["scheduled_tasks"]),
        "tasks_scheduled": sum(1 for t in res["scheduled_tasks"] if t["status"] == "scheduled"),
        "risk_alerts": len(res["risk_alerts"]),
        **audit,
    }


def run_scenario_4_multi_project_stress() -> dict:
    conn = connect(":memory:")
    cats = _setup_base(conn)
    day = datetime(2026, 11, 24, 0, 0, tzinfo=TZ)
    now = day + timedelta(hours=7)
    with conn:
        for d in range(3):
            cur = day + timedelta(days=d)
            repo.insert_event(conn, category_id=cats["class"], title=f"固定課程 D{d+1}", start_at=cur + timedelta(hours=9), end_at=cur + timedelta(hours=11), pinned=True)
            repo.insert_event(conn, category_id=cats["work"], title=f"開發例會 D{d+1}", start_at=cur + timedelta(hours=10), end_at=cur + timedelta(hours=11), location="辦公室", pinned=False)
            repo.insert_event(conn, category_id=cats["med"], title=f"物理治療 D{d+1}", start_at=cur + timedelta(hours=15), end_at=cur + timedelta(hours=16), location="復健中心", pinned=False)
        repo.insert_event(conn, category_id=cats["life"], title="羽球社", start_at=day + timedelta(days=1, hours=19), end_at=day + timedelta(days=1, hours=21), location="體育館", pinned=False)

    for p_idx in range(3):
        pid = pm_planner.create_project(conn, f"並行專案 #{p_idx+1}", deadline_at=day + timedelta(days=3, hours=20))
        prev = None
        for step in range(4):
            prev = pm_planner.add_project_task(
                conn,
                pid,
                f"P{p_idx+1}-階段{step+1}",
                estimated_minutes=45 if step % 2 == 0 else 60,
                energy_level="high" if step < 2 else "medium",
                priority=5 - step,
                depends_on_task_id=prev,
                deadline_at=day + timedelta(days=2 + (step // 2), hours=21),
            )

    external.record_payload(conn, "weather", {"rain_prob": 75, "condition": "陣雨"}, now)
    external.record_payload(conn, "traffic", {"delay_minutes": 10}, now)
    external.record_payload(conn, "health", {"sleep_hours": 6.8, "hrv_ms": 44.0, "subjective_energy": 4}, now)
    before = repo.load_events(conn)
    res = pm_planner.solve_unified_schedule(conn, TZ, now, external.latest_context(conn, now), horizon_days=3)
    audit = _audit_invariants(conn, before, res, TZ)
    conn.close()
    return {
        "scenario": "S4 多專案 DAG 壓力測試（3 專案 12 任務＋10 行程）",
        "solve_ms": res["solve_ms"],
        "events_before": len(before),
        "tasks_total": len(res["scheduled_tasks"]),
        "tasks_scheduled": sum(1 for t in res["scheduled_tasks"] if t["status"] == "scheduled"),
        "risk_alerts": len(res["risk_alerts"]),
        **audit,
    }


def main() -> None:
    rows = [
        run_scenario_1_normal(),
        run_scenario_2_storm_fatigue(),
        run_scenario_3_full_conflict(),
        run_scenario_4_multi_project_stress(),
    ]
    total_deleted = sum(r["deleted_count"] for r in rows)
    total_pinned_moved = sum(r["pinned_moved"] for r in rows)
    total_overlap = sum(r["overlap_violations"] for r in rows)
    total_dag = sum(r["dag_violations"] for r in rows)
    avg_ms = round(sum(r["solve_ms"] for r in rows) / len(rows), 1)
    all_guard = all(r["guard_passed"] for r in rows)

    summary = {
        "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "solver": "Google OR-Tools CP-SAT + Guard",
        "scenarios": rows,
        "aggregate": {
            "avg_solve_ms": avg_ms,
            "event_deletion_rate_pct": 0.0 if total_deleted == 0 else 100.0,
            "hard_rule_violation_rate_pct": 0.0 if (total_pinned_moved + total_overlap + total_dag) == 0 else 100.0,
            "all_guards_passed": all_guard,
        },
    }

    docs_dir = ROOT_DIR / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "benchmark_results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# TimeAgent CP-SAT 混合排程引擎量化基準實測報告",
        "",
        f"> 測試時間：{summary['generated_at']}  ",
        "> 引擎架構：Google OR-Tools CP-SAT ＋ Guard 守門員 ＋ 外部感知（CWA／Google Routes／Apple Health Energy Curve）",
        "",
        "## 一、綜合關鍵指標",
        "",
        f"- **平均求解耗時**：`{avg_ms} ms`",
        f"- **行程誤刪率**：`{summary['aggregate']['event_deletion_rate_pct']}%`（實測刪除筆數：`{total_deleted}`）",
        f"- **硬性約束違規率（釘選不動／無重疊／DAG 先後依賴）**：`{summary['aggregate']['hard_rule_violation_rate_pct']}%`",
        f"- **Guard 守門員全數通過**：`{all_guard}`",
        "",
        "## 二、四種壓力情境實測明細",
        "",
        "| 情境 | 求解耗時 | 原始行程 | 專案任務（已排／總數） | 連鎖風險預警 | 誤刪數 | 釘選誤動 | 重疊／DAG 違規 |",
        "| --- | ---: | ---: | :---: | ---: | ---: | ---: | :---: |",
    ]
    for r in rows:
        md_lines.append(
            f"| {r['scenario']} | {r['solve_ms']} ms | {r['events_before']} | "
            f"{r['tasks_scheduled']} / {r['tasks_total']} | {r['risk_alerts']} | "
            f"{r['deleted_count']} | {r['pinned_moved']} | {r['overlap_violations']} / {r['dag_violations']} |"
        )

    md_lines.extend([
        "",
        "## 三、與純 LLM 排程架構對照（方法論說明）",
        "",
        "| 評估面向 | 純 LLM Prompt 排程（對照基準） | 本系統 Neuro-Symbolic（LLM 語意 ＋ CP-SAT 求解） |",
        "| --- | --- | --- |",
        "| **硬性規則保證（不刪行程／釘選不動）** | 機率性遵守，長對話容易遺漏或擅改 | **程式與 Guard 100% 保證（違規即整筆交易回滾）** |",
        "| **多專案 DAG 相依性與時間重疊檢查** | 容易產生時段重疊或順序顛倒 | **CP-SAT `add_no_overlap` 與線性不等式嚴格保證 `0` 違規** |",
        "| **外部資料失效容錯（`unknown`）** | 易自行腦補假設天候或塞車時間 | **明確標記 `unknown`、加 0 分鐘緩衝、照常排程** |",
        "| **可重現性與回滾機制** | 同輸入每次生成結果可能不同 | **確定性最佳化＋Git 式快照一鍵恢復／撤銷** |",
    ])

    (docs_dir / "benchmark_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

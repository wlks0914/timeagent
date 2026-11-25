"""統一 PM 工作夥伴 ＋ 情境感知 OR-Tools CP-SAT 融合排程核心。

保證原則：
1. 絕不自動刪除任何行程（經 guard.check_no_add_or_delete 把關）。
2. 釘選、整類釘選、未授權重排類型、已開始行程完全不動（經 guard.check_plan 把關）。
3. 同時求解「個人既定行程」與「PM 專案子任務（含前置依賴 DAG、習慣工時校準、精力曲線對齊、疲勞緩衝）」。
4. 當外部突發狀況導致上游任務排不下或逾期，主動產出下游連鎖風險預警與 Git 式可撤銷快照。
"""
from __future__ import annotations

import json
import sqlite3
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, tzinfo
from typing import Any

from ortools.sat.python import cp_model

from . import habits, health, repo, snapshot
from .guard import GuardViolation, Move, check_no_add_or_delete, check_plan, is_locked
from .models import Event
from .rescheduler import _merge, buffers_from_context


def _round_up_5(minutes: int) -> int:
    return max(15, ((minutes + 4) // 5) * 5)


def ensure_project_category(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM category WHERE name = '專案工作'").fetchone()
    if row:
        return int(row["id"])
    return repo.insert_category(conn, "專案工作", color="#1E4E86", pinned=False, allow_reschedule=True)


def create_project(
    conn: sqlite3.Connection,
    name: str,
    *,
    description: str = "",
    deadline_at: datetime | None = None,
) -> int:
    now_str = repo.to_db(repo.now_utc())
    dl_str = repo.to_db(deadline_at) if deadline_at else None
    with conn:
        return int(
            conn.execute(
                "INSERT INTO project (name, description, deadline_at, status, created_at) VALUES (?, ?, ?, 'active', ?)",
                (name.strip(), description.strip(), dl_str, now_str),
            ).lastrowid
        )


def add_project_task(
    conn: sqlite3.Connection,
    project_id: int,
    title: str,
    *,
    estimated_minutes: int = 60,
    energy_level: str = "medium",
    priority: int = 3,
    depends_on_task_id: int | None = None,
    deadline_at: datetime | None = None,
) -> int:
    now_str = repo.to_db(repo.now_utc())
    dl_str = repo.to_db(deadline_at) if deadline_at else None
    with conn:
        return int(
            conn.execute(
                """INSERT INTO project_task
                   (project_id, title, estimated_minutes, energy_level, priority, depends_on_task_id, deadline_at, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', ?)""",
                (project_id, title.strip(), estimated_minutes, energy_level, priority, depends_on_task_id, dl_str, now_str),
            ).lastrowid
        )


def list_projects_with_tasks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    projects = conn.execute("SELECT * FROM project ORDER BY id DESC").fetchall()
    tasks = conn.execute(
        """SELECT t.*, e.start_at AS scheduled_start, e.end_at AS scheduled_end
           FROM project_task t
           LEFT JOIN event e ON t.scheduled_event_id = e.id
           ORDER BY t.id"""
    ).fetchall()
    by_proj: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        by_proj[int(t["project_id"])].append(dict(t))
    return [dict(p) | {"tasks": by_proj[int(p["id"])]} for p in projects]


def decompose_goal_to_wbs(
    conn: sqlite3.Connection,
    project_id: int,
    goal_text: str,
    tz: tzinfo,
    now: datetime,
) -> list[int]:
    """將自然語言專案目標拆解為含先後依賴（DAG）與精力標註的 WBS 子任務。"""
    proj = conn.execute("SELECT * FROM project WHERE id = ?", (project_id,)).fetchone()
    if not proj:
        raise KeyError(f"找不到專案 {project_id}")

    base_deadline = (
        repo.from_db(proj["deadline_at"])
        if proj["deadline_at"]
        else now.astimezone(tz).replace(hour=22, minute=0, second=0, microsecond=0) + timedelta(days=1)
    )
    templates = [
        (f"{goal_text}：目標盤點與規劃", 60, "high", 5, base_deadline - timedelta(hours=8)),
        (f"{goal_text}：核心執行階段", 90, "high", 5, base_deadline - timedelta(hours=4)),
        (f"{goal_text}：檢查修正與測試", 60, "medium", 4, base_deadline - timedelta(hours=2)),
        (f"{goal_text}：收尾整理與交付", 45, "low", 3, base_deadline),
    ]
    created_ids: list[int] = []
    prev_id: int | None = None
    for title, mins, energy, prio, dl in templates:
        tid = add_project_task(
            conn,
            project_id,
            title,
            estimated_minutes=mins,
            energy_level=energy,
            priority=prio,
            depends_on_task_id=prev_id,
            deadline_at=dl,
        )
        created_ids.append(tid)
        prev_id = tid
    return created_ids


def create_structured_wbs(
    conn: sqlite3.Connection,
    project_id: int,
    tasks_spec: list[dict[str, Any]],
    tz: tzinfo,
    now: datetime,
) -> list[dict[str, Any]]:
    """依宿主 Agent 產生的結構化 WBS 規格驗證 DAG、寫入子任務並回傳含校準工時之任務清單。"""
    proj = conn.execute("SELECT id FROM project WHERE id = ?", (project_id,)).fetchone()
    if not proj:
        raise KeyError(f"找不到專案 {project_id}")
    if not tasks_spec:
        raise ValueError("WBS 任務清單不可為空，請至少提供一個子任務。")

    n = len(tasks_spec)
    normalized: list[dict[str, Any]] = []
    for idx, raw in enumerate(tasks_spec):
        if not isinstance(raw, dict):
            raise ValueError(f"第 {idx} 項任務格式必須為物件（dict）。")
        title = str(raw.get("title") or "").strip()
        if not title:
            raise ValueError(f"第 {idx} 項任務缺少有效的標題（title）。")

        est_raw = raw.get("estimated_minutes")
        if est_raw is None:
            estimated_minutes = 60
        else:
            if isinstance(est_raw, bool):
                raise ValueError(f"任務「{title}」的 estimated_minutes 必須為整數。")
            try:
                est_val = int(est_raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"任務「{title}」的 estimated_minutes 無效：{est_raw}") from exc
            if est_val <= 0:
                raise ValueError(f"任務「{title}」的預估工時必須大於 0 分鐘。")
            estimated_minutes = max(5, min(480, est_val))

        energy_raw = raw.get("energy_level")
        energy_level = "medium" if energy_raw is None else str(energy_raw).strip().lower()
        if energy_level not in ("high", "medium", "low"):
            raise ValueError(f"任務「{title}」的 energy_level 必須為 high、medium 或 low。")

        prio_raw = raw.get("priority")
        if prio_raw is None:
            priority = 3
        else:
            if isinstance(prio_raw, bool):
                raise ValueError(f"任務「{title}」的 priority 必須為 1 到 5 的整數。")
            try:
                prio_val = int(prio_raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"任務「{title}」的 priority 無效：{prio_raw}") from exc
            priority = max(1, min(5, prio_val))

        dep_idx = raw.get("depends_on_index")
        if dep_idx is not None:
            if isinstance(dep_idx, bool) or not isinstance(dep_idx, int):
                raise ValueError(f"任務「{title}」的 depends_on_index 必須為 0-based 整數索引。")
            if dep_idx < 0 or dep_idx >= n:
                raise ValueError(
                    f"任務「{title}」的 depends_on_index={dep_idx} 超出範圍（有效索引為 0..{n - 1}）。"
                )
            if dep_idx == idx:
                raise ValueError(f"任務「{title}」不可將自己設為前置相依任務（depends_on_index={dep_idx}）。")

        dl_raw = raw.get("deadline_iso")
        dl_dt: datetime | None = None
        if dl_raw is not None and str(dl_raw).strip():
            try:
                dl_dt = datetime.fromisoformat(str(dl_raw).strip().replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"任務「{title}」的 deadline_iso 格式無效：{dl_raw}") from exc
            if dl_dt.tzinfo is None:
                dl_dt = dl_dt.replace(tzinfo=tz)

        normalized.append(
            {
                "title": title,
                "estimated_minutes": estimated_minutes,
                "energy_level": energy_level,
                "priority": priority,
                "depends_on_index": dep_idx,
                "deadline_dt": dl_dt,
            }
        )

    # 先進行拓撲排序與循環依賴檢查，通過後才寫入資料庫
    children: dict[int, list[int]] = defaultdict(list)
    indegree = [0] * n
    for idx, spec in enumerate(normalized):
        dep = spec["depends_on_index"]
        if dep is not None:
            children[dep].append(idx)
            indegree[idx] += 1

    queue: deque[int] = deque(i for i in range(n) if indegree[i] == 0)
    topo_order: list[int] = []
    while queue:
        u = queue.popleft()
        topo_order.append(u)
        for v in children[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(topo_order) != n:
        raise ValueError("專案任務相依關係存在循環依賴（Cycle），請修正 depends_on_index 後重試。")

    habit_profile = habits.compute_habit_profile(conn)
    duration_mult = float(habit_profile["duration_multiplier"])
    aware_now = now if now.tzinfo is not None else now.replace(tzinfo=tz)
    now_str = repo.to_db(aware_now)
    index_to_task_id: dict[int, int] = {}
    results_by_idx: dict[int, dict[str, Any]] = {}

    with conn:
        for idx in topo_order:
            spec = normalized[idx]
            dep_idx = spec["depends_on_index"]
            dep_task_id = index_to_task_id[dep_idx] if dep_idx is not None else None
            dl_str = repo.to_db(spec["deadline_dt"]) if spec["deadline_dt"] else None
            tid = int(
                conn.execute(
                    """INSERT INTO project_task
                       (project_id, title, estimated_minutes, energy_level, priority,
                        depends_on_task_id, deadline_at, status, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', ?)""",
                    (
                        project_id,
                        spec["title"],
                        spec["estimated_minutes"],
                        spec["energy_level"],
                        spec["priority"],
                        dep_task_id,
                        dl_str,
                        now_str,
                    ),
                ).lastrowid
            )
            index_to_task_id[idx] = tid
            results_by_idx[idx] = {
                "task_id": tid,
                "title": spec["title"],
                "estimated_minutes": spec["estimated_minutes"],
                "calibrated_minutes": _round_up_5(int(round(spec["estimated_minutes"] * duration_mult))),
                "energy_level": spec["energy_level"],
                "priority": spec["priority"],
                "depends_on_task_id": dep_task_id,
                "deadline_at": dl_str,
            }

    return [results_by_idx[i] for i in range(n)]


def _load_event_meta(conn: sqlite3.Connection) -> dict[int, dict[str, Any]]:
    rows = conn.execute("SELECT event_id, energy_level, is_outdoor, project_task_id FROM event_meta").fetchall()
    return {int(r["event_id"]): dict(r) for r in rows}


def _collect_cascade_alerts(
    tasks_by_id: dict[int, dict[str, Any]],
    task_results: dict[int, dict[str, Any]],
) -> list[dict[str, Any]]:
    children: dict[int, list[int]] = defaultdict(list)
    for tid, t in tasks_by_id.items():
        dep = t.get("depends_on_task_id")
        if dep is not None and int(dep) in tasks_by_id:
            children[int(dep)].append(tid)

    def _downstream(root_id: int) -> list[str]:
        seen, queue, names = {root_id}, list(children[root_id]), []
        while queue:
            cur = queue.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            names.append(tasks_by_id[cur]["title"])
            queue.extend(children[cur])
        return names

    alerts: list[dict[str, Any]] = []
    for tid, res in task_results.items():
        if res["status"] != "at_risk":
            continue
        t = tasks_by_id[tid]
        downstream = _downstream(tid)
        alerts.append(
            {
                "task_id": tid,
                "task_title": t["title"],
                "project_id": t["project_id"],
                "project_name": t["project_name"],
                "severity": "high" if downstream or t["priority"] >= 4 else "medium",
                "reason": res["reason"],
                "downstream_impacted": downstream,
                "suggested_actions": [
                    f"建議將「{t['title']}」拆分為兩個較小工期時段" if t["calibrated_minutes"] >= 60 else f"建議調整「{t['title']}」優先級或截止時間",
                    *( [f"下游連帶受影響任務：{' → '.join(downstream)}"] if downstream else [] ),
                ],
            }
        )
    return alerts


def solve_unified_schedule(
    conn: sqlite3.Connection,
    tz: tzinfo,
    now: datetime,
    context: dict[str, Any],
    *,
    horizon_days: int = 3,
    day_start_hour: int = 7,
    day_end_hour: int = 23,
    apply: bool = True,
    time_limit_s: float = 10.0,
) -> dict[str, Any]:
    """統一求解個人行程與 PM 子任務，回傳完整排程前後對照、精力曲線與連鎖風險預警。"""
    t0 = time.perf_counter()
    origin = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    horizon_end = origin + timedelta(days=horizon_days)

    events = repo.load_events(conn, origin, horizon_end)
    categories = repo.load_categories(conn)
    meta_map = _load_event_meta(conn)
    habit_profile = habits.compute_habit_profile(conn)
    duration_mult = float(habit_profile["duration_multiplier"])
    energy_curve = health.compile_energy_curve(context.get("health"), chronotype=habit_profile["chronotype"])
    hourly_curve = energy_curve["hourly_curve"]
    curve_len = horizon_days * 24 + 3
    curve_arr = [int(hourly_curve[h % 24]) for h in range(curve_len)]
    curve_arr_low = [4 - int(hourly_curve[h % 24]) for h in range(curve_len)]

    # 讀取未完成的專案任務
    raw_tasks = conn.execute(
        """SELECT t.*, p.name AS project_name, p.deadline_at AS project_deadline
           FROM project_task t
           JOIN project p ON t.project_id = p.id
           WHERE t.status != 'done' AND p.status = 'active'
           ORDER BY t.priority DESC, t.id"""
    ).fetchall()

    tasks_by_id: dict[int, dict[str, Any]] = {}
    linked_event_ids: set[int] = set()
    for r in raw_tasks:
        d = dict(r)
        d["calibrated_minutes"] = _round_up_5(int(round(d["estimated_minutes"] * duration_mult)))
        tasks_by_id[int(d["id"])] = d
        if d["scheduled_event_id"] is not None:
            linked_event_ids.add(int(d["scheduled_event_id"]))

    events_by_id = {e.id: e for e in events}
    started_ids = {e.id for e in events if e.start_at <= now}

    # 已釘選或已開始的既定事件（包含被使用者手動釘選的專案事件）都固定不動
    fixed_events: list[Event] = []
    movable_personal: list[Event] = []
    for ev in events:
        if is_locked(ev, categories) or ev.id in started_ids:
            fixed_events.append(ev)
        elif ev.id in linked_event_ids:
            # 先前系統自動排入、且未被釘選或開始的專案事件，交由本次 PM 任務重新求解
            continue
        else:
            movable_personal.append(ev)

    movable_personal.sort(
        key=lambda ev: (ev.start_at, ev.end_at, ev.title, ev.location or "", ev.category_id)
    )

    def to_min(dt: datetime) -> int:
        return int((dt - origin).total_seconds() // 60)

    buffers = buffers_from_context(movable_personal, context)
    model = cp_model.CpModel()
    fixed_spans = [
        (s, e)
        for s, e in _merge((max(0, to_min(x.start_at)), to_min(x.end_at)) for x in fixed_events if to_min(x.end_at) > 0)
        if e > s
    ]
    intervals = [
        model.new_fixed_size_interval_var(s, e - s, f"fixed_{s}")
        for s, e in fixed_spans
    ]

    now_min = max(0, to_min(now))
    ev_vars: dict[int, tuple[cp_model.IntVar, cp_model.BoolVar, int]] = {}
    obj_terms: list[Any] = []

    # 1) 個人可移動行程
    for ev in movable_personal:
        dur = to_min(ev.end_at) - to_min(ev.start_at)
        buf = buffers.get(ev.id, 0)
        day = ev.start_at.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        orig = to_min(ev.start_at)
        lo = max(min(to_min(day + timedelta(hours=day_start_hour)) + buf, orig), now_min + buf)
        hi = max(to_min(day + timedelta(hours=day_end_hour)) - dur, orig)
        grid = range(-(-lo // 5) * 5, hi + 1, 5)
        values = sorted({v for v in grid if v >= 0} | ({orig} if 0 <= lo <= orig <= hi else set()))
        if not values:
            continue
        s = model.new_int_var_from_domain(cp_model.Domain.FromValues(values), f"ev_s_{ev.id}")
        p = model.new_bool_var(f"ev_p_{ev.id}")
        intervals.append(model.new_optional_interval_var(s - buf, dur + buf, s + dur, p, f"ev_iv_{ev.id}"))
        dev = model.new_int_var(0, horizon_days * 24 * 60, f"ev_dev_{ev.id}")
        model.add(dev >= s - orig).only_enforce_if(p)
        model.add(dev >= orig - s).only_enforce_if(p)
        model.add(dev == 0).only_enforce_if(~p)
        ev_vars[ev.id] = (s, p, orig)
        obj_terms.append(100_000 * p)
        obj_terms.append(-20 * dev)

    # 2) PM 專案子任務（已釘選之舊專案事件視為固定完成位置，其餘全部聯合最佳化）
    fixed_task_spans: dict[int, tuple[int, int]] = {}
    schedulable_tasks: list[dict[str, Any]] = []
    for tid, t in tasks_by_id.items():
        eid = t.get("scheduled_event_id")
        if eid is not None and int(eid) in events_by_id:
            ev = events_by_id[int(eid)]
            if is_locked(ev, categories) or ev.id in started_ids:
                fixed_task_spans[tid] = (to_min(ev.start_at), to_min(ev.end_at))
                continue
        schedulable_tasks.append(t)

    schedulable_tasks.sort(
        key=lambda t: (
            -int(t["priority"]),
            int(t["calibrated_minutes"]),
            t.get("deadline_at") or t.get("project_deadline") or "",
            t["title"],
        )
    )

    task_vars: dict[int, tuple[cp_model.IntVar, cp_model.BoolVar, int]] = {}
    rec_break_high = int(energy_curve["recovery_break_minutes"])
    max_hr = len(curve_arr) - 1
    is_large_horizon = horizon_days > 4 or len(schedulable_tasks) > 10

    for t in schedulable_tasks:
        tid = int(t["id"])
        dur = int(t["calibrated_minutes"])
        extra_rec = rec_break_high if (t["energy_level"] == "high" and rec_break_high > 0) else 0
        span_dur = dur + extra_rec
        eff_dl = t.get("deadline_at") or t.get("project_deadline")
        dl_min = to_min(repo.from_db(eff_dl)) if eff_dl else None

        # 結合 15 分鐘標準網格與固定／可動行程邊界起點（支援奇數分鐘 .ics 空檔，大尺度下僅納入緊迫／無法被 15 分格涵蓋之縫隙邊界）
        boundary_pts: set[int] = set()
        if not is_large_horizon:
            for fs, fe in fixed_spans:
                boundary_pts.add(fe)
                boundary_pts.add(-(-fe // 5) * 5)
                fs_fit = fs - span_dur
                boundary_pts.add(fs_fit)
                boundary_pts.add((fs_fit // 5) * 5)
            for ev in movable_personal:
                ev_e = to_min(ev.end_at)
                boundary_pts.add(ev_e)
                boundary_pts.add(-(-ev_e // 5) * 5)
                ev_fit = to_min(ev.start_at) - buffers.get(ev.id, 0) - span_dur
                boundary_pts.add(ev_fit)
                boundary_pts.add((ev_fit // 5) * 5)
            if dl_min is not None:
                dl_fit = dl_min - dur
                boundary_pts.add(dl_fit)
                boundary_pts.add((dl_fit // 5) * 5)

        cand_set: set[int] = set()
        for d_idx in range(horizon_days):
            d_lo = d_idx * 24 * 60 + day_start_hour * 60
            d_hi = d_idx * 24 * 60 + day_end_hour * 60 - span_dur
            lo = max(d_lo, now_min)
            if lo <= d_hi:
                start_tick = -(-lo // 15) * 15
                cand_set.update(range(start_tick, d_hi + 1, 15))
                cand_set.add(lo)
                lo_5m = -(-lo // 5) * 5
                if lo_5m <= d_hi:
                    cand_set.add(lo_5m)
                if is_large_horizon:
                    day_end = d_hi + span_dur
                    cur = lo
                    for fs, fe in fixed_spans:
                        if fe <= cur:
                            continue
                        if fs >= day_end:
                            break
                        if cur < fs and fs - cur >= span_dur:
                            first15 = -(-cur // 15) * 15
                            if first15 + span_dur > fs or (fs - cur) < span_dur + 15:
                                cand_set.add(cur)
                                cand_set.add(-(-cur // 5) * 5)
                                cand_set.add(fs - span_dur)
                                cand_set.add(((fs - span_dur) // 5) * 5)
                        cur = max(cur, fe)
                    if cur < day_end and day_end - cur >= span_dur:
                        first15 = -(-cur // 15) * 15
                        if first15 + span_dur > day_end or (day_end - cur) < span_dur + 15:
                            cand_set.add(cur)
                            cand_set.add(-(-cur // 5) * 5)
                            cand_set.add(d_hi)
                for bp in boundary_pts:
                    if lo <= bp <= d_hi:
                        cand_set.add(bp)

        candidate_vals = sorted(
            v
            for v in cand_set
            if not any(fs < v + span_dur and fe > v for fs, fe in fixed_spans)
        )
        if not candidate_vals:
            continue

        s = model.new_int_var_from_domain(cp_model.Domain.FromValues(candidate_vals), f"t_s_{tid}")
        p = model.new_bool_var(f"t_p_{tid}")
        intervals.append(model.new_optional_interval_var(s, span_dur, s + span_dur, p, f"t_iv_{tid}"))
        task_vars[tid] = (s, p, dur)

        # 全區間 4 切片精力曲線對齊（嚴格門控於 p，未排入時貢獻為 0）
        offsets = [0, dur // 3, (2 * dur) // 3, max(0, dur - 1)]
        target_curve = curve_arr_low if t["energy_level"] == "low" else curve_arr
        e_vars: list[cp_model.IntVar] = []
        for k, offset in enumerate(offsets):
            abs_hr_k = model.new_int_var(0, max_hr, f"t_ah_{tid}_{k}")
            model.add_division_equality(abs_hr_k, s + offset, 60)
            e_k = model.new_int_var(1, 3, f"t_ek_{tid}_{k}")
            model.add_element(abs_hr_k, target_curve, e_k)
            e_vars.append(e_k)

        eff_e_sum = model.new_int_var(0, 12, f"t_es_{tid}")
        model.add(eff_e_sum == sum(e_vars)).only_enforce_if(p)
        model.add(eff_e_sum == 0).only_enforce_if(~p)

        priority = int(t["priority"])
        obj_terms.append(40_000 * priority * p)
        if t["energy_level"] == "high":
            obj_terms.append(300 * eff_e_sum)
        elif t["energy_level"] == "medium":
            obj_terms.append(100 * eff_e_sum)
        else:
            obj_terms.append(200 * eff_e_sum)

        # 準時達標加權 + 連續遲交懲罰（避免一旦逾期便放棄就近排入）
        if dl_min is not None:
            on_time = model.new_bool_var(f"t_ot_{tid}")
            model.add(s + dur <= dl_min).only_enforce_if(on_time)
            model.add(on_time <= p)
            obj_terms.append(15_000 * priority * on_time)

            late_ub = max(horizon_days * 1440, candidate_vals[-1] + dur - dl_min)
            late_min = model.new_int_var(0, late_ub, f"t_late_{tid}")
            model.add(late_min >= s + dur - dl_min).only_enforce_if(p)
            model.add(late_min == 0).only_enforce_if(~p)
            obj_terms.append(-25 * late_min)

        # 鼓勵儘早排入（嚴格門控於 p，未排入時懲罰為 0）
        max_tp = max(horizon_days * 24 * 4, candidate_vals[-1] // 15 + 1)
        raw_time_pen = model.new_int_var(0, max_tp, f"t_rtp_{tid}")
        model.add_division_equality(raw_time_pen, s, 15)
        eff_time_pen = model.new_int_var(0, max_tp, f"t_tp_{tid}")
        model.add(eff_time_pen == raw_time_pen).only_enforce_if(p)
        model.add(eff_time_pen == 0).only_enforce_if(~p)
        obj_terms.append(-2 * eff_time_pen)

    # 3) PM DAG 前置相依硬性約束
    for t in schedulable_tasks:
        tid = int(t["id"])
        dep = t.get("depends_on_task_id")
        if tid not in task_vars or dep is None:
            continue
        dep_id = int(dep)
        s_child, p_child, _ = task_vars[tid]
        if dep_id in fixed_task_spans:
            _, dep_end = fixed_task_spans[dep_id]
            model.add(s_child >= dep_end).only_enforce_if(p_child)
        elif dep_id in task_vars:
            s_dep, p_dep, dur_dep = task_vars[dep_id]
            model.add(p_child <= p_dep)
            model.add(s_child >= s_dep + dur_dep).only_enforce_if([p_child, p_dep])
        elif dep_id in tasks_by_id:
            # 上游任務根本沒有任何可用空檔 → 下游也不可假裝排入
            model.add(p_child == 0)

    model.add_no_overlap(intervals)
    if obj_terms:
        model.maximize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = min(time_limit_s, 2.0)
    solver.parameters.num_search_workers = 4
    solver.parameters.relative_gap_limit = 0.002 if is_large_horizon else 0.0
    solve_status = solver.solve(model)
    solved = solve_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    moves: list[Move] = []
    conflicts: list[int] = []
    task_results: dict[int, dict[str, Any]] = {}

    if solved:
        for ev in movable_personal:
            if ev.id not in ev_vars:
                conflicts.append(ev.id)
                continue
            s_var, p_var, orig_min = ev_vars[ev.id]
            if not solver.boolean_value(p_var):
                conflicts.append(ev.id)
                continue
            chosen = solver.value(s_var)
            if chosen != orig_min:
                new_start = origin + timedelta(minutes=chosen)
                moves.append(Move(ev.id, new_start, new_start + (ev.end_at - ev.start_at)))

        for tid, t in tasks_by_id.items():
            eff_dl = t.get("deadline_at") or t.get("project_deadline")
            dl_dt = repo.from_db(eff_dl) if eff_dl else None
            if tid in fixed_task_spans:
                st_m, en_m = fixed_task_spans[tid]
                st_dt = origin + timedelta(minutes=st_m)
                en_dt = origin + timedelta(minutes=en_m)
                late = dl_dt is not None and en_dt > dl_dt
                task_results[tid] = {
                    "task_id": tid,
                    "title": t["title"],
                    "status": "at_risk" if late else "scheduled",
                    "start_at": repo.to_db(st_dt),
                    "end_at": repo.to_db(en_dt),
                    "reason": "已超過截止時間" if late else "",
                }
            elif tid in task_vars and solver.boolean_value(task_vars[tid][1]):
                st_m = solver.value(task_vars[tid][0])
                dur_m = task_vars[tid][2]
                st_dt = origin + timedelta(minutes=st_m)
                en_dt = st_dt + timedelta(minutes=dur_m)
                late = dl_dt is not None and en_dt > dl_dt
                task_results[tid] = {
                    "task_id": tid,
                    "title": t["title"],
                    "status": "at_risk" if late else "scheduled",
                    "start_at": repo.to_db(st_dt),
                    "end_at": repo.to_db(en_dt),
                    "reason": (
                        f"受限於可用時段與體力緩衝，預計 {en_dt.astimezone(tz):%m/%d %H:%M} 完成已超過截止時間"
                        if late
                        else ""
                    ),
                }
            else:
                task_results[tid] = {
                    "task_id": tid,
                    "title": t["title"],
                    "status": "at_risk",
                    "start_at": None,
                    "end_at": None,
                    "reason": "考量固定行程、外部延誤與精力緩衝後，未來數日內無法排入此任務（或受上游任務卡住）",
                }
    else:
        for tid, t in tasks_by_id.items():
            task_results[tid] = {
                "task_id": tid,
                "title": t["title"],
                "status": "at_risk",
                "start_at": None,
                "end_at": None,
                "reason": "求解器未找到可行解，已保持原排程不動",
            }

    risk_alerts = _collect_cascade_alerts(tasks_by_id, task_results)
    before_personal = {e.id: e for e in movable_personal + fixed_events}
    guard_ok = True
    snap_id = None

    try:
        check_plan(before_personal, moves, categories)
    except GuardViolation:
        guard_ok = False
        moves = []

    if apply and solved and guard_ok:
        all_ids_before = {r[0] for r in conn.execute("SELECT id FROM event")}
        inserted_task_event_ids: set[int] = set()
        with conn:
            proj_cat_id = ensure_project_category(conn)
            snap_id = snapshot.take(conn, "reschedule", f"{now:%Y-%m-%d %H:%M} 情境感知 CP-SAT 重排前")
            run_status = "applied" if (moves or conflicts or task_results) else "no_change"
            run_id = conn.execute(
                """INSERT INTO reschedule_run (snapshot_id, ran_at, status, context_json, moved_count, conflict_count)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    snap_id,
                    repo.to_db(now),
                    run_status,
                    json.dumps(context, ensure_ascii=False),
                    len(moves),
                    len(conflicts),
                ),
            ).lastrowid

            for m in moves:
                old = before_personal[m.event_id]
                repo.move_event(conn, m.event_id, m.new_start, m.new_end)
                conn.execute(
                    """INSERT INTO reschedule_change (run_id, event_id, kind, old_start, old_end, new_start, new_end)
                       VALUES (?, ?, 'move', ?, ?, ?, ?)""",
                    (
                        run_id,
                        m.event_id,
                        repo.to_db(old.start_at),
                        repo.to_db(old.end_at),
                        repo.to_db(m.new_start),
                        repo.to_db(m.new_end),
                    ),
                )
            for eid in conflicts:
                repo.mark_conflict(conn, eid)
                conn.execute(
                    "INSERT INTO reschedule_change (run_id, event_id, kind, reason) VALUES (?, ?, 'conflict', ?)",
                    (run_id, eid, "受限於外部緩衝與固定行程，今日可用時段排不下"),
                )

            for tid, res in task_results.items():
                t = tasks_by_id[tid]
                existing_eid = t.get("scheduled_event_id")
                if res["start_at"] and res["end_at"]:
                    st_dt = repo.from_db(res["start_at"])
                    en_dt = repo.from_db(res["end_at"])
                    if existing_eid and conn.execute("SELECT 1 FROM event WHERE id = ?", (int(existing_eid),)).fetchone():
                        eid_val = int(existing_eid)
                        if eid_val not in {fe.id for fe in fixed_events}:
                            repo.move_event(conn, eid_val, st_dt, en_dt)
                    else:
                        eid_val = repo.insert_event(
                            conn,
                            category_id=proj_cat_id,
                            title=f"[專案] {t['title']}",
                            start_at=st_dt,
                            end_at=en_dt,
                        )
                        inserted_task_event_ids.add(eid_val)
                        conn.execute(
                            """INSERT INTO event_meta (event_id, energy_level, is_outdoor, project_task_id)
                               VALUES (?, ?, 0, ?)
                               ON CONFLICT(event_id) DO UPDATE SET
                                 energy_level = excluded.energy_level,
                                 project_task_id = excluded.project_task_id""",
                            (eid_val, t["energy_level"], tid),
                        )
                    conn.execute(
                        "UPDATE project_task SET status = ?, scheduled_event_id = ? WHERE id = ?",
                        (res["status"], eid_val, tid),
                    )
                else:
                    if existing_eid and int(existing_eid) in events_by_id:
                        repo.mark_conflict(conn, int(existing_eid))
                    conn.execute("UPDATE project_task SET status = 'at_risk' WHERE id = ?", (tid,))

            all_ids_after = {r[0] for r in conn.execute("SELECT id FROM event")}
            check_no_add_or_delete(all_ids_before, all_ids_after - inserted_task_event_ids)

    solve_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "solved": solved and guard_ok,
        "guard_passed": guard_ok,
        "solve_ms": solve_ms,
        "snapshot_id": snap_id,
        "duration_multiplier": duration_mult,
        "buffers": buffers,
        "energy_curve": energy_curve,
        "moves": [
            {
                "event_id": m.event_id,
                "title": before_personal[m.event_id].title,
                "old_start": repo.to_db(before_personal[m.event_id].start_at),
                "old_end": repo.to_db(before_personal[m.event_id].end_at),
                "new_start": repo.to_db(m.new_start),
                "new_end": repo.to_db(m.new_end),
            }
            for m in moves
        ],
        "conflicts": [{"event_id": eid, "title": before_personal[eid].title} for eid in conflicts],
        "scheduled_tasks": list(task_results.values()),
        "risk_alerts": risk_alerts,
        "after_events": [e.model_dump(mode="json") for e in repo.load_events(conn, origin, horizon_end)],
    }


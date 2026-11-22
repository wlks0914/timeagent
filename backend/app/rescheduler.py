"""每日自動重排：用 OR-Tools CP-SAT 求解，不讓 LLM 排程。

規則：
- 釘選、整類釘選、未授權重排的類型 → 固定區塊，根本不會變成變數。
- 可移動的行程只在「同一天的可用時段」內移動，長度不變。
- 排不下的行程留在原位、標成衝突，絕不刪除。
- 目標：先讓最多行程排得下，再讓移動距離最小（沒必要就不動）。
"""
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo

from ortools.sat.python import cp_model

from . import repo, snapshot
from .guard import GuardViolation, Move, check_no_add_or_delete, check_plan, is_locked
from .models import Category, Event


@dataclass
class Plan:
    moves: list[Move] = field(default_factory=list)
    conflicts: list[int] = field(default_factory=list)
    solved: bool = True


def _merge(spans):
    merged: list[list[int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return merged


def reschedule(events: list[Event], categories: dict[int, Category], tz: tzinfo, *,
               now: datetime | None = None, day_start_hour: int = 7, day_end_hour: int = 23,
               step_minutes: int = 5, buffers: dict[int, int] | None = None,
               time_limit_s: float = 10.0) -> Plan:
    """buffers：行程前要空出的分鐘數（例如公車誤點 → 提早出門）。"""
    if not events:
        return Plan()
    buffers = buffers or {}
    origin = min(e.start_at for e in events).astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)

    def minutes(dt: datetime) -> int:
        return int((dt - origin).total_seconds() // 60)

    started = {e.id for e in events if now is not None and e.start_at <= now}
    fixed = [e for e in events if is_locked(e, categories) or e.id in started]
    fixed_ids = {e.id for e in fixed}
    movable = [e for e in events if e.id not in fixed_ids]

    model = cp_model.CpModel()
    intervals = [
        model.new_fixed_size_interval_var(s, e - s, f"fixed_{s}")
        for s, e in _merge((minutes(x.start_at), minutes(x.end_at)) for x in fixed)
    ]
    starts, placed, devs = {}, {}, []
    for ev in movable:
        dur = minutes(ev.end_at) - minutes(ev.start_at)
        buf = buffers.get(ev.id, 0)
        day = ev.start_at.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        orig = minutes(ev.start_at)
        lo = min(minutes(day + timedelta(hours=day_start_hour)) + buf, orig)
        hi = max(minutes(day + timedelta(hours=day_end_hour)) - dur, orig)
        if now is not None:
            lo = max(lo, minutes(now) + buf)
        grid = range(-(-lo // step_minutes) * step_minutes, hi + 1, step_minutes)
        values = sorted({v for v in grid} | ({orig} if lo <= orig <= hi else set()))
        if not values:
            continue  # 沒有任何合法位置：留在原位，下面會標成衝突
        s = model.new_int_var_from_domain(cp_model.Domain.FromValues(values), f"s{ev.id}")
        p = model.new_bool_var(f"p{ev.id}")
        intervals.append(model.new_optional_interval_var(s - buf, dur + buf, s + dur, p, f"iv{ev.id}"))
        d = model.new_int_var(0, 7 * 24 * 60, f"d{ev.id}")
        model.add(d >= s - orig).only_enforce_if(p)
        model.add(d >= orig - s).only_enforce_if(p)
        model.add(d == 0).only_enforce_if(~p)
        starts[ev.id], placed[ev.id] = s, p
        devs.append(d)

    model.add_no_overlap(intervals)
    big = 7 * 24 * 60 * (len(movable) + 1)
    model.maximize(big * sum(placed.values()) - sum(devs))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Plan(solved=False)  # 求解失敗：完全不動

    plan = Plan()
    for ev in movable:
        if ev.id not in starts or not solver.boolean_value(placed[ev.id]):
            plan.conflicts.append(ev.id)
            continue
        new_start = origin + timedelta(minutes=solver.value(starts[ev.id]))
        if solver.value(starts[ev.id]) != minutes(ev.start_at):
            plan.moves.append(Move(ev.id, new_start, new_start + (ev.end_at - ev.start_at)))
    return plan


def buffers_from_context(events: list[Event], context: dict) -> dict[int, int]:
    """外部狀態 → 緩衝時間。來源是 unknown 就不加（不假設），驗收 17。"""
    extra_minutes = 0

    bus = context.get("bus", {})
    if bus.get("status") == "ok":
        extra_minutes += max(0, int(bus.get("delay_minutes", 0)))

    traffic = context.get("traffic", {})
    if traffic.get("status") == "ok":
        extra_minutes += max(0, int(traffic.get("delay_minutes", 0)))

    weather = context.get("weather", {})
    if weather.get("status") == "ok" and int(weather.get("rain_prob", 0)) >= 70:
        extra_minutes += 10

    if extra_minutes <= 0:
        return {}
    return {e.id: extra_minutes for e in events if e.location}


def run_daily(conn: sqlite3.Connection, tz: tzinfo, now: datetime, context: dict,
              horizon_days: int = 1) -> dict:
    """排程器每天呼叫一次：存快照 → 求解 → 守門 → 套用 → 記錄。"""
    start = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    events = repo.load_events(conn, start, start + timedelta(days=horizon_days + 1))
    categories = repo.load_categories(conn)
    before = {e.id: e for e in events}
    all_ids_before = {r[0] for r in conn.execute("SELECT id FROM event")}

    with conn:
        snap_id = snapshot.take(conn, "reschedule", f"{now:%Y-%m-%d} 自動重排前")
        plan = reschedule(events, categories, tz, now=now, buffers=buffers_from_context(events, context))
        status = "applied" if plan.moves or plan.conflicts else "no_change"
        try:
            check_plan(before, plan.moves, categories)
        except GuardViolation:
            status, plan = "rejected_by_guard", Plan(solved=False)
        if not plan.solved and status != "rejected_by_guard":
            status = "failed"
        run_id = conn.execute(
            """INSERT INTO reschedule_run (snapshot_id, ran_at, status, context_json, moved_count, conflict_count)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (snap_id, repo.to_db(now), status, json.dumps(context, ensure_ascii=False),
             len(plan.moves), len(plan.conflicts)),
        ).lastrowid
        for m in plan.moves:
            old = before[m.event_id]
            repo.move_event(conn, m.event_id, m.new_start, m.new_end)
            conn.execute(
                """INSERT INTO reschedule_change (run_id, event_id, kind, old_start, old_end, new_start, new_end)
                   VALUES (?, ?, 'move', ?, ?, ?, ?)""",
                (run_id, m.event_id, repo.to_db(old.start_at), repo.to_db(old.end_at),
                 repo.to_db(m.new_start), repo.to_db(m.new_end)),
            )
        for event_id in plan.conflicts:
            repo.mark_conflict(conn, event_id)
            conn.execute(
                "INSERT INTO reschedule_change (run_id, event_id, kind, reason) VALUES (?, ?, 'conflict', ?)",
                (run_id, event_id, "可用時段內排不下"),
            )
        check_no_add_or_delete(all_ids_before, {r[0] for r in conn.execute("SELECT id FROM event")})
    return {"run_id": run_id, "status": status, "moved": len(plan.moves), "conflicts": plan.conflicts}

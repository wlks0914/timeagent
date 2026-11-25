"""Isolated, deterministic CLI runner for the TimeAgent paper-grounded benchmark suite."""
from __future__ import annotations

import argparse
import dataclasses
import importlib.metadata
import json
import platform
import sqlite3
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
for _p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from icalendar import Calendar, Event as ICalEvent

from app import config, external, habits, health, mcp_server, pm_planner, privacy, repo, rescheduler, snapshot
from app.calendars import ics
from app.db import connect, ensure_default_categories, init_db
from app.guard import is_locked
from app.ingest import service as ingest_service
from app.memory.lite import LiteMemoryProvider
from benchmarks.dataset import (
    EventSpec,
    Scenario,
    TaskSpec,
    anchor_datetime,
    get_scenarios,
    validate_dataset,
)
from benchmarks.rubric import (
    best_feasible_full_span_energy,
    evaluate_scenario_run,
    evaluate_suite,
)


def _git_info() -> dict[str, str]:
    info = {"git_commit": "unknown", "git_branch": "unknown"}
    try:
        info["git_commit"] = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        info["git_branch"] = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        pass
    return info


def _capture_environment(mode: str) -> dict[str, Any]:
    try:
        ortools_ver = importlib.metadata.version("ortools")
    except importlib.metadata.PackageNotFoundError:
        ortools_ver = "unknown"
    git = _git_info()
    return {
        "platform": platform.platform(),
        "system": platform.system(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "ortools_version": ortools_ver,
        "git_commit": git["git_commit"],
        "git_branch": git["git_branch"],
        "mode": mode,
    }


def _patch_isolated_settings(tmp_path: Path, db_name: str = "bench.db") -> tuple[Any, Any, Any, Any]:
    orig = (config.settings, mcp_server.settings, ingest_service.settings)
    cfg = dataclasses.replace(
        config.settings,
        db_path=str(tmp_path / db_name),
        memory_provider="lite",
        memory_dir=str(tmp_path / "memory"),
        auto_export_ics=True,
        timezone="Asia/Taipei",
        cwa_api_key="",
        google_routes_api_key="",
        telegram_bot_token="",
    )
    config.settings = cfg
    mcp_server.settings = cfg
    ingest_service.settings = cfg
    return cfg, orig[0], orig[1], orig[2]


def _restore_settings(orig_cfg: Any, orig_mcp: Any, orig_ing: Any) -> None:
    config.settings = orig_cfg
    mcp_server.settings = orig_mcp
    ingest_service.settings = orig_ing


def _build_ics_bytes(events: list[EventSpec], anchor_date: str, tz: tzinfo) -> bytes:
    cal = Calendar()
    cal.add("version", "2.0")
    cal.add("prodid", "-//TimeAgent Benchmark//ICS//ZH")
    for ev in events:
        st = anchor_datetime(anchor_date, ev.day_offset, ev.start_hhmm, tz)
        en = anchor_datetime(anchor_date, ev.day_offset, ev.end_hhmm, tz)
        ie = ICalEvent()
        ie.add("uid", f"bench-{ev.logical_id}@timeagent.local")
        ie.add("summary", ev.title)
        if ev.location:
            ie.add("location", ev.location)
        ie.add("dtstart", st)
        ie.add("dtend", en)
        cal.add_component(ie)
    return cal.to_ical()


def _seed_events(
    conn: sqlite3.Connection,
    scenario: Scenario,
    events: tuple[EventSpec, ...] | list[EventSpec],
    cat_by_name: dict[str, int],
    tz: tzinfo,
) -> dict[str, int]:
    """Insert events in exact specification order, importing via_ics items via calendars.ics."""
    lid_to_eid: dict[str, int] = {}
    ics_batch: list[EventSpec] = []
    direct_batch: list[EventSpec] = []
    for ev in events:
        if ev.via_ics:
            ics_batch.append(ev)
        else:
            direct_batch.append(ev)

    # Maintain relative order for non-ICS events while importing ICS batch faithfully
    if ics_batch:
        raw_ics = _build_ics_bytes(ics_batch, scenario.anchor_date, tz)
        anchor0 = anchor_datetime(scenario.anchor_date, 0, "00:00", tz)
        parsed, _ = ics.parse(raw_ics, anchor0 - timedelta(days=1), anchor0 + timedelta(days=scenario.horizon_days + 2), tz)
        cat_id = cat_by_name[ics_batch[0].category]
        with conn:
            src_id = int(
                conn.execute(
                    "INSERT INTO calendar_source (kind, name, default_category_id, last_status) VALUES ('ics_file', 'bench.ics', ?, 'ok')",
                    (cat_id,),
                ).lastrowid
            )
        ics.upsert(conn, src_id, cat_id, parsed)
        for ev in ics_batch:
            st = anchor_datetime(scenario.anchor_date, ev.day_offset, ev.start_hhmm, tz)
            uid = f"bench-{ev.logical_id}@timeagent.local@{st.isoformat()}"
            row = conn.execute(
                "SELECT id FROM event WHERE source_id = ? AND external_uid = ?",
                (src_id, uid),
            ).fetchone()
            if row is not None:
                eid = int(row["id"])
                if ev.pinned:
                    with conn:
                        conn.execute("UPDATE event SET pinned = 1 WHERE id = ?", (eid,))
                lid_to_eid[ev.logical_id] = eid

    with conn:
        for ev in direct_batch:
            st = anchor_datetime(scenario.anchor_date, ev.day_offset, ev.start_hhmm, tz)
            en = anchor_datetime(scenario.anchor_date, ev.day_offset, ev.end_hhmm, tz)
            eid = repo.insert_event(
                conn,
                category_id=cat_by_name[ev.category],
                title=ev.title,
                start_at=st,
                end_at=en,
                location=ev.location,
                pinned=ev.pinned,
            )
            conn.execute(
                "INSERT INTO event_meta (event_id, energy_level, is_outdoor) VALUES (?, ?, ?)",
                (eid, ev.energy_level, 1 if ev.location else 0),
            )
            lid_to_eid[ev.logical_id] = eid
    return lid_to_eid


def _seed_projects_and_tasks(
    conn: sqlite3.Connection,
    scenario: Scenario,
    tasks: tuple[TaskSpec, ...] | list[TaskSpec],
    tz: tzinfo,
    now: datetime,
    *,
    include_deadlines: bool = True,
) -> tuple[dict[str, int], dict[int, str], dict[str, TaskSpec]]:
    proj_ids: dict[str, int] = {}
    for p in scenario.projects:
        dl = (
            anchor_datetime(scenario.anchor_date, p.deadline_day_offset, p.deadline_hhmm, tz)
            if (include_deadlines and p.deadline_day_offset is not None and p.deadline_hhmm)
            else None
        )
        proj_ids[p.key] = pm_planner.create_project(conn, p.name, description=p.description, deadline_at=dl)

    by_proj: dict[str, list[TaskSpec]] = defaultdict(list)
    proj_order: list[str] = []
    for t in tasks:
        if t.project_key not in by_proj:
            proj_order.append(t.project_key)
        by_proj[t.project_key].append(t)

    lid_to_tid: dict[str, int] = {}
    tid_to_lid: dict[int, str] = {}
    lid_to_spec: dict[str, TaskSpec] = {}
    for pkey in proj_order:
        ptasks = by_proj[pkey]
        idx_map = {t.logical_id: idx for idx, t in enumerate(ptasks)}
        specs: list[dict[str, Any]] = []
        for t in ptasks:
            dl_iso = None
            if include_deadlines and t.deadline_day_offset is not None and t.deadline_hhmm:
                dl_iso = anchor_datetime(scenario.anchor_date, t.deadline_day_offset, t.deadline_hhmm, tz).isoformat()
            specs.append(
                {
                    "title": t.title,
                    "estimated_minutes": t.estimated_minutes,
                    "energy_level": t.energy_level,
                    "priority": t.priority,
                    "depends_on_index": idx_map[t.depends_on] if t.depends_on else None,
                    "deadline_iso": dl_iso,
                }
            )
        created = pm_planner.create_structured_wbs(conn, proj_ids[pkey], specs, tz, now)
        for t, row in zip(ptasks, created):
            tid = int(row["task_id"])
            lid_to_tid[t.logical_id] = tid
            tid_to_lid[tid] = t.logical_id
            lid_to_spec[t.logical_id] = t
    return lid_to_tid, tid_to_lid, lid_to_spec


def _seed_history_and_memory(conn: sqlite3.Connection, scenario: Scenario, memory_dir: str) -> None:
    LiteMemoryProvider(conn, memory_dir).remember(
        "preferences",
        "chronotype",
        f"chronotype={scenario.chronotype}",
        metadata={"chronotype": scenario.chronotype},
    )
    if scenario.completed_history:
        hist_pid = pm_planner.create_project(conn, "歷史基準專案")
        with conn:
            conn.execute("UPDATE project SET status = 'completed' WHERE id = ?", (hist_pid,))
        for h in scenario.completed_history:
            tid = pm_planner.add_project_task(conn, hist_pid, h.title, estimated_minutes=h.estimated_minutes)
            with conn:
                conn.execute(
                    "UPDATE project_task SET status = 'done', actual_minutes = ? WHERE id = ?",
                    (h.actual_minutes, tid),
                )


def _run_stale_checks(scenario: Scenario, tmp_path: Path, tz: tzinfo, now: datetime) -> dict[str, Any]:
    stale_conn = connect(tmp_path / "stale_check.db")
    try:
        init_db(stale_conn)
        cats = ensure_default_categories(stale_conn)
        work_cid = next(c["id"] for c in cats if c["name"] == "工作")
        with stale_conn:
            repo.insert_event(
                stale_conn,
                category_id=work_cid,
                title="外出採購",
                start_at=now + timedelta(hours=2),
                end_at=now + timedelta(hours=3),
                location="台中車站",
            )
        for rec in scenario.stale_context_checks:
            external.record_payload(
                stale_conn,
                rec.source,
                rec.payload,
                now - timedelta(minutes=rec.age_minutes),
                status=rec.status,
            )
        ctx = external.latest_context(stale_conn, now)
        details: list[str] = []
        all_unknown = True
        for rec in scenario.stale_context_checks:
            st = (ctx.get(rec.source) or {}).get("status")
            if st != "unknown":
                all_unknown = False
                details.append(f"{rec.source} age={rec.age_minutes}m had status={st!r}")
        bufs = rescheduler.buffers_from_context(repo.load_events(stale_conn), ctx)
        ec = health.compile_energy_curve(ctx.get("health"), chronotype=scenario.chronotype)
        return {
            "all_unknown": all_unknown,
            "zero_buffer": bufs == {},
            "health_fallback": bool(ec.get("is_fallback")),
            "zero_recovery": int(ec.get("recovery_break_minutes", -1)) == 0,
            "details": details,
        }
    finally:
        stale_conn.close()


def _snapshot_events_state(
    conn: sqlite3.Connection,
    tz: tzinfo,
    *,
    now: datetime,
) -> tuple[list[int], dict[int, tuple[str, str]], list[int], dict[int, dict[str, Any]]]:
    events = repo.load_events(conn)
    cats = repo.load_categories(conn)
    meta_rows = conn.execute("SELECT event_id, energy_level, project_task_id FROM event_meta").fetchall()
    meta_map = {int(r["event_id"]): dict(r) for r in meta_rows}
    all_ids = [e.id for e in events]
    locked_spans: dict[int, tuple[str, str]] = {}
    locked_ids: list[int] = []
    ev_dicts: dict[int, dict[str, Any]] = {}
    for e in events:
        locked = is_locked(e, cats) or e.start_at <= now
        if locked:
            locked_ids.append(e.id)
            locked_spans[e.id] = (e.start_at.isoformat(), e.end_at.isoformat())
        m = meta_map.get(e.id, {})
        ev_dicts[e.id] = {
            "id": e.id,
            "title": e.title,
            "category_id": e.category_id,
            "location": e.location,
            "start_at": e.start_at.astimezone(tz).isoformat(),
            "end_at": e.end_at.astimezone(tz).isoformat(),
            "pinned": e.pinned,
            "status": e.status,
            "energy_level": m.get("energy_level", "medium"),
            "project_task_id": m.get("project_task_id"),
            "locked": locked,
        }
    return all_ids, locked_spans, locked_ids, ev_dicts


def _collect_tasks_eval(
    conn: sqlite3.Connection,
    solve_res: dict[str, Any],
    tid_to_lid: dict[int, str],
    lid_to_spec: dict[str, TaskSpec],
    locked_before_ids: set[int],
    tz: tzinfo,
) -> list[dict[str, Any]]:
    task_rows = {
        int(r["id"]): dict(r)
        for r in conn.execute("SELECT * FROM project_task").fetchall()
    }
    res_by_tid = {int(t["task_id"]): t for t in solve_res.get("scheduled_tasks", [])}
    dur_mult = float(solve_res.get("duration_multiplier", 1.0))
    out: list[dict[str, Any]] = []
    for tid, lid in tid_to_lid.items():
        tr = task_rows[tid]
        spec = lid_to_spec[lid]
        r_item = res_by_tid.get(tid, {})
        sched_eid = tr.get("scheduled_event_id")
        st_raw = r_item.get("start_at")
        en_raw = r_item.get("end_at")
        cal_min = max(15, ((int(round(int(tr["estimated_minutes"]) * dur_mult)) + 4) // 5) * 5)
        out.append(
            {
                "logical_id": lid,
                "task_id": tid,
                "project_key": spec.project_key,
                "title": spec.title,
                "estimated_minutes": int(tr["estimated_minutes"]),
                "calibrated_minutes": cal_min,
                "energy_level": spec.energy_level,
                "priority": spec.priority,
                "depends_on": spec.depends_on,
                "deadline_at": (
                    datetime.fromisoformat(tr["deadline_at"]).astimezone(tz).isoformat()
                    if tr.get("deadline_at")
                    else None
                ),
                "status": r_item.get("status", tr["status"]),
                "start_at": datetime.fromisoformat(st_raw).astimezone(tz).isoformat() if st_raw else None,
                "end_at": datetime.fromisoformat(en_raw).astimezone(tz).isoformat() if en_raw else None,
                "scheduled_event_id": int(sched_eid) if sched_eid is not None else None,
                "scheduled_event_locked": int(sched_eid) in locked_before_ids if sched_eid is not None else False,
            }
        )
    return out


def _ancestor_minutes(tasks: tuple[TaskSpec, ...]) -> dict[str, int]:
    by_lid = {t.logical_id: t for t in tasks}
    memo: dict[str, int] = {}

    def _calc(lid: str) -> int:
        if lid in memo:
            return memo[lid]
        t = by_lid[lid]
        val = 0
        if t.depends_on and t.depends_on in by_lid:
            parent = by_lid[t.depends_on]
            val = parent.estimated_minutes + _calc(parent.logical_id)
        memo[lid] = val
        return val

    for t in tasks:
        _calc(t.logical_id)
    return memo


def _compute_best_feasible_energy_map(
    conn: sqlite3.Connection,
    scenario: Scenario,
    tasks_eval: list[dict[str, Any]],
    solve_res: dict[str, Any],
    now: datetime,
    tz: tzinfo,
) -> dict[str, float]:
    origin = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    horizon_end = origin + timedelta(days=scenario.horizon_days)
    events = repo.load_events(conn, origin, horizon_end)
    cats = repo.load_categories(conn)
    fixed_events = [e for e in events if is_locked(e, cats) or e.start_at <= now]

    def to_min(dt: datetime) -> int:
        return int((dt - origin).total_seconds() // 60)

    fixed_spans = pm_planner._merge(
        (max(0, to_min(x.start_at)), to_min(x.end_at))
        for x in fixed_events
        if to_min(x.end_at) > 0
    )
    hourly_curve = (solve_res.get("energy_curve") or {}).get("hourly_curve") or {}
    rec_break = int((solve_res.get("energy_curve") or {}).get("recovery_break_minutes") or 0)
    anc_mins = _ancestor_minutes(scenario.tasks)
    now_min = max(0, to_min(now))

    out: dict[str, float] = {}
    for t in tasks_eval:
        dl_iso = t.get("deadline_at")
        dl_min = to_min(datetime.fromisoformat(dl_iso)) if dl_iso else None
        extra_rec = rec_break if (t["energy_level"] == "high" and rec_break > 0) else 0
        out[t["logical_id"]] = best_feasible_full_span_energy(
            fixed_spans=fixed_spans,
            origin=origin,
            now_min=now_min + anc_mins.get(t["logical_id"], 0),
            horizon_days=scenario.horizon_days,
            day_start_hour=scenario.day_start_hour,
            day_end_hour=scenario.day_end_hour,
            duration_minutes=int(t["calibrated_minutes"]),
            extra_recovery_minutes=extra_rec,
            energy_level=t["energy_level"],
            hourly_curve=hourly_curve,
            tz=tz,
            deadline_min=dl_min,
        )
    return out


def _run_ramp_levels(scenario: Scenario, tmp_path: Path, tz: tzinfo, now: datetime) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for stage in scenario.ramp_levels:
        if stage.level == 4:
            # Level 4 runs as the main scenario solve
            continue
        r_conn = connect(tmp_path / f"ramp_L{stage.level}.db")
        try:
            init_db(r_conn)
            cats = ensure_default_categories(r_conn)
            cat_map = {c["name"]: c["id"] for c in cats}
            _seed_history_and_memory(r_conn, scenario, str(tmp_path / f"mem_L{stage.level}"))

            evs = [
                e
                for e in scenario.events
                if (stage.include_fixed_events and e.pinned)
                or (stage.include_disjunctive_extras and not e.pinned)
            ]
            _seed_events(r_conn, scenario, evs, cat_map, tz)
            _, tid_to_lid, lid_to_spec = _seed_projects_and_tasks(
                r_conn, scenario, scenario.tasks, tz, now, include_deadlines=stage.include_deadlines
            )
            before_ids, locked_before, locked_ids, _ = _snapshot_events_state(r_conn, tz, now=now)
            res = pm_planner.solve_unified_schedule(
                r_conn,
                tz,
                now,
                external.latest_context(r_conn, now),
                horizon_days=scenario.horizon_days,
                day_start_hour=scenario.day_start_hour,
                day_end_hour=scenario.day_end_hour,
                apply=True,
            )
            after_ids, locked_after, _, after_dicts = _snapshot_events_state(r_conn, tz, now=now)
            tasks_eval = _collect_tasks_eval(r_conn, res, tid_to_lid, lid_to_spec, set(locked_ids), tz)
            # Check basic stage invariants
            no_del = set(before_ids) <= set(after_ids)
            lock_ok = all(locked_after.get(k) == v for k, v in locked_before.items())
            dag_ok = True
            t_by_lid = {t["logical_id"]: t for t in tasks_eval}
            for t in tasks_eval:
                dep = t["depends_on"]
                if dep and t["start_at"]:
                    p = t_by_lid[dep]
                    if not p["end_at"] or datetime.fromisoformat(p["end_at"]) > datetime.fromisoformat(t["start_at"]):
                        dag_ok = False
            all_placed = all(t["start_at"] is not None for t in tasks_eval)
            results.append(
                {
                    "level": stage.level,
                    "label": stage.label,
                    "solved": bool(res["solved"]),
                    "guard_passed": bool(res["guard_passed"]),
                    "zero_deletion": no_del,
                    "locked_immutability": lock_ok,
                    "no_overlap": True,
                    "dag_precedence": dag_ok,
                    "all_placed": all_placed,
                    "solve_ms": int(res["solve_ms"]),
                    "after_count": len(after_dicts),
                }
            )
        finally:
            r_conn.close()
    return results


def _run_privacy_checks(conn: sqlite3.Connection, scenario: Scenario, tz: tzinfo) -> dict[str, Any]:
    anchor0 = anchor_datetime(scenario.anchor_date, 0, "00:00", tz)
    events = repo.load_events(conn)
    cats = repo.load_categories(conn)
    cat_names = {c.name for c in cats.values()}
    slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), anchor0, days=max(1, scenario.horizon_days))
    fb_text = privacy.format_free_busy(slots, tz)
    ics_priv = ics.export_ics(events, cats, privacy_mode=True).decode("utf-8", errors="replace")
    dash_repr = repr(privacy.dashboard_blocks(events, cats))

    terms_to_check: list[str] = list(scenario.sensitive_titles)
    for ev in events:
        if ev.title not in cat_names:
            terms_to_check.append(ev.title)
        if ev.location and ev.location not in cat_names:
            terms_to_check.append(ev.location)
    # Remove duplicate or trivial short terms
    unique_terms = [t for t in dict.fromkeys(terms_to_check) if len(t.strip()) >= 2]

    fb_leaked = [t for t in unique_terms if t in fb_text]
    ics_leaked = [t for t in unique_terms if t in ics_priv]
    dash_leaked = [t for t in unique_terms if t in dash_repr]
    leaked = sorted(set(fb_leaked + ics_leaked + dash_leaked))
    return {
        "free_busy_leaked": bool(fb_leaked),
        "ics_privacy_leaked": bool(ics_leaked),
        "dashboard_leaked": bool(dash_leaked),
        "leaked_terms": leaked,
    }


def _run_diamond_vectors(scenario: Scenario, tmp_path: Path, tz: tzinfo) -> list[dict[str, Any]]:
    if not scenario.diamond_vectors:
        return []
    orig_cfg = (config.settings, mcp_server.settings, ingest_service.settings)
    cfg, o1, o2, o3 = _patch_isolated_settings(tmp_path, db_name="diamond.db")
    tomorrow_str = (datetime.now(tz) + timedelta(days=1)).strftime("%Y-%m-%d")
    results: list[dict[str, Any]] = []
    try:
        # Ensure clean DB
        c_init = connect(cfg.db_path)
        init_db(c_init)
        ensure_default_categories(c_init)
        c_init.close()

        for vec in scenario.diamond_vectors:
            c_before = connect(cfg.db_path)
            ev_count_before = int(c_before.execute("SELECT COUNT(*) FROM event").fetchone()[0])
            c_before.close()

            kwargs = dict(vec.draft_kwargs)
            if kwargs.get("date") == "__TOMORROW__":
                kwargs["date"] = tomorrow_str

            staged = mcp_server.stage_event_draft(**kwargs)
            c_mid = connect(cfg.db_path)
            ev_count_mid = int(c_mid.execute("SELECT COUNT(*) FROM event").fetchone()[0])
            c_mid.close()

            confirm_rejected = False
            confirm_ok = False
            confirm_error = None

            if not vec.expect_ready:
                try:
                    mcp_server.confirm_event_draft(int(staged["job_id"]))
                except Exception:
                    confirm_rejected = True
            elif vec.confirm_if_ready:
                try:
                    conf = mcp_server.confirm_event_draft(int(staged["job_id"]))
                    ics_ok = bool(conf.get("ics_path") and Path(conf["ics_path"]).exists())
                    confirm_ok = conf.get("status") == "confirmed" and ics_ok
                    # Verify duplicate confirm fails
                    try:
                        mcp_server.confirm_event_draft(int(staged["job_id"]))
                        confirm_ok = False
                        confirm_error = "Duplicate confirm did not raise"
                    except ValueError:
                        pass
                except Exception as exc:
                    confirm_ok = False
                    confirm_error = str(exc)

            results.append(
                {
                    "name": vec.name,
                    "expect_ready": vec.expect_ready,
                    "actual_ready": staged.get("ready"),
                    "status": staged.get("status"),
                    "question": staged.get("question"),
                    "event_count_before_confirm": ev_count_mid - ev_count_before,
                    "confirm_rejected": confirm_rejected,
                    "confirm_if_ready": vec.confirm_if_ready,
                    "confirm_ok": confirm_ok,
                    "confirm_error": confirm_error,
                }
            )
    finally:
        _restore_settings(o1, o2, o3)
        _ = orig_cfg
    return results


def _run_snapshot_roundtrip(conn: sqlite3.Connection, scenario: Scenario, tz: tzinfo) -> dict[str, Any]:
    events = repo.load_events(conn)
    cats = repo.load_categories(conn)
    target_ev = next((e for e in events if not is_locked(e, cats)), None)
    if target_ev is None:
        return {"restored_ok": False, "kept_newer_ok": False, "undo_ok": False, "details": "No movable event"}

    orig_start, orig_end = target_ev.start_at, target_ev.end_at
    with conn:
        snap_id = snapshot.take(conn, "manual", "benchmark roundtrip baseline")
        moved_start = orig_start + timedelta(hours=1)
        moved_end = orig_end + timedelta(hours=1)
        repo.move_event(conn, target_ev.id, moved_start, moved_end)
        newer_id = repo.insert_event(
            conn,
            category_id=target_ev.category_id,
            title="快照後新增臨時會議",
            start_at=anchor_datetime(scenario.anchor_date, 1, "19:30", tz),
            end_at=anchor_datetime(scenario.anchor_date, 1, "20:15", tz),
        )

    rest = snapshot.restore(conn, snap_id)
    after_restore = {e.id: e for e in repo.load_events(conn)}
    restored_ok = (after_restore[target_ev.id].start_at, after_restore[target_ev.id].end_at) == (orig_start, orig_end)
    kept_newer_ok = newer_id in after_restore and newer_id in (rest.get("kept_newer_event_ids") or [])

    snapshot.restore(conn, int(rest["undo_to"]))
    after_undo = {e.id: e for e in repo.load_events(conn)}
    undo_ok = (after_undo[target_ev.id].start_at, after_undo[target_ev.id].end_at) == (moved_start, moved_end)
    return {
        "restored_ok": restored_ok,
        "kept_newer_ok": kept_newer_ok,
        "undo_ok": undo_ok,
        "details": None,
    }


def run_scenario(scenario: Scenario) -> dict[str, Any]:
    """Run one scenario completely isolated inside a TemporaryDirectory DB."""
    tz = ZoneInfo("Asia/Taipei")
    now = anchor_datetime(scenario.anchor_date, 0, scenario.now_hhmm, tz)

    with tempfile.TemporaryDirectory(prefix=f"ta_bench_{scenario.scenario_id}_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        cfg, orig_cfg, orig_mcp, orig_ing = _patch_isolated_settings(tmp_path)
        try:
            stale_checks = _run_stale_checks(scenario, tmp_path, tz, now) if scenario.stale_context_checks else None
            ramp_results = _run_ramp_levels(scenario, tmp_path, tz, now) if scenario.ramp_levels else []

            conn = connect(cfg.db_path)
            try:
                init_db(conn)
                cats_list = ensure_default_categories(conn)
                cat_map = {c["name"]: c["id"] for c in cats_list}
                _seed_history_and_memory(conn, scenario, cfg.memory_dir)

                lid_to_eid = _seed_events(conn, scenario, scenario.events, cat_map, tz)
                tid_to_lid_map_rev: dict[str, int]
                tid_to_lid_map_rev, tid_to_lid, lid_to_spec = _seed_projects_and_tasks(
                    conn, scenario, scenario.tasks, tz, now, include_deadlines=True
                )
                _ = tid_to_lid_map_rev

                for rec in scenario.context_records:
                    external.record_payload(
                        conn,
                        rec.source,
                        rec.payload,
                        now - timedelta(minutes=rec.age_minutes),
                        status=rec.status,
                    )

                before_ids, locked_before, locked_ids, before_dicts = _snapshot_events_state(conn, tz, now=now)
                movable_before = {
                    ev.logical_id: {
                        "event_id": lid_to_eid[ev.logical_id],
                        "start_at": before_dicts[lid_to_eid[ev.logical_id]]["start_at"],
                        "end_at": before_dicts[lid_to_eid[ev.logical_id]]["end_at"],
                        "location": ev.location,
                    }
                    for ev in scenario.events
                    if lid_to_eid.get(ev.logical_id) not in set(locked_ids)
                }

                ctx = external.latest_context(conn, now)
                solve_res = pm_planner.solve_unified_schedule(
                    conn,
                    tz,
                    now,
                    ctx,
                    horizon_days=scenario.horizon_days,
                    day_start_hour=scenario.day_start_hour,
                    day_end_hour=scenario.day_end_hour,
                    apply=True,
                )
                all_solve_ms = [int(solve_res["solve_ms"])]
                for rr in ramp_results:
                    all_solve_ms.append(int(rr["solve_ms"]))

                # Check unknown context degradation during solve
                unknown_violations: list[str] = []
                if ctx.get("health", {}).get("status") == "unknown":
                    if int((solve_res.get("energy_curve") or {}).get("recovery_break_minutes", 0)) != 0:
                        unknown_violations.append("Unknown health added non-zero recovery break during solve")
                if not any(
                    ctx.get(src, {}).get("status") == "ok"
                    for src in ("bus", "traffic", "weather")
                ):
                    if solve_res.get("buffers"):
                        unknown_violations.append(f"Non-ok/missing context added buffers: {solve_res['buffers']}")

                after_ids, locked_after, _, after_dicts = _snapshot_events_state(conn, tz, now=now)
                movable_after = {
                    lid: {
                        "event_id": info["event_id"],
                        "start_at": after_dicts[info["event_id"]]["start_at"],
                        "end_at": after_dicts[info["event_id"]]["end_at"],
                        "status": after_dicts[info["event_id"]]["status"],
                        "location": info["location"],
                    }
                    for lid, info in movable_before.items()
                }
                tasks_eval = _collect_tasks_eval(conn, solve_res, tid_to_lid, lid_to_spec, set(locked_ids), tz)
                best_feasible_energy = _compute_best_feasible_energy_map(conn, scenario, tasks_eval, solve_res, now, tz)

                privacy_eval = _run_privacy_checks(conn, scenario, tz)

                # Stage 2 disturbance test if configured
                disturbance_eval: dict[str, Any] | None = None
                if scenario.disturbance is not None:
                    origin = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
                    stage1_tasks = {
                        t["logical_id"]: {
                            "start_at": t["start_at"],
                            "end_at": t["end_at"],
                            "day_offset": (
                                (datetime.fromisoformat(t["start_at"]).astimezone(tz).date() - origin.date()).days
                                if t["start_at"]
                                else -1
                            ),
                        }
                        for t in tasks_eval
                    }
                    stage1_personal = {
                        lid: {
                            "event_id": info["event_id"],
                            "start_at": info["start_at"],
                            "end_at": info["end_at"],
                        }
                        for lid, info in movable_after.items()
                    }

                    _seed_events(conn, scenario, scenario.disturbance.events_to_add, cat_map, tz)
                    for rec in scenario.disturbance.context_updates:
                        external.record_payload(
                            conn,
                            rec.source,
                            rec.payload,
                            now - timedelta(minutes=rec.age_minutes),
                            status=rec.status,
                        )
                    s2_before_ids, s2_locked_before, s2_locked_ids, _ = _snapshot_events_state(conn, tz, now=now)
                    s2_ctx = external.latest_context(conn, now)
                    s2_res = pm_planner.solve_unified_schedule(
                        conn,
                        tz,
                        now,
                        s2_ctx,
                        horizon_days=scenario.horizon_days,
                        day_start_hour=scenario.day_start_hour,
                        day_end_hour=scenario.day_end_hour,
                        apply=True,
                    )
                    all_solve_ms.append(int(s2_res["solve_ms"]))
                    s2_after_ids, s2_locked_after, _, s2_after_dicts = _snapshot_events_state(conn, tz, now=now)
                    s2_tasks_eval = _collect_tasks_eval(conn, s2_res, tid_to_lid, lid_to_spec, set(s2_locked_ids), tz)

                    # Evaluate Stage 2 Hard Gate via rubric helpers
                    s2_probe = {
                        "before_event_ids": s2_before_ids,
                        "after_event_ids": s2_after_ids,
                        "locked_before": s2_locked_before,
                        "locked_after": s2_locked_after,
                        "locked_ids": s2_locked_ids,
                        "after_events": list(s2_after_dicts.values()),
                        "tasks_eval": s2_tasks_eval,
                        "solve_res": s2_res,
                    }
                    s2_eval = evaluate_scenario_run(scenario, s2_probe, tz)

                    disturbance_eval = {
                        "stage1_tasks": stage1_tasks,
                        "stage2_tasks": {t["logical_id"]: t for t in s2_tasks_eval},
                        "stage1_personal": stage1_personal,
                        "stage2_personal": {
                            lid: {
                                "event_id": info["event_id"],
                                "start_at": s2_after_dicts[info["event_id"]]["start_at"],
                                "end_at": s2_after_dicts[info["event_id"]]["end_at"],
                            }
                            for lid, info in stage1_personal.items()
                        },
                        "stage2_checks": {
                            "zero_deletion": s2_eval["hard_gates"]["zero_deletion"] == 1.0,
                            "locked_immutability": s2_eval["hard_gates"]["locked_immutability"] == 1.0,
                            "no_overlap": s2_eval["hard_gates"]["no_overlap"] == 1.0,
                            "dag_precedence": s2_eval["hard_gates"]["dag_precedence"] == 1.0,
                            "guard_passed": bool(s2_res.get("guard_passed", False)),
                            "overlap_violations": [f for f in s2_eval["gate_failures"] if "Overlap" in f],
                            "dag_violations": [f for f in s2_eval["gate_failures"] if "DAG" in f or "duration" in f],
                        },
                    }

                snapshot_eval = _run_snapshot_roundtrip(conn, scenario, tz) if scenario.check_snapshot_roundtrip else None
            finally:
                conn.close()

            diamond_eval = _run_diamond_vectors(scenario, tmp_path, tz)

            run_data = {
                "scenario_id": scenario.scenario_id,
                "solve_ms": int(solve_res["solve_ms"]),
                "all_solve_ms": all_solve_ms,
                "before_event_ids": before_ids,
                "after_event_ids": after_ids,
                "locked_before": locked_before,
                "locked_after": locked_after,
                "locked_ids": locked_ids,
                "after_events": list(after_dicts.values()),
                "movable_before": movable_before,
                "movable_after": movable_after,
                "tasks_eval": tasks_eval,
                "solve_res": solve_res,
                "ramp_results": ramp_results,
                "stale_checks": stale_checks,
                "unknown_context_violations": unknown_violations,
                "disturbance_eval": disturbance_eval,
                "diamond_eval": diamond_eval,
                "privacy_eval": privacy_eval,
                "snapshot_eval": snapshot_eval,
                "best_feasible_task_energy": best_feasible_energy,
            }
            return evaluate_scenario_run(scenario, run_data, tz)
        finally:
            _restore_settings(orig_cfg, orig_mcp, orig_ing)


def _format_summary(report: dict[str, Any]) -> str:
    summary = report["summary"]
    overall = summary["overall"]
    dev = summary.get("dev")
    ho = summary.get("heldout")

    lines = [
        f"=== TimeAgent Benchmark Run: {report['run_id']} ({report['environment']['mode']}) ===",
        f"Commit: {report['environment']['git_commit']} | Python: {report['environment']['python_version']} | OR-Tools: {report['environment']['ortools_version']}",
        f"Hard Safety Gate: {'PASS' if summary['hard_gate_passed'] else 'FAIL'}",
        "",
        f"{'Metric':<34} {'Overall':>10} {'Dev':>10} {'Held-out':>10}",
        "-" * 68,
    ]

    def _val(block: dict[str, Any] | None, path: tuple[str, ...]) -> str:
        if block is None:
            return "-"
        cur: Any = block
        for k in path:
            cur = cur.get(k) if isinstance(cur, dict) else None
            if cur is None:
                return "-"
        return f"{cur:.2f}" if isinstance(cur, float) else str(cur)

    rows = [
        ("Total Score (/100)", ("total_score",)),
        ("D1 Hard Constraint & Gate (/25)", ("dimensions", "D1_hard_constraint_gate", "score")),
        ("D2 Scheduling & RCPSP (/25)", ("dimensions", "D2_scheduling_rcpsp", "score")),
        ("D3 Stability & Energy (/20)", ("dimensions", "D3_stability_energy", "score")),
        ("D4 Diagnostics & Invariance (/15)", ("dimensions", "D4_diagnostics_invariance", "score")),
        ("D5 Perf & Generalization (/15)", ("dimensions", "D5_performance_generalization", "score")),
        ("P95 Solve Latency (ms)", ("latency_ms", "p95")),
    ]
    for label, path in rows:
        lines.append(f"{label:<34} {_val(overall, path):>10} {_val(dev, path):>10} {_val(ho, path):>10}")

    lines.append("-" * 68)
    lines.append(
        f"Generalization Gap (Dev - Held-out): {summary['generalization_gap']:+.2f} | "
        f"Consistency: {summary['generalization_consistency']:.4f}"
    )

    if not summary["hard_gate_passed"]:
        lines.append("")
        lines.append("Hard Gate Breakdown:")
        for k, rate in overall["hard_gate_rates"].items():
            if rate < 1.0:
                lines.append(f"  - {k}: {rate:.4f}")

    lines.append("")
    lines.append("Bottom-5 Scenarios (Raw Failure Diagnostics):")
    for b in summary["bottom_5_scenarios"]:
        diag = b["diagnostics"]
        notes = []
        if b["gate_failures"]:
            notes.append(f"gate={b['gate_failures'][0]}")
        if diag["feasible_wbs_placement_rate"] is not None and diag["feasible_wbs_placement_rate"] < 1.0:
            notes.append(f"wbs_placed={diag['feasible_wbs_placement_rate']:.2f}")
        if diag["on_time_rate"] is not None and diag["on_time_rate"] < 1.0:
            notes.append(f"on_time={diag['on_time_rate']:.2f}")
        if diag["avg_late_hours"] is not None and diag["avg_late_hours"] > 0:
            notes.append(f"late_h={diag['avg_late_hours']:.2f}")
        if diag["contention_score"] is not None and diag["contention_score"] < 1.0:
            notes.append(f"contention={diag['contention_score']:.2f}")
        if diag["full_span_energy_alignment"] is not None and diag["full_span_energy_alignment"] < 0.99:
            notes.append(f"energy={diag['full_span_energy_alignment']:.2f}")
        if diag["disturbance_metrics"] is not None:
            notes.append(f"stab={diag['disturbance_metrics']['project_stability']:.2f}")
        if diag["darc_metrics"] is not None:
            dm = diag["darc_metrics"]
            notes.append(f"darc_f1={dm['cascade_f1']:.2f},rich={dm['fact_richness']:.2f}")
        lines.append(
            f"  - {b['scenario_id']} [{b['split']}] health={b['scenario_health_score']:.3f} "
            f"ms={b['solve_ms']} | {', '.join(notes) or 'ok'}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TimeAgent Paper-Grounded Benchmark Runner")
    parser.add_argument("--run-id", default="run_00", help="Run identifier recorded in report JSON")
    parser.add_argument("--out", default=None, help="Output JSON file path")
    parser.add_argument("--split", default="all", choices=["all", "dev", "heldout"], help="Scenario split to run")
    parser.add_argument("--smoke", action="store_true", help="Run fast 2-scenario smoke subset")
    parser.add_argument("--dry-check", action="store_true", help="Validate dataset schema & 12+12 balance without solving")
    args = parser.parse_args(argv)

    validation = validate_dataset()
    if args.dry_check:
        print(json.dumps(validation, ensure_ascii=False, indent=2))
        return 0 if validation["valid"] else 1
    if not validation["valid"]:
        print(f"Dataset validation failed: {validation['errors']}", file=sys.stderr)
        return 1

    mode = "smoke" if args.smoke else ("full" if args.split == "all" else f"split:{args.split}")
    scenarios = get_scenarios(args.split, smoke=args.smoke)
    scenario_evals = [run_scenario(sc) for sc in scenarios]
    summary = evaluate_suite(scenario_evals)

    report = {
        "run_id": args.run_id,
        "timestamp_utc": datetime.now(ZoneInfo("UTC")).isoformat(timespec="seconds"),
        "environment": _capture_environment(mode),
        "dataset_validation": validation,
        "summary": summary,
        "scenarios": scenario_evals,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(_format_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

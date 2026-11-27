#!/usr/bin/env python3
"""Real Local 27B End-to-End Public Scheduling Benchmark (`Qwen3.8-27B-oQ8e-mtp:nothink`).

Evaluates pure 27B end-to-end generation against 27B natural-language structured extraction
followed by TimeAgent's deterministic SQLite + WBS DAG + OR-Tools CP-SAT + Guard pipeline
with ZERO regex constraint parsing on the LLM -> CP-SAT path.

Suites:
1. Google DeepMind NATURAL PLAN — Calendar Scheduling (`n = 60`, deterministically
   stratified 10 per `num_people=2..7` across `num_days=1..5`):
   - `pred_5shot_pro`: Gemini-1.5-Pro 5-shot predictions shipped in dataset
   - `pure_local_27b_direct`: direct `prompt_0shot` -> slot text
   - `timeagent_27b_mcp_cpsat`: 27B JSON Schema extraction -> isolated TimeAgent DB +
     pinned events + `pm_planner.create_structured_wbs` + `solve_unified_schedule` + `Guard`
2. SCHEDBench — `RCPSP-SM` Natural Language (`n = 24`, deterministically stratified
   across `j30` phrasing templates):
   - `pure_local_27b_direct`: raw `problem_text` -> 27B JSON `{schedule: [...]}`
   - `timeagent_27b_mcp_cpsat`: raw `problem_text` -> 27B JSON `{activities: [...]}` ->
     `mcp_server.create_project_wbs` + `mcp_server.solve_schedule_cpsat` in isolated SQLite DB
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
for _p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app import external, mcp_server, pm_planner, repo
from app.db import connect, ensure_default_categories, init_db
from benchmarks.public_benchmarks import (
    DAY_TO_INDEX,
    DAYS_OF_WEEK,
    NATURAL_PLAN_FILENAME,
    NATURAL_PLAN_URL,
    SCHEDBENCH_FILENAME,
    SCHEDBENCH_URL,
    _capture_environment,
    _latency_summary,
    _merge_intervals,
    _min_to_hhmm,
    ensure_cached_file,
    is_natural_plan_slot_hard_feasible,
    is_natural_plan_slot_preference_feasible,
    parse_deepmind_slot,
    parse_natural_plan_prompt,
    parse_schedbench_rcpsp_sm,
)
from benchmarks.run_benchmark import _patch_isolated_settings, _restore_settings

TZ = ZoneInfo("Asia/Taipei")

NATURAL_PLAN_EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "duration_minutes": {
            "type": "integer",
            "minimum": 15,
            "maximum": 480,
            "description": "Requested meeting duration in minutes (e.g., half an hour=30, one hour=60).",
        },
        "work_start_hhmm": {
            "type": "string",
            "description": "Daily work window start in 24h HH:MM format (e.g., '09:00').",
        },
        "work_end_hhmm": {
            "type": "string",
            "description": "Daily work window end in 24h HH:MM format (e.g., '17:00').",
        },
        "prefer_earliest": {
            "type": "boolean",
            "description": "True only if the task asks for earliest/earlist availability.",
        },
        "busy_intervals": {
            "type": "array",
            "description": "All existing meetings or blocked calendar intervals across all participants.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "day": {"type": "string", "enum": list(DAYS_OF_WEEK)},
                    "start_hhmm": {"type": "string"},
                    "end_hhmm": {"type": "string"},
                },
                "required": ["day", "start_hhmm", "end_hhmm"],
            },
        },
        "allowed_windows": {
            "type": "array",
            "description": (
                "Candidate day windows and constraint windows: emit one 'allowed' entry per allowed "
                "weekday from the header spanning work_start_hhmm..work_end_hhmm; emit 'avoid' for "
                "soft preference avoidance windows (would rather not / avoid / do not want); emit "
                "'cannot' for hard cannot-meet windows."
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "day": {"type": "string", "enum": list(DAYS_OF_WEEK)},
                    "start_hhmm": {"type": "string"},
                    "end_hhmm": {"type": "string"},
                    "kind": {"type": "string", "enum": ["allowed", "avoid", "cannot"]},
                },
                "required": ["day", "start_hhmm", "end_hhmm", "kind"],
            },
        },
    },
    "required": [
        "duration_minutes",
        "work_start_hhmm",
        "work_end_hhmm",
        "prefer_earliest",
        "busy_intervals",
        "allowed_windows",
    ],
}

SCHEDBENCH_DIRECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "schedule": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "activity": {"type": "string"},
                    "start_unit": {"type": "integer", "minimum": 0},
                    "end_unit": {"type": "integer", "minimum": 0},
                },
                "required": ["activity", "start_unit", "end_unit"],
            },
        }
    },
    "required": ["schedule"],
}

SCHEDBENCH_DAG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "activities": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "duration_units": {"type": "integer", "minimum": 0},
                    "is_milestone": {"type": "boolean"},
                    "predecessors": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["name", "duration_units", "is_milestone", "predecessors"],
            },
        }
    },
    "required": ["activities"],
}


def _strip_json_fences(raw: str) -> str:
    s = (raw or "").strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    return s


def _call_omlx_chat(
    client: httpx.Client,
    omlx_v1: str,
    model_id: str,
    messages: list[dict[str, Any]],
    *,
    max_tokens: int = 1024,
    json_schema: dict[str, Any] | None = None,
    schema_name: str = "structured_output",
    timeout_s: float = 120.0,
) -> tuple[str, float, dict[str, Any]]:
    body: dict[str, Any] = {
        "model": model_id,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": max_tokens,
    }
    if json_schema is not None:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": json_schema,
            },
        }
    if omlx_v1.startswith("https://"):
        time.sleep(2.0)
    backoff_schedule = [10, 20, 30, 45, 60, 60, 60]
    t0 = time.perf_counter()
    data: dict[str, Any] = {}
    for attempt in range(8):
        resp = client.post(f"{omlx_v1}/chat/completions", json=body, timeout=timeout_s)
        if resp.status_code in (429, 502, 503) and attempt < 7:
            retry_after = resp.headers.get("Retry-After")
            wait_s = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else backoff_schedule[attempt]
            time.sleep(max(1.0, wait_s))
            continue
        resp.raise_for_status()
        data = resp.json()
        break
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    msg = (data.get("choices") or [{}])[0].get("message", {})
    content = msg.get("content") or ""
    if not content and msg.get("tool_calls"):
        content = (msg["tool_calls"][0].get("function") or {}).get("arguments") or ""
    if not content and "response_format" in body:
        fallback_body = {k: v for k, v in body.items() if k != "response_format"}
        resp2 = client.post(f"{omlx_v1}/chat/completions", json=fallback_body, timeout=timeout_s)
        if resp2.status_code == 200:
            data2 = resp2.json()
            msg2 = (data2.get("choices") or [{}])[0].get("message", {})
            content = msg2.get("content") or ""
            if content:
                data = data2
    usage = data.get("usage") or {}
    return content, latency_ms, usage


def _parse_hhmm_json(hhmm: str) -> int:
    parts = str(hhmm).strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM: {hhmm!r}")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m > 0):
        raise ValueError(f"Out-of-range HH:MM: {hhmm!r}")
    return h * 60 + m


def _stratify_natural_plan(all_items: list[tuple[str, dict[str, Any]]], total_n: int = 60) -> list[tuple[str, dict[str, Any]]]:
    """Deterministically select 10 per num_people=2..7 distributed across num_days=1..5."""
    per_people = max(1, total_n // 6)
    by_people_days: dict[int, dict[int, list[tuple[str, dict[str, Any]]]]] = defaultdict(lambda: defaultdict(list))
    for key, rec in sorted(all_items, key=lambda kv: int(kv[0].rsplit("_", 1)[-1]) if kv[0].rsplit("_", 1)[-1].isdigit() else 0):
        p = int(rec["num_people"])
        d = int(rec["num_days"])
        by_people_days[p][d].append((key, rec))

    chosen: list[tuple[str, dict[str, Any]]] = []
    for p in range(2, 8):
        days_map = by_people_days[p]
        avail_days = sorted(days_map.keys())
        picked_for_p: list[tuple[str, dict[str, Any]]] = []
        if not avail_days:
            continue
        if len(avail_days) > 1:
            base_k = per_people // len(avail_days)
            rem = per_people % len(avail_days)
            for idx_d, d in enumerate(avail_days):
                want = base_k + (1 if idx_d < rem else 0)
                bucket = days_map[d]
                for i in range(want):
                    pos = (i * len(bucket)) // max(1, want)
                    picked_for_p.append(bucket[pos])
        else:
            bucket = days_map[avail_days[0]]
            for i in range(min(per_people, len(bucket))):
                pos = (i * len(bucket)) // min(per_people, len(bucket))
                picked_for_p.append(bucket[pos])
        chosen.extend(picked_for_p)
    return chosen[:total_n]


def _solve_natural_plan_from_extracted(extracted: dict[str, Any]) -> dict[str, Any]:
    """Build isolated TimeAgent DB solely from LLM-extracted JSON and solve via CP-SAT + Guard."""
    dur_min = int(extracted["duration_minutes"])
    wh_start = _parse_hhmm_json(extracted["work_start_hhmm"])
    wh_end = _parse_hhmm_json(extracted["work_end_hhmm"])
    prefer_earliest = bool(extracted.get("prefer_earliest", False))

    allowed_days: list[str] = []
    allowed_day_ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    avoid_windows: dict[str, list[tuple[int, int]]] = defaultdict(list)
    cannot_windows: dict[str, list[tuple[int, int]]] = defaultdict(list)

    for w in extracted.get("allowed_windows") or []:
        day = str(w.get("day", "")).strip()
        if day not in DAY_TO_INDEX:
            continue
        s_m = _parse_hhmm_json(w["start_hhmm"])
        e_m = _parse_hhmm_json(w["end_hhmm"])
        kind = str(w.get("kind", "allowed")).strip().lower()
        if kind == "allowed":
            if day not in allowed_days:
                allowed_days.append(day)
            if e_m > s_m:
                allowed_day_ranges[day].append((s_m, e_m))
        elif kind == "avoid":
            if e_m > s_m:
                avoid_windows[day].append((s_m, e_m))
        elif kind == "cannot":
            if e_m > s_m:
                cannot_windows[day].append((s_m, e_m))

    if not allowed_days:
        raise ValueError("LLM extracted 0 allowed days")

    busy_by_day: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for iv in extracted.get("busy_intervals") or []:
        day = str(iv.get("day", "")).strip()
        if day not in DAY_TO_INDEX:
            continue
        s_m = _parse_hhmm_json(iv["start_hhmm"])
        e_m = _parse_hhmm_json(iv["end_hhmm"])
        if e_m > s_m:
            busy_by_day[day].append((s_m, e_m))

    allowed_days.sort(key=lambda d: DAY_TO_INDEX[d])
    allowed_set = set(allowed_days)
    min_day_idx = min(DAY_TO_INDEX[d] for d in allowed_days)
    max_day_idx = max(DAY_TO_INDEX[d] for d in allowed_days)
    horizon_days = max_day_idx + 1
    day_start_hr = wh_start // 60
    day_end_hr = (wh_end + 59) // 60
    anchor_monday = datetime(2026, 12, 7, 0, 0, tzinfo=TZ)

    def _attempt(include_soft_avoid: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix="ta_pub_llm_np_") as td:
            cfg, o1, o2, o3 = _patch_isolated_settings(Path(td))
            try:
                conn = connect(cfg.db_path)
                try:
                    init_db(conn)
                    cats = {c["name"]: c["id"] for c in ensure_default_categories(conn)}
                    fixed_cat = cats["固定課表與會議"]
                    with conn:
                        for d_idx in range(horizon_days):
                            day_name = DAYS_OF_WEEK[d_idx]
                            day_dt = anchor_monday + timedelta(days=d_idx)
                            if day_name not in allowed_set:
                                repo.insert_event(
                                    conn,
                                    category_id=fixed_cat,
                                    title=f"BlockedDay_{day_name}",
                                    start_at=day_dt,
                                    end_at=day_dt + timedelta(hours=23, minutes=59),
                                    pinned=True,
                                )
                                continue
                            raw_blocks = list(busy_by_day.get(day_name, []))
                            if wh_start > day_start_hr * 60:
                                raw_blocks.append((day_start_hr * 60, wh_start))
                            if wh_end < day_end_hr * 60:
                                raw_blocks.append((wh_end, min(1439, day_end_hr * 60)))
                            # Block any gaps inside [wh_start, wh_end] not covered by extracted 'allowed' ranges
                            day_allow = _merge_intervals(
                                [
                                    (max(wh_start, s), min(wh_end, e))
                                    for s, e in allowed_day_ranges.get(day_name, [])
                                ]
                            )
                            if day_allow:
                                cursor = wh_start
                                for as_m, ae_m in day_allow:
                                    if as_m > cursor:
                                        raw_blocks.append((cursor, as_m))
                                    cursor = max(cursor, ae_m)
                                if cursor < wh_end:
                                    raw_blocks.append((cursor, wh_end))
                            raw_blocks.extend(cannot_windows.get(day_name, []))
                            if include_soft_avoid:
                                raw_blocks.extend(avoid_windows.get(day_name, []))
                            for b_i, (bs, be) in enumerate(_merge_intervals(raw_blocks)):
                                bs_c, be_c = max(0, bs), min(1439, be)
                                if be_c > bs_c:
                                    repo.insert_event(
                                        conn,
                                        category_id=fixed_cat,
                                        title=f"Busy_{day_name}_{b_i}",
                                        start_at=day_dt + timedelta(minutes=bs_c),
                                        end_at=day_dt + timedelta(minutes=be_c),
                                        pinned=True,
                                    )

                    if prefer_earliest:
                        dl_dt = anchor_monday + timedelta(days=min_day_idx, minutes=wh_start + dur_min)
                    else:
                        dl_dt = anchor_monday + timedelta(days=max_day_idx, minutes=wh_end)

                    pid = pm_planner.create_project(conn, "NaturalPlanLLMMeeting", deadline_at=dl_dt)
                    pm_planner.create_structured_wbs(
                        conn,
                        pid,
                        [
                            {
                                "title": "GroupMeeting",
                                "estimated_minutes": dur_min,
                                "energy_level": "medium",
                                "priority": 5,
                                "deadline_iso": dl_dt.isoformat(),
                            }
                        ],
                        TZ,
                        anchor_monday,
                    )
                    ctx = external.latest_context(conn, anchor_monday)
                    return pm_planner.solve_unified_schedule(
                        conn,
                        TZ,
                        anchor_monday,
                        ctx,
                        horizon_days=horizon_days,
                        day_start_hour=day_start_hr,
                        day_end_hour=day_end_hr,
                        apply=True,
                    )
                finally:
                    conn.close()
            finally:
                _restore_settings(o1, o2, o3)

    solve_res = _attempt(include_soft_avoid=True)
    sched = solve_res["scheduled_tasks"][0] if solve_res.get("scheduled_tasks") else {}
    used_soft_relaxation = False
    if not sched.get("start_at"):
        solve_res = _attempt(include_soft_avoid=False)
        sched = solve_res["scheduled_tasks"][0] if solve_res.get("scheduled_tasks") else {}
        used_soft_relaxation = True

    formatted_slot: str | None = None
    if sched.get("start_at") and sched.get("end_at"):
        st_dt = datetime.fromisoformat(sched["start_at"]).astimezone(TZ)
        en_dt = datetime.fromisoformat(sched["end_at"]).astimezone(TZ)
        day_offset = (st_dt.date() - anchor_monday.date()).days
        if 0 <= day_offset < len(DAYS_OF_WEEK):
            day_name = DAYS_OF_WEEK[day_offset]
            s_m = st_dt.hour * 60 + st_dt.minute
            e_m = en_dt.hour * 60 + en_dt.minute
            formatted_slot = f"Here is the proposed time: {day_name}, {_min_to_hhmm(s_m)} - {_min_to_hhmm(e_m)}"

    return {
        "formatted_response": formatted_slot,
        "parsed_slot": parse_deepmind_slot(formatted_slot),
        "solve_ms": int(solve_res.get("solve_ms", 0)),
        "guard_passed": bool(solve_res.get("guard_passed", False)),
        "used_soft_relaxation": used_soft_relaxation,
    }


def _run_suite_natural_plan(
    client: httpx.Client,
    cache_dir: Path,
    omlx_v1: str,
    model_id: str,
    trace_dir: Path,
    *,
    n_eval: int = 60,
    timeout_s: float = 120.0,
) -> dict[str, Any]:
    file_meta = ensure_cached_file(NATURAL_PLAN_URL, cache_dir / NATURAL_PLAN_FILENAME)
    raw_obj = json.loads(Path(file_meta["path"]).read_text(encoding="utf-8"))
    all_items: list[tuple[str, dict[str, Any]]] = list(raw_obj.items())
    eval_items = _stratify_natural_plan(all_items, total_n=n_eval)

    np_trace_dir = trace_dir / "natural_plan"
    np_trace_dir.mkdir(parents=True, exist_ok=True)
    traces: list[dict[str, Any]] = []

    pro_stats = Counter()
    direct_stats = Counter()
    ta_stats = Counter()
    direct_latencies: list[float] = []
    ta_extract_latencies: list[float] = []
    ta_solve_latencies: list[float] = []
    ta_total_latencies: list[float] = []
    by_people: dict[str, dict[str, int]] = defaultdict(lambda: Counter())  # type: ignore[arg-type]

    for idx, (key, rec) in enumerate(eval_items, start=1):
        gt_parsed = parse_natural_plan_prompt(rec["prompt_0shot"])
        golden_slot = parse_deepmind_slot(rec.get("golden_plan"))
        task_text = rec["prompt_0shot"].split("TASK:")[-1].split("SOLUTION:")[0].strip()

        # (1) Dataset baseline: pred_5shot_pro
        pro_slot = parse_deepmind_slot(rec.get("pred_5shot_pro"))
        pro_hard = is_natural_plan_slot_hard_feasible(gt_parsed, pro_slot)
        pro_pref = is_natural_plan_slot_preference_feasible(gt_parsed, pro_slot)
        pro_exact = pro_slot is not None and pro_slot == golden_slot
        pro_stats["parsed"] += int(pro_slot is not None)
        pro_stats["hard"] += int(pro_hard)
        pro_stats["pref"] += int(pro_pref)
        pro_stats["exact"] += int(pro_exact)

        # (2) Pure Local 27B Direct
        direct_raw = ""
        direct_ms = 0.0
        direct_err = None
        try:
            direct_raw, direct_ms, _ = _call_omlx_chat(
                client,
                omlx_v1,
                model_id,
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a precise meeting scheduler. Reply with a single line in the exact "
                            "format: 'Here is the proposed time: <Day>, <HH:MM> - <HH:MM>'."
                        ),
                    },
                    {"role": "user", "content": rec["prompt_0shot"]},
                ],
                max_tokens=256,
                timeout_s=timeout_s,
            )
        except Exception as exc:
            direct_err = str(exc)
        direct_latencies.append(direct_ms)
        direct_slot = parse_deepmind_slot(direct_raw)
        direct_hard = is_natural_plan_slot_hard_feasible(gt_parsed, direct_slot)
        direct_pref = is_natural_plan_slot_preference_feasible(gt_parsed, direct_slot)
        direct_exact = direct_slot is not None and direct_slot == golden_slot
        direct_stats["parsed"] += int(direct_slot is not None)
        direct_stats["hard"] += int(direct_hard)
        direct_stats["pref"] += int(direct_pref)
        direct_stats["exact"] += int(direct_exact)

        # (3) TimeAgent 27B JSON Schema Extraction -> Isolated SQLite + CP-SAT + Guard
        ext_raw = ""
        ext_ms = 0.0
        ext_obj: dict[str, Any] | None = None
        ta_out: dict[str, Any] | None = None
        ta_err = None
        try:
            ext_raw, ext_ms, _ = _call_omlx_chat(
                client,
                omlx_v1,
                model_id,
                [
                    {
                        "role": "system",
                        "content": (
                            "Extract scheduling constraints from the TASK into the required JSON schema. "
                            "Rules: (1) Convert all times to 24-hour HH:MM; (2) Include every meeting/blocked "
                            "interval across all participants in busy_intervals (skip people with 'no meetings' or 'wide open'); "
                            "(3) In allowed_windows, emit one 'allowed' item spanning work_start_hhmm..work_end_hhmm for each "
                            "weekday permitted in the header, plus 'avoid' for 'would rather not meet / avoid more meetings / "
                            "do not want to meet' constraints and 'cannot' for 'cannot meet / can not meet' constraints "
                            "('before HH:MM' = work_start_hhmm..HH:MM, 'after HH:MM' = HH:MM..work_end_hhmm, whole day = work_start_hhmm..work_end_hhmm); "
                            "(4) Set prefer_earliest=true only if earliest/earlist availability is requested."
                        ),
                    },
                    {"role": "user", "content": task_text},
                ],
                max_tokens=1536,
                json_schema=NATURAL_PLAN_EXTRACTION_SCHEMA,
                schema_name="natural_plan_constraints",
                timeout_s=timeout_s,
            )
            ext_obj = json.loads(_strip_json_fences(ext_raw))
            ta_out = _solve_natural_plan_from_extracted(ext_obj)
        except Exception as exc:
            ta_err = str(exc)

        solve_ms = float(ta_out["solve_ms"]) if ta_out else 0.0
        total_ta_ms = round(ext_ms + solve_ms, 1)
        ta_extract_latencies.append(ext_ms)
        ta_solve_latencies.append(solve_ms)
        ta_total_latencies.append(total_ta_ms)

        ta_slot = ta_out["parsed_slot"] if ta_out else None
        ta_guard = bool(ta_out["guard_passed"]) if ta_out else False
        ta_hard = ta_guard and is_natural_plan_slot_hard_feasible(gt_parsed, ta_slot)
        ta_pref = ta_guard and is_natural_plan_slot_preference_feasible(gt_parsed, ta_slot)
        ta_exact = ta_slot is not None and ta_slot == golden_slot

        ta_stats["json_valid"] += int(ext_obj is not None)
        ta_stats["guard_passed"] += int(ta_guard)
        ta_stats["parsed"] += int(ta_slot is not None)
        ta_stats["hard"] += int(ta_hard)
        ta_stats["pref"] += int(ta_pref)
        ta_stats["exact"] += int(ta_exact)

        pk = str(rec["num_people"])
        by_people[pk]["count"] += 1
        by_people[pk]["pro_hard"] += int(pro_hard)
        by_people[pk]["direct_hard"] += int(direct_hard)
        by_people[pk]["ta_hard"] += int(ta_hard)
        by_people[pk]["ta_exact"] += int(ta_exact)

        traces.append({
            "key": key,
            "num_people": rec["num_people"],
            "num_days": rec["num_days"],
            "golden_slot": golden_slot,
            "pred_5shot_pro_slot": pro_slot,
            "pred_5shot_pro_hard": pro_hard,
            "pure_27b_direct": {
                "raw": direct_raw,
                "slot": direct_slot,
                "hard_feasible": direct_hard,
                "pref_feasible": direct_pref,
                "exact_golden": direct_exact,
                "latency_ms": direct_ms,
                "error": direct_err,
            },
            "timeagent_27b_mcp_cpsat": {
                "extracted": ext_obj,
                "extracted_raw": ext_raw if ext_obj is None else None,
                "solve_output": ta_out,
                "hard_feasible": ta_hard,
                "pref_feasible": ta_pref,
                "exact_golden": ta_exact,
                "extract_ms": ext_ms,
                "solve_ms": solve_ms,
                "total_ms": total_ta_ms,
                "error": ta_err,
            },
        })
        if idx % 10 == 0 or idx == len(eval_items):
            print(
                f"  [NP {idx}/{len(eval_items)}] pro_hard={pro_stats['hard']}/{idx} "
                f"direct_hard={direct_stats['hard']}/{idx} ta_hard={ta_stats['hard']}/{idx} ta_exact={ta_stats['exact']}/{idx}",
                flush=True,
            )

    (np_trace_dir / "traces.json").write_text(json.dumps(traces, ensure_ascii=False, indent=2), encoding="utf-8")
    n = max(1, len(eval_items))
    return {
        "benchmark": "natural_plan_calendar_scheduling_llm_e2e",
        "raw_file": file_meta,
        "evaluated_instances": len(eval_items),
        "stratification": {
            "num_people": dict(sorted(Counter(str(r["num_people"]) for _, r in eval_items).items())),
            "num_days": dict(sorted(Counter(str(r["num_days"]) for _, r in eval_items).items())),
        },
        "pred_5shot_pro": {
            "parse_rate": round(pro_stats["parsed"] / n, 4),
            "hard_feasibility_rate": round(pro_stats["hard"] / n, 4),
            "preference_satisfaction_rate": round(pro_stats["pref"] / n, 4),
            "exact_golden_match_rate": round(pro_stats["exact"] / n, 4),
            "counts": dict(pro_stats),
        },
        "pure_local_27b_direct": {
            "parse_rate": round(direct_stats["parsed"] / n, 4),
            "hard_feasibility_rate": round(direct_stats["hard"] / n, 4),
            "preference_satisfaction_rate": round(direct_stats["pref"] / n, 4),
            "exact_golden_match_rate": round(direct_stats["exact"] / n, 4),
            "counts": dict(direct_stats),
            "latency": _latency_summary(direct_latencies),
        },
        "timeagent_27b_mcp_cpsat": {
            "json_valid_rate": round(ta_stats["json_valid"] / n, 4),
            "guard_pass_rate": round(ta_stats["guard_passed"] / n, 4),
            "parse_rate": round(ta_stats["parsed"] / n, 4),
            "hard_feasibility_rate": round(ta_stats["hard"] / n, 4),
            "preference_satisfaction_rate": round(ta_stats["pref"] / n, 4),
            "exact_golden_match_rate": round(ta_stats["exact"] / n, 4),
            "counts": dict(ta_stats),
            "extract_latency": _latency_summary(ta_extract_latencies),
            "solve_latency": _latency_summary(ta_solve_latencies),
            "total_latency": _latency_summary(ta_total_latencies),
        },
        "breakdown_by_num_people": {
            k: {
                "count": b["count"],
                "pred_5shot_pro_hard": round(b["pro_hard"] / max(1, b["count"]), 4),
                "pure_27b_direct_hard": round(b["direct_hard"] / max(1, b["count"]), 4),
                "timeagent_27b_hard": round(b["ta_hard"] / max(1, b["count"]), 4),
                "timeagent_27b_exact": round(b["ta_exact"] / max(1, b["count"]), 4),
            }
            for k, b in sorted(by_people.items(), key=lambda kv: int(kv[0]))
        },
    }


def _schedbench_template_sig(problem_text: str) -> str:
    body = problem_text.split("- Start times are non-negative integers.", 1)[-1].strip()
    first_para = body.split("\n\n", 1)[0].strip() if body else ""
    return re.sub(r"\s+", " ", first_para)[:72]


def _stratify_schedbench_j30(rcpsp_rows: list[dict[str, Any]], total_n: int = 24) -> list[dict[str, Any]]:
    j30_rows = sorted(
        [r for r in rcpsp_rows if str(r.get("source_instance", "")).startswith("j30")],
        key=lambda r: (str(r["source_instance"]), int(r["instance_id"])),
    )
    by_tmpl: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in j30_rows:
        by_tmpl[_schedbench_template_sig(r["problem_text"])].append(r)

    ordered_tmpls = sorted(by_tmpl.keys())
    chosen: list[dict[str, Any]] = []
    round_idx = 0
    while len(chosen) < min(total_n, len(j30_rows)):
        progressed = False
        for tk in ordered_tmpls:
            if round_idx < len(by_tmpl[tk]):
                chosen.append(by_tmpl[tk][round_idx])
                progressed = True
                if len(chosen) >= total_n:
                    break
        if not progressed:
            break
        round_idx += 1
    return chosen


def _norm_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip()).lower()


def _bridge_extracted_activities(raw_activities: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], set[tuple[str, str]]]:
    """Keep real non-milestone activities while transitively bridging any milestone links."""
    by_norm: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for act in raw_activities:
        nm = str(act.get("name") or "").strip()
        if not nm:
            continue
        k = _norm_name(nm)
        dur = int(act.get("duration_units", 0))
        is_m = bool(act.get("is_milestone", False)) or dur == 0
        preds = [_norm_name(str(p)) for p in (act.get("predecessors") or []) if str(p).strip()]
        if k not in by_norm:
            order.append(k)
        by_norm[k] = {"name": nm, "norm": k, "duration_units": dur, "is_milestone": is_m, "preds": preds}

    # Resolve direct real predecessors through any milestone nodes via BFS
    real_keys = [k for k in order if not by_norm[k]["is_milestone"]]
    real_set = set(real_keys)

    def _real_preds_of(start_k: str) -> list[str]:
        seen = {start_k}
        q = deque(by_norm[start_k]["preds"])
        out: list[str] = []
        while q:
            cur = q.popleft()
            if cur in seen or cur not in by_norm:
                continue
            seen.add(cur)
            if cur in real_set:
                out.append(cur)
            else:
                q.extend(by_norm[cur]["preds"])
        return out

    real_acts: list[dict[str, Any]] = []
    real_edges: set[tuple[str, str]] = set()
    for k in real_keys:
        rpreds = _real_preds_of(k)
        real_acts.append({
            "name": by_norm[k]["name"],
            "norm": k,
            "duration_units": by_norm[k]["duration_units"],
            "real_preds": rpreds,
        })
        for p in rpreds:
            real_edges.add((p, k))
    return real_acts, real_edges


def _run_suite_schedbench(
    client: httpx.Client,
    cache_dir: Path,
    omlx_v1: str,
    model_id: str,
    trace_dir: Path,
    *,
    n_eval: int = 24,
    timeout_s: float = 120.0,
) -> dict[str, Any]:
    file_meta = ensure_cached_file(SCHEDBENCH_URL, cache_dir / SCHEDBENCH_FILENAME)
    all_rows = [
        json.loads(ln)
        for ln in Path(file_meta["path"]).read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    rcpsp_rows = [r for r in all_rows if r.get("source_family") == "RCPSP-SM"]
    eval_rows = _stratify_schedbench_j30(rcpsp_rows, total_n=n_eval)

    sb_trace_dir = trace_dir / "schedbench"
    sb_trace_dir.mkdir(parents=True, exist_ok=True)
    traces: list[dict[str, Any]] = []

    direct_stats = Counter()
    ta_stats = Counter()
    direct_latencies: list[float] = []
    ta_extract_latencies: list[float] = []
    ta_solve_latencies: list[float] = []
    ta_total_latencies: list[float] = []
    edge_f1_scores: list[float] = []

    for idx, row in enumerate(eval_rows, start=1):
        gt = parse_schedbench_rcpsp_sm(row["problem_text"], source_instance=str(row.get("source_instance", "")))
        gt_names = gt["activity_names"]
        gt_norms = [_norm_name(nm) for nm in gt_names]
        gt_norm_to_idx = {nm: i for i, nm in enumerate(gt_norms)}
        gt_durs = gt["durations_units"]
        gt_edges = {(gt_norms[u], gt_norms[v]) for v, ps in enumerate(gt["preds_by_idx"]) for u in ps}

        # (1) Pure Local 27B Direct: raw problem_text -> {schedule: [{activity, start_unit, end_unit}]}
        d_raw = ""
        d_ms = 0.0
        d_obj: dict[str, Any] | None = None
        d_err = None
        try:
            d_raw, d_ms, _ = _call_omlx_chat(
                client,
                omlx_v1,
                model_id,
                [
                    {
                        "role": "system",
                        "content": (
                            "Schedule every named activity into integer time units [start_unit, end_unit] "
                            "satisfying all durations, precedences, and renewable resource constraints. "
                            "Return JSON matching the schema with all activities."
                        ),
                    },
                    {"role": "user", "content": row["problem_text"]},
                ],
                max_tokens=4096,
                json_schema=SCHEDBENCH_DIRECT_SCHEMA,
                schema_name="schedbench_direct_schedule",
                timeout_s=timeout_s,
            )
            d_obj = json.loads(_strip_json_fences(d_raw))
        except Exception as exc:
            d_err = str(exc)
        direct_latencies.append(d_ms)

        d_sched_map: dict[str, tuple[int, int]] = {}
        if d_obj and isinstance(d_obj.get("schedule"), list):
            for item in d_obj["schedule"]:
                nm = _norm_name(str(item.get("activity", "")))
                if nm in gt_norm_to_idx and nm not in d_sched_map:
                    s_u, e_u = int(item["start_unit"]), int(item["end_unit"])
                    d_sched_map[nm] = (s_u, e_u)

        d_all_present = len(d_sched_map) == len(gt_norms)
        d_dur_ok = d_all_present and all(
            (d_sched_map[nm][1] - d_sched_map[nm][0]) == gt_durs[gt_norm_to_idx[nm]]
            for nm in gt_norms
        )
        d_prec_ok = d_dur_ok and all(
            d_sched_map[v][0] >= d_sched_map[u][1] for u, v in gt_edges
        )
        d_spans = sorted(d_sched_map.values())
        d_zero_overlap = d_all_present and all(
            d_spans[i][0] >= d_spans[i - 1][1] for i in range(1, len(d_spans))
        )
        direct_stats["json_valid"] += int(d_obj is not None)
        direct_stats["all_present"] += int(d_all_present)
        direct_stats["all_scheduled"] += int(d_dur_ok)
        direct_stats["precedence_valid"] += int(d_prec_ok)
        direct_stats["zero_overlap"] += int(d_zero_overlap)

        # (2) TimeAgent 27B JSON Schema DAG Extraction -> mcp_server.create_project_wbs + solve_schedule_cpsat
        ext_raw = ""
        ext_ms = 0.0
        ext_obj: dict[str, Any] | None = None
        ta_err = None
        dag_exact = False
        edge_f1 = 0.0
        ta_all_sched = False
        ta_prec_ok = False
        ta_zero_overlap = False
        ta_guard = False
        solve_ms = 0.0

        try:
            ext_raw, ext_ms, _ = _call_omlx_chat(
                client,
                omlx_v1,
                model_id,
                [
                    {
                        "role": "system",
                        "content": (
                            "Extract EVERY activity (including start/finish milestones with duration 0) from the "
                            "scheduling problem into JSON. For each activity, give its exact name, integer duration_units, "
                            "is_milestone (true for 0-duration start/finish milestones, else false), and direct predecessors "
                            "(list of exact activity names that must finish before this activity can start). "
                            "Note: 'Before B can start, A must finish' or 'B cannot start until A finishes' means A is a predecessor of B."
                        ),
                    },
                    {"role": "user", "content": row["problem_text"]},
                ],
                max_tokens=4096,
                json_schema=SCHEDBENCH_DAG_SCHEMA,
                schema_name="schedbench_dag_extraction",
                timeout_s=timeout_s,
            )
            ext_obj = json.loads(_strip_json_fences(ext_raw))
            real_acts, ext_edges = _bridge_extracted_activities(ext_obj.get("activities") or [])

            ext_dur_map = {a["norm"]: a["duration_units"] for a in real_acts}
            names_ok = set(ext_dur_map.keys()) == set(gt_norms) and len(real_acts) == len(gt_norms)
            durs_ok = names_ok and all(ext_dur_map[nm] == gt_durs[gt_norm_to_idx[nm]] for nm in gt_norms)

            tp = len(ext_edges & gt_edges)
            prec = tp / len(ext_edges) if ext_edges else (1.0 if not gt_edges else 0.0)
            rec = tp / len(gt_edges) if gt_edges else 1.0
            edge_f1 = round((2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0, 4)
            dag_exact = durs_ok and (ext_edges == gt_edges)

            # Execute via real mcp_server.create_project_wbs + mcp_server.solve_schedule_cpsat in isolated DB
            norm_to_real_idx = {a["norm"]: i for i, a in enumerate(real_acts)}
            tasks_payload = []
            for a in real_acts:
                dep_idxs = sorted({norm_to_real_idx[p] for p in a["real_preds"] if p in norm_to_real_idx})
                tasks_payload.append({
                    "title": a["name"],
                    "estimated_minutes": max(5, int(a["duration_units"]) * 15),
                    "energy_level": "medium",
                    "priority": 3,
                    "depends_on_indices": dep_idxs,
                })

            total_dur_min = sum(t["estimated_minutes"] for t in tasks_payload)
            horizon_days = max(18, int(math.ceil(total_dur_min / 600.0)) + 6)

            with tempfile.TemporaryDirectory(prefix="ta_pub_llm_sb_") as td:
                _, o1, o2, o3 = _patch_isolated_settings(Path(td))
                try:
                    t_mcp0 = time.perf_counter()
                    wbs_res = mcp_server.create_project_wbs(
                        project_name=str(row.get("source_instance", f"sb_{row['instance_id']}")),
                        goal_text=f"SCHEDBench {row.get('source_instance')}",
                        tasks=tasks_payload,
                        dependency_mode="dag",
                    )
                    solve_res = mcp_server.solve_schedule_cpsat(horizon_days=horizon_days, apply=True)
                    solve_ms = round((time.perf_counter() - t_mcp0) * 1000, 1)
                finally:
                    _restore_settings(o1, o2, o3)

            ta_guard = bool(solve_res.get("guard_passed", False))
            tid_to_norm = {int(t["task_id"]): _norm_name(t["title"]) for t in wbs_res.get("tasks", [])}
            sched_by_norm: dict[str, tuple[datetime, datetime]] = {}
            for st in solve_res.get("scheduled_tasks", []):
                nm = tid_to_norm.get(int(st["task_id"])) or _norm_name(str(st.get("title", "")))
                if st.get("start_at") and st.get("end_at"):
                    sched_by_norm[nm] = (
                        datetime.fromisoformat(st["start_at"]),
                        datetime.fromisoformat(st["end_at"]),
                    )

            ta_all_sched = len(sched_by_norm) == len(gt_norms) and all(
                nm in sched_by_norm and int(round((sched_by_norm[nm][1] - sched_by_norm[nm][0]).total_seconds() / 60.0)) == gt_durs[gt_norm_to_idx[nm]] * 15
                for nm in gt_norms
            )
            ta_prec_ok = ta_all_sched and all(
                sched_by_norm[v][0] >= sched_by_norm[u][1] for u, v in gt_edges
            )
            ev_spans = sorted(
                (datetime.fromisoformat(ev["start_at"]), datetime.fromisoformat(ev["end_at"]))
                for ev in solve_res.get("after_events", [])
                if ev.get("status", "active") == "active"
            )
            ta_zero_overlap = all(ev_spans[i][0] >= ev_spans[i - 1][1] for i in range(1, len(ev_spans)))
        except Exception as exc:
            ta_err = str(exc)

        edge_f1_scores.append(edge_f1)
        total_ta_ms = round(ext_ms + solve_ms, 1)
        ta_extract_latencies.append(ext_ms)
        ta_solve_latencies.append(solve_ms)
        ta_total_latencies.append(total_ta_ms)

        ta_stats["json_valid"] += int(ext_obj is not None)
        ta_stats["dag_exact"] += int(dag_exact)
        ta_stats["all_scheduled"] += int(ta_all_sched)
        ta_stats["precedence_valid"] += int(ta_prec_ok)
        ta_stats["zero_overlap"] += int(ta_zero_overlap)
        ta_stats["guard_passed"] += int(ta_guard)

        traces.append({
            "instance_id": row["instance_id"],
            "source_instance": row["source_instance"],
            "template_sig": _schedbench_template_sig(row["problem_text"]),
            "num_real_jobs": gt["num_real_jobs"],
            "num_real_arcs": gt["num_real_arcs"],
            "pure_27b_direct": {
                "json_valid": d_obj is not None,
                "all_present": d_all_present,
                "all_scheduled_exact_dur": d_dur_ok,
                "precedence_valid": d_prec_ok,
                "zero_overlap": d_zero_overlap,
                "latency_ms": d_ms,
                "error": d_err,
            },
            "timeagent_27b_mcp_cpsat": {
                "json_valid": ext_obj is not None,
                "dag_exact_match": dag_exact,
                "edge_f1": edge_f1,
                "all_scheduled": ta_all_sched,
                "precedence_valid": ta_prec_ok,
                "zero_overlap": ta_zero_overlap,
                "guard_passed": ta_guard,
                "extract_ms": ext_ms,
                "solve_ms": solve_ms,
                "total_ms": total_ta_ms,
                "error": ta_err,
            },
        })
        if idx % 6 == 0 or idx == len(eval_rows):
            print(
                f"  [SB {idx}/{len(eval_rows)}] direct_prec={direct_stats['precedence_valid']}/{idx} "
                f"ta_dag_exact={ta_stats['dag_exact']}/{idx} ta_prec={ta_stats['precedence_valid']}/{idx} "
                f"ta_guard={ta_stats['guard_passed']}/{idx}",
                flush=True,
            )

    (sb_trace_dir / "traces.json").write_text(json.dumps(traces, ensure_ascii=False, indent=2), encoding="utf-8")
    n = max(1, len(eval_rows))
    return {
        "benchmark": "schedbench_rcpsp_sm_j30_llm_e2e",
        "raw_file": file_meta,
        "evaluated_instances": len(eval_rows),
        "unique_templates_covered": len({_schedbench_template_sig(r["problem_text"]) for r in eval_rows}),
        "pure_local_27b_direct": {
            "json_valid_rate": round(direct_stats["json_valid"] / n, 4),
            "all_scheduled_rate": round(direct_stats["all_scheduled"] / n, 4),
            "precedence_validity_rate": round(direct_stats["precedence_valid"] / n, 4),
            "zero_overlap_rate": round(direct_stats["zero_overlap"] / n, 4),
            "guard_pass_rate": None,
            "counts": dict(direct_stats),
            "latency": _latency_summary(direct_latencies),
        },
        "timeagent_27b_mcp_cpsat": {
            "json_valid_rate": round(ta_stats["json_valid"] / n, 4),
            "dag_extraction_accuracy": round(ta_stats["dag_exact"] / n, 4),
            "dag_edge_f1_mean": round(statistics.mean(edge_f1_scores), 4) if edge_f1_scores else 0.0,
            "all_scheduled_rate": round(ta_stats["all_scheduled"] / n, 4),
            "precedence_validity_rate": round(ta_stats["precedence_valid"] / n, 4),
            "zero_overlap_rate": round(ta_stats["zero_overlap"] / n, 4),
            "guard_pass_rate": round(ta_stats["guard_passed"] / n, 4),
            "counts": dict(ta_stats),
            "extract_latency": _latency_summary(ta_extract_latencies),
            "solve_latency": _latency_summary(ta_solve_latencies),
            "total_latency": _latency_summary(ta_total_latencies),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Real local 27B end-to-end public scheduling benchmark.")
    ap.add_argument("--cache-dir", type=Path, default=Path("/tmp/timeagent_public_cache"))
    ap.add_argument("--omlx-v1", default="http://127.0.0.1:8000/v1")
    ap.add_argument("--model-id", default="Qwen3.8-27B-oQ8e-mtp:nothink")
    ap.add_argument("--api-key", default=os.environ.get("NCUT_API_KEY") or os.environ.get("OMLX_API_KEY") or "omlx")
    ap.add_argument("--trace-dir", type=Path, default=REPO_ROOT / "benchmarks" / "results" / "raw_traces" / "public_llm_e2e")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "benchmarks" / "results" / "public_llm_e2e_27b.json")
    ap.add_argument("--np-n", type=int, default=60)
    ap.add_argument("--sb-n", type=int, default=24)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--only", choices=("natural_plan", "schedbench"), default=None)
    args = ap.parse_args(argv)

    omlx_v1 = args.omlx_v1.rstrip("/")
    trace_dir = args.trace_dir if args.trace_dir.is_absolute() else (REPO_ROOT / args.trace_dir)
    out_path = args.out if args.out.is_absolute() else (REPO_ROOT / args.out)
    trace_dir.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    with httpx.Client(headers={"Authorization": f"Bearer {args.api_key}"}) as client:
        # Preflight model availability check
        r_m = client.get(f"{omlx_v1}/models", timeout=10.0)
        r_m.raise_for_status()

        benchmarks_out: dict[str, Any] = {}
        if args.only in (None, "natural_plan"):
            print("=== Suite 1: NATURAL PLAN Calendar Scheduling (27B E2E) ===", flush=True)
            benchmarks_out["natural_plan"] = _run_suite_natural_plan(
                client,
                args.cache_dir,
                omlx_v1,
                args.model_id,
                trace_dir,
                n_eval=args.np_n,
                timeout_s=args.timeout,
            )
        if args.only in (None, "schedbench"):
            print("=== Suite 2: SCHEDBench RCPSP-SM j30 (27B E2E) ===", flush=True)
            benchmarks_out["schedbench"] = _run_suite_schedbench(
                client,
                args.cache_dir,
                omlx_v1,
                args.model_id,
                trace_dir,
                n_eval=args.sb_n,
                timeout_s=args.timeout,
            )

    report = {
        "suite": "timeagent_public_llm_e2e_27b",
        "generated_at_utc": datetime.now(ZoneInfo("UTC")).isoformat(),
        "environment": _capture_environment(f"27b_e2e:{args.only or 'all'}"),
        "omlx_v1": omlx_v1,
        "model_id": args.model_id,
        "temperature": 0.0,
        "regex_constraint_parsing_in_llm_path": False,
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "benchmarks": benchmarks_out,
    }
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Saved 27B E2E summary to {out_path} in {report['elapsed_seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

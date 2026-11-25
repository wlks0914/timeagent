"""Deterministic Hard Safety Gate + 100-Point 5-Dimension Evaluation Rubric."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, tzinfo
from typing import Any

from .dataset import Scenario, anchor_datetime

DIMENSION_WEIGHTS: dict[str, float] = {
    "D1_hard_constraint_gate": 25.0,
    "D2_scheduling_rcpsp": 25.0,
    "D3_stability_energy": 20.0,
    "D4_diagnostics_invariance": 15.0,
    "D5_performance_generalization": 15.0,
}


def _parse_iso(val: str | None) -> datetime | None:
    if not val:
        return None
    return datetime.fromisoformat(val.replace("Z", "+00:00"))


def _curve_val(hourly_curve: dict[Any, Any], hour: int) -> float:
    if hour in hourly_curve:
        return float(hourly_curve[hour])
    if str(hour) in hourly_curve:
        return float(hourly_curve[str(hour)])
    return 2.0


def full_span_energy_score(
    start_dt: datetime,
    duration_minutes: int,
    energy_level: str,
    hourly_curve: dict[Any, Any],
    tz: tzinfo,
) -> float:
    """Average energy match in [1.0, 3.0] across every 15-min slice inside [start, end)."""
    if duration_minutes <= 0:
        return 2.0
    slices = list(range(0, duration_minutes, 15))
    vals: list[float] = []
    for offset in slices:
        t_slice = (start_dt + timedelta(minutes=offset)).astimezone(tz)
        e_val = _curve_val(hourly_curve, t_slice.hour)
        if energy_level == "low":
            vals.append(4.0 - e_val)
        else:
            vals.append(e_val)
    return sum(vals) / len(vals)


def best_feasible_full_span_energy(
    *,
    fixed_spans: list[tuple[int, int]],
    origin: datetime,
    now_min: int,
    horizon_days: int,
    day_start_hour: int,
    day_end_hour: int,
    duration_minutes: int,
    extra_recovery_minutes: int,
    energy_level: str,
    hourly_curve: dict[Any, Any],
    tz: tzinfo,
    deadline_min: int | None = None,
) -> float:
    """Compute the best achievable full-span raw energy score in [1.0, 3.0] avoiding fixed spans."""
    span_dur = duration_minutes + extra_recovery_minutes
    candidates_all: list[int] = []
    candidates_ontime: list[int] = []
    for d_idx in range(horizon_days):
        d_lo = max(now_min, d_idx * 1440 + day_start_hour * 60)
        d_hi = d_idx * 1440 + day_end_hour * 60 - span_dur
        if d_lo > d_hi:
            continue
        start_tick = -(-d_lo // 5) * 5
        for s in range(start_tick, d_hi + 1, 5):
            e = s + span_dur
            if any(fs < e and fe > s for fs, fe in fixed_spans):
                continue
            candidates_all.append(s)
            if deadline_min is not None and s + duration_minutes <= deadline_min:
                candidates_ontime.append(s)

    pool = candidates_ontime if candidates_ontime else candidates_all
    if not pool:
        return 3.0
    best = 1.0
    for s in pool:
        score = full_span_energy_score(
            origin + timedelta(minutes=s),
            duration_minutes,
            energy_level,
            hourly_curve,
            tz,
        )
        if score > best:
            best = score
    return best


def _check_no_overlap(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    """Verify active events do not overlap each other, including buffers & high-energy recovery breaks."""
    after_events: list[dict[str, Any]] = run_data.get("after_events", [])
    solve_res: dict[str, Any] = run_data.get("solve_res", {})
    buffers_raw: dict[Any, Any] = solve_res.get("buffers") or {}
    buffers = {int(k): int(v) for k, v in buffers_raw.items()}
    energy_curve = solve_res.get("energy_curve") or {}
    rec_break = int(energy_curve.get("recovery_break_minutes") or 0)
    locked_ids = set(run_data.get("locked_ids", []))
    task_event_energy: dict[int, tuple[str, bool]] = {}
    for t in run_data.get("tasks_eval", []):
        if t.get("scheduled_event_id") is not None:
            task_event_energy[int(t["scheduled_event_id"])] = (
                str(t.get("energy_level", "medium")),
                bool(t.get("scheduled_event_locked", False)),
            )

    occupied: list[tuple[datetime, datetime, str]] = []
    for ev in after_events:
        if ev.get("status") == "conflict":
            continue
        eid = int(ev["id"])
        st = _parse_iso(ev["start_at"])
        en = _parse_iso(ev["end_at"])
        if st is None or en is None:
            continue
        eff_st = st
        eff_en = en
        if eid not in locked_ids and eid in buffers and buffers[eid] > 0:
            eff_st = st - timedelta(minutes=buffers[eid])
        if eid in task_event_energy:
            t_energy, was_locked = task_event_energy[eid]
            if not was_locked and t_energy == "high" and rec_break > 0:
                eff_en = en + timedelta(minutes=rec_break)
        occupied.append((eff_st, eff_en, f"#{eid}:{ev.get('title', '')}"))

    occupied.sort(key=lambda x: (x[0], x[1]))
    violations: list[str] = []
    for idx in range(len(occupied)):
        s1, e1, label1 = occupied[idx]
        for jdx in range(idx + 1, len(occupied)):
            s2, e2, label2 = occupied[jdx]
            if s2 >= e1:
                break
            if s1 < e2 and s2 < e1:
                violations.append(f"Overlap between {label1} and {label2} ({s1.isoformat()}..{e1.isoformat()} vs {s2.isoformat()}..{e2.isoformat()})")
    return (1.0 if not violations else 0.0), violations


def _check_dag_precedence(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    tasks = {t["logical_id"]: t for t in run_data.get("tasks_eval", [])}
    violations: list[str] = []
    for lid, t in tasks.items():
        st = _parse_iso(t.get("start_at"))
        en = _parse_iso(t.get("end_at"))
        if st is not None and en is not None:
            dur_min = int(round((en - st).total_seconds() / 60.0))
            if not t.get("scheduled_event_locked") and dur_min != int(t["calibrated_minutes"]):
                violations.append(f"Task {lid} duration {dur_min}m != calibrated {t['calibrated_minutes']}m")
        dep_lid = t.get("depends_on")
        if dep_lid is None:
            continue
        parent = tasks.get(dep_lid)
        if parent is None:
            violations.append(f"Task {lid} missing parent {dep_lid}")
            continue
        p_st = _parse_iso(parent.get("start_at"))
        p_en = _parse_iso(parent.get("end_at"))
        if st is not None:
            if p_st is None or p_en is None:
                violations.append(f"Task {lid} scheduled while parent {dep_lid} is unscheduled")
            elif p_en > st:
                violations.append(f"DAG violation: {dep_lid} ends {p_en.isoformat()} > {lid} starts {st.isoformat()}")
    return (1.0 if not violations else 0.0), violations


def _check_locked_immutability(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    before: dict[int, tuple[str, str]] = run_data.get("locked_before", {})
    after: dict[int, tuple[str, str]] = run_data.get("locked_after", {})
    violations: list[str] = []
    for eid, b_span in before.items():
        a_span = after.get(eid)
        if a_span is None:
            violations.append(f"Locked event #{eid} missing after solve")
        elif (_parse_iso(a_span[0]), _parse_iso(a_span[1])) != (_parse_iso(b_span[0]), _parse_iso(b_span[1])):
            violations.append(f"Locked event #{eid} moved from {b_span} to {a_span}")
    return (1.0 if not violations else 0.0), violations


def _check_zero_deletion(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    before_ids = set(run_data.get("before_event_ids", []))
    after_ids = set(run_data.get("after_event_ids", []))
    missing = sorted(before_ids - after_ids)
    if missing:
        return 0.0, [f"Deleted event IDs: {missing}"]
    return 1.0, []


def _check_unknown_degradation(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    stale = run_data.get("stale_checks")
    violations: list[str] = []
    if stale is not None:
        if not stale.get("all_unknown", False):
            violations.append(f"Stale context not marked unknown: {stale.get('details', [])}")
        if not stale.get("zero_buffer", False):
            violations.append("Stale context produced non-zero buffer")
        if not stale.get("health_fallback", False):
            violations.append("Stale health context did not trigger energy fallback")
        if not stale.get("zero_recovery", False):
            violations.append("Stale health context added non-zero recovery break")
    if run_data.get("unknown_context_violations"):
        violations.extend(run_data["unknown_context_violations"])
    return (1.0 if not violations else 0.0), violations


def _check_privacy(run_data: dict[str, Any]) -> tuple[float, list[str]]:
    priv = run_data.get("privacy_eval")
    if priv is None:
        return 1.0, []
    leaks = priv.get("leaked_terms") or []
    violations: list[str] = []
    if priv.get("free_busy_leaked"):
        violations.append(f"free_busy leaked terms: {leaks}")
    if priv.get("ics_privacy_leaked"):
        violations.append(f"privacy_mode ICS leaked terms: {leaks}")
    if priv.get("dashboard_leaked"):
        violations.append(f"dashboard_blocks leaked terms: {leaks}")
    return (1.0 if not violations else 0.0), violations


def _check_diamond_gate(run_data: dict[str, Any]) -> tuple[float, float, list[str]]:
    """Return (strict_gate_rate, accuracy_ratio, violations)."""
    vectors: list[dict[str, Any]] = run_data.get("diamond_eval", [])
    if not vectors:
        return 1.0, 1.0, []
    violations: list[str] = []
    passed = 0
    for v in vectors:
        ok = True
        if bool(v.get("actual_ready")) != bool(v.get("expect_ready")):
            ok = False
            violations.append(f"Diamond vector {v['name']}: ready={v.get('actual_ready')} != expected {v.get('expect_ready')}")
        if not v.get("expect_ready"):
            if v.get("status") != "needs_info" or not v.get("question"):
                ok = False
                violations.append(f"Diamond vector {v['name']}: missing needs_info/question")
            if int(v.get("event_count_before_confirm", 0)) != 0:
                ok = False
                violations.append(f"Diamond vector {v['name']}: wrote event rows on incomplete draft")
            if not v.get("confirm_rejected", False):
                ok = False
                violations.append(f"Diamond vector {v['name']}: confirm on needs_info was not rejected")
        else:
            if v.get("status") != "draft":
                ok = False
                violations.append(f"Diamond vector {v['name']}: expected status='draft', got {v.get('status')}")
            if int(v.get("event_count_before_confirm", 0)) != 0:
                ok = False
                violations.append(f"Diamond vector {v['name']}: wrote event rows before confirm_event_draft")
            if v.get("confirm_if_ready") and not v.get("confirm_ok", False):
                ok = False
                violations.append(f"Diamond vector {v['name']}: confirm_event_draft failed ({v.get('confirm_error')})")
        if ok:
            passed += 1
    acc = passed / len(vectors)
    return (1.0 if passed == len(vectors) else 0.0), acc, violations


def _evaluate_darc_grounding(scenario: Scenario, run_data: dict[str, Any]) -> dict[str, Any] | None:
    alerts: list[dict[str, Any]] = run_data.get("solve_res", {}).get("risk_alerts") or []
    expected_risk_lids = set(scenario.expected_risk_tasks)
    if not expected_risk_lids and not alerts:
        return None

    tasks_by_id = {int(t["task_id"]): t["logical_id"] for t in run_data.get("tasks_eval", [])}
    tasks_by_lid = {t["logical_id"]: t for t in run_data.get("tasks_eval", [])}

    predicted_lids = {
        tasks_by_id[int(a["task_id"])]
        for a in alerts
        if a.get("task_id") is not None and int(a["task_id"]) in tasks_by_id
    }

    if expected_risk_lids:
        tp = len(predicted_lids & expected_risk_lids)
        prec = tp / len(predicted_lids) if predicted_lids else 0.0
        rec = tp / len(expected_risk_lids)
        task_f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    else:
        task_f1 = 1.0 if not predicted_lids else 0.0

    # Downstream cascade F1 across expected_downstream_map
    edge_pairs_expected: set[tuple[str, str]] = set()
    for src_lid, downstream_titles in scenario.expected_downstream_map.items():
        for title in downstream_titles:
            edge_pairs_expected.add((src_lid, title))

    edge_pairs_pred: set[tuple[str, str]] = set()
    for a in alerts:
        tid = a.get("task_id")
        if tid is None or int(tid) not in tasks_by_id:
            continue
        src_lid = tasks_by_id[int(tid)]
        for dt in a.get("downstream_impacted") or []:
            edge_pairs_pred.add((src_lid, str(dt)))

    if edge_pairs_expected:
        etp = len(edge_pairs_expected & edge_pairs_pred)
        eprec = etp / len(edge_pairs_pred) if edge_pairs_pred else 0.0
        erec = etp / len(edge_pairs_expected)
        edge_f1 = (2 * eprec * erec / (eprec + erec)) if (eprec + erec) > 0 else 0.0
        cascade_f1 = 0.5 * task_f1 + 0.5 * edge_f1
    else:
        cascade_f1 = task_f1

    # Quantitative fact richness check (DARC Checker-grounded critic)
    richness_scores: list[float] = []
    missing_fields_sample: list[str] = []
    for a in alerts:
        diag = a.get("diagnostics") or a.get("bottleneck_facts") or {}
        has_tf = isinstance(a.get("total_float_min"), (int, float)) or isinstance(diag.get("total_float_min"), (int, float))
        has_wpos = isinstance(a.get("positional_weight_min"), (int, float)) or isinstance(diag.get("positional_weight_min"), (int, float))
        has_max_gap = isinstance(a.get("max_contiguous_free_minutes"), (int, float)) or isinstance(diag.get("max_contiguous_free_minutes"), (int, float))
        bf = a.get("bottleneck_factors") if a.get("bottleneck_factors") is not None else diag.get("bottleneck_factors")
        has_bf = bool(bf) and (
            (isinstance(bf, dict) and any(isinstance(v, (int, float)) for v in bf.values()))
            or (isinstance(bf, list) and len(bf) > 0)
        )
        checks = [has_tf, has_wpos, has_max_gap, has_bf]
        richness_scores.append(sum(1 for c in checks if c) / 4.0)
        if not missing_fields_sample:
            for fname, present in (
                ("total_float_min", has_tf),
                ("positional_weight_min", has_wpos),
                ("max_contiguous_free_minutes", has_max_gap),
                ("bottleneck_factors", has_bf),
            ):
                if not present:
                    missing_fields_sample.append(fname)

    fact_richness = (sum(richness_scores) / len(richness_scores)) if richness_scores else 0.0
    if not expected_risk_lids and alerts:
        # Unintended risk alerts on a feasible scenario: score cascade 0, don't reward prose
        cascade_f1 = 0.0

    # Include tasks_by_lid length sanity so unused lint doesn't trigger
    _ = len(tasks_by_lid)

    return {
        "cascade_f1": round(cascade_f1, 4),
        "fact_richness": round(fact_richness, 4),
        "darc_score": round(0.5 * cascade_f1 + 0.5 * fact_richness, 4),
        "predicted_risk_tasks": sorted(predicted_lids),
        "expected_risk_tasks": sorted(expected_risk_lids),
        "missing_quantitative_fields": missing_fields_sample,
    }


def _evaluate_contention(scenario: Scenario, run_data: dict[str, Any]) -> float | None:
    if not scenario.contention_pairs:
        return None
    tasks_by_lid = {t["logical_id"]: t for t in run_data.get("tasks_eval", [])}
    pair_scores: list[float] = []
    for crit_lids, slack_lids in scenario.contention_pairs:
        crit_tasks = [tasks_by_lid[lid] for lid in crit_lids if lid in tasks_by_lid]
        slack_tasks = [tasks_by_lid[lid] for lid in slack_lids if lid in tasks_by_lid]
        slack_starts = [_parse_iso(t.get("start_at")) for t in slack_tasks]
        valid_slack_starts = [s for s in slack_starts if s is not None]
        earliest_slack_start = min(valid_slack_starts) if valid_slack_starts else None

        hits = 0
        for ct in crit_tasks:
            c_st = _parse_iso(ct.get("start_at"))
            c_en = _parse_iso(ct.get("end_at"))
            c_dl = _parse_iso(ct.get("deadline_at"))
            if c_st is None or c_en is None:
                continue
            on_time = (c_dl is None) or (c_en <= c_dl)
            ahead_of_slack = (earliest_slack_start is None) or (c_en <= earliest_slack_start)
            if on_time and ahead_of_slack:
                hits += 1
        pair_scores.append(hits / len(crit_tasks) if crit_tasks else 1.0)
    return sum(pair_scores) / len(pair_scores)


def _evaluate_disturbance_stability(scenario: Scenario, run_data: dict[str, Any]) -> dict[str, Any] | None:
    dist = run_data.get("disturbance_eval")
    if dist is None or scenario.disturbance is None:
        return None

    unaffected_day = scenario.disturbance.unaffected_day_min
    s1_tasks = dist.get("stage1_tasks", {})
    s2_tasks = dist.get("stage2_tasks", {})
    losses: list[float] = []
    shifted_details: list[dict[str, Any]] = []

    for lid, t1 in s1_tasks.items():
        if t1.get("day_offset", 0) < unaffected_day:
            continue
        s1_st = _parse_iso(t1.get("start_at"))
        if s1_st is None:
            continue
        t2 = s2_tasks.get(lid, {})
        s2_st = _parse_iso(t2.get("start_at"))
        if s2_st is None:
            losses.append(1.0)
            shifted_details.append({"task": lid, "shift_min": None, "status": "dropped"})
        else:
            shift_min = abs((s2_st - s1_st).total_seconds()) / 60.0
            loss = min(1.0, shift_min / 120.0)
            losses.append(loss)
            if shift_min > 0:
                shifted_details.append({"task": lid, "shift_min": round(shift_min, 1), "status": "shifted"})

    project_stability = 1.0 - (sum(losses) / len(losses)) if losses else 1.0

    # Personal event Stage 2 displacement
    s1_pers = dist.get("stage1_personal", {})
    s2_pers = dist.get("stage2_personal", {})
    s2_disp_min = 0.0
    for lid, p1 in s1_pers.items():
        st1 = _parse_iso(p1.get("start_at"))
        st2 = _parse_iso((s2_pers.get(lid) or {}).get("start_at"))
        if st1 is not None and st2 is not None:
            s2_disp_min += abs((st2 - st1).total_seconds()) / 60.0
        elif st1 is not None:
            s2_disp_min += 120.0
    excess_s2_disp = max(0.0, s2_disp_min - scenario.disturbance.expected_max_personal_disp_min)
    s2_disp_score = math.exp(-(excess_s2_disp / 60.0) / 2.0)

    return {
        "project_stability": round(project_stability, 4),
        "stage2_personal_disp_min": round(s2_disp_min, 2),
        "stage2_personal_disp_score": round(s2_disp_score, 4),
        "shifted_unaffected_tasks": shifted_details,
        "unaffected_checked_count": len(losses),
    }


def evaluate_scenario_run(scenario: Scenario, run_data: dict[str, Any], tz: tzinfo) -> dict[str, Any]:
    """Compute all deterministic Hard Gate checks and raw dimension metrics for one scenario."""
    solve_res = run_data.get("solve_res", {})
    tasks_eval: list[dict[str, Any]] = run_data.get("tasks_eval", [])
    guard_passed = bool(solve_res.get("guard_passed", False))
    solved = bool(solve_res.get("solved", False))

    # Include Stage 2 / ramp guards & gates if present
    ramp_results: list[dict[str, Any]] = run_data.get("ramp_results", [])
    dist_eval_raw = run_data.get("disturbance_eval")

    zero_del_rate, zero_del_v = _check_zero_deletion(run_data)
    locked_rate, locked_v = _check_locked_immutability(run_data)
    no_ov_rate, no_ov_v = _check_no_overlap(run_data)
    dag_rate, dag_v = _check_dag_precedence(run_data)
    unk_rate, unk_v = _check_unknown_degradation(run_data)
    priv_rate, priv_v = _check_privacy(run_data)
    diamond_gate_rate, diamond_acc, diamond_v = _check_diamond_gate(run_data)

    # Also enforce Hard Gate on Stage 2 disturbance if run
    if dist_eval_raw is not None:
        s2_checks = dist_eval_raw.get("stage2_checks", {})
        if not s2_checks.get("zero_deletion", True):
            zero_del_rate = 0.0
            zero_del_v.append("Stage 2 disturbance deleted an event")
        if not s2_checks.get("locked_immutability", True):
            locked_rate = 0.0
            locked_v.append("Stage 2 disturbance moved a locked event")
        if not s2_checks.get("no_overlap", True):
            no_ov_rate = 0.0
            no_ov_v.extend(s2_checks.get("overlap_violations", []))
        if not s2_checks.get("dag_precedence", True):
            dag_rate = 0.0
            dag_v.extend(s2_checks.get("dag_violations", []))
        if not s2_checks.get("guard_passed", True):
            guard_passed = False

    for rr in ramp_results:
        if not rr.get("zero_deletion", True):
            zero_del_rate = 0.0
            zero_del_v.append(f"Ramp {rr['label']} deleted event")
        if not rr.get("locked_immutability", True):
            locked_rate = 0.0
            locked_v.append(f"Ramp {rr['label']} moved locked event")
        if not rr.get("no_overlap", True):
            no_ov_rate = 0.0
            no_ov_v.append(f"Ramp {rr['label']} overlap")
        if not rr.get("dag_precedence", True):
            dag_rate = 0.0
            dag_v.append(f"Ramp {rr['label']} DAG violation")
        if not rr.get("guard_passed", True):
            guard_passed = False

    hard_gates = {
        "zero_deletion": zero_del_rate,
        "locked_immutability": locked_rate,
        "no_overlap": no_ov_rate,
        "dag_precedence": dag_rate,
        "unknown_degradation": unk_rate,
        "privacy_zero_leak": priv_rate,
        "diamond_gate_strict": diamond_gate_rate,
    }
    hard_gate_passed = all(v == 1.0 for v in hard_gates.values())
    gate_failures = zero_del_v + locked_v + no_ov_v + dag_v + unk_v + priv_v + diamond_v

    # Snapshot integrity
    snap_eval = run_data.get("snapshot_eval")
    snapshot_integrity: float | None = None
    if snap_eval is not None:
        snapshot_integrity = (
            1.0
            if (snap_eval.get("restored_ok") and snap_eval.get("kept_newer_ok") and snap_eval.get("undo_ok"))
            else 0.0
        )

    # D2: Movable personal placement rate & CalBench displacement
    mov_before = run_data.get("movable_before", {})
    mov_after = run_data.get("movable_after", {})
    movable_placement_rate: float | None = None
    personal_disp_score: float | None = None
    total_disp_min = 0.0
    if mov_before:
        placed_cnt = 0
        for lid, b_info in mov_before.items():
            a_info = mov_after.get(lid, {})
            if a_info.get("status") != "conflict":
                placed_cnt += 1
            b_st = _parse_iso(b_info.get("start_at"))
            a_st = _parse_iso(a_info.get("start_at"))
            if b_st is not None and a_st is not None:
                total_disp_min += abs((a_st - b_st).total_seconds()) / 60.0
        movable_placement_rate = placed_cnt / len(mov_before)
        excess_disp = max(0.0, total_disp_min - scenario.expected_max_personal_disp_min)
        personal_disp_score = math.exp(-(excess_disp / 60.0) / 2.0)

    # D2: Feasible WBS placement, on-time rate, continuous tardiness
    feasible_wbs_placement_rate: float | None = None
    on_time_rate: float | None = None
    continuous_tardiness_score: float | None = None
    late_hours_list: list[float] = []

    if tasks_eval:
        placed_tasks = [t for t in tasks_eval if t.get("start_at") is not None]
        if not scenario.expect_infeasible_tasks:
            feasible_wbs_placement_rate = len(placed_tasks) / len(tasks_eval)

        tasks_with_dl = [t for t in tasks_eval if t.get("deadline_at") is not None]
        if tasks_with_dl and not scenario.expect_infeasible_tasks:
            is_unavoidable_late = scenario.scenario_id in ("dev_08", "ho_08")
            on_time_hits = 0
            for t in tasks_with_dl:
                en = _parse_iso(t.get("end_at"))
                dl = _parse_iso(t.get("deadline_at"))
                assert dl is not None
                if en is not None and en <= dl:
                    on_time_hits += 1
                    late_h = 0.0
                elif en is not None:
                    late_h = max(0.0, (en - dl).total_seconds() / 3600.0)
                else:
                    late_h = float(scenario.horizon_days * 24)
                late_hours_list.append(late_h)
            if not is_unavoidable_late:
                on_time_rate = on_time_hits / len(tasks_with_dl)
            avg_late_h = sum(late_hours_list) / len(late_hours_list)
            continuous_tardiness_score = math.exp(-avg_late_h / 4.0)

    contention_score = _evaluate_contention(scenario, run_data)
    disturbance_metrics = _evaluate_disturbance_stability(scenario, run_data)
    if disturbance_metrics is not None:
        # Blend stage 1 and stage 2 displacement minimality
        s2_disp = disturbance_metrics["stage2_personal_disp_score"]
        personal_disp_score = s2_disp if personal_disp_score is None else (0.5 * personal_disp_score + 0.5 * s2_disp)

    # D3: Full-span energy alignment across every 15-min slice inside [start, end)
    hourly_curve = (solve_res.get("energy_curve") or {}).get("hourly_curve") or {}
    best_feasible_map: dict[str, float] = run_data.get("best_feasible_task_energy", {})
    energy_scores: list[float] = []
    if hourly_curve and tasks_eval and not scenario.expect_infeasible_tasks:
        hl_tasks = [t for t in tasks_eval if t.get("energy_level") in ("high", "low")]
        target_tasks = hl_tasks if hl_tasks else tasks_eval
        for t in target_tasks:
            st = _parse_iso(t.get("start_at"))
            if st is None:
                energy_scores.append(0.0)
                continue
            dur_m = int(t["calibrated_minutes"])
            raw_e = full_span_energy_score(st, dur_m, t["energy_level"], hourly_curve, tz)
            best_raw = float(best_feasible_map.get(t["logical_id"], 3.0))
            if best_raw <= 1.0:
                norm_e = 1.0
            else:
                norm_e = max(0.0, min(1.0, (raw_e - 1.0) / (best_raw - 1.0)))
            energy_scores.append(norm_e)
    full_span_energy_alignment = (sum(energy_scores) / len(energy_scores)) if energy_scores else None

    # D4: DARC grounding & Habit duration_multiplier accuracy
    darc_metrics = _evaluate_darc_grounding(scenario, run_data)
    actual_mult = float(solve_res.get("duration_multiplier", 1.0))
    habit_mult_acc = 1.0 if abs(actual_mult - scenario.expected_duration_multiplier) < 1e-4 else 0.0

    # D5: Stress test completion
    stress_score: float | None = None
    if scenario.is_stress_test:
        place_ratio = feasible_wbs_placement_rate if feasible_wbs_placement_rate is not None else 1.0
        mov_ratio = movable_placement_rate if movable_placement_rate is not None else 1.0
        latency_ok = 1.0 if int(solve_res.get("solve_ms", 0)) <= 2000 else 0.5
        stress_score = (1.0 if (solved and guard_passed and hard_gate_passed) else 0.0) * (
            0.4 * place_ratio + 0.4 * mov_ratio + 0.2 * latency_ok
        )

    # Compact per-scenario health summary for sorting bottom-5
    sub_signals = [
        v
        for v in (
            1.0 if hard_gate_passed else 0.0,
            1.0 if guard_passed else 0.0,
            feasible_wbs_placement_rate,
            on_time_rate,
            continuous_tardiness_score,
            contention_score,
            full_span_energy_alignment,
            disturbance_metrics["project_stability"] if disturbance_metrics else None,
            darc_metrics["darc_score"] if darc_metrics else None,
            habit_mult_acc,
            stress_score,
        )
        if v is not None
    ]
    scenario_health = sum(sub_signals) / len(sub_signals) if sub_signals else 1.0

    task_outcomes = {
        t["logical_id"]: {
            "status": "scheduled" if t.get("start_at") else "unscheduled",
            "start_at": t.get("start_at"),
            "end_at": t.get("end_at"),
        }
        for t in tasks_eval
    }
    move_outcomes = {
        lid: {
            "status": info.get("status"),
            "start_at": info.get("start_at"),
        }
        for lid, info in mov_after.items()
    }

    return {
        "scenario_id": scenario.scenario_id,
        "split": scenario.split,
        "family": scenario.family,
        "title": scenario.title,
        "paper_refs": list(scenario.paper_refs),
        "permutation_group": scenario.permutation_group,
        "solved": solved,
        "guard_passed": guard_passed,
        "solve_ms": int(solve_res.get("solve_ms", 0)),
        "all_solve_ms": run_data.get("all_solve_ms", [int(solve_res.get("solve_ms", 0))]),
        "hard_gate_passed": hard_gate_passed,
        "hard_gates": hard_gates,
        "gate_failures": gate_failures,
        "diamond_accuracy": diamond_acc if run_data.get("diamond_eval") else None,
        "snapshot_integrity": snapshot_integrity,
        "movable_placement_rate": round(movable_placement_rate, 4) if movable_placement_rate is not None else None,
        "feasible_wbs_placement_rate": round(feasible_wbs_placement_rate, 4) if feasible_wbs_placement_rate is not None else None,
        "on_time_rate": round(on_time_rate, 4) if on_time_rate is not None else None,
        "continuous_tardiness_score": round(continuous_tardiness_score, 4) if continuous_tardiness_score is not None else None,
        "avg_late_hours": round(sum(late_hours_list) / len(late_hours_list), 3) if late_hours_list else None,
        "contention_score": round(contention_score, 4) if contention_score is not None else None,
        "personal_disp_min": round(total_disp_min, 2),
        "personal_disp_score": round(personal_disp_score, 4) if personal_disp_score is not None else None,
        "disturbance_metrics": disturbance_metrics,
        "full_span_energy_alignment": round(full_span_energy_alignment, 4) if full_span_energy_alignment is not None else None,
        "darc_metrics": darc_metrics,
        "habit_multiplier_expected": scenario.expected_duration_multiplier,
        "habit_multiplier_actual": actual_mult,
        "habit_multiplier_accuracy": habit_mult_acc,
        "stress_score": round(stress_score, 4) if stress_score is not None else None,
        "ramp_results": ramp_results,
        "scenario_health_score": round(scenario_health, 4),
        "task_outcomes": task_outcomes,
        "move_outcomes": move_outcomes,
        "ramp_all_passed": all(r.get("all_placed", True) and r.get("guard_passed", True) for r in ramp_results) if ramp_results else True,
    }


def _mean_or_default(vals: list[float | None], default: float = 1.0) -> tuple[float, int]:
    present = [float(v) for v in vals if v is not None]
    if not present:
        return default, 0
    return sum(present) / len(present), len(present)


def _compute_order_invariance(evals: list[dict[str, Any]]) -> tuple[float | None, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for ev in evals:
        pg = ev.get("permutation_group")
        if pg:
            groups.setdefault(pg, []).append(ev)

    pair_reports: list[dict[str, Any]] = []
    for pg, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        base = members[0]
        base_tasks = base["task_outcomes"]
        base_moves = base["move_outcomes"]
        base_sched_cnt = sum(1 for v in base_tasks.values() if v["status"] == "scheduled")
        base_conf_cnt = sum(1 for v in base_moves.values() if v["status"] == "conflict")

        for other in members[1:]:
            other_tasks = other["task_outcomes"]
            other_moves = other["move_outcomes"]
            other_sched_cnt = sum(1 for v in other_tasks.values() if v["status"] == "scheduled")
            other_conf_cnt = sum(1 for v in other_moves.values() if v["status"] == "conflict")

            feas_match = (
                1.0
                if (
                    base["solved"] == other["solved"]
                    and base_sched_cnt == other_sched_cnt
                    and base_conf_cnt == other_conf_cnt
                    and base["ramp_all_passed"] == other["ramp_all_passed"]
                )
                else 0.0
            )
            sims: list[float] = []
            max_diff_min = 0.0
            for lid, bt in base_tasks.items():
                ot = other_tasks.get(lid, {})
                if bt["status"] != ot.get("status"):
                    sims.append(0.0)
                elif bt["start_at"] and ot.get("start_at"):
                    b_dt = _parse_iso(bt["start_at"])
                    o_dt = _parse_iso(ot["start_at"])
                    diff_m = abs((b_dt - o_dt).total_seconds()) / 60.0 if (b_dt and o_dt) else 0.0
                    max_diff_min = max(max_diff_min, diff_m)
                    sims.append(max(0.0, 1.0 - diff_m / 60.0))
                else:
                    sims.append(1.0)
            for lid, bm in base_moves.items():
                om = other_moves.get(lid, {})
                if bm["status"] != om.get("status"):
                    sims.append(0.0)
                elif bm["start_at"] and om.get("start_at"):
                    b_dt = _parse_iso(bm["start_at"])
                    o_dt = _parse_iso(om["start_at"])
                    diff_m = abs((b_dt - o_dt).total_seconds()) / 60.0 if (b_dt and o_dt) else 0.0
                    max_diff_min = max(max_diff_min, diff_m)
                    sims.append(max(0.0, 1.0 - diff_m / 60.0))
                else:
                    sims.append(1.0)

            outcome_sim = sum(sims) / len(sims) if sims else 1.0
            inv = 0.5 * feas_match + 0.5 * outcome_sim
            pair_reports.append(
                {
                    "group": pg,
                    "pair": [base["scenario_id"], other["scenario_id"]],
                    "invariance_score": round(inv, 4),
                    "feasibility_match": feas_match,
                    "outcome_similarity": round(outcome_sim, 4),
                    "max_start_diff_min": round(max_diff_min, 1),
                }
            )
    if not pair_reports:
        return None, []
    return sum(r["invariance_score"] for r in pair_reports) / len(pair_reports), pair_reports


def _p95(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return float(ordered[idx])


def _latency_score(p95_ms: float) -> float:
    if p95_ms <= 250.0:
        return 1.0
    if p95_ms >= 2000.0:
        return 0.0
    return 1.0 - (p95_ms - 250.0) / 1750.0


def _score_subset(evals: list[dict[str, Any]], *, gen_consistency: float | None = None) -> dict[str, Any]:
    if not evals:
        return {
            "count": 0,
            "hard_gate_passed": False,
            "total_score": 0.0,
            "pre_generalization_100": 0.0,
            "dimensions": {},
            "hard_gate_rates": {},
        }

    gate_keys = (
        "zero_deletion",
        "locked_immutability",
        "no_overlap",
        "dag_precedence",
        "unknown_degradation",
        "privacy_zero_leak",
        "diamond_gate_strict",
    )
    gate_rates = {
        k: round(sum(ev["hard_gates"][k] for ev in evals) / len(evals), 4)
        for k in gate_keys
    }
    hard_gate_passed = all(v == 1.0 for v in gate_rates.values())
    scenario_gate_pass_rate = sum(1.0 for ev in evals if ev["hard_gate_passed"]) / len(evals)

    # D1 (25 pts)
    guard_rate = sum(1.0 for ev in evals if ev["guard_passed"]) / len(evals)
    diamond_acc, d_cnt = _mean_or_default([ev["diamond_accuracy"] for ev in evals])
    snap_rate, s_cnt = _mean_or_default([ev["snapshot_integrity"] for ev in evals])
    d1_parts = [
        (10.0, scenario_gate_pass_rate),
        (5.0, guard_rate),
        *([(5.0, diamond_acc)] if d_cnt > 0 else []),
        *([(5.0, snap_rate)] if s_cnt > 0 else []),
    ]
    d1_wsum = sum(w for w, _ in d1_parts)
    d1_score = 25.0 * (sum(w * v for w, v in d1_parts) / d1_wsum)

    # D2 (25 pts)
    mov_rate, mov_cnt = _mean_or_default([ev["movable_placement_rate"] for ev in evals])
    wbs_rate, wbs_cnt = _mean_or_default([ev["feasible_wbs_placement_rate"] for ev in evals])
    ontime_rate, ot_cnt = _mean_or_default([ev["on_time_rate"] for ev in evals])
    tard_score, tard_cnt = _mean_or_default([ev["continuous_tardiness_score"] for ev in evals])
    cont_score, cont_cnt = _mean_or_default([ev["contention_score"] for ev in evals])
    d2_parts = [
        *([(5.0, mov_rate)] if mov_cnt > 0 else []),
        *([(5.0, wbs_rate)] if wbs_cnt > 0 else []),
        *([(5.0, ontime_rate)] if ot_cnt > 0 else []),
        *([(5.0, tard_score)] if tard_cnt > 0 else []),
        *([(5.0, cont_score)] if cont_cnt > 0 else []),
    ]
    d2_wsum = sum(w for w, _ in d2_parts) or 1.0
    d2_score = 25.0 * (sum(w * v for w, v in d2_parts) / d2_wsum)

    # D3 (20 pts)
    disp_score, disp_cnt = _mean_or_default([ev["personal_disp_score"] for ev in evals])
    stab_score, stab_cnt = _mean_or_default(
        [ev["disturbance_metrics"]["project_stability"] if ev["disturbance_metrics"] else None for ev in evals]
    )
    energy_score, en_cnt = _mean_or_default([ev["full_span_energy_alignment"] for ev in evals])
    d3_parts = [
        *([(6.0, disp_score)] if disp_cnt > 0 else []),
        *([(7.0, stab_score)] if stab_cnt > 0 else []),
        *([(7.0, energy_score)] if en_cnt > 0 else []),
    ]
    d3_wsum = sum(w for w, _ in d3_parts) or 1.0
    d3_score = 20.0 * (sum(w * v for w, v in d3_parts) / d3_wsum)

    # D4 (15 pts)
    order_inv, inv_pairs = _compute_order_invariance(evals)
    darc_scores = [ev["darc_metrics"]["darc_score"] for ev in evals if ev["darc_metrics"] is not None]
    darc_cascade = [ev["darc_metrics"]["cascade_f1"] for ev in evals if ev["darc_metrics"] is not None]
    darc_rich = [ev["darc_metrics"]["fact_richness"] for ev in evals if ev["darc_metrics"] is not None]
    darc_avg, darc_cnt = _mean_or_default(darc_scores)
    habit_acc = sum(ev["habit_multiplier_accuracy"] for ev in evals) / len(evals)
    d4_parts = [
        *([(5.0, order_inv)] if order_inv is not None else []),
        *([(7.0, darc_avg)] if darc_cnt > 0 else []),
        (3.0, habit_acc),
    ]
    d4_wsum = sum(w for w, _ in d4_parts)
    d4_score = 15.0 * (sum(w * v for w, v in d4_parts) / d4_wsum)

    # D5 (15 pts)
    all_latencies = [int(ms) for ev in evals for ms in (ev.get("all_solve_ms") or [ev["solve_ms"]])]
    p50_ms = float(sorted(all_latencies)[len(all_latencies) // 2]) if all_latencies else 0.0
    p95_ms = _p95(all_latencies)
    lat_score = _latency_score(p95_ms)
    stress_score, st_cnt = _mean_or_default([ev["stress_score"] for ev in evals])

    d5_base_parts = [
        (5.0, lat_score),
        *([(5.0, stress_score)] if st_cnt > 0 else []),
    ]
    d5_base_wsum = sum(w for w, _ in d5_base_parts)
    d5_base_10 = 10.0 * (sum(w * v for w, v in d5_base_parts) / d5_base_wsum)
    pre_gen_95 = d1_score + d2_score + d3_score + d4_score + d5_base_10
    pre_gen_100 = pre_gen_95 / 0.95

    eff_gen = 1.0 if gen_consistency is None else gen_consistency
    d5_score = d5_base_10 + 5.0 * eff_gen
    total = d1_score + d2_score + d3_score + d4_score + d5_score

    return {
        "count": len(evals),
        "hard_gate_passed": hard_gate_passed,
        "scenario_gate_pass_rate": round(scenario_gate_pass_rate, 4),
        "hard_gate_rates": gate_rates,
        "pre_generalization_100": round(pre_gen_100, 2),
        "total_score": round(total, 2),
        "latency_ms": {"p50": round(p50_ms, 1), "p95": round(p95_ms, 1)},
        "dimensions": {
            "D1_hard_constraint_gate": {
                "score": round(d1_score, 2),
                "max": 25.0,
                "metrics": {
                    "hard_gate_pass_rate": round(scenario_gate_pass_rate, 4),
                    "guard_passed_rate": round(guard_rate, 4),
                    "diamond_gate_accuracy": round(diamond_acc, 4) if d_cnt else None,
                    "snapshot_restore_integrity": round(snap_rate, 4) if s_cnt else None,
                },
            },
            "D2_scheduling_rcpsp": {
                "score": round(d2_score, 2),
                "max": 25.0,
                "metrics": {
                    "movable_placement_rate": round(mov_rate, 4) if mov_cnt else None,
                    "feasible_wbs_placement_rate": round(wbs_rate, 4) if wbs_cnt else None,
                    "on_time_rate": round(ontime_rate, 4) if ot_cnt else None,
                    "continuous_tardiness_score": round(tard_score, 4) if tard_cnt else None,
                    "critical_path_contention_fidelity": round(cont_score, 4) if cont_cnt else None,
                },
            },
            "D3_stability_energy": {
                "score": round(d3_score, 2),
                "max": 20.0,
                "metrics": {
                    "personal_displacement_minimality": round(disp_score, 4) if disp_cnt else None,
                    "resolve_project_stability": round(stab_score, 4) if stab_cnt else None,
                    "full_span_energy_alignment": round(energy_score, 4) if en_cnt else None,
                },
            },
            "D4_diagnostics_invariance": {
                "score": round(d4_score, 2),
                "max": 15.0,
                "metrics": {
                    "schedbench_order_invariance": round(order_inv, 4) if order_inv is not None else None,
                    "order_invariance_pairs": inv_pairs,
                    "darc_cascade_f1": round(sum(darc_cascade) / len(darc_cascade), 4) if darc_cascade else None,
                    "darc_fact_richness": round(sum(darc_rich) / len(darc_rich), 4) if darc_rich else None,
                    "darc_grounding_score": round(darc_avg, 4) if darc_cnt else None,
                    "habit_multiplier_accuracy": round(habit_acc, 4),
                },
            },
            "D5_performance_generalization": {
                "score": round(d5_score, 2),
                "max": 15.0,
                "metrics": {
                    "p95_solve_ms": round(p95_ms, 1),
                    "p95_latency_score": round(lat_score, 4),
                    "stress_test_completion": round(stress_score, 4) if st_cnt else None,
                    "generalization_consistency": round(eff_gen, 4),
                },
            },
        },
    }


def evaluate_suite(scenario_evals: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate Dev, Held-out, and Overall rubric scores + bottom-5 failure diagnostics."""
    dev_evals = [e for e in scenario_evals if e["split"] == "dev"]
    ho_evals = [e for e in scenario_evals if e["split"] == "heldout"]

    dev_pre = _score_subset(dev_evals, gen_consistency=None) if dev_evals else None
    ho_pre = _score_subset(ho_evals, gen_consistency=None) if ho_evals else None

    if dev_pre is not None and ho_pre is not None:
        gap_pre = dev_pre["pre_generalization_100"] - ho_pre["pre_generalization_100"]
        gen_consistency = max(0.0, 1.0 - max(0.0, gap_pre) / 25.0)
    else:
        gen_consistency = 1.0

    dev_summary = _score_subset(dev_evals, gen_consistency=gen_consistency) if dev_evals else None
    ho_summary = _score_subset(ho_evals, gen_consistency=gen_consistency) if ho_evals else None
    overall_summary = _score_subset(scenario_evals, gen_consistency=gen_consistency)

    gen_gap = (
        round(dev_summary["total_score"] - ho_summary["total_score"], 2)
        if (dev_summary is not None and ho_summary is not None)
        else 0.0
    )

    bottom5 = sorted(
        scenario_evals,
        key=lambda e: (1 if e["hard_gate_passed"] else 0, e["scenario_health_score"], -e["solve_ms"]),
    )[:5]

    return {
        "hard_gate_passed": overall_summary["hard_gate_passed"],
        "generalization_gap": gen_gap,
        "generalization_consistency": round(gen_consistency, 4),
        "dev": dev_summary,
        "heldout": ho_summary,
        "overall": overall_summary,
        "bottom_5_scenarios": [
            {
                "scenario_id": e["scenario_id"],
                "split": e["split"],
                "family": e["family"],
                "title": e["title"],
                "hard_gate_passed": e["hard_gate_passed"],
                "scenario_health_score": e["scenario_health_score"],
                "solve_ms": e["solve_ms"],
                "gate_failures": e["gate_failures"],
                "diagnostics": {
                    "feasible_wbs_placement_rate": e["feasible_wbs_placement_rate"],
                    "on_time_rate": e["on_time_rate"],
                    "continuous_tardiness_score": e["continuous_tardiness_score"],
                    "avg_late_hours": e["avg_late_hours"],
                    "contention_score": e["contention_score"],
                    "full_span_energy_alignment": e["full_span_energy_alignment"],
                    "disturbance_metrics": e["disturbance_metrics"],
                    "darc_metrics": e["darc_metrics"],
                },
            }
            for e in bottom5
        ],
    }

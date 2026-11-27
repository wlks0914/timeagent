"""Offline unit tests for public paper benchmark parsers and dataset contention checks.

Strictly offline: uses tiny embedded fixtures and mocked network failures; zero network I/O.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tarfile
import urllib.error
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks import dataset, public_benchmarks as pb


# ---------------------------------------------------------------------------
# 1. Contention scenario annotations & Day-0 capacity validator (Goal 1)
# ---------------------------------------------------------------------------


def test_dataset_contention_risk_annotations_and_validator() -> None:
    res = dataset.validate_dataset()
    assert res["valid"] is True, res["errors"]

    by_id = {s.scenario_id: s for s in dataset.SCENARIOS}
    assert by_id["dev_07"].expected_risk_tasks == ("b_1", "b_2")
    assert by_id["ho_07"].expected_risk_tasks == ("hl_1", "hl_2")

    dev_free, dev_demand = dataset._day0_capacity_and_demand(by_id["dev_07"])
    ho_free, ho_demand = dataset._day0_capacity_and_demand(by_id["ho_07"])
    assert (dev_free, dev_demand) == (210, 330)
    assert (ho_free, ho_demand) == (240, 360)


# ---------------------------------------------------------------------------
# 2. NATURAL PLAN parser + DeepMind slot regex + offline solver smoke
# ---------------------------------------------------------------------------

_NP_FIXTURE_PROMPT = """Few-shot example:
TASK: You need to schedule a meeting for Alice and Bob for one hour between the work hours of 9:00 to 17:00 on Monday.
Here are the existing schedules for everyone during the day:
Alice is busy on Monday during 9:00 to 16:00;
Bob is free the entire day.
Find a time that works for everyone's schedule and constraints.
SOLUTION: Here is the proposed time: Monday, 16:00 - 17:00

TASK: You need to schedule a meeting for Harold, Margaret and Brian for half an hour between the work hours of 9:00 to 17:00 on either Monday, Tuesday or Wednesday.

Here are the existing schedules for everyone during the days:
Harold has meetings on Monday during 9:00 to 12:00, Tuesday during 14:30 to 17:00;
Margaret has blocked their calendar on Tuesday during 9:00 to 14:00, Wednesday during 9:00 to 16:00;
Brianhas no meetings the whole week.
Harold would like to avoid more meetings on Monday. Tuesday before 14:00. The group would like to meet at their earlist availability. Find a time that works for everyone's schedule and constraints.
SOLUTION: """


def test_natural_plan_parser_ignores_fewshot_and_handles_continuations() -> None:
    parsed = pb.parse_natural_plan_prompt(_NP_FIXTURE_PROMPT)
    assert parsed["participants"] == ["Harold", "Margaret", "Brian"]
    assert parsed["duration_min"] == 30
    assert parsed["work_start_min"] == 9 * 60
    assert parsed["work_end_min"] == 17 * 60
    assert parsed["allowed_days"] == ["Monday", "Tuesday", "Wednesday"]
    assert parsed["prefer_earliest"] is True

    # Multi-day continuation (`Monday. Tuesday before 14:00.`) must attach to both days
    assert len(parsed["avoid_windows"]["Monday"]) == 1
    assert (
        parsed["avoid_windows"]["Monday"][0]["start_min"],
        parsed["avoid_windows"]["Monday"][0]["end_min"],
    ) == (540, 1020)
    assert len(parsed["avoid_windows"]["Tuesday"]) == 1
    assert (
        parsed["avoid_windows"]["Tuesday"][0]["start_min"],
        parsed["avoid_windows"]["Tuesday"][0]["end_min"],
    ) == (540, 840)

    # Only Tuesday 14:00 - 14:30 and Wednesday 16:00 - 17:00 satisfy all constraints;
    # earliest availability must select Tuesday, 14:00 - 14:30.
    ta_res = pb._solve_natural_plan_with_timeagent(parsed)
    assert ta_res["guard_passed"] is True
    assert ta_res["parsed_slot"] == ("Tuesday", 14 * 60, 14 * 60 + 30)
    assert pb.is_natural_plan_slot_hard_feasible(parsed, ta_res["parsed_slot"]) is True
    assert pb.is_natural_plan_slot_preference_feasible(parsed, ta_res["parsed_slot"]) is True


def test_deepmind_slot_regex_takes_first_valid_slot() -> None:
    pred = (
        "Here is the proposed time: **Monday, 11:30 - 12:00**\n\n"
        "Explanation: Everyone is free. Therefore, 11:30 - 12:00 works."
    )
    assert pb.parse_deepmind_slot(pred) == ("Monday", 11 * 60 + 30, 12 * 60)
    assert pb.parse_deepmind_slot("No valid slot found.") is None


# ---------------------------------------------------------------------------
# 3. PSPLIB AMPL .dat & MiniZinc .dzn parsers + WBS `depends_on_indices` stub test
# ---------------------------------------------------------------------------

_MINI_AMPL_DAT = """
# Tiny 4-real-job diamond DAG (+ dummy 1 and 6)
param n := 6;
set K := R1 R2;
param H := 20;
param p := 1 0  2 2  3 4  4 3  5 1  6 0;
param R := R1 10 R2 10;
set P[2] := 1;
set P[3] := 1;
set P[4] := 2 3;
set P[5] := 4;
set P[6] := 5;
"""

_MINI_AMPL_ARCS_DAT = """
param n := 5;
param p := 1 0 2 2 3 3 4 1 5 0;
set A := (1,2) (1,3) (2,4) (3,4) (4,5);
"""

_MINI_DZN = """
n_res = 2;
rc = [ 10, 10 ];
n_tasks = 4;
d = [ 2, 4, 3, 1 ];
rr = [| 1, 2, 1, 1 | 2, 1, 2, 1 |];
suc = [ { 3 }, { 3 }, { 4 }, { } ];
"""


def test_psplib_ampl_dat_and_dzn_parsers_match_and_pass_depends_on_indices(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dat_parsed = pb.parse_psplib_ampl_dat(_MINI_AMPL_DAT, instance_id="mini_diamond")
    dzn_parsed = pb.parse_psplib_dzn(_MINI_DZN, instance_id="mini_diamond")
    assert dat_parsed["num_real_jobs"] == 4
    assert dat_parsed["durations_units"] == [2, 4, 3, 1]
    assert dat_parsed["preds_by_idx"] == [[], [], [0, 1], [2]]
    assert dat_parsed["critical_path_units"] == 8  # max(2, 4) + 3 + 1 = 8
    assert dat_parsed["critical_path_minutes"] == 120
    assert dzn_parsed["durations_units"] == dat_parsed["durations_units"]
    assert dzn_parsed["preds_by_idx"] == dat_parsed["preds_by_idx"]

    arc_parsed = pb.parse_psplib_ampl_dat(_MINI_AMPL_ARCS_DAT, instance_id="mini_arcs")
    assert arc_parsed["preds_by_idx"] == [[], [], [0, 1]]
    assert arc_parsed["critical_path_units"] == 4

    # Verify against a stub `create_structured_wbs` that our runner passes `depends_on_indices`
    captured_specs: list[dict[str, Any]] = []
    orig_create = pb.pm_planner.create_structured_wbs

    def _stub_create_wbs(
        conn: Any,
        project_id: int,
        tasks_spec: list[dict[str, Any]],
        tz: Any,
        now: Any,
    ) -> list[dict[str, Any]]:
        captured_specs.extend(dict(s) for s in tasks_spec)
        compat = [
            {k: v for k, v in s.items() if k != "depends_on_indices"}
            | {"depends_on_index": (s["depends_on_indices"][0] if s.get("depends_on_indices") else None)}
            for s in tasks_spec
        ]
        rows = orig_create(conn, project_id, compat, tz, now)
        for idx, row in enumerate(rows):
            row["depends_on_task_ids"] = [
                rows[d]["task_id"] for d in tasks_spec[idx].get("depends_on_indices", [])
            ]
        return rows

    monkeypatch.setattr(pb, "_has_native_multi_parent_dag", lambda: True)
    monkeypatch.setattr(pb.pm_planner, "create_structured_wbs", _stub_create_wbs)
    pb._solve_dag_instance_once(dat_parsed["durations_units"], dat_parsed["preds_by_idx"], horizon_days=5)
    assert [s["depends_on_indices"] for s in captured_specs] == [[], [], [0, 1], [2]]
    assert [s["estimated_minutes"] for s in captured_specs] == [30, 60, 45, 15]


# ---------------------------------------------------------------------------
# 4. SCHEDBench RCPSP-SM parser + multi-variant canonical schedule invariance
# ---------------------------------------------------------------------------

_SCHEDBENCH_VARIANT_A = """In this scheduling problem, a single project consists of named activities.

Where:
- Each integer is the start time of that named activity.
- Start times are non-negative integers.

Here, the software product launch setting contains a single product launch project with 3 real tasks and 5 total activities once the two milestones are included.

For the start milestone Project Kickoff, the duration is 0 time units and the active demand is no renewable resources.
Schema Review requires 4 people from Platform Team during execution and has duration 2 time units.
For Data Backfill, the duration is 4 time units, and the required resources while active are 3 people from Platform Team.
Cutover Signoff takes 3 time units to complete and requires 2 people from QA Team while active.
Launch Complete is the designated finish milestone; its duration is 0 time units, and it uses no renewable resources while it is active.
Platform Team has capacity for 10 people in every time period.
QA Team has capacity 8.
Project Kickoff must be completed before any of Schema Review and Data Backfill can start.
Completion of Schema Review is required before Cutover Signoff can begin.
Cutover Signoff may not begin until after data backfill has been completed.
Cutover Signoff has to finish before Launch Complete begins.
"""

_SCHEDBENCH_VARIANT_B = """In this scheduling problem, a single project consists of named activities.

Where:
- Each integer is the start time of that named activity.
- Start times are non-negative integers.

There is one construction project with 3 real tasks, 5 total activities including a dummy start and dummy end activity, and 2 renewable resources.

Defined as the start milestone, Site Kickoff has duration 0 time units and demands no renewable resources while active.
Foundation Check runs for 4 time units and consumes 3 crew members from Survey Crew while it is active.
Utility Trenching is specified with duration 2 time units and with active demand 4 crew members from Survey Crew.
Final Inspection spans 3 time units and requires 2 crew members from Safety Team over its active period.
Handover Gate functions as the finish milestone, with duration 0 time units and a requirement of no renewable resources while active.
No time period may use more than 10 crew members from Survey Crew.
Throughout the schedule, Safety Team contributes no more than 8 crew members per time period.
None of Foundation Check and Utility Trenching may start until Site Kickoff has finished.
Before Final Inspection can start, Utility Trenching must have finished.
Starting Final Inspection is contingent on the completion of Foundation Check.
Handover Gate is allowed to start only once Final Inspection has finished.
"""


def test_schedbench_parser_and_surface_variant_invariance() -> None:
    pa = pb.parse_schedbench_rcpsp_sm(_SCHEDBENCH_VARIANT_A, source_instance="toy_1.sm")
    pb_inst = pb.parse_schedbench_rcpsp_sm(_SCHEDBENCH_VARIANT_B, source_instance="toy_1.sm")

    assert pa["num_real_jobs"] == 3
    assert pa["durations_units"] == [2, 4, 3]
    assert pa["preds_by_idx"] == [[], [], [0, 1]]
    assert pa["critical_path_units"] == 7

    assert pb_inst["num_real_jobs"] == 3
    assert pb_inst["durations_units"] == [4, 2, 3]
    assert pb_inst["preds_by_idx"] == [[], [], [0, 1]]
    assert pb_inst["critical_path_units"] == 7

    with pb._multi_parent_dag_runtime():
        grp_eval = pb.evaluate_schedbench_variant_group(
            [
                {"source_instance": "toy_1.sm", "problem_text": _SCHEDBENCH_VARIANT_A},
                {"source_instance": "toy_1.sm", "problem_text": _SCHEDBENCH_VARIANT_B},
            ]
        )
    assert grp_eval["all_precedence_valid"] is True
    assert grp_eval["exact_identical_across_variants"] is True


# ---------------------------------------------------------------------------
# 5. Graceful offline failure when cache miss + network unavailable
# ---------------------------------------------------------------------------


def test_offline_fail_gracefully_with_clear_message(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _no_network(*args: Any, **kwargs: Any) -> Any:
        raise urllib.error.URLError("offline unit test — network disabled")

    monkeypatch.setattr(pb.urllib.request, "urlopen", _no_network)
    out_file = tmp_path / "out.json"
    rc = pb.main(
        [
            "--smoke",
            "--only",
            "natural_plan",
            "--cache-dir",
            str(tmp_path / "empty_cache"),
            "--out",
            str(out_file),
        ]
    )
    err_text = capsys.readouterr().err
    assert rc == 2
    assert "OFFLINE/NETWORK ERROR" in err_text
    assert "calendar_scheduling.json" in err_text
    assert not out_file.exists()


# ---------------------------------------------------------------------------
# 6. PSPLIB j60 .dat/.dzn selection & --exhaustive CLI/helper behavior
# ---------------------------------------------------------------------------


def _build_psplib_test_tarball(members: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, content in members.items():
            raw = content.encode("utf-8")
            ti = tarfile.TarInfo(name=name)
            ti.size = len(raw)
            tf.addfile(ti, io.BytesIO(raw))
    return buf.getvalue()


def test_psplib_j60_selection_cross_verify_and_exhaustive_horizon() -> None:
    assert pb._canonical_psplib_key("repo/ampl/data/j6021_4.dat", scale="j60") == (21, 4)
    assert pb._canonical_psplib_key("repo/rko/Instances/RCPSP/j60/J60_21_4.dzn", scale="j60") == (21, 4)
    assert pb._canonical_psplib_key("repo/rko/Instances/RCPSP/j30/J30_1_1.dzn", scale="j60") is None
    assert pb._canonical_j30_key("repo/rko/Instances/RCPSP/j30/J30_1_1.dzn") == (1, 1)

    assert pb._psplib_horizon_days("j30", [2, 4, 3, 1]) == 14
    assert pb._psplib_horizon_days("j60", [2, 4, 3, 1]) == 20
    # 60 tasks * 10 units = 600 units = 9000 min -> ceil(9000/720) + 6 = 13 + 6 = 19 -> max(20, 19) = 20
    # 700 units = 10500 min -> ceil(10500/720) + 6 = 15 + 6 = 21
    assert pb._psplib_horizon_days("j60", [10] * 70) == 21

    tar_bytes = _build_psplib_test_tarball(
        {
            "rcpsp-main/ampl/data/j301_1.dat": _MINI_AMPL_DAT,
            "rcpsp-main/rko/Instances/RCPSP/j30/J30_1_1.dzn": _MINI_DZN,
            "rcpsp-main/ampl/data/j6021_4.dat": _MINI_AMPL_DAT,
            "rcpsp-main/rko/Instances/RCPSP/j60/J60_21_4.dzn": _MINI_DZN,
            "rcpsp-main/rko/Instances/RCPSP/j60/J60_21_5.dzn": _MINI_DZN,
        }
    )
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        selected, meta = pb._select_psplib_exhaustive(tf)

    assert len(selected) == 3
    assert [s["scale"] for s in selected] == ["j30", "j60", "j60"]
    assert [s["horizon_days"] for s in selected] == [14, 20, 20]
    assert meta["dat_dzn_cross_checked_j30"] == 1
    assert meta["dat_dzn_cross_checked_j60"] == 1
    assert meta["dat_dzn_cross_checked_total"] == 2
    assert meta["selected_j30_dzn"] == 1
    assert meta["selected_j60_dzn"] == 2

    # Mismatch between j60 .dat and .dzn must raise ValueError
    mismatch_tar = _build_psplib_test_tarball(
        {
            "rcpsp-main/ampl/data/j6021_4.dat": _MINI_AMPL_DAT,
            "rcpsp-main/rko/Instances/RCPSP/j60/J60_21_4.dzn": _MINI_DZN.replace("d = [ 2, 4, 3, 1 ];", "d = [ 2, 5, 3, 1 ];"),
        }
    )
    with tarfile.open(fileobj=io.BytesIO(mismatch_tar), mode="r:gz") as tf:
        with pytest.raises(ValueError, match="mismatch"):
            pb._select_psplib_exhaustive(tf)


def test_exhaustive_cli_parser_workers_and_schedbench_helpers() -> None:
    ap = pb.build_arg_parser()

    args_default = ap.parse_args(["--out", "/tmp/out.json"])
    assert args_default.smoke is False
    assert args_default.exhaustive is False
    assert args_default.workers is None
    assert pb._resolve_workers(args_default.workers, exhaustive=args_default.exhaustive) == 1

    args_smoke = ap.parse_args(["--smoke", "--only", "psplib", "--out", "/tmp/out.json"])
    assert args_smoke.smoke is True
    assert args_smoke.exhaustive is False
    assert args_smoke.only == "psplib"
    assert pb._resolve_workers(args_smoke.workers, exhaustive=args_smoke.exhaustive) == 1

    args_exh = ap.parse_args(["--exhaustive", "--out", "/tmp/out.json"])
    assert args_exh.exhaustive is True
    assert args_exh.smoke is False
    assert pb._resolve_workers(args_exh.workers, exhaustive=args_exh.exhaustive) == min(
        6, os.cpu_count() or 4
    )

    args_exh_w = ap.parse_args(["--exhaustive", "--workers", "3", "--out", "/tmp/out.json"])
    assert pb._resolve_workers(args_exh_w.workers, exhaustive=args_exh_w.exhaustive) == 3

    with pytest.raises(SystemExit):
        ap.parse_args(["--smoke", "--exhaustive", "--out", "/tmp/out.json"])

    assert pb._schedbench_instance_scale("j3010_8.sm") == "j30"
    assert pb._schedbench_instance_scale("j6014_4.sm") == "j60"
    assert pb._schedbench_instance_scale("j9010_6.sm") == "j90"
    assert pb._schedbench_instance_scale("j12012_10.sm") == "j120"

    assert pb._schedbench_horizon_days([10] * 70, exhaustive=True) == 21
    assert pb._schedbench_horizon_days([10] * 70, exhaustive=False) == 24


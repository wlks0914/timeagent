"""Public paper benchmark suite for TimeAgent's deterministic scheduling engine.

Evaluates TimeAgent's real SQLite + Guard + OR-Tools CP-SAT engine (`repo`, `guard`,
`pm_planner.create_structured_wbs`, `pm_planner.solve_unified_schedule`) in isolated
temporary databases against three external public scheduling datasets:

1. NATURAL PLAN — Calendar Scheduling (Zheng et al., arXiv:2406.04520)
   Source: https://raw.githubusercontent.com/google-deepmind/natural-plan/main/data/calendar_scheduling.json
   1,000 multi-party calendar coordination prompts + Gemini-1.5-Pro 5-shot baseline.

2. PSPLIB j30 RCPSP (Kolisch & Sprecher; R-ConstraintBench / arXiv:2609.03754)
   Source: https://codeload.github.com/Otavio-Novais/rcpsp-baterias/tar.gz/refs/heads/main
   Single-tarball evaluation over deterministic stratified sample of 60 j30 DAGs
   (all 10 `ampl/data/j30*_*.dat` AMPL files + 50 stratified `rko/Instances/RCPSP/j30/J30_*_*.dzn`
   files covering all 48 ProGen parameter groups; 5 `ampl/data/j30*_*.dat` in `--smoke`).
   Note: PSPLIB renewable-resource capacities (R1..R4) are intentionally NOT modeled
   because TimeAgent schedules a single user's personal calendar (unary non-overlap
   within daily working hours); this benchmark evaluates multi-parent DAG precedence,
   zero-overlap calendar feasibility, 2-run bit-reproducibility, and makespan vs CPM LB.

3. SCHEDBench (arXiv:2608.00991)
   Source: https://huggingface.co/datasets/SCHEDBench/SCHEDBench/resolve/main/SCHEDBench-v1.jsonl
   Natural-language templated RCPSP-SM descriptions with varied surface-form phrasings.
   Groups `RCPSP-SM` rows by `source_instance`; evaluates surface-form schedule invariance
   when `>= 2` variants exist per `source_instance`, or reports `multi_variant_group_count=0`
   and evaluates full 400-row parse coverage + DAG precedence validity + 2-run determinism
   + canonical-relabeling invariance over N instances.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import hashlib
import io
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict, deque
from collections.abc import Iterator
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
for _p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ortools.sat.python import cp_model

from app import external, pm_planner, repo
from app.db import connect, ensure_default_categories, init_db
from benchmarks.run_benchmark import (
    _capture_environment,
    _patch_isolated_settings,
    _restore_settings,
)

NATURAL_PLAN_URL = (
    "https://raw.githubusercontent.com/google-deepmind/natural-plan/main/data/calendar_scheduling.json"
)
PSPLIB_TARBALL_URL = (
    "https://codeload.github.com/Otavio-Novais/rcpsp-baterias/tar.gz/refs/heads/main"
)
SCHEDBENCH_URL = (
    "https://huggingface.co/datasets/SCHEDBench/SCHEDBench/resolve/main/SCHEDBench-v1.jsonl"
)

NATURAL_PLAN_FILENAME = "calendar_scheduling.json"
PSPLIB_TARBALL_FILENAME = "rcpsp-baterias-main.tar.gz"
SCHEDBENCH_FILENAME = "SCHEDBench-v1.jsonl"

DAYS_OF_WEEK: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
DAY_TO_INDEX: dict[str, int] = {d: i for i, d in enumerate(DAYS_OF_WEEK)}

# DeepMind's official slot extraction pattern from natural-plan calendar_scheduling evaluation
DEEPMIND_SLOT_RE = re.compile(r"([A-Za-z]+),\s*([0-9]+:[0-9]+)\s*-\s*([0-9]+:[0-9]+)")


class OfflineBenchmarkError(RuntimeError):
    """Raised when a required public dataset file is absent from cache and cannot be fetched."""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def ensure_cached_file(
    url: str,
    dest_path: Path,
    *,
    retries: int = 3,
    timeout_s: float = 45.0,
    backoff_s: float = 1.0,
) -> dict[str, Any]:
    """Return raw file metadata + SHA256, downloading with retry if not already cached."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and dest_path.stat().st_size > 0:
        digest = _sha256_file(dest_path)
        size_b = dest_path.stat().st_size
        print(
            f"[public-bench] cache-hit {dest_path.name} ({size_b} bytes, sha256={digest})",
            file=sys.stderr,
        )
        return {
            "filename": dest_path.name,
            "path": str(dest_path),
            "url": url,
            "size_bytes": size_b,
            "sha256": digest,
            "source": "cache",
        }

    last_err: Exception | None = None
    tmp_part = dest_path.with_suffix(dest_path.suffix + ".part")
    for attempt in range(1, max(1, retries) + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "TimeAgent-PublicBench/1.0 (+offline-reproducible)"},
            )
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                payload = resp.read()
            if not payload:
                raise OfflineBenchmarkError(f"Downloaded empty response from {url}")
            tmp_part.write_bytes(payload)
            tmp_part.replace(dest_path)
            digest = _sha256_file(dest_path)
            size_b = dest_path.stat().st_size
            print(
                f"[public-bench] downloaded {dest_path.name} ({size_b} bytes, sha256={digest})",
                file=sys.stderr,
            )
            return {
                "filename": dest_path.name,
                "path": str(dest_path),
                "url": url,
                "size_bytes": size_b,
                "sha256": digest,
                "source": "download",
            }
        except (urllib.error.URLError, TimeoutError, OSError, OfflineBenchmarkError) as exc:
            last_err = exc
            if tmp_part.exists():
                tmp_part.unlink(missing_ok=True)
            if attempt < retries and backoff_s > 0:
                time.sleep(backoff_s * (2 ** (attempt - 1)))

    raise OfflineBenchmarkError(
        f"Cannot fetch required dataset '{dest_path.name}' from {url} after {retries} attempt(s) "
        f"(last error: {last_err}). Either restore network connectivity or pre-populate "
        f"'{dest_path}' inside --cache-dir."
    )


def _percentile(values: list[float] | list[int], q: float) -> float:
    if not values:
        return 0.0
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return round(xs[0], 2)
    pos = (len(xs) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return round(xs[lo], 2)
    frac = pos - lo
    return round(xs[lo] * (1.0 - frac) + xs[hi] * frac, 2)


def _latency_summary(ms_list: list[int | float]) -> dict[str, float]:
    if not ms_list:
        return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0, "mean_ms": 0.0}
    return {
        "count": len(ms_list),
        "p50_ms": _percentile(ms_list, 0.50),
        "p95_ms": _percentile(ms_list, 0.95),
        "max_ms": round(float(max(ms_list)), 2),
        "mean_ms": round(float(statistics.mean(ms_list)), 2),
    }


def _resolve_workers(workers: int | None, *, exhaustive: bool) -> int:
    """Resolve worker process count (defaults to min(6, cpu_count) under --exhaustive)."""
    if workers is not None:
        val = int(workers)
        if val < 1:
            raise ValueError(f"--workers must be >= 1, got {workers}")
        return val
    if exhaustive:
        return min(6, os.cpu_count() or 4)
    return 1


def _map_instances(
    worker_fn: Any,
    items: list[Any],
    *,
    workers: int,
    chunksize: int = 1,
    progress_label: str | None = None,
) -> list[Any]:
    """Run `worker_fn` across items sequentially or with ProcessPoolExecutor."""
    total = len(items)
    if workers <= 1 or total <= 1:
        out: list[Any] = []
        for idx, item in enumerate(items, 1):
            out.append(worker_fn(item))
            if progress_label and (idx % 100 == 0 or idx == total):
                print(f"[public-bench] {progress_label}: {idx}/{total}", file=sys.stderr)
        return out

    out = []
    step_report = max(50, min(100, total // 5 or 1))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as executor:
        for idx, res in enumerate(executor.map(worker_fn, items, chunksize=chunksize), 1):
            out.append(res)
            if progress_label and (idx % step_report == 0 or idx == total):
                print(f"[public-bench] {progress_label}: {idx}/{total}", file=sys.stderr)
    return out


def _hhmm_to_min(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM time string: {hhmm!r}")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m > 0):
        raise ValueError(f"Out-of-range HH:MM time string: {hhmm!r}")
    return h * 60 + m


def _min_to_hhmm(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02d}"


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    cleaned = sorted((s, e) for s, e in intervals if e > s)
    merged: list[tuple[int, int]] = []
    for s, e in cleaned:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


# ---------------------------------------------------------------------------
# Multi-parent DAG compatibility helper (uses native pm_planner API when merged,
# or an in-memory runtime shim before arch-solver merges to main).
# ---------------------------------------------------------------------------


def _has_native_multi_parent_dag() -> bool:
    """Detect whether backend/app/pm_planner.py already has native `depends_on_indices` support."""
    if hasattr(pm_planner, "_load_task_deps"):
        return True
    tz = ZoneInfo("Asia/Taipei")
    now = datetime(2026, 12, 7, 7, 0, tzinfo=tz)
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        init_db(conn)
        ensure_default_categories(conn)
        pid = pm_planner.create_project(conn, "probe")
        created = pm_planner.create_structured_wbs(
            conn,
            pid,
            [
                {"title": "p0", "estimated_minutes": 30, "depends_on_indices": []},
                {"title": "p1", "estimated_minutes": 60, "depends_on_indices": []},
                {"title": "c", "estimated_minutes": 30, "depends_on_indices": [0, 1]},
            ],
            tz,
            now,
        )
        return "depends_on_task_ids" in created[2] and len(created[2]["depends_on_task_ids"]) == 2
    except Exception:
        return False
    finally:
        conn.close()


@contextlib.contextmanager
def _multi_parent_dag_runtime() -> Iterator[str]:
    """Yield `'native'` if pm_planner supports `depends_on_indices`, else `'pre_merge_compat_shim'`."""
    if _has_native_multi_parent_dag():
        yield "native"
        return

    orig_create = pm_planner.create_structured_wbs
    orig_solve = cp_model.CpSolver.solve
    extra_edges_by_tid: dict[int, list[tuple[int, int]]] = {}
    all_deps_by_tid: dict[int, list[tuple[int, int]]] = {}
    dur_by_tid: dict[int, int] = {}

    def _compat_create_wbs(
        conn: sqlite3.Connection,
        project_id: int,
        tasks_spec: list[dict[str, Any]],
        tz: tzinfo,
        now: datetime,
    ) -> list[dict[str, Any]]:
        extra_edges_by_tid.clear()
        all_deps_by_tid.clear()
        dur_by_tid.clear()
        n = len(tasks_spec)
        all_deps: list[list[int]] = []
        for idx, raw in enumerate(tasks_spec):
            deps: list[int] = []
            if raw.get("depends_on_index") is not None:
                deps.append(int(raw["depends_on_index"]))
            if raw.get("depends_on_indices") is not None:
                for d in raw["depends_on_indices"]:
                    if int(d) not in deps:
                        deps.append(int(d))
            for d in deps:
                if d < 0 or d >= n or d == idx:
                    raise ValueError(f"Invalid dependency index {d} on task {idx} (n={n})")
            all_deps.append(deps)

        # Kahn cycle check across ALL multi-parent edges
        indeg = [len(ds) for ds in all_deps]
        succ: dict[int, list[int]] = defaultdict(list)
        for u_idx, ds in enumerate(all_deps):
            for p_idx in ds:
                succ[p_idx].append(u_idx)
        q = deque(i for i in range(n) if indeg[i] == 0)
        visited = 0
        while q:
            u = q.popleft()
            visited += 1
            for v in succ[u]:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)
        if visited != n:
            raise ValueError("Cycle detected in depends_on_indices DAG")

        compat_specs = []
        for idx, raw in enumerate(tasks_spec):
            item = dict(raw)
            item.pop("depends_on_indices", None)
            item["depends_on_index"] = all_deps[idx][0] if all_deps[idx] else None
            compat_specs.append(item)

        created = orig_create(conn, project_id, compat_specs, tz, now)
        for idx, row in enumerate(created):
            tid = int(row["task_id"])
            dur_by_tid[tid] = int(row["calibrated_minutes"])
            dep_tids = [int(created[d]["task_id"]) for d in all_deps[idx]]
            row["depends_on_task_ids"] = dep_tids
            all_deps_by_tid[tid] = [
                (int(created[d]["task_id"]), int(created[d]["calibrated_minutes"]))
                for d in all_deps[idx]
            ]
            if len(all_deps[idx]) > 1:
                extra_edges_by_tid[tid] = all_deps_by_tid[tid][1:]
        return created

    def _compat_cp_solve(self: cp_model.CpSolver, model: cp_model.CpModel, *args: Any, **kwargs: Any) -> Any:
        s_idx_by_tid: dict[int, int] = {}
        p_idx_by_tid: dict[int, int] = {}
        domain_by_tid: dict[int, list[int]] = {}
        for proto_i, var_proto in enumerate(model.proto.variables):
            nm = var_proto.name
            if nm.startswith("t_s_") and nm[4:].isdigit():
                tid_v = int(nm[4:])
                s_idx_by_tid[tid_v] = proto_i
                vals: list[int] = []
                dm = var_proto.domain
                for di in range(0, len(dm), 2):
                    lo_d, hi_d = int(dm[di]), int(dm[di + 1])
                    if hi_d - lo_d <= 2000:
                        vals.extend(range(lo_d, hi_d + 1))
                domain_by_tid[tid_v] = vals
            elif nm.startswith("t_p_") and nm[4:].isdigit():
                p_idx_by_tid[int(nm[4:])] = proto_i

        for child_tid, extra_parents in list(extra_edges_by_tid.items()):
            if child_tid not in s_idx_by_tid or child_tid not in p_idx_by_tid:
                continue
            s_child = model.get_int_var_from_proto_index(s_idx_by_tid[child_tid])
            p_child = model.get_bool_var_from_proto_index(p_idx_by_tid[child_tid])
            for dep_tid, dep_dur in extra_parents:
                if dep_tid in s_idx_by_tid and dep_tid in p_idx_by_tid:
                    s_dep = model.get_int_var_from_proto_index(s_idx_by_tid[dep_tid])
                    p_dep = model.get_bool_var_from_proto_index(p_idx_by_tid[dep_tid])
                    model.add(p_child <= p_dep)
                    model.add(s_child >= s_dep + dep_dur).only_enforce_if([p_child, p_dep])

        # Topological greedy warm-start hint + deterministic work budget for pre-merge smoke
        tids = sorted(s_idx_by_tid.keys())
        if tids and all_deps_by_tid:
            indeg_t = {t: 0 for t in tids}
            succ_t: dict[int, list[int]] = defaultdict(list)
            for t in tids:
                for p_t, _ in all_deps_by_tid.get(t, []):
                    if p_t in indeg_t:
                        succ_t[p_t].append(t)
                        indeg_t[t] += 1
            qt = deque(t for t in tids if indeg_t[t] == 0)
            cursor = 0
            end_t: dict[int, int] = {}
            while qt:
                u_t = qt.popleft()
                lb = max([cursor] + [end_t[p_t] for p_t, _ in all_deps_by_tid.get(u_t, []) if p_t in end_t])
                dur_u = dur_by_tid.get(u_t, 15)
                chosen = next((v for v in domain_by_tid.get(u_t, []) if v >= lb), None)
                if chosen is not None:
                    model.add_hint(model.get_int_var_from_proto_index(s_idx_by_tid[u_t]), chosen)
                    model.add_hint(model.get_bool_var_from_proto_index(p_idx_by_tid[u_t]), 1)
                    end_t[u_t] = chosen + dur_u
                    cursor = chosen + dur_u
                for v_t in succ_t[u_t]:
                    indeg_t[v_t] -= 1
                    if indeg_t[v_t] == 0:
                        qt.append(v_t)

        self.parameters.num_search_workers = 1
        self.parameters.random_seed = 42
        self.parameters.max_time_in_seconds = 60.0
        self.parameters.max_deterministic_time = 5.0
        return orig_solve(self, model, *args, **kwargs)

    pm_planner.create_structured_wbs = _compat_create_wbs
    cp_model.CpSolver.solve = _compat_cp_solve
    try:
        yield "pre_merge_compat_shim"
    finally:
        pm_planner.create_structured_wbs = orig_create
        cp_model.CpSolver.solve = orig_solve


# ---------------------------------------------------------------------------
# (a) NATURAL PLAN Calendar Scheduling (arXiv:2406.04520)
# ---------------------------------------------------------------------------


def parse_deepmind_slot(text: str | None) -> tuple[str, int, int] | None:
    """Extract `(day_name, start_min, end_min)` using DeepMind's official regex rule."""
    if not text:
        return None
    m = DEEPMIND_SLOT_RE.search(text)
    if not m:
        return None
    day_name, start_str, end_str = m.group(1), m.group(2), m.group(3)
    if day_name not in DAY_TO_INDEX:
        return None
    try:
        s_min, e_min = _hhmm_to_min(start_str), _hhmm_to_min(end_str)
    except ValueError:
        return None
    if e_min <= s_min:
        return None
    return day_name, s_min, e_min


def parse_natural_plan_prompt(prompt_0shot: str) -> dict[str, Any]:
    """Deterministically parse the LAST `TASK:` block of a NATURAL PLAN calendar prompt.

    Surveyed across all 1,000 instances in `calendar_scheduling.json`:
    - Header: participants, meeting duration (`half an hour` | `one hour` | `<N> minutes/hours`),
      work hours (`HH:MM to HH:MM`), allowed days (`on <Day>` or `on either <Day>, ... or <Day>`).
    - Schedule lines:
      * `<Person> (has meetings on|has blocked their calendar on|is busy on) <Day> during HH:MM to HH:MM, ...;`
      * Open-calendar lines (`wide open`, `no meetings`, `free the entire day/week`, including missing-space
        typos in upstream prompts such as `Brianhas no meetings the whole day.`).
    - Preference / constraint sentences:
      * `(The group|You) would like to (meet|schedule the meeting) at their earlist/earliest availability.`
      * `<Person> (would like to avoid more meetings|would rather not meet|do not want to meet|can not meet|cannot meet) on <Day> [(before|after) HH:MM].`
      * Multi-day period-separated continuations emitted by DeepMind's prompt template:
        `<Day>.` or `<Day> (before|after) HH:MM.` inheriting the preceding constraint verb.
    """
    if "TASK:" in prompt_0shot:
        task_block = prompt_0shot.split("TASK:")[-1]
    else:
        task_block = prompt_0shot
    if "SOLUTION:" in task_block:
        task_block = task_block.split("SOLUTION:")[0]

    lines = [ln.strip() for ln in task_block.strip().splitlines() if ln.strip()]
    if not lines:
        raise ValueError("Empty TASK block in NATURAL PLAN prompt")

    header_m = re.match(
        r"^You need to schedule a meeting for (.+?) for "
        r"(half an hour|one hour|\d+\s+hours?|\d+\s+minutes?) "
        r"between the work hours of (\d{1,2}:\d{2}) to (\d{1,2}:\d{2}) on (?:either )?(.+)\.$",
        lines[0],
    )
    if not header_m:
        raise ValueError(f"Unrecognized NATURAL PLAN header line: {lines[0]!r}")

    people_raw, dur_raw, wh_start_str, wh_end_str, days_raw = header_m.groups()
    participants = [p.strip() for p in re.split(r",\s*|\s+and\s+", people_raw) if p.strip()]
    if dur_raw == "half an hour":
        duration_min = 30
    elif dur_raw == "one hour":
        duration_min = 60
    elif "hour" in dur_raw:
        duration_min = int(re.search(r"\d+", dur_raw).group(0)) * 60  # type: ignore[union-attr]
    else:
        duration_min = int(re.search(r"\d+", dur_raw).group(0))  # type: ignore[union-attr]

    work_start_min = _hhmm_to_min(wh_start_str)
    work_end_min = _hhmm_to_min(wh_end_str)
    allowed_days = re.findall(
        r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
        days_raw,
    )
    if not allowed_days:
        raise ValueError(f"No valid weekday names found in {days_raw!r}")

    sched_hdr_idx = next(
        (i for i, ln in enumerate(lines) if ln.startswith("Here are the existing schedules")),
        None,
    )
    if sched_hdr_idx is None:
        raise ValueError("Missing 'Here are the existing schedules' line in NATURAL PLAN prompt")

    per_person_busy: dict[str, dict[str, list[tuple[int, int]]]] = {
        p: {d: [] for d in allowed_days} for p in participants
    }
    raw_union_busy: dict[str, list[tuple[int, int]]] = {d: [] for d in allowed_days}
    tail_lines: list[str] = []

    for ln in lines[sched_hdr_idx + 1 :]:
        if re.search(r"(wide open|no meetings|free the entire|nothing scheduled)", ln, re.I):
            continue
        busy_m = re.match(
            r"^([A-Za-z]+)\s+(?:has meetings on|has blocked their calendar on|is busy on)\s+(.+);$",
            ln,
        )
        if busy_m:
            person, schedule_body = busy_m.groups()
            day_chunks = re.findall(
                r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+during\s+([^;]+?)"
                r"(?=,\s*(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+during|$)",
                schedule_body,
            )
            if not day_chunks:
                raise ValueError(f"Malformed busy schedule line: {ln!r}")
            for d_name, ivs_text in day_chunks:
                ivs = re.findall(r"(\d{1,2}:\d{2})\s+to\s+(\d{1,2}:\d{2})", ivs_text)
                if not ivs:
                    raise ValueError(f"No HH:MM intervals parsed from {ivs_text!r} in {ln!r}")
                for s_str, e_str in ivs:
                    s_m, e_m = _hhmm_to_min(s_str), _hhmm_to_min(e_str)
                    if d_name in raw_union_busy:
                        raw_union_busy[d_name].append((s_m, e_m))
                        per_person_busy.setdefault(person, {}).setdefault(d_name, []).append((s_m, e_m))
            continue
        tail_lines.append(ln)

    tail_text = (
        " ".join(tail_lines)
        .replace("Find a time that works for everyone's schedule and constraints.", "")
        .strip()
    )
    prefer_earliest = False
    avoid_windows: dict[str, list[dict[str, Any]]] = {d: [] for d in allowed_days}

    if tail_text:
        clauses = [c.strip().rstrip(".") for c in re.split(r"\.\s*", tail_text) if c.strip()]
        last_kind = "avoid"
        last_person = ""
        for clause in clauses:
            if not clause:
                continue
            if "earlist availability" in clause.lower() or "earliest availability" in clause.lower():
                prefer_earliest = True
                continue
            full_m = re.match(
                r"^([A-Za-z]+)\s+"
                r"(would like to avoid more meetings|would rather not meet|do not want to meet|can not meet|cannot meet)"
                r"\s+on\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
                r"(?:\s+(before|after)\s+(\d{1,2}:\d{2}))?$",
                clause,
            )
            if full_m:
                person, verb, d_name, rel, t_str = full_m.groups()
                last_person = person
                last_kind = "cannot" if "can" in verb else "avoid"
                if d_name in avoid_windows:
                    lo, hi = (
                        (work_start_min, work_end_min)
                        if rel is None
                        else (
                            (work_start_min, _hhmm_to_min(t_str))
                            if rel == "before"
                            else (_hhmm_to_min(t_str), work_end_min)
                        )
                    )
                    avoid_windows[d_name].append(
                        {"person": person, "kind": last_kind, "start_min": lo, "end_min": hi}
                    )
                continue

            cont_m = re.match(
                r"^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
                r"(?:\s+(before|after)\s+(\d{1,2}:\d{2}))?$",
                clause,
            )
            if cont_m:
                d_name, rel, t_str = cont_m.groups()
                if d_name in avoid_windows:
                    lo, hi = (
                        (work_start_min, work_end_min)
                        if rel is None
                        else (
                            (work_start_min, _hhmm_to_min(t_str))
                            if rel == "before"
                            else (_hhmm_to_min(t_str), work_end_min)
                        )
                    )
                    avoid_windows[d_name].append(
                        {"person": last_person, "kind": last_kind, "start_min": lo, "end_min": hi}
                    )
                continue

            raise ValueError(f"Unrecognized NATURAL PLAN constraint clause: {clause!r}")

    union_busy = {d: _merge_intervals(ivs) for d, ivs in raw_union_busy.items()}
    return {
        "participants": participants,
        "duration_min": duration_min,
        "work_start_min": work_start_min,
        "work_end_min": work_end_min,
        "allowed_days": allowed_days,
        "per_person_busy": per_person_busy,
        "union_busy": union_busy,
        "prefer_earliest": prefer_earliest,
        "avoid_windows": avoid_windows,
    }


def is_natural_plan_slot_hard_feasible(parsed: dict[str, Any], slot: tuple[str, int, int] | None) -> bool:
    """Verify hard constraints directly against every individual participant's busy blocks."""
    if slot is None:
        return False
    day_name, s_min, e_min = slot
    if day_name not in parsed["allowed_days"]:
        return False
    if s_min < parsed["work_start_min"] or e_min > parsed["work_end_min"]:
        return False
    if (e_min - s_min) != parsed["duration_min"]:
        return False
    for person_sched in parsed["per_person_busy"].values():
        for bs, be in person_sched.get(day_name, []):
            if bs < e_min and be > s_min:
                return False
    return True


def is_natural_plan_slot_preference_feasible(
    parsed: dict[str, Any],
    slot: tuple[str, int, int] | None,
) -> bool:
    if not is_natural_plan_slot_hard_feasible(parsed, slot):
        return False
    assert slot is not None
    day_name, s_min, e_min = slot
    for aw in parsed["avoid_windows"].get(day_name, []):
        if aw["start_min"] < e_min and aw["end_min"] > s_min:
            return False
    return True


def _select_natural_plan_subset(
    items: list[tuple[str, dict[str, Any]]],
    *,
    smoke: bool,
) -> list[tuple[str, dict[str, Any]]]:
    if not smoke:
        return items
    # Deterministic 10-item stratified sample spanning single-day & multi-day, varied group sizes
    buckets: dict[tuple[int, int], list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for pair in items:
        nd = int(pair[1]["num_days"])
        np_cnt = int(pair[1]["num_people"])
        buckets[(nd, np_cnt)].append(pair)
    ordered_keys = sorted(buckets.keys())
    chosen: list[tuple[str, dict[str, Any]]] = []
    round_idx = 0
    while len(chosen) < min(10, len(items)):
        progressed = False
        for bk in ordered_keys:
            if round_idx < len(buckets[bk]):
                chosen.append(buckets[bk][round_idx])
                progressed = True
                if len(chosen) >= 10:
                    break
        if not progressed:
            break
        round_idx += 1
    return chosen


def _solve_natural_plan_with_timeagent(parsed: dict[str, Any]) -> dict[str, Any]:
    """Encode parsed NATURAL PLAN instance in TimeAgent SQLite and solve via `solve_unified_schedule`.

    Encoding (faithful union-of-busy + window constraints, zero generator tie-break leakage):
    - Anchor `Monday` = `2026-12-07` (`Asia/Taipei`), `now = 2026-12-07T00:00:00+08:00`.
    - `horizon_days = max_allowed_day_index + 1`, `day_start_hour = work_start // 60`,
      `day_end_hour = ceil(work_end / 60)`.
    - Non-allowed weekdays in `0..horizon_days-1` and sub-hour boundary margins (if any) are
      blocked as pinned `固定課表與會議` events.
    - Union of participant busy intervals + stated participant avoidance/cannot windows are
      merged per day and inserted as pinned events (with automatic fallback to hard `cannot`
      windows only if soft `avoid` windows ever over-constrain an instance).
    - The group meeting is created as a single WBS task via `pm_planner.create_project` +
      `pm_planner.create_structured_wbs`. When the prompt explicitly requests earliest
      availability (`prefer_earliest=True`), `deadline_iso` is set to the opening slot of the
      first allowed day so TimeAgent's continuous tardiness term selects the earliest feasible
      slot; otherwise `deadline_iso` is the end of the allowed horizon, letting TimeAgent's
      standard circadian + linear early tie-breaker pick among valid slots.
    """
    tz = ZoneInfo("Asia/Taipei")
    anchor_monday = datetime(2026, 12, 7, 0, 0, tzinfo=tz)  # 2026-12-07 is a Monday
    allowed_set = set(parsed["allowed_days"])
    min_day_idx = min(DAY_TO_INDEX[d] for d in parsed["allowed_days"])
    max_day_idx = max(DAY_TO_INDEX[d] for d in parsed["allowed_days"])
    horizon_days = max_day_idx + 1
    wh_start = int(parsed["work_start_min"])
    wh_end = int(parsed["work_end_min"])
    day_start_hr = wh_start // 60
    day_end_hr = (wh_end + 59) // 60
    dur_min = int(parsed["duration_min"])

    def _attempt(include_soft_avoid: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix="ta_pub_np_") as td:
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
                            raw_blocks = list(parsed["union_busy"].get(day_name, []))
                            if wh_start > day_start_hr * 60:
                                raw_blocks.append((day_start_hr * 60, wh_start))
                            if wh_end < day_end_hr * 60:
                                raw_blocks.append((wh_end, min(1439, day_end_hr * 60)))
                            for aw in parsed["avoid_windows"].get(day_name, []):
                                if include_soft_avoid or aw["kind"] == "cannot":
                                    raw_blocks.append((int(aw["start_min"]), int(aw["end_min"])))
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

                    if parsed["prefer_earliest"]:
                        dl_dt = anchor_monday + timedelta(days=min_day_idx, minutes=wh_start + dur_min)
                    else:
                        dl_dt = anchor_monday + timedelta(days=max_day_idx, minutes=wh_end)

                    pid = pm_planner.create_project(conn, "NaturalPlanMeeting", deadline_at=dl_dt)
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
                        tz,
                        anchor_monday,
                    )
                    ctx = external.latest_context(conn, anchor_monday)
                    res = pm_planner.solve_unified_schedule(
                        conn,
                        tz,
                        anchor_monday,
                        ctx,
                        horizon_days=horizon_days,
                        day_start_hour=day_start_hr,
                        day_end_hour=day_end_hr,
                        apply=True,
                    )
                    return res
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
        st_dt = datetime.fromisoformat(sched["start_at"]).astimezone(tz)
        en_dt = datetime.fromisoformat(sched["end_at"]).astimezone(tz)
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


def _eval_natural_plan_worker(pair: tuple[str, dict[str, Any]]) -> dict[str, Any]:
    key, rec = pair
    parsed = parse_natural_plan_prompt(rec["prompt_0shot"])
    golden_slot = parse_deepmind_slot(rec.get("golden_plan"))
    ta_out = _solve_natural_plan_with_timeagent(parsed)
    pro_slot = parse_deepmind_slot(rec.get("pred_5shot_pro"))
    return {
        "key": key,
        "num_days": rec["num_days"],
        "num_people": rec["num_people"],
        "parsed": parsed,
        "golden_slot": golden_slot,
        "ta_out": ta_out,
        "pro_slot": pro_slot,
    }


def run_natural_plan_benchmark(
    cache_dir: Path,
    *,
    smoke: bool = False,
    exhaustive: bool = False,
    workers: int = 1,
) -> dict[str, Any]:
    file_meta = ensure_cached_file(NATURAL_PLAN_URL, cache_dir / NATURAL_PLAN_FILENAME)
    raw_obj = json.loads(Path(file_meta["path"]).read_text(encoding="utf-8"))
    all_items: list[tuple[str, dict[str, Any]]] = (
        list(raw_obj.items())
        if isinstance(raw_obj, dict)
        else [(f"idx_{i}", row) for i, row in enumerate(raw_obj)]
    )

    # Always verify deterministic parser coverage across all 1,000 prompts in dataset
    full_parse_ok = 0
    full_parse_errors: list[str] = []
    for key, rec in all_items:
        try:
            parse_natural_plan_prompt(rec["prompt_0shot"])
            full_parse_ok += 1
        except Exception as exc:
            if len(full_parse_errors) < 5:
                full_parse_errors.append(f"{key}: {exc}")

    eval_items = _select_natural_plan_subset(all_items, smoke=smoke and not exhaustive)
    worker_results = _map_instances(
        _eval_natural_plan_worker,
        eval_items,
        workers=workers,
        chunksize=16 if workers > 1 else 1,
        progress_label="natural_plan" if exhaustive else None,
    )
    solve_ms_list: list[int] = []

    ta_hard_ok = 0
    ta_pref_ok = 0
    ta_exact_golden = 0
    ta_feasible_diff_golden = 0
    ta_tiebreak_only_diff = 0
    ta_guard_ok = 0

    pro_regex_parsed = 0
    pro_hard_ok = 0
    pro_pref_ok = 0
    pro_exact_golden = 0
    pro_feasible_diff_golden = 0

    by_days: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "count": 0,
            "ta_hard_feasible": 0,
            "ta_exact_golden": 0,
            "ta_feasible_diff_golden": 0,
            "pro_hard_feasible": 0,
            "pro_exact_golden": 0,
        }
    )
    by_people: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "count": 0,
            "ta_hard_feasible": 0,
            "ta_exact_golden": 0,
            "ta_feasible_diff_golden": 0,
            "pro_hard_feasible": 0,
            "pro_exact_golden": 0,
        }
    )
    tiebreak_examples: list[dict[str, Any]] = []

    for item_res in worker_results:
        key = item_res["key"]
        parsed = item_res["parsed"]
        golden_slot = item_res["golden_slot"]
        ta_out = item_res["ta_out"]
        pro_slot = item_res["pro_slot"]
        ta_slot = ta_out["parsed_slot"]
        solve_ms_list.append(ta_out["solve_ms"])

        if ta_out["guard_passed"]:
            ta_guard_ok += 1
        t_hard = ta_out["guard_passed"] and is_natural_plan_slot_hard_feasible(parsed, ta_slot)
        t_pref = ta_out["guard_passed"] and is_natural_plan_slot_preference_feasible(parsed, ta_slot)
        t_exact = ta_slot is not None and ta_slot == golden_slot
        t_diff = t_hard and not t_exact
        t_tie = t_pref and not t_exact

        if t_hard:
            ta_hard_ok += 1
        if t_pref:
            ta_pref_ok += 1
        if t_exact:
            ta_exact_golden += 1
        if t_diff:
            ta_feasible_diff_golden += 1
        if t_tie:
            ta_tiebreak_only_diff += 1
            if len(tiebreak_examples) < 5 and ta_slot and golden_slot:
                tiebreak_examples.append(
                    {
                        "id": key,
                        "prefer_earliest": parsed["prefer_earliest"],
                        "timeagent_slot": f"{ta_slot[0]}, {_min_to_hhmm(ta_slot[1])} - {_min_to_hhmm(ta_slot[2])}",
                        "golden_slot": f"{golden_slot[0]}, {_min_to_hhmm(golden_slot[1])} - {_min_to_hhmm(golden_slot[2])}",
                    }
                )

        if pro_slot is not None:
            pro_regex_parsed += 1
        p_hard = is_natural_plan_slot_hard_feasible(parsed, pro_slot)
        p_pref = is_natural_plan_slot_preference_feasible(parsed, pro_slot)
        p_exact = pro_slot is not None and pro_slot == golden_slot
        if p_hard:
            pro_hard_ok += 1
        if p_pref:
            pro_pref_ok += 1
        if p_exact:
            pro_exact_golden += 1
        if p_hard and not p_exact:
            pro_feasible_diff_golden += 1

        dk = str(item_res["num_days"])
        pk = str(item_res["num_people"])
        for bucket in (by_days[dk], by_people[pk]):
            bucket["count"] += 1
            bucket["ta_hard_feasible"] += int(t_hard)
            bucket["ta_exact_golden"] += int(t_exact)
            bucket["ta_feasible_diff_golden"] += int(t_diff)
            bucket["pro_hard_feasible"] += int(p_hard)
            bucket["pro_exact_golden"] += int(p_exact)

    n_eval = len(eval_items)

    def _finalize_breakdown(raw_bd: dict[str, dict[str, int]]) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for k in sorted(raw_bd.keys(), key=lambda x: int(x)):
            b = raw_bd[k]
            c = max(1, b["count"])
            out[k] = {
                "count": b["count"],
                "timeagent_hard_feasibility_rate": round(b["ta_hard_feasible"] / c, 4),
                "timeagent_exact_golden_match_rate": round(b["ta_exact_golden"] / c, 4),
                "timeagent_feasible_diff_golden_rate": round(b["ta_feasible_diff_golden"] / c, 4),
                "gemini_1_5_pro_5shot_hard_feasibility_rate": round(b["pro_hard_feasible"] / c, 4),
                "gemini_1_5_pro_5shot_exact_golden_match_rate": round(b["pro_exact_golden"] / c, 4),
            }
        return out

    mode_name = "exhaustive" if exhaustive else ("smoke" if smoke else "full")
    return {
        "benchmark": "natural_plan_calendar_scheduling",
        "paper_ref": "arXiv:2406.04520",
        "raw_file": file_meta,
        "mode": mode_name,
        "dataset_total_instances": len(all_items),
        "dataset_prompt_parse_coverage": {
            "parsed_ok": full_parse_ok,
            "total": len(all_items),
            "rate": round(full_parse_ok / max(1, len(all_items)), 4),
            "errors": full_parse_errors,
        },
        "evaluated_instances": n_eval,
        "encoding_notes": (
            "Anchor Monday=2026-12-07 (Asia/Taipei); participant busy intervals and stated "
            "avoid/cannot windows merged into pinned events (`固定課表與會議`); non-allowed days "
            "blocked; meeting modeled as a single WBS task via create_structured_wbs + "
            "solve_unified_schedule. `deadline_iso` is set to the opening slot ONLY when the "
            "prompt explicitly specifies earliest availability; otherwise deadline_iso is end of "
            "allowed window, so differences from golden_plan are genuine tie-breaks among equally "
            "valid slots (e.g. TimeAgent preferring higher-energy afternoon/morning hours over "
            "the 12:00-14:00 post-lunch dip when earliest availability was not requested)."
        ),
        "timeagent": {
            "hard_feasibility_rate": round(ta_hard_ok / max(1, n_eval), 4),
            "preference_satisfaction_rate": round(ta_pref_ok / max(1, n_eval), 4),
            "exact_golden_match_rate": round(ta_exact_golden / max(1, n_eval), 4),
            "feasible_but_different_from_golden_rate": round(ta_feasible_diff_golden / max(1, n_eval), 4),
            "preference_valid_tiebreak_diff_rate": round(ta_tiebreak_only_diff / max(1, n_eval), 4),
            "guard_pass_rate": round(ta_guard_ok / max(1, n_eval), 4),
            "counts": {
                "hard_feasible": ta_hard_ok,
                "preference_satisfied": ta_pref_ok,
                "exact_golden_match": ta_exact_golden,
                "feasible_but_different_from_golden": ta_feasible_diff_golden,
                "preference_valid_tiebreak_diff": ta_tiebreak_only_diff,
            },
            "solve_latency": _latency_summary(solve_ms_list),
        },
        "baseline_pred_5shot_pro": {
            "model": "Gemini-1.5-Pro (5-shot predictions shipped in dataset)",
            "regex_parse_rate": round(pro_regex_parsed / max(1, n_eval), 4),
            "hard_feasibility_rate": round(pro_hard_ok / max(1, n_eval), 4),
            "preference_satisfaction_rate": round(pro_pref_ok / max(1, n_eval), 4),
            "exact_golden_match_rate": round(pro_exact_golden / max(1, n_eval), 4),
            "feasible_but_different_from_golden_rate": round(pro_feasible_diff_golden / max(1, n_eval), 4),
            "counts": {
                "regex_parsed": pro_regex_parsed,
                "hard_feasible": pro_hard_ok,
                "preference_satisfied": pro_pref_ok,
                "exact_golden_match": pro_exact_golden,
                "feasible_but_different_from_golden": pro_feasible_diff_golden,
            },
        },
        "breakdown_by_num_days": _finalize_breakdown(by_days),
        "breakdown_by_num_people": _finalize_breakdown(by_people),
        "tiebreak_diff_samples": tiebreak_examples,
    }


# ---------------------------------------------------------------------------
# (b) PSPLIB j30 RCPSP (arXiv:2609.03754 / R-ConstraintBench)
# ---------------------------------------------------------------------------


def _compute_dag_critical_path_units(durations: list[int], preds_by_idx: list[list[int]]) -> int:
    """Validate DAG acyclicity and return critical-path lower bound in native time units."""
    n = len(durations)
    indeg = [len(ps) for ps in preds_by_idx]
    succ: dict[int, list[int]] = defaultdict(list)
    for v_idx, ps in enumerate(preds_by_idx):
        for u_idx in ps:
            if u_idx < 0 or u_idx >= n or u_idx == v_idx:
                raise ValueError(f"Invalid DAG edge {u_idx} -> {v_idx} for n={n}")
            succ[u_idx].append(v_idx)

    q = deque(i for i in range(n) if indeg[i] == 0)
    es = [0] * n
    visited = 0
    while q:
        u = q.popleft()
        visited += 1
        ef = es[u] + durations[u]
        for v in succ[u]:
            if ef > es[v]:
                es[v] = ef
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    if visited != n:
        raise ValueError("Cycle detected in precedence graph")
    return max((es[i] + durations[i] for i in range(n)), default=0)


def parse_psplib_ampl_dat(text: str, *, instance_id: str = "") -> dict[str, Any]:
    """Parse an AMPL `.dat` RCPSP instance (`ampl/data/j30*_*.dat`).

    Supports predecessor sets (`set P[j] := ...;`), successor sets (`set S[j] := ...;`),
    and explicit arc sets (`set A := (u,v) ...;` or `u v`). Drops dummy start (`1`) and
    dummy sink (`n`) milestones (duration 0), keeping the `n-2` real jobs (`2..n-1` -> `0..n-3`).
    """
    clean = re.sub(r"#[^\n]*", "", text)
    n_m = re.search(r"param\s+n\s*:=\s*(\d+)\s*;", clean)
    if not n_m:
        raise ValueError(f"Missing `param n := ...;` in {instance_id or 'AMPL .dat'}")
    n_total = int(n_m.group(1))
    if n_total < 3:
        raise ValueError(f"Expected >=3 total activities (incl. 2 dummy milestones), got {n_total}")

    p_m = re.search(r"param\s+p\s*:=\s*([^;]+);", clean, re.S)
    if not p_m:
        raise ValueError(f"Missing `param p := ...;` in {instance_id or 'AMPL .dat'}")
    p_toks = p_m.group(1).split()
    if len(p_toks) % 2 != 0:
        raise ValueError(f"Malformed `param p` token count in {instance_id or 'AMPL .dat'}")
    p_map = {int(p_toks[i]): int(p_toks[i + 1]) for i in range(0, len(p_toks), 2)}

    n_real = n_total - 2
    durations = [int(p_map[j]) for j in range(2, n_total)]
    preds_sets: list[set[int]] = [set() for _ in range(n_real)]

    for m in re.finditer(r"set\s+P\[(\d+)\]\s*:=\s*([^;]*);", clean):
        j = int(m.group(1))
        if 2 <= j <= n_total - 1:
            for tok in m.group(2).split():
                pred_j = int(tok)
                if 2 <= pred_j <= n_total - 1:
                    preds_sets[j - 2].add(pred_j - 2)

    for m in re.finditer(r"set\s+S\[(\d+)\]\s*:=\s*([^;]*);", clean):
        u = int(m.group(1))
        if 2 <= u <= n_total - 1:
            for tok in m.group(2).split():
                v = int(tok)
                if 2 <= v <= n_total - 1:
                    preds_sets[v - 2].add(u - 2)

    a_m = re.search(r"set\s+A\s*:=\s*([^;]+);", clean, re.S)
    if a_m:
        nums = [int(x) for x in re.findall(r"\d+", a_m.group(1))]
        for i in range(0, len(nums) - 1, 2):
            u, v = nums[i], nums[i + 1]
            if 2 <= u <= n_total - 1 and 2 <= v <= n_total - 1:
                preds_sets[v - 2].add(u - 2)

    preds_by_idx = [sorted(ps) for ps in preds_sets]
    cp_units = _compute_dag_critical_path_units(durations, preds_by_idx)
    return {
        "instance_id": instance_id,
        "format": "ampl_dat",
        "num_real_jobs": n_real,
        "durations_units": durations,
        "preds_by_idx": preds_by_idx,
        "num_real_arcs": sum(len(ps) for ps in preds_by_idx),
        "critical_path_units": cp_units,
        "critical_path_minutes": cp_units * 15,
        "total_work_minutes": sum(durations) * 15,
    }


def parse_psplib_dzn(text: str, *, instance_id: str = "") -> dict[str, Any]:
    """Parse a MiniZinc `.dzn` PSPLIB j30 instance (`rko/Instances/RCPSP/j30/J30_*_*.dzn`)."""
    nt_m = re.search(r"n_tasks\s*=\s*(\d+)\s*;", text)
    d_m = re.search(r"d\s*=\s*\[([^\]]+)\]\s*;", text, re.S)
    suc_m = re.search(r"suc\s*=\s*\[(.*?)\]\s*;", text, re.S)
    if not (nt_m and d_m and suc_m):
        raise ValueError(f"Malformed PSPLIB .dzn file: {instance_id}")
    n_real = int(nt_m.group(1))
    durations = [int(x.strip()) for x in d_m.group(1).split(",") if x.strip()]
    if len(durations) != n_real:
        raise ValueError(f"Expected {n_real} durations in {instance_id}, got {len(durations)}")
    suc_groups = re.findall(r"\{([^}]*)\}", suc_m.group(1))
    if len(suc_groups) != n_real:
        raise ValueError(f"Expected {n_real} successor sets in {instance_id}, got {len(suc_groups)}")
    preds_sets: list[set[int]] = [set() for _ in range(n_real)]
    for u_idx, grp in enumerate(suc_groups):
        for tok in re.findall(r"\d+", grp):
            v_idx = int(tok) - 1
            if 0 <= v_idx < n_real:
                preds_sets[v_idx].add(u_idx)
    preds_by_idx = [sorted(ps) for ps in preds_sets]
    cp_units = _compute_dag_critical_path_units(durations, preds_by_idx)
    return {
        "instance_id": instance_id,
        "format": "minizinc_dzn",
        "num_real_jobs": n_real,
        "durations_units": durations,
        "preds_by_idx": preds_by_idx,
        "num_real_arcs": sum(len(ps) for ps in preds_by_idx),
        "critical_path_units": cp_units,
        "critical_path_minutes": cp_units * 15,
        "total_work_minutes": sum(durations) * 15,
    }


def _canonical_psplib_key(member_name: str, *, scale: str) -> tuple[int, int] | None:
    base = member_name.rsplit("/", 1)[-1]
    m_dat = re.match(rf"^{re.escape(scale)}(\d+)_(\d+)\.dat$", base, re.I)
    if m_dat:
        return int(m_dat.group(1)), int(m_dat.group(2))
    m_dzn = re.match(rf"^{re.escape(scale)}_(\d+)_(\d+)\.dzn$", base, re.I)
    if m_dzn:
        return int(m_dzn.group(1)), int(m_dzn.group(2))
    return None


def _canonical_j30_key(member_name: str) -> tuple[int, int] | None:
    return _canonical_psplib_key(member_name, scale="j30")


def _psplib_horizon_days(scale: str, durations_units: list[int]) -> int:
    """Compute deterministic calendar horizon for PSPLIB j30/j60 single-user solving."""
    total_work_min = sum(durations_units) * 15
    if scale == "j30":
        return max(14, int(math.ceil(total_work_min / 720.0)) + 4)
    if scale == "j60":
        return max(20, int(math.ceil(total_work_min / 720.0)) + 6)
    raise ValueError(f"Unsupported PSPLIB scale: {scale!r}")


def _collect_psplib_members(
    tf: tarfile.TarFile,
    *,
    scale: str,
) -> tuple[dict[tuple[int, int], str], dict[tuple[int, int], str]]:
    dat_by_key: dict[tuple[int, int], str] = {}
    dzn_by_key: dict[tuple[int, int], str] = {}
    dat_prefix = f"/ampl/data/{scale}"
    dzn_dir = f"/{scale}/"
    for member in tf.getmembers():
        if not member.isfile():
            continue
        if dat_prefix in member.name and member.name.endswith(".dat"):
            key = _canonical_psplib_key(member.name, scale=scale)
            if key:
                dat_by_key[key] = member.name
        elif dzn_dir in member.name and member.name.endswith(".dzn"):
            key = _canonical_psplib_key(member.name, scale=scale)
            if key:
                dzn_by_key[key] = member.name
    return dat_by_key, dzn_by_key


def _cross_verify_psplib_dat_vs_dzn(
    tf: tarfile.TarFile,
    dat_by_key: dict[tuple[int, int], str],
    dzn_by_key: dict[tuple[int, int], str],
    *,
    scale: str,
    require_match: bool = False,
) -> int:
    cross_checked = 0
    for key, dat_member in sorted(dat_by_key.items()):
        if key not in dzn_by_key:
            if require_match:
                raise ValueError(f"Missing matching .dzn for {scale}{key[0]}_{key[1]}.dat")
            continue
        inst_id = f"{scale}{key[0]}_{key[1]}"
        dat_parsed = parse_psplib_ampl_dat(
            tf.extractfile(dat_member).read().decode("utf-8"),  # type: ignore[union-attr]
            instance_id=inst_id,
        )
        dzn_parsed = parse_psplib_dzn(
            tf.extractfile(dzn_by_key[key]).read().decode("utf-8"),  # type: ignore[union-attr]
            instance_id=inst_id,
        )
        if (
            dat_parsed["durations_units"] != dzn_parsed["durations_units"]
            or dat_parsed["preds_by_idx"] != dzn_parsed["preds_by_idx"]
        ):
            raise ValueError(f"AMPL .dat vs .dzn mismatch on {inst_id}")
        cross_checked += 1
    return cross_checked


def _select_psplib_exhaustive(tf: tarfile.TarFile) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Cross-verify all .dat vs .dzn (j30 + j60) and load every .dzn instance."""
    j30_dat, j30_dzn = _collect_psplib_members(tf, scale="j30")
    j60_dat, j60_dzn = _collect_psplib_members(tf, scale="j60")

    xcheck_j30 = _cross_verify_psplib_dat_vs_dzn(tf, j30_dat, j30_dzn, scale="j30", require_match=True)
    xcheck_j60 = _cross_verify_psplib_dat_vs_dzn(tf, j60_dat, j60_dzn, scale="j60", require_match=True)

    instances: list[dict[str, Any]] = []
    for scale, dzn_by_key in (("j30", j30_dzn), ("j60", j60_dzn)):
        for k in sorted(dzn_by_key.keys()):
            raw_txt = tf.extractfile(dzn_by_key[k]).read().decode("utf-8")  # type: ignore[union-attr]
            parsed = parse_psplib_dzn(raw_txt, instance_id=f"{scale}_{k[0]}_{k[1]}")
            parsed["scale"] = scale
            parsed["horizon_days"] = _psplib_horizon_days(scale, parsed["durations_units"])
            instances.append(parsed)

    return instances, {
        "tarball_ampl_j30_dat_total": len(j30_dat),
        "tarball_rko_j30_dzn_total": len(j30_dzn),
        "tarball_ampl_j60_dat_total": len(j60_dat),
        "tarball_rko_j60_dzn_total": len(j60_dzn),
        "dat_dzn_cross_checked_j30": xcheck_j30,
        "dat_dzn_cross_checked_j60": xcheck_j60,
        "dat_dzn_cross_checked_total": xcheck_j30 + xcheck_j60,
        "selected_j30_dzn": len(j30_dzn),
        "selected_j60_dzn": len(j60_dzn),
        "covered_j30_progen_groups": len({k[0] for k in j30_dzn}),
        "covered_j60_progen_groups": len({k[0] for k in j60_dzn}),
    }


def _select_psplib_j30_sample(
    tf: tarfile.TarFile,
    *,
    smoke: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Select deterministic stratified j30 sample from tarball and cross-check .dat vs .dzn."""
    dat_by_key, dzn_by_key = _collect_psplib_members(tf, scale="j30")
    cross_checked = _cross_verify_psplib_dat_vs_dzn(tf, dat_by_key, dzn_by_key, scale="j30")

    sorted_dat_keys = sorted(dat_by_key.keys())
    if smoke:
        # 5 evenly spaced AMPL .dat files from ampl/data/j30*_*.dat
        step = max(1, len(sorted_dat_keys) // 5)
        chosen_dat = [sorted_dat_keys[i * step] for i in range(min(5, len(sorted_dat_keys)))]
        parsed_list = [
            parse_psplib_ampl_dat(
                tf.extractfile(dat_by_key[k]).read().decode("utf-8"),  # type: ignore[union-attr]
                instance_id=f"j30{k[0]}_{k[1]}",
            )
            for k in chosen_dat
        ]
        return parsed_list, {
            "tarball_ampl_j30_dat_total": len(dat_by_key),
            "tarball_rko_j30_dzn_total": len(dzn_by_key),
            "dat_dzn_cross_checked": cross_checked,
            "selected_ampl_dat": len(parsed_list),
            "selected_minizinc_dzn": 0,
        }

    # Full mode: deterministic stratified sample of 60 unique j30 instances:
    # Include ALL `ampl/data/j30*_*.dat` files (10 in upstream tarball) + 50 stratified
    # `rko/Instances/RCPSP/j30/J30_*_*.dzn` files across all 48 ProGen parameter groups.
    selected: list[tuple[tuple[int, int], str, str]] = [
        (k, "dat", dat_by_key[k]) for k in sorted_dat_keys
    ]
    used_keys = set(sorted_dat_keys)
    by_group: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for k in sorted(dzn_by_key.keys()):
        if k not in used_keys:
            by_group[k[0]].append(k)

    # Pass 1: ensure every ProGen group g=1..48 without a .dat file gets 1 instance first
    covered_groups = {k[0] for k in used_keys}
    for g in sorted(by_group.keys()):
        if len(selected) >= 60:
            break
        if g not in covered_groups and by_group[g]:
            pick = by_group[g].pop(0)
            used_keys.add(pick)
            selected.append((pick, "dzn", dzn_by_key[pick]))
            covered_groups.add(g)

    # Pass 2: fill remaining slots up to 60 evenly across groups 1..48
    all_groups = sorted(by_group.keys())
    g_cursor = 0
    while len(selected) < 60 and all_groups:
        progressed = False
        for idx_g in range(len(all_groups)):
            if len(selected) >= 60:
                break
            # stride by 4 across 48 groups for uniform ProGen NC/RF/RS stratification
            g = all_groups[(g_cursor + idx_g * 4) % len(all_groups)]
            if by_group[g]:
                pick = by_group[g].pop(0)
                used_keys.add(pick)
                selected.append((pick, "dzn", dzn_by_key[pick]))
                progressed = True
        if not progressed:
            break
        g_cursor += 1

    selected.sort(key=lambda item: item[0])
    parsed_full: list[dict[str, Any]] = []
    for k, kind, member_path in selected:
        raw_txt = tf.extractfile(member_path).read().decode("utf-8")  # type: ignore[union-attr]
        inst_id = f"j30{k[0]}_{k[1]}"
        if kind == "dat":
            parsed_full.append(parse_psplib_ampl_dat(raw_txt, instance_id=inst_id))
        else:
            parsed_full.append(parse_psplib_dzn(raw_txt, instance_id=inst_id))

    return parsed_full, {
        "tarball_ampl_j30_dat_total": len(dat_by_key),
        "tarball_rko_j30_dzn_total": len(dzn_by_key),
        "dat_dzn_cross_checked": cross_checked,
        "selected_ampl_dat": sum(1 for _, kd, _ in selected if kd == "dat"),
        "selected_minizinc_dzn": sum(1 for _, kd, _ in selected if kd == "dzn"),
        "covered_progen_groups": len({k[0] for k, _, _ in selected}),
    }


def _solve_dag_instance_once(
    durations_units: list[int],
    preds_by_idx: list[list[int]],
    *,
    titles: list[str] | None = None,
    horizon_days: int = 18,
    day_start_hour: int = 7,
    day_end_hour: int = 23,
) -> dict[str, Any]:
    """Run one DAG instance through TimeAgent's SQLite + WBS + CP-SAT engine."""
    tz = ZoneInfo("Asia/Taipei")
    now = datetime(2026, 12, 7, day_start_hour, 0, tzinfo=tz)
    n = len(durations_units)
    task_titles = titles if titles is not None else [f"job_{i + 1:03d}" for i in range(n)]

    with tempfile.TemporaryDirectory(prefix="ta_pub_dag_") as td:
        cfg, o1, o2, o3 = _patch_isolated_settings(Path(td))
        try:
            conn = connect(cfg.db_path)
            try:
                init_db(conn)
                ensure_default_categories(conn)
                pid = pm_planner.create_project(conn, "PublicDAGBenchmark")
                wbs_specs = [
                    {
                        "title": task_titles[i],
                        "estimated_minutes": max(5, int(durations_units[i]) * 15),
                        "energy_level": "medium",
                        "priority": 3,
                        "depends_on_indices": list(preds_by_idx[i]),
                    }
                    for i in range(n)
                ]
                created = pm_planner.create_structured_wbs(conn, pid, wbs_specs, tz, now)
                tid_to_idx = {int(row["task_id"]): idx for idx, row in enumerate(created)}
                ctx = external.latest_context(conn, now)
                solve_res = pm_planner.solve_unified_schedule(
                    conn,
                    tz,
                    now,
                    ctx,
                    horizon_days=horizon_days,
                    day_start_hour=day_start_hour,
                    day_end_hour=day_end_hour,
                    apply=True,
                )
            finally:
                conn.close()
        finally:
            _restore_settings(o1, o2, o3)

    origin = now.replace(hour=0, minute=0, second=0, microsecond=0)
    open_min = day_start_hour * 60
    work_per_day = (day_end_hour - day_start_hour) * 60

    def _to_min(iso_str: str) -> int:
        dt = datetime.fromisoformat(iso_str).astimezone(tz)
        return int((dt - origin).total_seconds() // 60)

    def _to_working_min(abs_min: int) -> int:
        d_i, rem = divmod(abs_min, 1440)
        within = max(0, min(work_per_day, rem - open_min))
        return d_i * work_per_day + within

    by_idx: dict[int, dict[str, Any]] = {}
    for tr in solve_res.get("scheduled_tasks", []):
        tid = int(tr["task_id"])
        if tid not in tid_to_idx:
            continue
        idx = tid_to_idx[tid]
        if tr.get("start_at") and tr.get("end_at"):
            s_m = _to_min(tr["start_at"])
            e_m = _to_min(tr["end_at"])
            by_idx[idx] = {
                "start_at": tr["start_at"],
                "end_at": tr["end_at"],
                "start_min": s_m,
                "end_min": e_m,
                "status": tr["status"],
            }
        else:
            by_idx[idx] = {
                "start_at": None,
                "end_at": None,
                "start_min": None,
                "end_min": None,
                "status": tr.get("status", "at_risk"),
            }

    scheduled_count = sum(1 for i in range(n) if by_idx.get(i, {}).get("start_min") is not None)

    arc_violations = 0
    for v_idx, ps in enumerate(preds_by_idx):
        v_s = by_idx.get(v_idx, {}).get("start_min")
        for u_idx in ps:
            u_e = by_idx.get(u_idx, {}).get("end_min")
            if v_s is None or u_e is None or v_s < u_e:
                arc_violations += 1

    # Check non-overlap across all active calendar events
    ev_spans = sorted(
        (_to_min(ev["start_at"]), _to_min(ev["end_at"]))
        for ev in solve_res.get("after_events", [])
        if ev.get("status", "active") == "active"
    )
    overlap_violations = sum(
        1 for i in range(1, len(ev_spans)) if ev_spans[i][0] < ev_spans[i - 1][1]
    )

    if scheduled_count == n and n > 0:
        max_end_min = max(by_idx[i]["end_min"] for i in range(n))
        wall_makespan_min = max_end_min - open_min
        working_makespan_min = _to_working_min(max_end_min)
    else:
        wall_makespan_min = None
        working_makespan_min = None

    canonical_signature = tuple(
        (i, by_idx.get(i, {}).get("start_min"), by_idx.get(i, {}).get("end_min"), by_idx.get(i, {}).get("status"))
        for i in range(n)
    )
    return {
        "scheduled_count": scheduled_count,
        "total_jobs": n,
        "all_scheduled": scheduled_count == n,
        "arc_violations": arc_violations,
        "all_arcs_satisfied": arc_violations == 0 and scheduled_count == n,
        "overlap_violations": overlap_violations,
        "zero_overlaps": overlap_violations == 0,
        "guard_passed": bool(solve_res.get("guard_passed", False)),
        "solve_ms": int(solve_res.get("solve_ms", 0)),
        "wall_makespan_min": wall_makespan_min,
        "working_makespan_min": working_makespan_min,
        "canonical_signature": canonical_signature,
    }


def _eval_psplib_worker(inst: dict[str, Any]) -> dict[str, Any]:
    horizon_days = int(inst.get("horizon_days", 14))
    with _multi_parent_dag_runtime():
        r1 = _solve_dag_instance_once(
            inst["durations_units"],
            inst["preds_by_idx"],
            horizon_days=horizon_days,
        )
        r2 = _solve_dag_instance_once(
            inst["durations_units"],
            inst["preds_by_idx"],
            horizon_days=horizon_days,
        )
    return {
        "instance_id": inst["instance_id"],
        "scale": inst.get("scale", "j30"),
        "critical_path_minutes": int(inst["critical_path_minutes"]),
        "total_work_minutes": int(inst["total_work_minutes"]),
        "r1": r1,
        "r2": r2,
    }


def _summarize_psplib_records(
    records: list[dict[str, Any]],
    *,
    include_legacy_30_key: bool = False,
) -> tuple[dict[str, Any], dict[str, int]]:
    solve_ms_all: list[int] = []
    all_scheduled_cnt = 0
    all_arcs_ok_cnt = 0
    zero_overlap_cnt = 0
    guard_ok_cnt = 0
    bit_identical_cnt = 0
    wall_ratios: list[float] = []
    working_ratios: list[float] = []
    work_to_cp_ratios: list[float] = []

    for rec in records:
        r1 = rec["r1"]
        r2 = rec["r2"]
        solve_ms_all.extend([r1["solve_ms"], r2["solve_ms"]])
        if r1["all_scheduled"]:
            all_scheduled_cnt += 1
        if r1["all_arcs_satisfied"]:
            all_arcs_ok_cnt += 1
        if r1["zero_overlaps"]:
            zero_overlap_cnt += 1
        if r1["guard_passed"] and r2["guard_passed"]:
            guard_ok_cnt += 1
        if r1["canonical_signature"] == r2["canonical_signature"]:
            bit_identical_cnt += 1

        cp_lb = max(15, int(rec["critical_path_minutes"]))
        if r1["wall_makespan_min"] is not None and r1["working_makespan_min"] is not None:
            wall_ratios.append(r1["wall_makespan_min"] / cp_lb)
            working_ratios.append(r1["working_makespan_min"] / cp_lb)
            work_to_cp_ratios.append(int(rec["total_work_minutes"]) / cp_lb)

    n_inst = len(records)
    sched_rate = round(all_scheduled_cnt / max(1, n_inst), 4)
    metrics: dict[str, Any] = {
        **({"scheduled_30_of_30_rate": sched_rate} if include_legacy_30_key else {}),
        "all_scheduled_rate": sched_rate,
        "all_precedence_arcs_satisfied_rate": round(all_arcs_ok_cnt / max(1, n_inst), 4),
        "zero_overlap_rate": round(zero_overlap_cnt / max(1, n_inst), 4),
        "guard_pass_rate": round(guard_ok_cnt / max(1, n_inst), 4),
        "two_run_bit_identical_rate": round(bit_identical_cnt / max(1, n_inst), 4),
        "makespan_vs_critical_path_lb": {
            "working_makespan_to_cp_lb_mean_ratio": round(statistics.mean(working_ratios), 4)
            if working_ratios
            else None,
            "working_makespan_to_cp_lb_p50_ratio": _percentile(working_ratios, 0.50)
            if working_ratios
            else None,
            "wall_clock_makespan_to_cp_lb_mean_ratio": round(statistics.mean(wall_ratios), 4)
            if wall_ratios
            else None,
            "single_user_work_sum_to_cp_lb_mean_ratio": round(statistics.mean(work_to_cp_ratios), 4)
            if work_to_cp_ratios
            else None,
        },
        "solve_latency": _latency_summary(solve_ms_all),
    }
    counts: dict[str, int] = {
        **({"scheduled_30_of_30": all_scheduled_cnt} if include_legacy_30_key else {}),
        "all_scheduled": all_scheduled_cnt,
        "all_precedence_arcs_satisfied": all_arcs_ok_cnt,
        "zero_overlaps": zero_overlap_cnt,
        "guard_passed": guard_ok_cnt,
        "two_run_bit_identical": bit_identical_cnt,
    }
    return metrics, counts


def run_psplib_benchmark(
    cache_dir: Path,
    *,
    smoke: bool = False,
    exhaustive: bool = False,
    workers: int = 1,
) -> dict[str, Any]:
    file_meta = ensure_cached_file(PSPLIB_TARBALL_URL, cache_dir / PSPLIB_TARBALL_FILENAME)
    raw_bytes = Path(file_meta["path"]).read_bytes()
    with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:gz") as tf:
        if exhaustive:
            sample, sample_meta = _select_psplib_exhaustive(tf)
        else:
            sample, sample_meta = _select_psplib_j30_sample(tf, smoke=smoke)
            for inst in sample:
                inst.setdefault("scale", "j30")
                inst.setdefault("horizon_days", 14)

    with _multi_parent_dag_runtime() as dag_engine_mode:
        records = _map_instances(
            _eval_psplib_worker,
            sample,
            workers=workers,
            chunksize=1,
            progress_label="psplib" if exhaustive else None,
        )

    n_inst = len(records)
    if exhaustive:
        j30_records = [r for r in records if r["scale"] == "j30"]
        j60_records = [r for r in records if r["scale"] == "j60"]
        j30_metrics, j30_counts = _summarize_psplib_records(j30_records)
        j60_metrics, j60_counts = _summarize_psplib_records(j60_records)
        comb_metrics, comb_counts = _summarize_psplib_records(records)
        return {
            "benchmark": "psplib_j30_j60_rcpsp_dag_calendar",
            "paper_ref": "arXiv:2609.03754 / R-ConstraintBench",
            "raw_file": file_meta,
            "mode": "exhaustive",
            "multi_parent_engine_mode": dag_engine_mode,
            "sampling": sample_meta,
            "evaluated_instances": n_inst,
            "total_solves": n_inst * 2,
            "modeling_notes": (
                "1 PSPLIB time unit = 15 minutes; dummy start and sink milestones dropped; "
                "all real jobs and all real-to-real multi-parent precedence arcs passed to "
                "create_structured_wbs(depends_on_indices=...) across ALL 480 j30 + ALL 480 j60 "
                "= 960 .dzn instances (with 15/15 .dat vs .dzn cross-verified). "
                "Horizon: j30=max(14, ceil(sum(d)*15/720)+4), j60=max(20, ceil(sum(d)*15/720)+6) "
                "on a 07:00-23:00 single-user calendar (unary capacity=1; R1..R4 omitted)."
            ),
            "metrics": comb_metrics,
            "counts": comb_counts,
            "breakdowns": {
                "j30": {
                    "scale": "j30",
                    "evaluated_instances": len(j30_records),
                    "total_solves": len(j30_records) * 2,
                    "metrics": j30_metrics,
                    "counts": j30_counts,
                },
                "j60": {
                    "scale": "j60",
                    "evaluated_instances": len(j60_records),
                    "total_solves": len(j60_records) * 2,
                    "metrics": j60_metrics,
                    "counts": j60_counts,
                },
                "combined": {
                    "scale": "combined",
                    "evaluated_instances": n_inst,
                    "total_solves": n_inst * 2,
                    "metrics": comb_metrics,
                    "counts": comb_counts,
                },
            },
        }

    metrics, counts = _summarize_psplib_records(records, include_legacy_30_key=True)
    return {
        "benchmark": "psplib_j30_rcpsp_dag_calendar",
        "paper_ref": "arXiv:2609.03754 / R-ConstraintBench",
        "raw_file": file_meta,
        "mode": "smoke" if smoke else "full",
        "multi_parent_engine_mode": dag_engine_mode,
        "sampling": sample_meta,
        "evaluated_instances": n_inst,
        "modeling_notes": (
            "1 PSPLIB time unit = 15 minutes; dummy start (1) and sink (32) milestones dropped; "
            "all 30 real jobs and all real-to-real multi-parent precedence arcs passed to "
            "create_structured_wbs(depends_on_indices=...) in a single project over a 14-day "
            "07:00-23:00 single-user calendar. PSPLIB renewable-resource capacities (R1..R4) are "
            "intentionally NOT modeled because TimeAgent schedules a single user's non-overlapping "
            "calendar (unary capacity = 1). Consequently, working-time makespan is lower-bounded "
            "by total work sum(durations) rather than parallel critical-path length."
        ),
        "metrics": metrics,
        "counts": counts,
    }


# ---------------------------------------------------------------------------
# (c) SCHEDBench (arXiv:2608.00991)
# ---------------------------------------------------------------------------

_SCHEDBENCH_ANCHOR = "- Start times are non-negative integers."

_SCHED_MILESTONE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^For the (?:start|finish|starting|ending) milestone (.+?), the duration is (\d+)"),
    re.compile(
        r"^(?:As|Defined as) the (?:start|finish|starting|ending) milestone, (.+?) "
        r"(?:lasts|has duration|runs for) (\d+)"
    ),
    re.compile(
        r"^The (?:start|finish|starting|ending) milestone is (.+?), which "
        r"(?:has duration|lasts|runs for) (\d+)"
    ),
    re.compile(
        r"^(.+?), the (?:start|finish|starting|ending) milestone, "
        r"(?:remains active for|lasts|has duration) (\d+)"
    ),
    re.compile(
        r"^(.+?) (?:is|serves as|marks|corresponds to|acts as|represents|functions as|denotes|"
        r"is identified as) the (?:designated |project's )?(?:start|finish|starting|ending) "
        r"milestone.*?\b(\d+) time units"
    ),
)

_SCHED_DURATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^For (.+?), the duration is (\d+) time units?,"),
    re.compile(r"^During its execution, (.+?) uses .+ and has duration (\d+) time units?\.$"),
    re.compile(r"^The active profile of (.+?) is duration (\d+) time units?\b"),
    re.compile(r"^The instance assigns (.+?) a duration of (\d+) time units?\b"),
    re.compile(r"^While (.+?) is active, .+; its duration is (\d+) time units?\.$"),
    re.compile(r"^The duration of (.+?) is (\d+) time units?,"),
    re.compile(r"^(.+?) remains active for (\d+) time units? and draws "),
    re.compile(r"^(.+?) spans (\d+) time units? and requires "),
    re.compile(r"^(.+?) takes (\d+) time units? to complete\b"),
    re.compile(r"^(.+?) has duration (\d+) time units?; while it runs,"),
    re.compile(r"^(.+?) has duration (\d+)(?: time units?)? and (?:requires|uses|has no)\b"),
    re.compile(r"^(.+?) requires .+ during execution and has duration (\d+) time units?\.$"),
    re.compile(r"^(.+?) is active for (\d+) time units? and (?:requires|uses|demands)\b"),
    re.compile(r"^(.+?) is specified with duration (\d+) time units?\b"),
    re.compile(r"^(.+?) is defined by duration (\d+) time units?\b"),
    re.compile(r"^(.+?) runs for (\d+) time units? and consumes\b"),
    re.compile(r"^(.+?) executes for (\d+) time units? and needs\b"),
    re.compile(r"^(.+?) has a processing time of (\d+) time units?\b"),
    re.compile(r"^(.+?) is associated with duration (\d+) time units?\b"),
    re.compile(r"^(.+?) has an active duration of (\d+) time units?\b"),
    re.compile(r"^(.+?) lasts (\d+) time units? and uses\b"),
)

_SCHED_PREC_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"^Prior completion of (.+?) is necessary before (.+?) (?:can )?(?:starts?|begins?)\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^Completion of (.+?) is required before (.+?) (?:can )?(?:begins?|starts?)\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^(.+?) must be completed before (.+?) (?:can )?(?:starts?|begins?)\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^(.+?) has to finish before (.+?) (?:can )?(?:begins?|starts?)\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^(.+?) must finish before (.+?) (?:can )?(?:starts?|begins?)\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^(.+?) has to be complete before (.+?) (?:is|are) permitted to start\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^(.+?) must reach completion before (.+?) may begin\.$"),
        "pred_succ",
    ),
    (
        re.compile(r"^Before (.+?) can (?:start|begin), (.+?) must have (?:finished|been completed)\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) must wait until (.+?) has finished before starting\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^Every activity named in (.+?) may begin only after (.+?) has been completed\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^None of (.+?) may start until (.+?) has finished\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^No activity in (.+?) can begin prior to the completion of (.+)\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^Starting (.+?) is contingent on the completion of (.+)\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^The start of (.+?) requires prior completion of (.+)\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) may not begin until after (.+?) has been completed\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) cannot begin prior to the completion of (.+)\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) cannot start until (.+?) has finished\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) may start only after (.+?) is complete\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) (?:is|are) allowed to start only once (.+?) has finished\.$"),
        "succ_pred",
    ),
    (
        re.compile(r"^(.+?) can start only after (.+?) has finished\.$"),
        "succ_pred",
    ),
)

_SCHED_RESOURCE_CAP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:every|each|any) (?:time )?period\b", re.I),
    re.compile(r"\bper time period\b", re.I),
    re.compile(r"^No time period may use more than "),
    re.compile(r" has capacity \d+\.$"),
    re.compile(r"^The per-period capacity of "),
    re.compile(r"^The schedule may draw on no more than "),
)

_SCHED_LIST_PREFIXES: tuple[str, ...] = (
    "any of ",
    "all of ",
    "each of ",
    "any activity in ",
    "every activity in ",
    "each activity in ",
    "every activity named in ",
    "each activity named in ",
)


def _split_schedbench_activity_list(
    expr: str,
    norm_to_canon: dict[str, str],
    sorted_norms: list[str],
) -> list[str]:
    s = expr.strip()
    changed = True
    while changed:
        changed = False
        sl = s.lower()
        for prefix in _SCHED_LIST_PREFIXES:
            if sl.startswith(prefix):
                s = s[len(prefix) :].strip()
                changed = True
                break
    if s.lower() in norm_to_canon:
        return [norm_to_canon[s.lower()]]

    resolved: list[str] = []
    rem = s
    while rem:
        rem_l = rem.lower()
        matched_norm: str | None = None
        for nm in sorted_norms:
            if rem_l.startswith(nm):
                after = rem[len(nm) :]
                if not after or re.match(r"^(?:,\s*and\s+|,\s*or\s+|,\s+|\s+and\s+|\s+or\s+)", after, re.I):
                    matched_norm = nm
                    rem = re.sub(
                        r"^(?:,\s*and\s+|,\s*or\s+|,\s+|\s+and\s+|\s+or\s+)",
                        "",
                        after,
                        flags=re.I,
                    ).strip()
                    break
        if matched_norm is None:
            raise ValueError(f"Cannot resolve activity name in {rem!r} (full list={expr!r})")
        resolved.append(norm_to_canon[matched_norm])
    return resolved


def parse_schedbench_rcpsp_sm(problem_text: str, *, source_instance: str = "") -> dict[str, Any]:
    """Parse a SCHEDBench `RCPSP-SM` natural-language `problem_text` into a canonical DAG.

    Skips renewable-resource demand and per-period capacity clauses (documented single-user
    calendar scope), drops 0-duration start/finish milestones, resolves multi-target and
    case-varied precedence sentences, and validates DAG acyclicity.
    """
    body_src = (
        problem_text.split(_SCHEDBENCH_ANCHOR, 1)[1].strip()
        if _SCHEDBENCH_ANCHOR in problem_text
        else problem_text.strip()
    )
    paragraphs = [p.strip() for p in body_src.split("\n\n") if p.strip()]
    if not paragraphs:
        raise ValueError(f"Empty problem_text in SCHEDBench instance {source_instance!r}")

    expected_real: int | None = None
    expected_total: int | None = None
    stmt_paragraphs = paragraphs
    cnt_m = re.search(
        r"(\d+)\s+real tasks(?:,\s*and\s+|,\s*|\s+and\s+)(\d+)\s+total activities",
        paragraphs[0],
    )
    if cnt_m:
        expected_real = int(cnt_m.group(1))
        expected_total = int(cnt_m.group(2))
        stmt_paragraphs = paragraphs[1:]

    acts_order: list[str] = []
    acts_meta: dict[str, tuple[int, bool]] = {}
    remaining_lines: list[str] = []

    for para in stmt_paragraphs:
        for raw_ln in para.splitlines():
            ln = raw_ln.strip()
            if not ln:
                continue
            mile_hit = False
            if "milestone" in ln.lower() and re.search(r"\b0\b", ln):
                for mp in _SCHED_MILESTONE_PATTERNS:
                    mm = mp.match(ln)
                    if mm:
                        nm, dv = mm.group(1).strip(), int(mm.group(2))
                        if nm not in acts_meta:
                            acts_order.append(nm)
                        acts_meta[nm] = (dv, True)
                        mile_hit = True
                        break
            if mile_hit:
                continue

            dur_hit = False
            for dp in _SCHED_DURATION_PATTERNS:
                dm = dp.match(ln)
                if dm:
                    nm, dv = dm.group(1).strip(), int(dm.group(2))
                    if nm not in acts_meta:
                        acts_order.append(nm)
                    acts_meta[nm] = (dv, dv == 0)
                    dur_hit = True
                    break
            if not dur_hit:
                remaining_lines.append(ln)

    if not acts_order:
        raise ValueError(f"No activities parsed from SCHEDBench instance {source_instance!r}")
    if expected_total is not None and len(acts_meta) != expected_total:
        raise ValueError(
            f"{source_instance}: parsed {len(acts_meta)} total activities, expected {expected_total}"
        )

    real_names = [nm for nm in acts_order if not acts_meta[nm][1]]
    if expected_real is not None and len(real_names) != expected_real:
        raise ValueError(
            f"{source_instance}: parsed {len(real_names)} real activities, expected {expected_real}"
        )

    norm_to_canon = {nm.lower(): nm for nm in acts_order}
    sorted_norms = sorted(norm_to_canon.keys(), key=len, reverse=True)
    edges: set[tuple[str, str]] = set()

    for ln in remaining_lines:
        if any(cp.search(ln) for cp in _SCHED_RESOURCE_CAP_PATTERNS):
            continue
        matched = False
        for pp, direction in _SCHED_PREC_PATTERNS:
            pm = pp.match(ln)
            if pm:
                pred_expr, succ_expr = (
                    (pm.group(1), pm.group(2))
                    if direction == "pred_succ"
                    else (pm.group(2), pm.group(1))
                )
                us = _split_schedbench_activity_list(pred_expr, norm_to_canon, sorted_norms)
                vs = _split_schedbench_activity_list(succ_expr, norm_to_canon, sorted_norms)
                for u in us:
                    for v in vs:
                        edges.add((u, v))
                matched = True
                break
        if not matched:
            raise ValueError(f"{source_instance}: unrecognized SCHEDBench sentence: {ln!r}")

    real_idx_map = {nm: i for i, nm in enumerate(real_names)}
    durations_units = [acts_meta[nm][0] for nm in real_names]
    preds_sets: list[set[int]] = [set() for _ in real_names]
    for u, v in edges:
        if u in real_idx_map and v in real_idx_map:
            preds_sets[real_idx_map[v]].add(real_idx_map[u])

    preds_by_idx = [sorted(ps) for ps in preds_sets]
    cp_units = _compute_dag_critical_path_units(durations_units, preds_by_idx)
    return {
        "source_instance": source_instance,
        "activity_names": real_names,
        "durations_units": durations_units,
        "preds_by_idx": preds_by_idx,
        "num_real_jobs": len(real_names),
        "num_real_arcs": sum(len(ps) for ps in preds_by_idx),
        "critical_path_units": cp_units,
        "critical_path_minutes": cp_units * 15,
    }


def canonicalize_dag_instance(parsed: dict[str, Any]) -> dict[str, Any]:
    """Produce a surface-name-invariant canonical ordering of activities for variant comparison.

    Computes bottom-up/top-down structural DAG keys `(level_es, -pos_weight, dur, in_deg, out_deg, orig_rank)`
    so two surface-form variants with renamed activities canonicalize to `act_000 .. act_{n-1}` identically
    whenever structural signatures are distinct (or preserve relative introduction order on ties).
    """
    n = len(parsed["durations_units"])
    durs = parsed["durations_units"]
    preds = parsed["preds_by_idx"]
    succ: list[list[int]] = [[] for _ in range(n)]
    for v_i, ps in enumerate(preds):
        for u_i in ps:
            succ[u_i].append(v_i)

    # Forward earliest-start in units
    indeg = [len(ps) for ps in preds]
    q = deque(i for i in range(n) if indeg[i] == 0)
    es = [0] * n
    topo: list[int] = []
    while q:
        u = q.popleft()
        topo.append(u)
        for v in succ[u]:
            es[v] = max(es[v], es[u] + durs[u])
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    # Backward positional weight (duration + descendant duration sum)
    desc_cache: dict[int, set[int]] = {}
    for u in reversed(topo):
        ds: set[int] = set()
        for v in succ[u]:
            ds.add(v)
            ds.update(desc_cache[v])
        desc_cache[u] = ds
    w_pos = [durs[i] + sum(durs[d] for d in desc_cache[i]) for i in range(n)]

    order = sorted(
        range(n),
        key=lambda i: (es[i], -w_pos[i], durs[i], len(preds[i]), len(succ[i]), i),
    )
    old_to_new = {old_i: new_i for new_i, old_i in enumerate(order)}
    new_durs = [durs[old_i] for old_i in order]
    new_preds = [sorted(old_to_new[p] for p in preds[old_i]) for old_i in order]
    canon_titles = [f"act_{new_i:03d}" for new_i in range(n)]
    return {
        "canonical_titles": canon_titles,
        "durations_units": new_durs,
        "preds_by_idx": new_preds,
        "old_to_new": old_to_new,
    }


def evaluate_schedbench_variant_group(variants: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate schedule invariance across >=2 surface-form variants of one `source_instance`."""
    signatures: list[tuple[Any, ...]] = []
    all_valid = True
    ms_list: list[int] = []
    for row in variants:
        parsed = parse_schedbench_rcpsp_sm(
            row["problem_text"],
            source_instance=str(row.get("source_instance", "")),
        )
        canon = canonicalize_dag_instance(parsed)
        horizon_days = max(18, int(math.ceil(sum(canon["durations_units"]) * 15 / 600.0)) + 6)
        res = _solve_dag_instance_once(
            canon["durations_units"],
            canon["preds_by_idx"],
            titles=canon["canonical_titles"],
            horizon_days=horizon_days,
        )
        ms_list.append(res["solve_ms"])
        if not (res["all_scheduled"] and res["all_arcs_satisfied"] and res["zero_overlaps"]):
            all_valid = False
        signatures.append(res["canonical_signature"])

    exact_identical = len(set(signatures)) == 1 and all_valid
    return {
        "variant_count": len(variants),
        "all_precedence_valid": all_valid,
        "exact_identical_across_variants": exact_identical,
        "solve_ms": ms_list,
    }


def _schedbench_instance_scale(source_instance: str) -> str:
    m = re.match(r"^(j(?:30|60|90|120))(?=\d|_|$)", str(source_instance).strip())
    return m.group(1) if m else "other"


def _schedbench_horizon_days(durations_units: list[int], *, exhaustive: bool = False) -> int:
    denom = 720.0 if exhaustive else 600.0
    return max(18, int(math.ceil(sum(durations_units) * 15 / denom)) + 6)


def _eval_schedbench_worker(item: tuple[dict[str, Any], str, int]) -> dict[str, Any]:
    parsed, scale, horizon_days = item
    with _multi_parent_dag_runtime():
        r_orig_1 = _solve_dag_instance_once(
            parsed["durations_units"],
            parsed["preds_by_idx"],
            titles=parsed["activity_names"],
            horizon_days=horizon_days,
        )
        r_orig_2 = _solve_dag_instance_once(
            parsed["durations_units"],
            parsed["preds_by_idx"],
            titles=parsed["activity_names"],
            horizon_days=horizon_days,
        )
        canon = canonicalize_dag_instance(parsed)
        r_canon = _solve_dag_instance_once(
            canon["durations_units"],
            canon["preds_by_idx"],
            titles=canon["canonical_titles"],
            horizon_days=horizon_days,
        )

    remapped_orig = tuple(
        (
            canon["old_to_new"][orig_i],
            r_orig_1["canonical_signature"][orig_i][1],
            r_orig_1["canonical_signature"][orig_i][2],
            r_orig_1["canonical_signature"][orig_i][3],
        )
        for orig_i in sorted(range(parsed["num_real_jobs"]), key=lambda k: canon["old_to_new"][k])
    )
    return {
        "source_instance": parsed["source_instance"],
        "scale": scale,
        "all_scheduled": bool(r_orig_1["all_scheduled"]),
        "precedence_valid": bool(
            r_orig_1["all_arcs_satisfied"] and r_orig_1["zero_overlaps"] and r_orig_1["guard_passed"]
        ),
        "zero_overlaps": bool(r_orig_1["zero_overlaps"]),
        "two_run_deterministic": bool(
            r_orig_1["canonical_signature"] == r_orig_2["canonical_signature"]
        ),
        "canonical_relabel_exact_match": bool(remapped_orig == r_canon["canonical_signature"]),
        "solve_ms": [r_orig_1["solve_ms"], r_orig_2["solve_ms"], r_canon["solve_ms"]],
    }


def _summarize_schedbench_records(
    records: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, int]]:
    n_eval = len(records)
    sched_ok_cnt = sum(1 for r in records if r["all_scheduled"])
    prec_ok_cnt = sum(1 for r in records if r["precedence_valid"])
    zero_ov_cnt = sum(1 for r in records if r["zero_overlaps"])
    det_2run_cnt = sum(1 for r in records if r["two_run_deterministic"])
    canon_inv_cnt = sum(1 for r in records if r["canonical_relabel_exact_match"])
    solve_ms_all = [ms for r in records for ms in r["solve_ms"]]

    metrics = {
        "all_scheduled_rate": round(sched_ok_cnt / max(1, n_eval), 4),
        "precedence_validity_rate": round(prec_ok_cnt / max(1, n_eval), 4),
        "zero_overlap_rate": round(zero_ov_cnt / max(1, n_eval), 4),
        "two_run_determinism_rate": round(det_2run_cnt / max(1, n_eval), 4),
        "canonical_relabel_exact_match_rate": round(canon_inv_cnt / max(1, n_eval), 4),
        "solve_latency": _latency_summary(solve_ms_all),
    }
    counts = {
        "all_scheduled": sched_ok_cnt,
        "precedence_valid": prec_ok_cnt,
        "zero_overlaps": zero_ov_cnt,
        "two_run_deterministic": det_2run_cnt,
        "canonical_relabel_exact_match": canon_inv_cnt,
    }
    return metrics, counts


def run_schedbench_benchmark(
    cache_dir: Path,
    *,
    smoke: bool = False,
    exhaustive: bool = False,
    workers: int = 1,
) -> dict[str, Any]:
    file_meta = ensure_cached_file(SCHEDBENCH_URL, cache_dir / SCHEDBENCH_FILENAME)
    all_rows = [
        json.loads(ln)
        for ln in Path(file_meta["path"]).read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    rcpsp_rows = [r for r in all_rows if r.get("source_family") == "RCPSP-SM"]

    # 1. Measure parser coverage across ALL RCPSP-SM rows in SCHEDBench-v1.jsonl
    parsed_by_id: dict[Any, dict[str, Any]] = {}
    parse_errors: list[str] = []
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rcpsp_rows:
        src_inst = str(row.get("source_instance", ""))
        groups[src_inst].append(row)
        try:
            parsed_by_id[row["instance_id"]] = parse_schedbench_rcpsp_sm(
                row["problem_text"],
                source_instance=src_inst,
            )
        except Exception as exc:
            if len(parse_errors) < 10:
                parse_errors.append(f"{src_inst} (id={row.get('instance_id')}): {exc}")

    multi_groups = [
        (inst_key, grp)
        for inst_key, grp in sorted(groups.items())
        if len(grp) >= 2
    ]

    mode_name = "exhaustive" if exhaustive else ("smoke" if smoke else "full")
    with _multi_parent_dag_runtime() as dag_engine_mode:
        if multi_groups:
            target_groups = multi_groups[:3] if (smoke and not exhaustive) else multi_groups
            ident_cnt = 0
            valid_cnt = 0
            solve_ms_all: list[int] = []
            for _, grp in target_groups:
                g_res = evaluate_schedbench_variant_group(grp)
                solve_ms_all.extend(g_res["solve_ms"])
                if g_res["all_precedence_valid"]:
                    valid_cnt += 1
                if g_res["exact_identical_across_variants"]:
                    ident_cnt += 1
            n_g = len(target_groups)
            return {
                "benchmark": "schedbench_rcpsp_sm",
                "paper_ref": "arXiv:2608.00991",
                "raw_file": file_meta,
                "mode": mode_name,
                "multi_parent_engine_mode": dag_engine_mode,
                "has_multi_variant_groups": True,
                "multi_variant_group_count": len(multi_groups),
                "dataset_parse_coverage": {
                    "parsed_ok": len(parsed_by_id),
                    "total_rcpsp_sm_rows": len(rcpsp_rows),
                    "rate": round(len(parsed_by_id) / max(1, len(rcpsp_rows)), 4),
                    "errors": parse_errors,
                },
                "evaluated_groups": n_g,
                "metrics": {
                    "variant_schedule_exact_identical_rate": round(ident_cnt / max(1, n_g), 4),
                    "precedence_validity_rate": round(valid_cnt / max(1, n_g), 4),
                    "solve_latency": _latency_summary(solve_ms_all),
                },
            }

        scale_order = {"j30": 0, "j60": 1, "j90": 2, "j120": 3}
        if exhaustive:
            eval_rows = sorted(
                [r for r in rcpsp_rows if r["instance_id"] in parsed_by_id],
                key=lambda r: (
                    scale_order.get(_schedbench_instance_scale(str(r.get("source_instance", ""))), 99),
                    str(r.get("source_instance", "")),
                ),
            )
        else:
            j30_rows = sorted(
                [
                    r
                    for r in rcpsp_rows
                    if _schedbench_instance_scale(str(r.get("source_instance", ""))) == "j30"
                    and r["instance_id"] in parsed_by_id
                ],
                key=lambda r: str(r["source_instance"]),
            )
            if smoke:
                step = max(1, len(j30_rows) // 3)
                eval_rows = [j30_rows[i * step] for i in range(min(3, len(j30_rows)))]
            else:
                step = max(1, len(j30_rows) // 50)
                eval_rows = [j30_rows[i * step] for i in range(min(50, len(j30_rows)))]

        work_items: list[tuple[dict[str, Any], str, int]] = []
        for row in eval_rows:
            parsed = parsed_by_id[row["instance_id"]]
            scale = _schedbench_instance_scale(str(row.get("source_instance", "")))
            horizon_days = _schedbench_horizon_days(parsed["durations_units"], exhaustive=exhaustive)
            work_items.append((parsed, scale, horizon_days))

        records = _map_instances(
            _eval_schedbench_worker,
            work_items,
            workers=workers,
            chunksize=1,
            progress_label="schedbench" if exhaustive else None,
        )

        n_eval = len(records)
        parse_rate = round(len(parsed_by_id) / max(1, len(rcpsp_rows)), 4)
        overall_metrics, overall_counts = _summarize_schedbench_records(records)
        overall_metrics = {"parse_success_rate_all_400": parse_rate, **overall_metrics}

        scale_breakdown = Counter(
            _schedbench_instance_scale(str(r.get("source_instance", "")))
            for r in rcpsp_rows
        )
        grouping_note = (
            "SCHEDBench-v1.jsonl contains 400 RCPSP-SM rows across 400 unique `source_instance` "
            "IDs (100 each of j30, j60, j90, j120; 0 groups with >=2 variants). "
            + (
                "Under --exhaustive, all 400/400 instances are solved across 3 runs each (1,200 solves) "
                "using horizon_days = max(18, ceil(sum(durations)*15/720) + 6) and adaptive deterministic "
                "budget (renewable-resource demand/capacity clauses skipped and documented)."
                if exhaustive
                else (
                    "Per specification, we report deterministic parser coverage over all 400 RCPSP-SM rows "
                    "(all phrasing templates) and evaluate schedule feasibility, DAG precedence validity, and "
                    "2-run determinism over N stratified j30 instances (renewable-resource demand/capacity "
                    "clauses skipped and documented)."
                )
            )
        )
        payload: dict[str, Any] = {
            "benchmark": "schedbench_rcpsp_sm",
            "paper_ref": "arXiv:2608.00991",
            "raw_file": file_meta,
            "mode": mode_name,
            "multi_parent_engine_mode": dag_engine_mode,
            "has_multi_variant_groups": False,
            "multi_variant_group_count": 0,
            "grouping_note": grouping_note,
            "dataset_parse_coverage": {
                "parsed_ok": len(parsed_by_id),
                "total_rcpsp_sm_rows": len(rcpsp_rows),
                "rate": parse_rate,
                "by_instance_scale": dict(sorted(scale_breakdown.items())),
                "errors": parse_errors,
            },
            "evaluated_instances": n_eval,
            "total_solves": n_eval * 3,
            "metrics": overall_metrics,
            "counts": overall_counts,
        }
        if exhaustive:
            by_scale: dict[str, Any] = {}
            for sc in ("j30", "j60", "j90", "j120"):
                sc_recs = [r for r in records if r["scale"] == sc]
                sc_metrics, sc_counts = _summarize_schedbench_records(sc_recs)
                by_scale[sc] = {
                    "scale": sc,
                    "evaluated_instances": len(sc_recs),
                    "total_solves": len(sc_recs) * 3,
                    "metrics": sc_metrics,
                    "counts": sc_counts,
                }
            payload["by_scale"] = by_scale
        return payload


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def run_public_benchmarks(
    cache_dir: Path,
    *,
    smoke: bool = False,
    only: str | None = None,
    exhaustive: bool = False,
    workers: int | None = None,
) -> dict[str, Any]:
    if smoke and exhaustive:
        raise ValueError("Cannot combine --smoke and --exhaustive")
    effective_workers = _resolve_workers(workers, exhaustive=exhaustive)
    t0 = time.perf_counter()
    mode_prefix = "exhaustive" if exhaustive else ("smoke" if smoke else "full")
    mode_label = f"{mode_prefix}:{only or 'all'}"
    suites_to_run = [only] if only else ["natural_plan", "psplib", "schedbench"]

    results: dict[str, Any] = {}
    raw_files: list[dict[str, Any]] = []

    if "natural_plan" in suites_to_run:
        np_res = run_natural_plan_benchmark(
            cache_dir, smoke=smoke, exhaustive=exhaustive, workers=effective_workers
        )
        results["natural_plan"] = np_res
        raw_files.append(np_res["raw_file"])

    if "psplib" in suites_to_run:
        psp_res = run_psplib_benchmark(
            cache_dir, smoke=smoke, exhaustive=exhaustive, workers=effective_workers
        )
        results["psplib"] = psp_res
        raw_files.append(psp_res["raw_file"])

    if "schedbench" in suites_to_run:
        sb_res = run_schedbench_benchmark(
            cache_dir, smoke=smoke, exhaustive=exhaustive, workers=effective_workers
        )
        results["schedbench"] = sb_res
        raw_files.append(sb_res["raw_file"])

    elapsed_s = round(time.perf_counter() - t0, 2)
    return {
        "suite": "timeagent_public_paper_benchmarks",
        "generated_at_utc": datetime.now(ZoneInfo("UTC")).isoformat(),
        "environment": _capture_environment(mode_label),
        "cache_dir": str(cache_dir),
        "smoke": smoke,
        "exhaustive": exhaustive,
        "workers": effective_workers,
        "only": only,
        "elapsed_seconds": elapsed_s,
        "raw_files": raw_files,
        "benchmarks": results,
    }


def _format_console_summary(report: dict[str, Any]) -> str:
    mode_tag = "EXHAUSTIVE" if report.get("exhaustive") else ("SMOKE" if report["smoke"] else "FULL")
    lines = [
        f"=== TimeAgent Public Paper Benchmarks ({mode_tag}, workers={report.get('workers', 1)}) ===",
        f"Elapsed: {report['elapsed_seconds']}s | Cache: {report['cache_dir']}",
    ]
    for rf in report.get("raw_files", []):
        lines.append(f"  raw: {rf['filename']} ({rf['size_bytes']}B, sha256={rf['sha256'][:16]}...)")
    b = report["benchmarks"]
    if "natural_plan" in b:
        np_b = b["natural_plan"]
        ta = np_b["timeagent"]
        pro = np_b["baseline_pred_5shot_pro"]
        lines.append(
            f"[NATURAL PLAN n={np_b['evaluated_instances']}] "
            f"parse_all={np_b['dataset_prompt_parse_coverage']['rate']:.3f} | "
            f"TimeAgent hard_feas={ta['hard_feasibility_rate']:.3f}, "
            f"exact_golden={ta['exact_golden_match_rate']:.3f}, "
            f"feas_diff_golden={ta['feasible_but_different_from_golden_rate']:.3f} "
            f"(p50={ta['solve_latency']['p50_ms']}ms, p95={ta['solve_latency']['p95_ms']}ms) | "
            f"Gemini-1.5-Pro-5shot hard_feas={pro['hard_feasibility_rate']:.3f}, "
            f"exact_golden={pro['exact_golden_match_rate']:.3f}"
        )
    if "psplib" in b:
        psp = b["psplib"]
        if psp.get("mode") == "exhaustive" and "breakdowns" in psp:
            for label, blk in psp["breakdowns"].items():
                bm = blk["metrics"]
                lines.append(
                    f"[PSPLIB {label} n={blk['evaluated_instances']} ({psp['multi_parent_engine_mode']})] "
                    f"sched={bm['all_scheduled_rate']:.4f}, "
                    f"arcs_ok={bm['all_precedence_arcs_satisfied_rate']:.4f}, "
                    f"no_overlap={bm['zero_overlap_rate']:.4f}, "
                    f"guard={bm['guard_pass_rate']:.4f}, "
                    f"2run_ident={bm['two_run_bit_identical_rate']:.4f}, "
                    f"work_makespan/cp_lb={bm['makespan_vs_critical_path_lb']['working_makespan_to_cp_lb_mean_ratio']} "
                    f"(p50={bm['solve_latency']['p50_ms']}ms, p95={bm['solve_latency']['p95_ms']}ms)"
                )
        else:
            m = psp["metrics"]
            lines.append(
                f"[PSPLIB j30 n={psp['evaluated_instances']} ({psp['multi_parent_engine_mode']})] "
                f"sched_30/30={m['scheduled_30_of_30_rate']:.3f}, "
                f"arcs_ok={m['all_precedence_arcs_satisfied_rate']:.3f}, "
                f"no_overlap={m['zero_overlap_rate']:.3f}, "
                f"2run_ident={m['two_run_bit_identical_rate']:.3f}, "
                f"work_makespan/cp_lb={m['makespan_vs_critical_path_lb']['working_makespan_to_cp_lb_mean_ratio']} "
                f"(p50={m['solve_latency']['p50_ms']}ms, p95={m['solve_latency']['p95_ms']}ms)"
            )
    if "schedbench" in b:
        sb = b["schedbench"]
        m = sb["metrics"]
        if sb["has_multi_variant_groups"]:
            lines.append(
                f"[SCHEDBench groups={sb['evaluated_groups']}] "
                f"parse_all={sb['dataset_parse_coverage']['rate']:.3f}, "
                f"variant_ident={m['variant_schedule_exact_identical_rate']:.3f}, "
                f"prec_ok={m['precedence_validity_rate']:.3f}"
            )
        else:
            lines.append(
                f"[SCHEDBench n={sb['evaluated_instances']} (multi_variant_groups=0)] "
                f"parse_all_400={m['parse_success_rate_all_400']:.4f}, "
                f"all_sched={m['all_scheduled_rate']:.4f}, "
                f"prec_ok={m['precedence_validity_rate']:.4f}, "
                f"no_overlap={m['zero_overlap_rate']:.4f}, "
                f"2run_det={m['two_run_determinism_rate']:.4f}, "
                f"canon={m['canonical_relabel_exact_match_rate']:.4f} "
                f"(p50={m['solve_latency']['p50_ms']}ms, p95={m['solve_latency']['p95_ms']}ms)"
            )
            for sc, sblk in sb.get("by_scale", {}).items():
                sm = sblk["metrics"]
                lines.append(
                    f"  - SCHEDBench {sc} (n={sblk['evaluated_instances']}): "
                    f"all_sched={sm['all_scheduled_rate']:.4f}, "
                    f"prec_ok={sm['precedence_validity_rate']:.4f}, "
                    f"no_overlap={sm['zero_overlap_rate']:.4f}, "
                    f"2run_det={sm['two_run_determinism_rate']:.4f}, "
                    f"canon={sm['canonical_relabel_exact_match_rate']:.4f} "
                    f"(p50={sm['solve_latency']['p50_ms']}ms, p95={sm['solve_latency']['p95_ms']}ms)"
                )
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Evaluate TimeAgent on external public scheduling benchmarks (NATURAL PLAN, PSPLIB, SCHEDBench)."
    )
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("/tmp/timeagent_public_cache"),
        help="Directory outside git to cache downloaded raw benchmark files.",
    )
    ap.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output JSON report path.",
    )
    mode_grp = ap.add_mutually_exclusive_group()
    mode_grp.add_argument(
        "--smoke",
        action="store_true",
        help="Run fast smoke subset (10 natural_plan, 5 psplib, 3 schedbench).",
    )
    mode_grp.add_argument(
        "--exhaustive",
        action="store_true",
        help="Run 100%% exhaustive evaluation across all instances (NATURAL PLAN 1,000, PSPLIB 960, SCHEDBench 400).",
    )
    ap.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Worker processes across instances (defaults to min(6, cpu_count) under --exhaustive, else 1).",
    )
    ap.add_argument(
        "--only",
        choices=("natural_plan", "psplib", "schedbench"),
        default=None,
        help="Run only one benchmark family.",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    if args.workers is not None and args.workers < 1:
        ap.error("--workers must be >= 1")
    try:
        report = run_public_benchmarks(
            args.cache_dir,
            smoke=args.smoke,
            only=args.only,
            exhaustive=args.exhaustive,
            workers=args.workers,
        )
    except OfflineBenchmarkError as exc:
        print(f"[public-bench] OFFLINE/NETWORK ERROR: {exc}", file=sys.stderr)
        return 2

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(_format_console_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

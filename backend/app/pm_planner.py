"""統一 PM 工作夥伴 ＋ 情境感知 OR-Tools CP-SAT 融合排程核心。

保證原則：
1. 絕不自動刪除任何行程（經 guard.check_no_add_or_delete 把關）。
2. 釘選、整類釘選、未授權重排類型、已開始行程完全不動（經 guard.check_plan 把關）。
3. 同時求解「個人既定行程」與「PM 專案子任務（含前置依賴 DAG、習慣工時校準、精力曲線對齊、疲勞緩衝）」。
4. 當外部突發狀況導致上游任務排不下或逾期，主動產出下游連鎖風險預警與 Git 式可撤銷快照。
"""
from __future__ import annotations

import heapq
import json
import logging
import sqlite3
import time
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import datetime, timedelta, tzinfo
from typing import Any

from ortools.sat.python import cp_model

from . import crypto, habits, health, repo, snapshot
from .guard import GuardViolation, Move, check_no_add_or_delete, check_plan, is_locked
from .models import Event
from .rescheduler import _merge, buffers_from_context

log = logging.getLogger(__name__)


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
        tid = int(
            conn.execute(
                """INSERT INTO project_task
                   (project_id, title, estimated_minutes, energy_level, priority, depends_on_task_id, deadline_at, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', ?)""",
                (project_id, title.strip(), estimated_minutes, energy_level, priority, depends_on_task_id, dl_str, now_str),
            ).lastrowid
        )
        if depends_on_task_id is not None:
            conn.execute(
                "INSERT OR IGNORE INTO project_task_dep (task_id, depends_on_task_id) VALUES (?, ?)",
                (tid, int(depends_on_task_id)),
            )
        return tid


def _load_task_deps(
    conn: sqlite3.Connection,
    tasks_by_id: dict[int, dict[str, Any]],
) -> dict[int, list[int]]:
    """合併 project_task.depends_on_task_id（主要前置）與 project_task_dep（多前置）為完整前置清單。

    回傳 task_id -> 前置 task_id 清單（主要前置在前，其餘遞增排序；僅保留存在於 tasks_by_id 且非自身者）。
    """
    extra: dict[int, set[int]] = defaultdict(set)
    if tasks_by_id:
        placeholders = ",".join("?" for _ in tasks_by_id)
        rows = conn.execute(
            f"SELECT task_id, depends_on_task_id FROM project_task_dep WHERE task_id IN ({placeholders})",
            tuple(tasks_by_id),
        ).fetchall()
        for r in rows:
            extra[int(r[0])].add(int(r[1]))
    result: dict[int, list[int]] = {}
    for tid in sorted(tasks_by_id):
        primary = tasks_by_id[tid].get("depends_on_task_id")
        ordered: list[int] = []
        if primary is not None and int(primary) in tasks_by_id and int(primary) != tid:
            ordered.append(int(primary))
        for dep in sorted(extra.get(tid, ())):
            if dep in tasks_by_id and dep != tid and dep not in ordered:
                ordered.append(dep)
        result[tid] = ordered
    return result


def _dep_ids_of(task: dict[str, Any], tasks_by_id: dict[int, dict[str, Any]]) -> list[int]:
    """取得單一任務之完整前置清單（合併 depends_on_task_id 與 depends_on_task_ids）。"""
    tid = int(task["id"]) if task.get("id") is not None else None
    raw_ids: list[Any] = []
    if task.get("depends_on_task_id") is not None:
        raw_ids.append(task["depends_on_task_id"])
    if task.get("depends_on_task_ids"):
        raw_ids.extend(task["depends_on_task_ids"])
    out: list[int] = []
    for d in raw_ids:
        if d is None:
            continue
        di = int(d)
        if di in tasks_by_id and di != tid and di not in out:
            out.append(di)
    return out


def list_projects_with_tasks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    projects = conn.execute("SELECT * FROM project ORDER BY id DESC").fetchall()
    tasks = conn.execute(
        """SELECT t.*, e.start_at AS scheduled_start, e.end_at AS scheduled_end
           FROM project_task t
           LEFT JOIN event e ON t.scheduled_event_id = e.id
           ORDER BY t.id"""
    ).fetchall()
    task_rows = [dict(t) for t in tasks]
    all_tasks = {int(t["id"]): t for t in task_rows}
    deps_map = _load_task_deps(conn, all_tasks)
    by_proj: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for t in task_rows:
        t["depends_on_task_ids"] = list(deps_map.get(int(t["id"]), []))
        by_proj[int(t["project_id"])].append(t)
    return [dict(p) | {"tasks": by_proj[int(p["id"])]} for p in projects]


_WBS_DECOMPOSE_SCHEMA = {
    "name": "wbs_decompose",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "tasks": {
                "type": "array",
                "minItems": 3,
                "maxItems": 6,
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "estimated_minutes": {"type": "integer", "minimum": 15, "maximum": 360},
                        "energy_level": {"type": "string", "enum": ["high", "medium", "low"]},
                        "priority": {"type": "integer", "minimum": 1, "maximum": 5},
                        "depends_on_indices": {
                            "type": "array",
                            "items": {"type": "integer", "minimum": 0, "maximum": 5},
                        },
                    },
                    "required": ["title", "estimated_minutes", "energy_level", "priority", "depends_on_indices"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["tasks"],
        "additionalProperties": False,
    },
}


def _decompose_goal_with_ai(
    conn: sqlite3.Connection,
    project_id: int,
    goal_text: str,
    tz: tzinfo,
    now: datetime,
) -> list[int] | None:
    """若資料庫已設定可用文字模型，呼叫真實 OpenAI 相容端點拆解領域 WBS DAG；否則回傳 None 降級。"""
    from .ingest import azure_client

    models = azure_client.pick_models(conn, "text")
    if not models:
        return None

    for model in models:
        try:
            key = crypto.decrypt(model["api_key_enc"])
            client = azure_client._openai(
                model["endpoint"],
                key,
                provider=model["provider"],
                timeout=25.0,
                max_retries=0,
            )
            resp = client.chat.completions.create(
                model=model["deployment"],
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是專業專案管理（WBS）拆解助理。請將使用者的專案目標拆解成 3 至 6 個具體、"
                            "可執行、具先後相依性（DAG 無環圖，0-based depends_on_indices）的子任務，"
                            "並依認知負荷標註 energy_level（high/medium/low）與 priority（1–5，5 最高）。"
                        ),
                    },
                    {"role": "user", "content": f"請拆解專案目標：{goal_text}"},
                ],
                response_format={"type": "json_schema", "json_schema": _WBS_DECOMPOSE_SCHEMA},
            )
            raw = resp.choices[0].message.content or "{}"
            payload = json.loads(raw)
            tasks_spec = payload.get("tasks") or []
            if not tasks_spec:
                continue
            created = create_structured_wbs(conn, project_id, tasks_spec, tz, now)
            return [int(item["task_id"]) for item in created]
        except Exception as exc:
            log.warning("AI 拆解 WBS 失敗（model=%s），嘗試備援或降級：%s", model["deployment"], exc)
            continue
    return None


def decompose_goal_to_wbs(
    conn: sqlite3.Connection,
    project_id: int,
    goal_text: str,
    tz: tzinfo,
    now: datetime,
    *,
    use_ai: bool = True,
) -> list[int]:
    """將自然語言專案目標拆解為含先後依賴（DAG）與精力標註的 WBS 子任務。

    已設定可用 AI 模型時優先呼叫真實模型 Structured Outputs 拆解；未設定或失敗時安全降級至領域中立模板。
    """
    proj = conn.execute("SELECT * FROM project WHERE id = ?", (project_id,)).fetchone()
    if not proj:
        raise KeyError(f"找不到專案 {project_id}")

    if use_ai:
        ai_tids = _decompose_goal_with_ai(conn, project_id, goal_text, tz, now)
        if ai_tids:
            return ai_tids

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

        dep_list: list[int] = []
        dep_idx = raw.get("depends_on_index")
        if dep_idx is not None:
            if isinstance(dep_idx, bool) or not isinstance(dep_idx, int):
                raise ValueError(f"任務「{title}」的 depends_on_index 必須為 0-based 整數索引。")
            dep_list.append(dep_idx)
        dep_indices = raw.get("depends_on_indices")
        if dep_indices is not None:
            if not isinstance(dep_indices, (list, tuple)):
                raise ValueError(f"任務「{title}」的 depends_on_indices 必須為 0-based 整數索引清單。")
            for di in dep_indices:
                if isinstance(di, bool) or not isinstance(di, int):
                    raise ValueError(f"任務「{title}」的 depends_on_indices 必須為 0-based 整數索引清單。")
                dep_list.append(di)
        merged_deps: list[int] = []
        for di in dep_list:
            if di < 0 or di >= n:
                raise ValueError(
                    f"任務「{title}」的 depends_on_index={di} 超出範圍（有效索引為 0..{n - 1}）。"
                )
            if di == idx:
                raise ValueError(f"任務「{title}」不可將自己設為前置相依任務（depends_on_index={di}）。")
            if di not in merged_deps:
                merged_deps.append(di)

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
                "depends_on_indices": merged_deps,
                "deadline_dt": dl_dt,
            }
        )

    # 先進行拓撲排序與循環依賴檢查，通過後才寫入資料庫
    children: dict[int, list[int]] = defaultdict(list)
    indegree = [0] * n
    for idx, spec in enumerate(normalized):
        for dep in spec["depends_on_indices"]:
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
        raise ValueError("專案任務相依關係存在循環依賴（Cycle），請修正 depends_on_index／depends_on_indices 後重試。")

    habit_profile = habits.compute_habit_profile(conn)
    duration_mult = float(habit_profile["duration_multiplier"])
    aware_now = now if now.tzinfo is not None else now.replace(tzinfo=tz)
    now_str = repo.to_db(aware_now)
    index_to_task_id: dict[int, int] = {}
    results_by_idx: dict[int, dict[str, Any]] = {}

    with conn:
        for idx in topo_order:
            spec = normalized[idx]
            dep_task_ids = [index_to_task_id[di] for di in spec["depends_on_indices"]]
            dep_task_id = dep_task_ids[0] if dep_task_ids else None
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
            for dep_tid in dep_task_ids:
                conn.execute(
                    "INSERT OR IGNORE INTO project_task_dep (task_id, depends_on_task_id) VALUES (?, ?)",
                    (tid, dep_tid),
                )
            results_by_idx[idx] = {
                "task_id": tid,
                "title": spec["title"],
                "estimated_minutes": spec["estimated_minutes"],
                "calibrated_minutes": _round_up_5(int(round(spec["estimated_minutes"] * duration_mult))),
                "energy_level": spec["energy_level"],
                "priority": spec["priority"],
                "depends_on_task_id": dep_task_id,
                "depends_on_task_ids": dep_task_ids,
                "deadline_at": dl_str,
            }

    return [results_by_idx[i] for i in range(n)]


def _load_event_meta(conn: sqlite3.Connection) -> dict[int, dict[str, Any]]:
    rows = conn.execute("SELECT event_id, energy_level, is_outdoor, project_task_id FROM event_meta").fetchall()
    return {int(r["event_id"]): dict(r) for r in rows}


def compute_cpm_metrics(
    tasks_by_id: dict[int, dict[str, Any]],
    *,
    now_min: int,
    horizon_end_min: int,
    to_min: Callable[[datetime], int],
    fixed_task_spans: dict[int, tuple[int, int]] | None = None,
    rec_break_high: int = 0,
) -> dict[int, dict[str, int]]:
    """執行 CPM 正向／反向掃描，計算各任務 ES/EF/LS/LF、總浮時與位置權重 W_pos。"""
    if not tasks_by_id:
        return {}
    fixed_spans_map = fixed_task_spans or {}
    children: dict[int, list[int]] = defaultdict(list)
    parents_of: dict[int, list[int]] = {}
    indegree: dict[int, int] = {tid: 0 for tid in tasks_by_id}

    for tid in sorted(tasks_by_id):
        pids = _dep_ids_of(tasks_by_id[tid], tasks_by_id)
        parents_of[tid] = pids
        for pid in pids:
            children[pid].append(tid)
            indegree[tid] += 1

    queue: deque[int] = deque(tid for tid in sorted(tasks_by_id) if indegree[tid] == 0)
    topo_order: list[int] = []
    while queue:
        u = queue.popleft()
        topo_order.append(u)
        for v in children[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)
    if len(topo_order) < len(tasks_by_id):
        seen_topo = set(topo_order)
        topo_order.extend(tid for tid in sorted(tasks_by_id) if tid not in seen_topo)

    es_map: dict[int, int] = {}
    ef_map: dict[int, int] = {}
    for tid in topo_order:
        if tid in fixed_spans_map:
            fs, fe = fixed_spans_map[tid]
            es_map[tid] = fs
            ef_map[tid] = fe
            continue
        dur = int(tasks_by_id[tid]["calibrated_minutes"])
        es_val = now_min
        for pid in parents_of[tid]:
            p_extra = (
                rec_break_high
                if (
                    pid not in fixed_spans_map
                    and tasks_by_id[pid].get("energy_level") == "high"
                    and rec_break_high > 0
                )
                else 0
            )
            cand_es = ef_map[pid] + p_extra
            if cand_es > es_val:
                es_val = cand_es
        es_map[tid] = es_val
        ef_map[tid] = es_val + dur

    ls_map: dict[int, int] = {}
    lf_map: dict[int, int] = {}
    for tid in reversed(topo_order):
        if tid in fixed_spans_map:
            fs, fe = fixed_spans_map[tid]
            ls_map[tid] = fs
            lf_map[tid] = fe
            continue
        t = tasks_by_id[tid]
        dur = int(t["calibrated_minutes"])
        eff_dl = t.get("deadline_at") or t.get("project_deadline")
        own_lf = to_min(repo.from_db(eff_dl)) if eff_dl else horizon_end_min
        lf_val = own_lf
        self_extra = rec_break_high if (t.get("energy_level") == "high" and rec_break_high > 0) else 0
        for cid in children[tid]:
            lf_val = min(lf_val, ls_map[cid] - self_extra)
        lf_map[tid] = lf_val
        ls_map[tid] = lf_val - dur

    metrics: dict[int, dict[str, int]] = {}
    for tid in tasks_by_id:
        seen_desc: set[int] = set()
        stack = list(children[tid])
        while stack:
            cur = stack.pop()
            if cur in seen_desc or cur == tid:
                continue
            seen_desc.add(cur)
            stack.extend(children[cur])
        dur = int(tasks_by_id[tid]["calibrated_minutes"])
        w_pos = dur + sum(int(tasks_by_id[d]["calibrated_minutes"]) for d in seen_desc)
        metrics[tid] = {
            "es_min": es_map[tid],
            "ef_min": ef_map[tid],
            "ls_min": ls_map[tid],
            "lf_min": lf_map[tid],
            "total_float_min": ls_map[tid] - es_map[tid],
            "downstream_count": len(seen_desc),
            "positional_weight_min": w_pos,
        }
    return metrics


def _window_free_stats(
    fixed_spans: list[tuple[int, int]],
    *,
    horizon_days: int,
    day_start_hour: int,
    day_end_hour: int,
    window_start: int,
    window_end: int,
) -> tuple[int, int, int]:
    """計算指定時間窗內之 (max_contiguous_free_minutes, available_free_minutes, fixed_blocked_minutes)。"""
    if window_end <= window_start:
        return 0, 0, 0
    max_gap = 0
    avail_free = 0
    fixed_blocked = 0
    for d_idx in range(horizon_days):
        d_lo = d_idx * 1440 + day_start_hour * 60
        d_hi = d_idx * 1440 + day_end_hour * 60
        seg_lo = max(d_lo, window_start)
        seg_hi = min(d_hi, window_end)
        if seg_lo >= seg_hi:
            continue
        cur = seg_lo
        for fs, fe in fixed_spans:
            if fe <= cur:
                continue
            if fs >= seg_hi:
                break
            cfs = max(cur, fs)
            cfe = min(seg_hi, fe)
            if cfs > cur:
                gap = cfs - cur
                avail_free += gap
                if gap > max_gap:
                    max_gap = gap
            if cfe > cfs:
                fixed_blocked += cfe - cfs
            cur = max(cur, cfe)
        if cur < seg_hi:
            gap = seg_hi - cur
            avail_free += gap
            if gap > max_gap:
                max_gap = gap
    return max_gap, avail_free, fixed_blocked


def _collect_cascade_alerts(
    tasks_by_id: dict[int, dict[str, Any]],
    task_results: dict[int, dict[str, Any]],
    *,
    cpm_metrics: dict[int, dict[str, int]] | None = None,
    fixed_spans: list[tuple[int, int]] | None = None,
    now_min: int = 0,
    horizon_days: int = 3,
    day_start_hour: int = 7,
    day_end_hour: int = 23,
    rec_break_high: int = 0,
    to_min: Callable[[datetime], int] | None = None,
) -> list[dict[str, Any]]:
    children: dict[int, list[int]] = defaultdict(list)
    for tid in sorted(tasks_by_id):
        for pid in _dep_ids_of(tasks_by_id[tid], tasks_by_id):
            children[pid].append(tid)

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

    cpm_map = cpm_metrics or {}
    spans = fixed_spans or []
    horizon_end_min = horizon_days * 1440

    alerts: list[dict[str, Any]] = []
    for tid, res in task_results.items():
        if res["status"] != "at_risk":
            continue
        t = tasks_by_id[tid]
        downstream = _downstream(tid)
        dur = int(t.get("calibrated_minutes") or t.get("estimated_minutes") or 0)
        rec_break = rec_break_high if (t.get("energy_level") == "high" and rec_break_high > 0) else 0
        eff_span = dur + rec_break

        cpm_m = cpm_map.get(tid, {})
        total_float_min = int(cpm_m.get("total_float_min", 0))
        w_pos = int(cpm_m.get("positional_weight_min", dur))
        win_start = max(now_min, int(cpm_m.get("es_min", now_min)))
        eff_dl = t.get("deadline_at") or t.get("project_deadline")
        if eff_dl and to_min is not None:
            dl_min = to_min(repo.from_db(eff_dl))
            win_end = min(dl_min, horizon_end_min)
        else:
            win_end = horizon_end_min

        max_gap, avail_free, fixed_blocked = _window_free_stats(
            spans,
            horizon_days=horizon_days,
            day_start_hour=day_start_hour,
            day_end_hour=day_end_hour,
            window_start=win_start,
            window_end=win_end,
        )
        slack_deficit_min = max(0, eff_span - max_gap, -total_float_min)
        bottleneck_factors = {
            "calibrated_required_minutes": dur,
            "recovery_break_minutes": rec_break,
            "effective_span_minutes": eff_span,
            "fixed_blocked_minutes": fixed_blocked,
            "available_free_minutes": avail_free,
            "max_contiguous_free_minutes": max_gap,
            "chain_required_minutes": w_pos,
            "slack_deficit_min": slack_deficit_min,
        }
        diagnostics = {
            "total_float_min": total_float_min,
            "positional_weight_min": w_pos,
            "max_contiguous_free_minutes": max_gap,
            "bottleneck_factors": bottleneck_factors,
        }
        alerts.append(
            {
                "task_id": tid,
                "task_title": t["title"],
                "project_id": t["project_id"],
                "project_name": t["project_name"],
                "severity": "high" if downstream or t["priority"] >= 4 else "medium",
                "reason": res["reason"],
                "downstream_impacted": downstream,
                "total_float_min": total_float_min,
                "positional_weight_min": w_pos,
                "max_contiguous_free_minutes": max_gap,
                "bottleneck_factors": bottleneck_factors,
                "diagnostics": diagnostics,
                "suggested_actions": [
                    (
                        f"可用最大連續空檔 {max_gap} 分鐘，所需區間 {eff_span} 分鐘（全鏈路需求 {w_pos} 分鐘、總浮時 {total_float_min} 分鐘）；"
                        + (
                            f"建議將「{t['title']}」拆分為兩個較小工期時段"
                            if dur >= 60
                            else f"建議調整「{t['title']}」優先級或截止時間"
                        )
                    ),
                    *([f"下游連帶受影響任務：{' → '.join(downstream)}"] if downstream else []),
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
    deterministic_time_s: float | None = None,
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

    deps_by_tid = _load_task_deps(conn, tasks_by_id)
    for tid, d in tasks_by_id.items():
        d["depends_on_task_ids"] = deps_by_tid.get(tid, [])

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
    horizon_end_min = horizon_days * 1440
    obj_scale = 15  # 縮放係數使線性早排懲罰 -2*eff_s 與原 15 分鐘刻度一致，徹底移除 s//15 整數除法
    ev_vars: dict[int, tuple[cp_model.IntVar, cp_model.BoolVar, int]] = {}
    ev_hint_specs: list[tuple[cp_model.IntVar, cp_model.BoolVar, cp_model.IntVar, int, int, int, list[int]]] = []
    obj_terms: list[Any] = []

    # 1) 個人可移動行程
    for ev_idx, ev in enumerate(movable_personal):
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
        s = model.new_int_var_from_domain(cp_model.Domain.FromValues(values), f"ev_s_{ev_idx}")
        p = model.new_bool_var(f"ev_p_{ev_idx}")
        model.add(s == values[0]).only_enforce_if(~p)
        intervals.append(model.new_optional_interval_var(s - buf, dur + buf, s + dur, p, f"ev_iv_{ev_idx}"))
        dev = model.new_int_var(0, horizon_days * 24 * 60, f"ev_dev_{ev_idx}")
        model.add(dev >= s - orig).only_enforce_if(p)
        model.add(dev >= orig - s).only_enforce_if(p)
        model.add(dev == 0).only_enforce_if(~p)
        ev_vars[ev.id] = (s, p, orig)
        ev_hint_specs.append((s, p, dev, orig, dur, buf, values))
        obj_terms.append(100_000 * obj_scale * p)
        obj_terms.append(-20 * obj_scale * dev)

    # 2) PM 專案子任務（已釘選之舊專案事件視為固定完成位置，其餘全部聯合最佳化）
    fixed_task_spans: dict[int, tuple[int, int]] = {}
    prev_task_starts: dict[int, int] = {}
    schedulable_tasks: list[dict[str, Any]] = []
    for tid, t in tasks_by_id.items():
        eid = t.get("scheduled_event_id")
        if eid is not None and int(eid) in events_by_id:
            ev = events_by_id[int(eid)]
            if is_locked(ev, categories) or ev.id in started_ids:
                fixed_task_spans[tid] = (to_min(ev.start_at), to_min(ev.end_at))
                continue
            prev_task_starts[tid] = to_min(ev.start_at)
        schedulable_tasks.append(t)

    rec_break_high = int(energy_curve["recovery_break_minutes"])
    cpm_metrics = compute_cpm_metrics(
        tasks_by_id,
        now_min=now_min,
        horizon_end_min=horizon_end_min,
        to_min=to_min,
        fixed_task_spans=fixed_task_spans,
        rec_break_high=rec_break_high,
    )

    schedulable_tasks.sort(
        key=lambda t: (
            -int(t["priority"]),
            -cpm_metrics[int(t["id"])]["positional_weight_min"],
            cpm_metrics[int(t["id"])]["total_float_min"],
            cpm_metrics[int(t["id"])]["es_min"],
            -cpm_metrics[int(t["id"])]["downstream_count"],
            len(_dep_ids_of(t, tasks_by_id)),
            int(t["calibrated_minutes"]),
            t.get("deadline_at") or t.get("project_deadline") or "",
            t["title"],
            t.get("project_name") or "",
        )
    )

    canon_rank: dict[int, int] = {int(t["id"]): idx for idx, t in enumerate(schedulable_tasks)}
    sched_by_id: dict[int, dict[str, Any]] = {int(t["id"]): t for t in schedulable_tasks}
    span_dur_by_tid: dict[int, int] = {}
    for tid, t in sched_by_id.items():
        dur = int(t["calibrated_minutes"])
        extra_rec = rec_break_high if (t["energy_level"] == "high" and rec_break_high > 0) else 0
        span_dur_by_tid[tid] = dur + extra_rec

    # 2a) 拓撲順序計算數學健全之前向早起點下界剪枝（p_child=1 蘊含所有祖先皆已排入且互不重疊）
    sched_children: dict[int, list[int]] = defaultdict(list)
    sched_indeg: dict[int, int] = {tid: 0 for tid in sched_by_id}
    for tid, t in sched_by_id.items():
        for dep_id in _dep_ids_of(t, tasks_by_id):
            if dep_id in sched_by_id:
                sched_children[dep_id].append(tid)
                sched_indeg[tid] += 1

    topo_heap: list[tuple[int, int]] = [(canon_rank[tid], tid) for tid, deg in sched_indeg.items() if deg == 0]
    heapq.heapify(topo_heap)
    sched_topo: list[int] = []
    indeg_work = dict(sched_indeg)
    while topo_heap:
        _, u = heapq.heappop(topo_heap)
        sched_topo.append(u)
        for v in sched_children[u]:
            indeg_work[v] -= 1
            if indeg_work[v] == 0:
                heapq.heappush(topo_heap, (canon_rank[v], v))
    if len(sched_topo) < len(sched_by_id):
        seen_s = set(sched_topo)
        sched_topo.extend(tid for tid in canon_rank if tid not in seen_s)

    max_hr = len(curve_arr) - 1
    is_large_horizon = horizon_days > 4 or len(schedulable_tasks) > 10

    candidate_vals_by_tid: dict[int, list[int]] = {}
    anc_sched_by_tid: dict[int, set[int]] = {}
    for tid in sched_topo:
        t = sched_by_id[tid]
        dur = int(t["calibrated_minutes"])
        span_dur = span_dur_by_tid[tid]
        deps = _dep_ids_of(t, tasks_by_id)

        impossible = False
        lb_min = now_min
        anc_set: set[int] = set()
        for dep_id in deps:
            if dep_id in fixed_task_spans:
                lb_min = max(lb_min, fixed_task_spans[dep_id][1])
            elif dep_id in candidate_vals_by_tid and candidate_vals_by_tid[dep_id]:
                lb_min = max(lb_min, candidate_vals_by_tid[dep_id][0] + span_dur_by_tid[dep_id])
                anc_set.add(dep_id)
                anc_set.update(anc_sched_by_tid.get(dep_id, ()))
            else:
                impossible = True
                break

        anc_sched_by_tid[tid] = anc_set
        if impossible:
            candidate_vals_by_tid[tid] = []
            continue

        if len(anc_set) > 1:
            # Jackson 單機釋放時間下界：所有必須先完成的祖先在單一行事曆上互不重疊
            t_jackson = now_min
            for a_id in sorted(anc_set, key=lambda x: candidate_vals_by_tid[x][0]):
                t_jackson = max(t_jackson, candidate_vals_by_tid[a_id][0]) + span_dur_by_tid[a_id]
            lb_min = max(lb_min, t_jackson)

        eff_dl = t.get("deadline_at") or t.get("project_deadline")
        dl_min = to_min(repo.from_db(eff_dl)) if eff_dl else None
        prev_start_min = prev_task_starts.get(tid)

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
        if prev_start_min is not None:
            boundary_pts.add(prev_start_min)

        cand_set: set[int] = set()
        for d_idx in range(horizon_days):
            d_lo = d_idx * 24 * 60 + day_start_hour * 60
            d_hi = d_idx * 24 * 60 + day_end_hour * 60 - span_dur
            if d_hi < lb_min:
                continue
            lo = max(d_lo, now_min)
            if lo <= d_hi:
                eff_lo = max(lo, lb_min)
                start_tick = -(-eff_lo // 15) * 15
                cand_set.update(range(start_tick, d_hi + 1, 15))
                if lo >= lb_min:
                    cand_set.add(lo)
                lo_5m = -(-lo // 5) * 5
                if lb_min <= lo_5m <= d_hi:
                    cand_set.add(lo_5m)
                if lb_min > lo:
                    cand_set.add(lb_min)
                    lb_5m = -(-lb_min // 5) * 5
                    if lb_5m <= d_hi:
                        cand_set.add(lb_5m)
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

        candidate_vals_by_tid[tid] = sorted(
            v
            for v in cand_set
            if v >= lb_min and not any(fs < v + span_dur and fe > v for fs, fe in fixed_spans)
        )

    # 2b) 依正規排序建立 CP-SAT 變數與預先查表精力約束（零整數除法）
    task_vars: dict[int, tuple[cp_model.IntVar, cp_model.BoolVar, int]] = {}
    task_hint_meta: dict[int, dict[str, Any]] = {}

    for c_idx, t in enumerate(schedulable_tasks):
        tid = int(t["id"])
        candidate_vals = candidate_vals_by_tid.get(tid, [])
        if not candidate_vals:
            continue

        dur = int(t["calibrated_minutes"])
        span_dur = span_dur_by_tid[tid]
        eff_dl = t.get("deadline_at") or t.get("project_deadline")
        dl_min = to_min(repo.from_db(eff_dl)) if eff_dl else None
        prev_start_min = prev_task_starts.get(tid)
        cpm_m = cpm_metrics[tid]

        v0 = candidate_vals[0]
        s = model.new_int_var_from_domain(cp_model.Domain.FromValues(candidate_vals), f"t_s_{c_idx}")
        p = model.new_bool_var(f"t_p_{c_idx}")
        model.add(s == v0).only_enforce_if(~p)
        intervals.append(model.new_optional_interval_var(s, span_dur, s + span_dur, p, f"t_iv_{c_idx}"))
        task_vars[tid] = (s, p, dur)

        # 全區間 4 切片預先查表精力對齊：以 add_allowed_assignments 取代整數除法與 element 約束
        offsets = [0, dur // 3, (2 * dur) // 3, max(0, dur - 1)]
        target_curve = curve_arr_low if t["energy_level"] == "low" else curve_arr
        e_by_val = {
            v: sum(target_curve[min(max_hr, (v + o) // 60)] for o in offsets)
            for v in candidate_vals
        }
        e0 = e_by_val[v0]
        e_vals_domain = sorted(set(e_by_val.values()))
        raw_e = model.new_int_var_from_domain(cp_model.Domain.FromValues(e_vals_domain), f"t_re_{c_idx}")
        model.add_allowed_assignments([s, raw_e], [(v, e_by_val[v]) for v in candidate_vals])

        priority = int(t["priority"])
        wpos_bonus = min(4_000, cpm_m["positional_weight_min"] * 10)
        tf_urgency = max(0, min(2_000, (horizon_end_min - max(0, cpm_m["total_float_min"])) // 4))
        p_weight = (40_000 * priority + wpos_bonus + tf_urgency) * obj_scale

        if t["energy_level"] == "high":
            e_weight = 300 * obj_scale
        elif t["energy_level"] == "medium":
            e_weight = 100 * obj_scale
        else:
            e_weight = 200 * obj_scale

        ds_extra = 1 if cpm_m["downstream_count"] > 0 else 0
        lin_coeff = 2 + ds_extra

        # 利用 ~p => (s == v0 且 raw_e == e0) 恆等式直接線性化目標，省去大值域半具體化輔助變數：
        #   p=0 時 e_weight*(raw_e - e0) + e_weight*e0*p = 0，且 -lin_coeff*(s - v0) - lin_coeff*v0*p = 0
        #   p=1 時精確還原 e_weight*raw_e - lin_coeff*s
        obj_terms.append((p_weight + e_weight * e0 - lin_coeff * v0) * p)
        obj_terms.append(e_weight * (raw_e - e0))
        obj_terms.append(-lin_coeff * (s - v0))

        # 準時達標加權 + 連續遲交懲罰（雙向傳播強化 LP 鬆弛與邊界收斂）
        on_time_var: cp_model.BoolVar | None = None
        late_min_var: cp_model.IntVar | None = None
        ot_w = 0
        if dl_min is not None:
            ot_w = (15_000 * priority + min(2_000, cpm_m["positional_weight_min"] * 5)) * obj_scale
            if candidate_vals[-1] + dur <= dl_min:
                obj_terms.append(ot_w * p)
            elif v0 + dur > dl_min:
                late_ub = max(horizon_end_min, candidate_vals[-1] + dur - dl_min)
                late_min_var = model.new_int_var(0, late_ub, f"t_late_{c_idx}")
                model.add(late_min_var == s + dur - dl_min).only_enforce_if(p)
                model.add(late_min_var == 0).only_enforce_if(~p)
                obj_terms.append(-25 * obj_scale * late_min_var)
            else:
                on_time_var = model.new_bool_var(f"t_ot_{c_idx}")
                model.add(s + dur <= dl_min).only_enforce_if(on_time_var)
                model.add(s + dur > dl_min).only_enforce_if([p, ~on_time_var])
                model.add(on_time_var <= p)
                obj_terms.append(ot_w * on_time_var)

                late_ub = max(horizon_end_min, candidate_vals[-1] + dur - dl_min)
                late_min_var = model.new_int_var(0, late_ub, f"t_late_{c_idx}")
                model.add(late_min_var >= s + dur - dl_min).only_enforce_if(p)
                model.add(late_min_var == 0).only_enforce_if(on_time_var)
                model.add(late_min_var == 0).only_enforce_if(~p)
                obj_terms.append(-25 * obj_scale * late_min_var)

        # 二階段局部干擾重排穩定錨定（未受干擾之既定任務優先維持前次排定時間）
        task_dev_var: cp_model.IntVar | None = None
        stayed_var: cp_model.BoolVar | None = None
        if prev_start_min is not None:
            dev_ub = max(
                horizon_end_min,
                abs(candidate_vals[-1] - prev_start_min),
                abs(v0 - prev_start_min),
            )
            task_dev_var = model.new_int_var(0, dev_ub, f"t_dev_{c_idx}")
            model.add(task_dev_var >= s - prev_start_min).only_enforce_if(p)
            model.add(task_dev_var >= prev_start_min - s).only_enforce_if(p)
            model.add(task_dev_var == 0).only_enforce_if(~p)
            obj_terms.append(-15 * obj_scale * task_dev_var)
            if prev_start_min in candidate_vals:
                stayed_var = model.new_bool_var(f"t_stay_{c_idx}")
                model.add(s == prev_start_min).only_enforce_if(stayed_var)
                model.add(s != prev_start_min).only_enforce_if([p, ~stayed_var])
                model.add(stayed_var <= p)
                obj_terms.append(300 * obj_scale * stayed_var)

        task_hint_meta[tid] = {
            "s": s,
            "p": p,
            "raw_e": raw_e,
            "on_time": on_time_var,
            "late_min": late_min_var,
            "task_dev": task_dev_var,
            "stayed": stayed_var,
            "dur": dur,
            "span_dur": span_dur,
            "dl_min": dl_min,
            "ot_w": ot_w,
            "prev_start_min": prev_start_min,
            "e_by_val": e_by_val,
            "e_weight": e_weight,
            "lin_coeff": lin_coeff,
            "candidate_vals": candidate_vals,
        }

    # 3) PM 多前置 DAG 硬性約束（涵蓋所有前置任務與固定任務區間）
    for t in schedulable_tasks:
        tid = int(t["id"])
        if tid not in task_vars:
            continue
        s_child, p_child, _ = task_vars[tid]
        deps = sorted(_dep_ids_of(t, tasks_by_id), key=lambda d: canon_rank.get(d, 10**9))
        for dep_id in deps:
            if dep_id in fixed_task_spans:
                _, dep_end = fixed_task_spans[dep_id]
                model.add(s_child >= dep_end).only_enforce_if(p_child)
            elif dep_id in task_vars:
                s_dep, p_dep, dur_dep = task_vars[dep_id]
                span_dep = span_dur_by_tid[dep_id]
                model.add(p_child <= p_dep)
                model.add(s_child >= s_dep + dur_dep).only_enforce_if([p_child, p_dep])
                if span_dep > dur_dep:
                    model.add(s_child >= s_dep + span_dep).only_enforce_if([p_child, p_dep])
            elif dep_id in tasks_by_id:
                # 上游任務根本沒有任何可用空檔 → 下游也不可假裝排入
                model.add(p_child == 0)

    # 4) 拓撲貪婪熱啟動（Warm Start Hints，為單執行緒確定性求解提供高品質初始可行解）
    occ_spans: list[tuple[int, int]] = list(fixed_spans)

    def _slot_free(lo_m: int, hi_m: int) -> bool:
        return not any(fs < hi_m and fe > lo_m for fs, fe in occ_spans)

    for s_var, p_var, dev_var, orig, dur, buf, values in ev_hint_specs:
        chosen_ev: int | None = None
        for v in sorted(values, key=lambda x: (abs(x - orig), x)):
            if _slot_free(v - buf, v + dur):
                chosen_ev = v
                break
        if chosen_ev is not None:
            occ_spans.append((chosen_ev - buf, chosen_ev + dur))
            model.add_hint(p_var, 1)
            model.add_hint(s_var, chosen_ev)
            model.add_hint(dev_var, abs(chosen_ev - orig))
        else:
            model.add_hint(p_var, 0)
            model.add_hint(s_var, values[0])
            model.add_hint(dev_var, 0)

    greedy_span_end: dict[int, int] = {tid: en for tid, (_, en) in fixed_task_spans.items()}
    ready_heap: list[tuple[int, int]] = [(canon_rank[tid], tid) for tid, deg in sched_indeg.items() if deg == 0]
    heapq.heapify(ready_heap)
    rem_indeg = dict(sched_indeg)

    while ready_heap:
        _, tid = heapq.heappop(ready_heap)
        for cid in sched_children[tid]:
            rem_indeg[cid] -= 1
            if rem_indeg[cid] == 0:
                heapq.heappush(ready_heap, (canon_rank[cid], cid))

        meta = task_hint_meta.get(tid)
        if meta is None:
            continue

        deps = _dep_ids_of(sched_by_id[tid], tasks_by_id)
        preds_ok = all(d in greedy_span_end for d in deps)
        best_v: int | None = None
        if preds_ok:
            min_s = max([now_min, *(greedy_span_end[d] for d in deps)])
            dur = meta["dur"]
            span_dur = meta["span_dur"]
            dl_min = meta["dl_min"]
            ot_w = meta["ot_w"]
            prev_s = meta["prev_start_min"]
            e_by_val = meta["e_by_val"]
            e_w = meta["e_weight"]
            lin_c = meta["lin_coeff"]
            best_score: int | None = None
            for v in meta["candidate_vals"]:
                if v < min_s or not _slot_free(v, v + span_dur):
                    continue
                sc = e_w * e_by_val[v] - lin_c * v
                if dl_min is not None:
                    if v + dur <= dl_min:
                        sc += ot_w
                    else:
                        sc -= 25 * obj_scale * (v + dur - dl_min)
                if prev_s is not None:
                    sc -= 15 * obj_scale * abs(v - prev_s)
                    if v == prev_s:
                        sc += 300 * obj_scale
                if best_score is None or sc > best_score:
                    best_score = sc
                    best_v = v

        cvals = meta["candidate_vals"]
        if best_v is not None:
            occ_spans.append((best_v, best_v + meta["span_dur"]))
            greedy_span_end[tid] = best_v + meta["span_dur"]
            ev_score = meta["e_by_val"][best_v]
            model.add_hint(meta["p"], 1)
            model.add_hint(meta["s"], best_v)
            model.add_hint(meta["raw_e"], ev_score)
            if meta["on_time"] is not None:
                model.add_hint(meta["on_time"], 1 if best_v + meta["dur"] <= meta["dl_min"] else 0)
            if meta["late_min"] is not None:
                model.add_hint(meta["late_min"], max(0, best_v + meta["dur"] - meta["dl_min"]))
            if meta["task_dev"] is not None:
                model.add_hint(meta["task_dev"], abs(best_v - meta["prev_start_min"]))
            if meta["stayed"] is not None:
                model.add_hint(meta["stayed"], 1 if best_v == meta["prev_start_min"] else 0)
        else:
            v0 = cvals[0]
            model.add_hint(meta["p"], 0)
            model.add_hint(meta["s"], v0)
            model.add_hint(meta["raw_e"], meta["e_by_val"][v0])
            if meta["on_time"] is not None:
                model.add_hint(meta["on_time"], 0)
            if meta["late_min"] is not None:
                model.add_hint(meta["late_min"], 0)
            if meta["task_dev"] is not None:
                model.add_hint(meta["task_dev"], 0)
            if meta["stayed"] is not None:
                model.add_hint(meta["stayed"], 0)

    model.add_no_overlap(intervals)
    if obj_terms:
        model.maximize(sum(obj_terms))

    # Adaptive deterministic work budget: preserve 0.20s for <=30 tasks, scale linearly up to 2.40s for larger DAGs
    if deterministic_time_s is not None:
        det_budget = max(0.05, float(deterministic_time_s))
    elif len(schedulable_tasks) <= 30:
        det_budget = 0.20
    else:
        det_budget = min(2.40, round(0.015 * len(schedulable_tasks), 3))

    solver = cp_model.CpSolver()
    solver.parameters.random_seed = 42
    solver.parameters.num_search_workers = 1
    solver.parameters.cp_model_probing_level = 0
    solver.parameters.max_deterministic_time = det_budget
    solver.parameters.max_time_in_seconds = max(
        float(time_limit_s),
        30.0 if len(schedulable_tasks) > 30 else 10.0,
    )
    if is_large_horizon:
        solver.parameters.max_presolve_iterations = 1
        solver.parameters.relative_gap_limit = 0.002
    else:
        solver.parameters.relative_gap_limit = 0.0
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

    risk_alerts = _collect_cascade_alerts(
        tasks_by_id,
        task_results,
        cpm_metrics=cpm_metrics,
        fixed_spans=fixed_spans,
        now_min=now_min,
        horizon_days=horizon_days,
        day_start_hour=day_start_hour,
        day_end_hour=day_end_hour,
        rec_break_high=rec_break_high,
        to_min=to_min,
    )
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


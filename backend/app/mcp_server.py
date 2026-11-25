"""MCP 入口：Host-LLM-First 零金鑰個人時間管理與 PM 排程核心伺服器。

所有對排程與個人資料的寫入操作都經過 Guard 守門員與確認邊界：
- 讀取類（list_categories, list_events, free_busy, context_sync, list_projects_and_tasks）不外流多餘個人細項
- 行程建立（stage_event_draft -> confirm_event_draft）落實反問缺欄閘門與明確確認後寫入
- 排程執行（solve_schedule_cpsat）全程由 Google OR-Tools CP-SAT + Guard 保證 0 刪除，並自動輸出 .ics

執行方式：
  本機 stdio（Hermes / Antigravity / Claude Code）：
    uv --directory backend run timeagent-mcp
  遠端 Streamable HTTP：
    uv --directory backend run timeagent-mcp --transport streamable-http --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any

import httpx

try:
    from mcp.server.mcpserver import MCPServer  # mcp 2.x
except ImportError:  # pragma: no cover
    from mcp.server.fastmcp import FastMCP as MCPServer  # mcp 1.x

from . import config, context_providers, external, habits, health, pm_planner, privacy, repo, snapshot
from .calendars import ics
from .config import _default_data_dir, settings as _initial_settings
from .db import DEFAULT_CATEGORIES, connect, ensure_default_categories, init_db
from .ingest import service
from .ingest.validate import to_candidate, to_candidates
from .memory.adapters import get_memory_provider
from .memory.lite import LiteMemoryProvider
from .models import Category, Event

settings = _initial_settings

mcp = MCPServer(
    "timeagent",
    instructions=(
        "你是 TimeAgent 個人時間管理與專案排程助理。"
        "所有行程寫入皆須經 stage_event_draft 驗證並由使用者確認後再呼叫 confirm_event_draft；"
        "缺少結束時間或日期時必須先向使用者提問，嚴禁自行猜測；"
        "排程最佳化一律呼叫 solve_schedule_cpsat 由確定性求解器計算。"
    ),
)

_DEFAULT_CATEGORY_MAP = {c["name"]: c for c in DEFAULT_CATEGORIES}

_NULL_LIKE_STRINGS = {"none", "null", "n/a", "nil", "undefined"}

_CATEGORY_ALIASES: dict[str, str] = {
    "醫療": "醫療與重要事項",
    "看病": "醫療與重要事項",
    "回診": "醫療與重要事項",
    "看診": "醫療與重要事項",
    "健康": "醫療與重要事項",
    "medical": "醫療與重要事項",
    "課表": "固定課表與會議",
    "上課": "固定課表與會議",
    "課程": "固定課表與會議",
    "會議": "固定課表與會議",
    "開會": "固定課表與會議",
    "class": "固定課表與會議",
    "meeting": "固定課表與會議",
    "專案": "學習與專案",
    "學習": "學習與專案",
    "讀書": "學習與專案",
    "作業": "學習與專案",
    "project": "學習與專案",
    "study": "學習與專案",
    "生活": "個人與生活",
    "個人": "個人與生活",
    "休閒": "個人與生活",
    "私人": "個人與生活",
    "personal": "個人與生活",
    "life": "個人與生活",
    "上班": "工作",
    "辦公": "工作",
    "work": "工作",
}


def _clean_optional_str(val: str | None) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in _NULL_LIKE_STRINGS:
        return None
    return s


def _settings():
    if settings is not _initial_settings:
        return settings
    return config.settings


def _open_conn() -> sqlite3.Connection:
    cfg = _settings()
    if cfg.db_path != ":memory:":
        Path(cfg.db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(cfg.db_path)
    init_db(conn)
    ensure_default_categories(conn)
    return conn


def _auto_export_ics(conn: sqlite3.Connection) -> str | None:
    cfg = _settings()
    if not cfg.auto_export_ics or cfg.db_path == ":memory:":
        return None
    start = datetime.now(cfg.tz).replace(hour=0, minute=0, second=0, microsecond=0)
    events = repo.load_events(conn, start, start + timedelta(days=30))
    payload = ics.export_ics(events, repo.load_categories(conn), privacy_mode=False)
    out = Path(cfg.db_path).parent / "calendar.ics"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    return str(out)


def _normalize_energy(energy_level: str | None, default: str = "medium") -> str:
    if energy_level is None:
        return default
    val = str(energy_level).strip().lower()
    if val not in ("high", "medium", "low"):
        raise ValueError(f"energy_level 必須為 high、medium 或 low，收到：{energy_level}")
    return val


def _parse_iso(raw: str, tz: tzinfo, field_name: str = "時間") -> datetime:
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name}格式無效，請使用 ISO 8601 格式：{raw}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt


def _resolve_category(
    conn: sqlite3.Connection,
    category_name: str,
    *,
    allow_fallback: bool = False,
) -> tuple[int, str]:
    name = (category_name or "").strip()
    if name:
        for candidate in (name, _CATEGORY_ALIASES.get(name.lower())):
            if not candidate:
                continue
            row = conn.execute("SELECT id, name FROM category WHERE name = ?", (candidate,)).fetchone()
            if row:
                return int(row["id"]), str(row["name"])
            if candidate in _DEFAULT_CATEGORY_MAP:
                spec = _DEFAULT_CATEGORY_MAP[candidate]
                with conn:
                    conn.execute(
                        """INSERT OR IGNORE INTO category (name, color, pinned, allow_reschedule, created_at)
                           VALUES (?, ?, ?, ?, ?)""",
                        (spec["name"], spec["color"], int(spec["pinned"]), int(spec["allow_reschedule"]), repo.to_db(repo.now_utc())),
                    )
                row = conn.execute("SELECT id, name FROM category WHERE name = ?", (candidate,)).fetchone()
                if row:
                    return int(row["id"]), str(row["name"])

    if allow_fallback:
        fallback_row = conn.execute("SELECT id, name FROM category WHERE name = '個人與生活'").fetchone()
        if fallback_row:
            return int(fallback_row["id"]), str(fallback_row["name"])
        first_row = conn.execute("SELECT id, name FROM category ORDER BY id LIMIT 1").fetchone()
        if first_row:
            return int(first_row["id"]), str(first_row["name"])

    available = [r["name"] for r in conn.execute("SELECT name FROM category ORDER BY id").fetchall()]
    raise ValueError(f"找不到分類「{category_name}」，目前可用分類：{', '.join(available)}")


_WEEKDAYS = "一二三四五六日"


def _local_dt_pair(iso_or_dt: str | datetime | None, tz: tzinfo) -> tuple[str | None, str | None]:
    if not iso_or_dt:
        return None, None
    dt = repo.from_db(iso_or_dt) if isinstance(iso_or_dt, str) else iso_or_dt
    local_dt = dt.astimezone(tz)
    return f"{local_dt:%Y-%m-%d %H:%M} (週{_WEEKDAYS[local_dt.weekday()]})", local_dt.isoformat()


def _enrich_solve_result_tz(res: dict[str, Any], tz: tzinfo, tz_name: str) -> dict[str, Any]:
    """補充本地時區顯示欄位（start_local / end_local / start_iso），避免宿主 LLM 心算 UTC 跨日出錯。"""
    moves_out = []
    for m in res.get("moves") or []:
        os_loc, os_iso = _local_dt_pair(m.get("old_start"), tz)
        oe_loc, oe_iso = _local_dt_pair(m.get("old_end"), tz)
        ns_loc, ns_iso = _local_dt_pair(m.get("new_start"), tz)
        ne_loc, ne_iso = _local_dt_pair(m.get("new_end"), tz)
        moves_out.append(
            m
            | {
                "old_start_local": os_loc,
                "old_end_local": oe_loc,
                "new_start_local": ns_loc,
                "new_end_local": ne_loc,
                "old_start_iso": os_iso,
                "old_end_iso": oe_iso,
                "new_start_iso": ns_iso,
                "new_end_iso": ne_iso,
            }
        )

    tasks_out = []
    for t in res.get("scheduled_tasks") or []:
        s_loc, s_iso = _local_dt_pair(t.get("start_at"), tz)
        e_loc, e_iso = _local_dt_pair(t.get("end_at"), tz)
        tasks_out.append(
            t | {"start_local": s_loc, "end_local": e_loc, "start_iso": s_iso, "end_iso": e_iso}
        )

    events_out = []
    for ev in res.get("after_events") or []:
        s_loc, s_iso = _local_dt_pair(ev.get("start_at"), tz)
        e_loc, e_iso = _local_dt_pair(ev.get("end_at"), tz)
        events_out.append(
            ev | {"start_local": s_loc, "end_local": e_loc, "start_iso": s_iso, "end_iso": e_iso}
        )

    return res | {
        "timezone": tz_name,
        "moves": moves_out,
        "scheduled_tasks": tasks_out,
        "after_events": events_out,
    }


def _load_energy_map(conn: sqlite3.Connection) -> dict[int, str]:
    rows = conn.execute("SELECT event_id, energy_level FROM event_meta").fetchall()
    return {int(r["event_id"]): str(r["energy_level"]) for r in rows}


def _format_event(ev: Event, cats: dict[int, Category], energy_map: dict[int, str], tz: tzinfo) -> dict[str, Any]:
    st_local = ev.start_at.astimezone(tz)
    en_local = ev.end_at.astimezone(tz)
    return {
        "id": ev.id,
        "title": ev.title,
        "category": cats[ev.category_id].name if ev.category_id in cats else "未分類",
        "location": ev.location,
        "start_local": f"{st_local:%Y-%m-%d %H:%M} (週{_WEEKDAYS[st_local.weekday()]})",
        "end_local": f"{en_local:%Y-%m-%d %H:%M} (週{_WEEKDAYS[en_local.weekday()]})",
        "start_iso": st_local.isoformat(),
        "end_iso": en_local.isoformat(),
        "pinned": bool(ev.pinned),
        "status": ev.status,
        "energy_level": energy_map.get(ev.id, "medium"),
    }


def _detect_chronotype(text: str) -> str:
    raw = text or ""
    lower = raw.lower()
    if "balanced" in lower or "均衡" in raw:
        return "balanced"
    if "night" in lower or any(k in raw for k in ("夜貓", "夜型", "晚型", "熬夜", "深夜", "晚睡", "夜間")):
        return "night"
    if "morning" in lower or any(k in raw for k in ("早鳥", "晨型", "早型", "清晨", "上午", "早起")):
        return "morning"
    if "早上" in raw and not any(neg in raw for neg in ("起不來", "沒精神", "精神差")):
        return "morning"
    if "晚上" in raw and not any(neg in raw for neg in ("不工作", "休息", "不排")):
        return "night"
    return "balanced"


@mcp.tool()
def list_categories() -> list[dict[str, Any]]:
    """列出目前所有行程分類（含顏色、是否整類釘選、是否允許重排）。[list calendar categories]"""
    conn = _open_conn()
    try:
        return ensure_default_categories(conn)
    finally:
        conn.close()


@mcp.tool()
def list_events(
    days: int = 7,
    category: str | None = None,
    include_past_hours: int = 0,
) -> dict[str, Any]:
    """查詢指定天數內的行程清單，時間已轉換為使用者本地時區。[list calendar events schedule agenda this week]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        now = datetime.now(cfg.tz)
        start = now - timedelta(hours=max(0, int(include_past_hours)))
        end = now + timedelta(days=max(1, int(days)))
        events = repo.load_events(conn, start, end)
        cats = repo.load_categories(conn)
        energy_map = _load_energy_map(conn)

        cat_filter = _clean_optional_str(category)
        if cat_filter and cat_filter not in {c.name for c in cats.values()}:
            cat_filter = _CATEGORY_ALIASES.get(cat_filter.lower(), cat_filter)
        formatted = []
        for ev in events:
            item = _format_event(ev, cats, energy_map, cfg.tz)
            if cat_filter and item["category"] != cat_filter:
                continue
            formatted.append(item)

        return {
            "events": formatted,
            "count": len(formatted),
            "window": {
                "start_iso": start.isoformat(),
                "end_iso": end.isoformat(),
                "timezone": cfg.timezone,
                "today": now.strftime("%Y-%m-%d"),
                "now_local": _local_dt_pair(now, cfg.tz)[0],
                "days": days,
                "include_past_hours": include_past_hours,
                "category": cat_filter,
            },
        }
    finally:
        conn.close()


@mcp.tool()
def free_busy(days: int = 7) -> str:
    """未來幾天的空／忙清單（不含任何行程名稱），可以直接轉給問你有沒有空的人。[free busy availability open slots]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        start = datetime.now(cfg.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=days))
        slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), start, days, cfg.slot_minutes)
        return privacy.format_free_busy(slots, cfg.tz)
    finally:
        conn.close()


@mcp.tool()
def stage_event_draft(
    title: str,
    date: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    category: str = "個人與生活",
    location: str | None = None,
    pinned: bool = False,
    energy_level: str = "medium",
) -> dict[str, Any]:
    """零金鑰結構化行程草稿驗證閘門：缺少日期/開始/結束時間時回傳 needs_info 問題，完整才回傳 draft 供使用者確認。[stage add create event draft]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        norm_energy = _normalize_energy(energy_level)
        _, cat_name = _resolve_category(conn, _clean_optional_str(category) or "個人與生活")
        clean_date = _clean_optional_str(date)
        clean_start = _clean_optional_str(start_time)
        clean_end = _clean_optional_str(end_time)
        clean_loc = _clean_optional_str(location)
        draft = {
            "title": title,
            "date": clean_date,
            "start_time": clean_start,
            "end_time": clean_end,
            "location": clean_loc,
            "category_guess": cat_name,
            "confidence": 1.0,
            "pinned": bool(pinned),
            "energy_level": norm_energy,
        }
        cand = to_candidate(draft, cfg.tz)
        cand_dict = {
            "title": cand.title,
            "date": clean_date,
            "start_time": clean_start,
            "end_time": clean_end,
            "start_iso": cand.start_at.astimezone(cfg.tz).isoformat() if cand.start_at else None,
            "end_iso": cand.end_at.astimezone(cfg.tz).isoformat() if cand.end_at else None,
            "category": cand.category,
            "location": cand.location,
            "pinned": bool(pinned),
            "energy_level": norm_energy,
            "ready": cand.ready,
            "question": cand.question,
        }
        status = "needs_info" if cand.question is not None else "draft"
        with conn:
            job_id = int(
                conn.execute(
                    """INSERT INTO ingest_job (input_kind, model_id, status, result_json, question, latency_ms, created_at)
                       VALUES ('text', NULL, ?, ?, ?, 0, ?)""",
                    (
                        status,
                        json.dumps([draft], ensure_ascii=False),
                        cand.question,
                        repo.to_db(repo.now_utc()),
                    ),
                ).lastrowid
            )

        if cand.question is not None:
            return {
                "job_id": job_id,
                "status": "needs_info",
                "ready": False,
                "question": cand.question,
                "candidate": cand_dict,
            }

        return {
            "job_id": job_id,
            "status": "draft",
            "ready": True,
            "candidate": cand_dict,
            "next_step": "請向使用者呈現確認資訊，使用者同意後呼叫 confirm_event_draft(job_id)。",
        }
    finally:
        conn.close()


@mcp.tool()
def confirm_event_draft(job_id: int) -> dict[str, Any]:
    """確認並正式寫入已通過檢查的行程草稿（必須先取得使用者同意），並自動匯出 calendar.ics。[confirm save staged event draft]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        row = conn.execute("SELECT * FROM ingest_job WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise KeyError(f"找不到草稿 #{job_id}")
        if row["status"] == "confirmed":
            raise ValueError(f"草稿 #{job_id} 已經確認建立過了")
        if row["status"] == "rejected":
            raise ValueError(f"草稿 #{job_id} 已被取消，無法確認")
        if row["status"] != "draft":
            raise ValueError(row["question"] or f"草稿 #{job_id} 狀態為 {row['status']}，尚未齊全，請先透過 stage_event_draft 補齊欄位")

        drafts = json.loads(row["result_json"] or "[]")
        candidates = to_candidates(drafts, cfg.tz)
        if not candidates or any(not c.ready or not c.start_at or not c.end_at for c in candidates):
            raise ValueError(f"草稿 #{job_id} 缺少有效開始或結束時間，無法建立")

        created_ids: list[int] = []
        with conn:
            for draft, cand in zip(drafts, candidates):
                cid, _ = _resolve_category(conn, cand.category, allow_fallback=True)
                ev_pinned = bool(draft.get("pinned", False))
                ev_energy = _normalize_energy(draft.get("energy_level"), default="medium")
                eid = repo.insert_event(
                    conn,
                    category_id=cid,
                    title=cand.title,
                    start_at=cand.start_at,
                    end_at=cand.end_at,
                    location=cand.location,
                    pinned=ev_pinned,
                    ingest_job_id=job_id,
                )
                conn.execute(
                    """INSERT INTO event_meta (event_id, energy_level, is_outdoor)
                       VALUES (?, ?, 0)
                       ON CONFLICT(event_id) DO UPDATE SET energy_level = excluded.energy_level""",
                    (eid, ev_energy),
                )
                created_ids.append(eid)
            conn.execute("UPDATE ingest_job SET status = 'confirmed' WHERE id = ?", (job_id,))

        cats = repo.load_categories(conn)
        energy_map = _load_energy_map(conn)
        created_events = [
            _format_event(ev, cats, energy_map, cfg.tz)
            for ev in repo.load_events(conn)
            if ev.id in set(created_ids)
        ]
        ics_path = _auto_export_ics(conn)
        first = created_events[0]
        return {
            "job_id": job_id,
            "status": "confirmed",
            "event_id": first["id"],
            "title": first["title"],
            "category": first["category"],
            "start_local": first["start_local"],
            "end_local": first["end_local"],
            "start_iso": first["start_iso"],
            "end_iso": first["end_iso"],
            "location": first["location"],
            "pinned": first["pinned"],
            "energy_level": first["energy_level"],
            "events": created_events,
            "ics_path": ics_path,
        }
    finally:
        conn.close()


@mcp.tool()
def draft_event(text: str) -> dict[str, Any]:
    """將自然語言轉成行程草稿（相容舊介面；零金鑰插件模式時引導使用 stage_event_draft）。"""
    conn = _open_conn()
    try:
        result = service.create_job(conn, "text", text=text)
        return result | {"next_step": "請向使用者確認後呼叫 confirm_event_draft(job_id) 或確認 API 建立。"}
    except RuntimeError:
        return {
            "status": "use_stage_event_draft",
            "ready": False,
            "message": "目前為零金鑰插件模式，請由宿主 Agent 直接解析文字欄位後呼叫 stage_event_draft(...)。",
        }
    finally:
        conn.close()


@mcp.tool()
def update_event(
    event_id: int,
    title: str | None = None,
    start_iso: str | None = None,
    end_iso: str | None = None,
    location: str | None = None,
    category: str | None = None,
    pinned: bool | None = None,
    energy_level: str | None = None,
) -> dict[str, Any]:
    """修改既有行程的標題、時間、地點、分類、釘選狀態或精力需求，並同步更新 calendar.ics。[update edit modify calendar event]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        row = conn.execute("SELECT * FROM event WHERE id = ?", (event_id,)).fetchone()
        if not row:
            raise KeyError(f"找不到行程 #{event_id}")

        clean_title = _clean_optional_str(title)
        new_title = clean_title if clean_title is not None else row["title"]

        clean_start_iso = _clean_optional_str(start_iso)
        clean_end_iso = _clean_optional_str(end_iso)
        new_start = _parse_iso(clean_start_iso, cfg.tz, "開始時間") if clean_start_iso is not None else repo.from_db(row["start_at"])
        new_end = _parse_iso(clean_end_iso, cfg.tz, "結束時間") if clean_end_iso is not None else repo.from_db(row["end_at"])
        if new_end <= new_start:
            raise ValueError("結束時間必須晚於開始時間")

        clean_loc = _clean_optional_str(location)
        new_location = clean_loc if clean_loc is not None else row["location"]

        clean_cat = _clean_optional_str(category)
        if clean_cat is not None:
            new_category_id, _ = _resolve_category(conn, clean_cat)
        else:
            new_category_id = int(row["category_id"])

        new_pinned = int(pinned) if pinned is not None else int(row["pinned"])
        new_status = "active" if (clean_start_iso is not None or clean_end_iso is not None) else row["status"]
        clean_energy = _clean_optional_str(energy_level)
        norm_energy = _normalize_energy(clean_energy) if clean_energy is not None else None

        with conn:
            conn.execute(
                """UPDATE event
                   SET category_id = ?, title = ?, location = ?, start_at = ?, end_at = ?,
                       pinned = ?, status = ?, updated_at = ?
                   WHERE id = ?""",
                (
                    new_category_id,
                    new_title,
                    new_location,
                    repo.to_db(new_start),
                    repo.to_db(new_end),
                    new_pinned,
                    new_status,
                    repo.to_db(repo.now_utc()),
                    event_id,
                ),
            )
            if norm_energy is not None:
                conn.execute(
                    """INSERT INTO event_meta (event_id, energy_level, is_outdoor)
                       VALUES (?, ?, 0)
                       ON CONFLICT(event_id) DO UPDATE SET energy_level = excluded.energy_level""",
                    (event_id, norm_energy),
                )

        cats = repo.load_categories(conn)
        energy_map = _load_energy_map(conn)
        updated_ev = next(e for e in repo.load_events(conn) if e.id == event_id)
        ics_path = _auto_export_ics(conn)
        return _format_event(updated_ev, cats, energy_map, cfg.tz) | {"updated": True, "ics_path": ics_path}
    finally:
        conn.close()


@mcp.tool()
def delete_event(event_id: int) -> dict[str, Any]:
    """依使用者明確指示刪除指定行程（系統重排絕不會主動呼叫此工具），並更新 calendar.ics。[delete remove calendar event]"""
    conn = _open_conn()
    try:
        row = conn.execute("SELECT id, title FROM event WHERE id = ?", (event_id,)).fetchone()
        if not row:
            raise KeyError(f"找不到行程 #{event_id}")
        with conn:
            conn.execute("DELETE FROM event WHERE id = ?", (event_id,))
        ics_path = _auto_export_ics(conn)
        return {"deleted": event_id, "title": str(row["title"]), "ics_path": ics_path}
    finally:
        conn.close()


@mcp.tool()
def pin_event(event_id: int, pinned: bool = True) -> dict[str, Any]:
    """釘選或取消釘選行程；釘選後的行程在 CP-SAT 動態重排時絕對不會被移動。[pin lock unpin calendar event]"""
    conn = _open_conn()
    try:
        row = conn.execute("SELECT id, title FROM event WHERE id = ?", (event_id,)).fetchone()
        if not row:
            raise KeyError(f"找不到行程 #{event_id}")
        with conn:
            conn.execute(
                "UPDATE event SET pinned = ?, updated_at = ? WHERE id = ?",
                (int(bool(pinned)), repo.to_db(repo.now_utc()), event_id),
            )
        ics_path = _auto_export_ics(conn)
        return {"event_id": event_id, "title": str(row["title"]), "pinned": bool(pinned), "ics_path": ics_path}
    finally:
        conn.close()


@mcp.tool()
def manage_todos(
    action: str = "list",
    title: str | None = None,
    category: str = "個人與生活",
    remind_iso: str | None = None,
    todo_id: int | None = None,
    done: bool | None = None,
) -> dict[str, Any]:
    """管理不佔行事曆時段的待辦事項（支援 list / add / update / complete / delete）。[manage todos checklist reminders]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        act = (action or "list").strip().lower()

        if act == "list":
            rows = conn.execute(
                """SELECT t.*, c.name AS category_name
                   FROM todo t
                   JOIN category c ON t.category_id = c.id
                   ORDER BY t.done, t.id DESC"""
            ).fetchall()
            items = []
            for r in rows:
                rem_dt = repo.from_db(r["remind_at"]).astimezone(cfg.tz) if r["remind_at"] else None
                items.append(
                    {
                        "id": int(r["id"]),
                        "title": str(r["title"]),
                        "category": str(r["category_name"]),
                        "done": bool(r["done"]),
                        "remind_local": rem_dt.strftime("%Y-%m-%d %H:%M") if rem_dt else None,
                        "remind_iso": rem_dt.isoformat() if rem_dt else None,
                    }
                )
            return {"action": "list", "todos": items, "count": len(items)}

        if act in ("add", "create"):
            clean_title = (title or "").strip()
            if not clean_title:
                raise ValueError("新增待辦時必須提供有效的 title")
            cid, cat_name = _resolve_category(conn, category)
            rem_dt = _parse_iso(remind_iso, cfg.tz, "提醒時間") if (remind_iso and remind_iso.strip()) else None
            with conn:
                tid = repo.insert_todo(conn, category_id=cid, title=clean_title, remind_at=rem_dt)
            return {
                "action": "add",
                "todo_id": tid,
                "title": clean_title,
                "category": cat_name,
                "done": False,
                "remind_iso": rem_dt.astimezone(cfg.tz).isoformat() if rem_dt else None,
            }

        if act in ("update", "complete", "done", "toggle"):
            if todo_id is None:
                raise ValueError("更新待辦時必須提供 todo_id")
            row = conn.execute("SELECT * FROM todo WHERE id = ?", (todo_id,)).fetchone()
            if not row:
                raise KeyError(f"找不到待辦 #{todo_id}")
            new_title = title.strip() if (title is not None and title.strip()) else str(row["title"])
            if act in ("complete", "done") and done is None:
                new_done = 1
            elif act == "toggle" and done is None:
                new_done = 0 if row["done"] else 1
            elif done is not None:
                new_done = int(bool(done))
            else:
                new_done = int(row["done"])

            if remind_iso is not None:
                new_remind_str = (
                    repo.to_db(_parse_iso(remind_iso, cfg.tz, "提醒時間"))
                    if remind_iso.strip()
                    else None
                )
            else:
                new_remind_str = row["remind_at"]

            with conn:
                conn.execute(
                    "UPDATE todo SET title = ?, done = ?, remind_at = ? WHERE id = ?",
                    (new_title, new_done, new_remind_str, todo_id),
                )
            rem_dt = repo.from_db(new_remind_str).astimezone(cfg.tz) if new_remind_str else None
            return {
                "action": act,
                "todo_id": todo_id,
                "title": new_title,
                "done": bool(new_done),
                "remind_iso": rem_dt.isoformat() if rem_dt else None,
            }

        if act in ("delete", "remove"):
            if todo_id is None:
                raise ValueError("刪除待辦時必須提供 todo_id")
            row = conn.execute("SELECT id, title FROM todo WHERE id = ?", (todo_id,)).fetchone()
            if not row:
                raise KeyError(f"找不到待辦 #{todo_id}")
            with conn:
                conn.execute("DELETE FROM todo WHERE id = ?", (todo_id,))
            return {"action": "delete", "deleted": todo_id, "title": str(row["title"])}

        raise ValueError(f"不支援的 action：{action}，可用操作為 list, add, update, complete, delete")
    finally:
        conn.close()


@mcp.tool()
def import_ics(
    source: str,
    category: str = "固定課表與會議",
    days_ahead: int = 30,
    days_back: int = 1,
) -> dict[str, Any]:
    """從本機 .ics 檔案或 http/https/webcal 訂閱網址匯入行程（重複匯入會去重更新）。[import ics calendar file url]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        src = (source or "").strip()
        if not src:
            raise ValueError("source 不可為空，請提供 .ics 檔案路徑或訂閱網址")

        cid, cat_name = _resolve_category(conn, category)
        if src.startswith(("http://", "https://", "webcal://")):
            url = "https://" + src[len("webcal://"):] if src.startswith("webcal://") else src
            resp = httpx.get(url, timeout=15.0, follow_redirects=True)
            resp.raise_for_status()
            raw_bytes = resp.content
            kind = "ics_url"
            source_name = url
        else:
            local_path = Path(src).expanduser().resolve()
            if not local_path.is_file():
                raise FileNotFoundError(f"找不到 ICS 檔案：{local_path}")
            raw_bytes = local_path.read_bytes()
            kind = "ics_file"
            source_name = str(local_path)

        existing = conn.execute(
            "SELECT id FROM calendar_source WHERE kind = ? AND name = ?",
            (kind, source_name),
        ).fetchone()
        with conn:
            if existing:
                source_id = int(existing["id"])
                conn.execute(
                    "UPDATE calendar_source SET default_category_id = ? WHERE id = ?",
                    (cid, source_id),
                )
            else:
                source_id = int(
                    conn.execute(
                        """INSERT INTO calendar_source (kind, name, default_category_id, last_status)
                           VALUES (?, ?, ?, 'never')""",
                        (kind, source_name, cid),
                    ).lastrowid
                )

        now = datetime.now(cfg.tz)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = today_start - timedelta(days=max(0, int(days_back)))
        end = today_start + timedelta(days=max(1, int(days_ahead)))
        try:
            items, skipped_all_day = ics.parse(raw_bytes, start, end, cfg.tz)
        except Exception as exc:
            with conn:
                conn.execute(
                    "UPDATE calendar_source SET last_sync_at = ?, last_status = 'error' WHERE id = ?",
                    (repo.to_db(now), source_id),
                )
            raise ValueError(f"解析 ICS 內容失敗：{exc}") from exc

        imported_count = ics.upsert(conn, source_id, cid, items)
        with conn:
            conn.execute(
                "UPDATE calendar_source SET last_sync_at = ?, last_status = 'ok' WHERE id = ?",
                (repo.to_db(now), source_id),
            )
        ics_path = _auto_export_ics(conn)
        return {
            "source_id": source_id,
            "kind": kind,
            "source": source_name,
            "category": cat_name,
            "imported_count": imported_count,
            "skipped_all_day": skipped_all_day,
            "window_days_back": days_back,
            "window_days_ahead": days_ahead,
            "ics_path": ics_path,
        }
    finally:
        conn.close()


@mcp.tool()
def export_ics_file(
    output_path: str | None = None,
    days: int = 30,
    privacy_mode: bool = False,
) -> dict[str, Any]:
    """將排程結果匯出成標準 .ics 行事曆檔，可直接訂閱或匯入 Apple／Google 行事曆。[export ics calendar file]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        start = datetime.now(cfg.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=max(1, int(days))))
        payload = ics.export_ics(events, repo.load_categories(conn), privacy_mode=privacy_mode)
        if output_path and output_path.strip():
            out = Path(output_path).expanduser()
        elif cfg.db_path != ":memory:":
            out = Path(cfg.db_path).parent / "calendar.ics"
        else:
            out = _default_data_dir() / "calendar.ics"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        return {"output_path": str(out), "events_count": len(events), "privacy_mode": privacy_mode}
    finally:
        conn.close()


@mcp.tool()
def list_projects_and_tasks() -> list[dict[str, Any]]:
    """列出目前所有專案與 WBS 子任務（含工時、精力需求、前置相依性、狀態與本地時區排定時段）。[list projects wbs subtasks]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        projects = pm_planner.list_projects_with_tasks(conn)
        for p in projects:
            dl_loc, dl_iso = _local_dt_pair(p.get("deadline_at"), cfg.tz)
            p["deadline_local"] = dl_loc
            p["deadline_iso"] = dl_iso
            for t in p.get("tasks") or []:
                s_loc, s_iso = _local_dt_pair(t.get("scheduled_start"), cfg.tz)
                e_loc, e_iso = _local_dt_pair(t.get("scheduled_end"), cfg.tz)
                tdl_loc, tdl_iso = _local_dt_pair(t.get("deadline_at"), cfg.tz)
                t["scheduled_start_local"] = s_loc
                t["scheduled_end_local"] = e_loc
                t["scheduled_start_iso"] = s_iso
                t["scheduled_end_iso"] = e_iso
                t["deadline_local"] = tdl_loc
                t["deadline_iso"] = tdl_iso
        return projects
    finally:
        conn.close()


@mcp.tool()
def create_project_wbs(
    project_name: str,
    goal_text: str = "",
    deadline_iso: str | None = None,
    tasks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """建立專案並寫入具先後依賴（DAG）與精力標註的 WBS 子任務（優先支援宿主 Agent 傳入結構化 tasks 陣列）。[create project wbs subtasks dag]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        clean_name = (project_name or "").strip()
        if not clean_name:
            raise ValueError("project_name 不可為空")
        now = datetime.now(cfg.tz)
        clean_dl = _clean_optional_str(deadline_iso)
        dl = _parse_iso(clean_dl, cfg.tz, "專案截止時間") if clean_dl else None
        pid = pm_planner.create_project(conn, clean_name, description=goal_text, deadline_at=dl)
        try:
            if tasks is not None:
                structured_tasks = pm_planner.create_structured_wbs(conn, pid, tasks, cfg.tz, now)
                tids = [int(t["task_id"]) for t in structured_tasks]
            else:
                tids = pm_planner.decompose_goal_to_wbs(conn, pid, goal_text or clean_name, cfg.tz, now)
                structured_tasks = None
        except Exception:
            with conn:
                conn.execute("DELETE FROM project WHERE id = ?", (pid,))
            raise

        habit = habits.compute_habit_profile(conn)
        all_projects = pm_planner.list_projects_with_tasks(conn)
        task_rows = (
            structured_tasks
            if structured_tasks is not None
            else next((p["tasks"] for p in all_projects if int(p["id"]) == pid), [])
        )
        return {
            "project_id": pid,
            "project_name": clean_name,
            "task_ids": tids,
            "tasks": task_rows,
            "applied_duration_multiplier": habit["duration_multiplier"],
            "projects": all_projects,
        }
    finally:
        conn.close()


@mcp.tool()
def complete_project_task(task_id: int, actual_minutes: int | None = None) -> dict[str, Any]:
    """將專案子任務標記為完成，並依實際耗時更新個人習慣工時校準係數（只產建議，不擅改未完成任務設定）。[complete finish project task actual minutes]"""
    conn = _open_conn()
    try:
        row = conn.execute("SELECT * FROM project_task WHERE id = ?", (task_id,)).fetchone()
        if not row:
            raise KeyError(f"找不到專案任務 #{task_id}")
        if actual_minutes is not None:
            if isinstance(actual_minutes, bool) or int(actual_minutes) <= 0:
                raise ValueError("actual_minutes 必須為大於 0 的整數分鐘數")
            new_actual = int(actual_minutes)
        else:
            new_actual = row["actual_minutes"]

        with conn:
            conn.execute(
                "UPDATE project_task SET status = 'done', actual_minutes = ? WHERE id = ?",
                (new_actual, task_id),
            )

        habit_distilled = (
            habits.distill_habits_to_memory(conn, create_suggestion=True)
            if actual_minutes is not None
            else None
        )
        return {
            "task_id": task_id,
            "title": str(row["title"]),
            "status": "done",
            "estimated_minutes": int(row["estimated_minutes"]),
            "actual_minutes": new_actual,
            "habit_distilled": habit_distilled,
        }
    finally:
        conn.close()


@mcp.tool()
def solve_schedule_cpsat(horizon_days: int = 3, apply: bool = True) -> dict[str, Any]:
    """執行確定性情境感知 CP-SAT 排程：融合天氣、Google 路況、健康精力、習慣工時與 PM 相依任務，保證 0 刪除並產生連鎖風險預警與本地時區時段。[solve schedule cpsat optimize reschedule]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        now = datetime.now(cfg.tz)
        ctx = external.latest_context(conn, now)
        res = pm_planner.solve_unified_schedule(
            conn,
            cfg.tz,
            now,
            ctx,
            horizon_days=horizon_days,
            apply=apply,
        )
        ics_path = _auto_export_ics(conn) if apply else None
        enriched = _enrich_solve_result_tz(res, cfg.tz, cfg.timezone)
        return enriched | {"ics_path": ics_path}
    finally:
        conn.close()


@mcp.tool()
def list_snapshots(limit: int = 10) -> list[dict[str, Any]]:
    """列出最近的 Git 式排程快照（可供 snapshot_restore 一鍵回復）。[list schedule snapshots history]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        capped = max(1, min(100, int(limit)))
        rows = conn.execute(
            "SELECT id, parent_id, kind, message, restored_from, created_at FROM snapshot ORDER BY id DESC LIMIT ?",
            (capped,),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            c_loc, c_iso = _local_dt_pair(item.get("created_at"), cfg.tz)
            item["created_local"] = c_loc
            item["created_iso"] = c_iso
            out.append(item)
        return out
    finally:
        conn.close()


@mcp.tool()
def snapshot_restore(snapshot_id: int) -> dict[str, Any]:
    """將行程恢復到指定 Git 式快照版本（不刪除快照後新增的行程，並回傳 undo_to 可隨時撤銷）。[restore rollback undo schedule snapshot]"""
    conn = _open_conn()
    try:
        res = snapshot.restore(conn, snapshot_id)
        ics_path = _auto_export_ics(conn)
        return res | {"ics_path": ics_path}
    finally:
        conn.close()


@mcp.tool()
def context_sync(
    sync_external: bool = False,
    sleep_hours: float | None = None,
    subjective_energy: int | None = None,
) -> dict[str, Any]:
    """取得或更新目前天氣、路況、健康精力曲線與習慣係數（支援口頭回報 sleep_hours 與 subjective_energy）。[sync context weather traffic health sleep energy]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        now = datetime.now(cfg.tz)
        recorded_health = None
        if sleep_hours is not None or subjective_energy is not None:
            raw_health: dict[str, Any] = {
                "source_device": "agent_checkin",
                "recorded_at": now.isoformat(),
            }
            if sleep_hours is not None:
                raw_health["sleep_hours"] = float(sleep_hours)
            if subjective_energy is not None:
                subj = int(subjective_energy)
                if not (1 <= subj <= 5):
                    raise ValueError("subjective_energy 必須為 1 到 5 之間的整數")
                raw_health["subjective_energy"] = subj
            recorded_health = health.normalize_health_payload(raw_health)
            external.record_payload(conn, "health", recorded_health, now, status="ok")

        sync_result = context_providers.sync_external_sources(conn, cfg, now) if sync_external else None
        ctx = external.latest_context(conn, now)
        habit = habits.compute_habit_profile(conn)
        ec = health.compile_energy_curve(ctx.get("health"), chronotype=habit["chronotype"])
        return {
            "synced": sync_result,
            "recorded_health": recorded_health,
            "context": ctx,
            "energy_curve": ec,
            "habit_profile": habit,
        }
    finally:
        conn.close()


@mcp.tool()
def memory_recall_and_save(
    action: str = "recall",
    query_or_content: str = "",
    namespace: str = "preferences",
    key: str = "note",
) -> dict[str, Any]:
    """存取可插拔記憶系統（recall 查詢偏好與習慣；save 儲存使用者作息偏好或專案脈絡）。[memory recall save preferences habits chronotype]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        if cfg is not config.settings and cfg.memory_provider == "lite":
            provider = LiteMemoryProvider(conn, cfg.memory_dir)
        else:
            provider = get_memory_provider(conn)
        if action == "save":
            metadata = None
            if namespace == "preferences" and key == "chronotype":
                metadata = {"chronotype": _detect_chronotype(query_or_content)}
            item = provider.remember(namespace, key, query_or_content, metadata=metadata)
            return {
                "provider": provider.name,
                "saved": {
                    "namespace": item.namespace,
                    "key": item.key,
                    "content": item.content,
                    "metadata": item.metadata,
                    "updated_at": item.updated_at,
                },
            }
        hits = provider.recall(query_or_content, namespace=namespace if namespace != "all" else None)
        return {
            "provider": provider.name,
            "items": [
                {
                    "namespace": h.namespace,
                    "key": h.key,
                    "content": h.content,
                    "metadata": h.metadata,
                    "updated_at": h.updated_at,
                }
                for h in hits
            ],
        }
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TimeAgent MCP Server")
    parser.add_argument("--transport", default="stdio", choices=["stdio", "streamable-http", "sse"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

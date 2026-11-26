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
import re
import sqlite3
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Annotated, Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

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


_ZH_NUM_MAP: dict[str, int] = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "兩": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "十一": 11,
    "十二": 12,
    "十三": 13,
    "十四": 14,
    "十五": 15,
    "十六": 16,
    "十七": 17,
    "十八": 18,
    "十九": 19,
    "二十": 20,
    "二十一": 21,
    "二十二": 22,
    "二十三": 23,
    "二十四": 24,
}

_HHMM_RANGE_RE = re.compile(
    r"\b\d{1,2}:\d{2}\s*(?:[-~～—–]|to\b|until\b|到|至)\s*\d{1,2}:\d{2}\b",
    re.IGNORECASE,
)
_HOUR_DASH_RANGE_RE = re.compile(
    r"(?:\d{1,2}|[零〇一二兩三四五六七八九十]{1,3})\s*(?:點|時|:\d{2}|am|pm)?\s*"
    r"(?:[-~～—–]|至)\s*(?:今天|明天|後天|早上|上午|中午|下午|傍晚|晚上|凌晨)?\s*"
    r"(?:\d{1,2}|[零〇一二兩三四五六七八九十]{1,3})\s*(?:點|時|:\d{2}|\s*(?:am|pm)\b)",
    re.IGNORECASE,
)
_CONNECTOR_TO_TIME_RE = re.compile(
    r"(?:到|至|~|～|—|–|\bto\b|\buntil\b)\s*"
    r"(?:今天|明天|後天|早上|上午|中午|下午|傍晚|晚上|凌晨)?\s*"
    r"(?:(?:\d{1,2}|[零〇一二兩三四五六七八九十]{1,3})\s*(?:點|時|:\d{2})|\d{1,2}\s*(?:am|pm)\b|中午|午夜)",
    re.IGNORECASE,
)
_DURATION_EVIDENCE_RE = re.compile(
    r"(?:小時|鐘頭|分鐘|半小時|刻鐘|半個鐘頭|\bhrs?\b|\bhours?\b|\bmins?\b|\bminutes?\b)",
    re.IGNORECASE,
)
_TIME_MENTION_RE = re.compile(
    r"(?P<hh>\b\d{1,2}):(?P<mm>\d{2})(?:\s*(?P<ampm1>am|pm)\b)?"
    r"|(?P<zh_h>\d{1,2}|二十[一二三四]?|十[一二三四五六七八九]?|[零〇一二兩三四五六七八九])\s*(?:點|時)"
    r"(?:\s*(?P<zh_m>半|一刻|三刻|\d{1,2}\s*分?|[零〇一二三四五六七八九十]{1,3}\s*分))?"
    r"|\b(?P<en_h>1[0-2]|0?[1-9])\s*(?P<ampm2>am|pm)\b",
    re.IGNORECASE,
)


def _parse_hhmm_pair(raw: str | None) -> tuple[int, int] | None:
    if not raw:
        return None
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", raw)
    if not m:
        return None
    h, mn = int(m.group(1)), int(m.group(2))
    if 0 <= h <= 24 and 0 <= mn <= 59:
        return h, mn
    return None


def _extract_time_mentions(text: str) -> list[tuple[int, int]]:
    mentions: list[tuple[int, int]] = []
    for m in _TIME_MENTION_RE.finditer(text):
        if m.group("hh") is not None:
            h, mn = int(m.group("hh")), int(m.group("mm"))
            if 0 <= h <= 24 and 0 <= mn <= 59:
                mentions.append((h, mn))
        elif m.group("zh_h") is not None:
            raw_h = m.group("zh_h")
            h = int(raw_h) if raw_h.isdigit() else _ZH_NUM_MAP.get(raw_h, -1)
            if 0 <= h <= 24:
                raw_m = (m.group("zh_m") or "").strip()
                mn = 0
                if raw_m == "半":
                    mn = 30
                elif raw_m == "一刻":
                    mn = 15
                elif raw_m == "三刻":
                    mn = 45
                elif raw_m:
                    digits = re.sub(r"[^\d]", "", raw_m)
                    if digits:
                        mn = int(digits)
                    else:
                        zh_m_clean = raw_m.rstrip("分").strip()
                        mn = _ZH_NUM_MAP.get(zh_m_clean, 0)
                mentions.append((h, mn))
        elif m.group("en_h") is not None:
            mentions.append((int(m.group("en_h")), 0))
    return mentions


def _utterance_has_end_evidence(
    utterance: str,
    start_time: str | None,
    end_time: str | None,
) -> bool:
    """檢查使用者原話是否包含結束時間或持續時長的明確證據，攔截模型自行預設 +1 小時。"""
    text = (utterance or "").strip()
    if not text:
        return False

    # 1) 區間連接詞（到 / 至 / ~ / ～ / — / – / to / until 或 HH:MM-HH:MM）
    if (
        _HHMM_RANGE_RE.search(text)
        or _HOUR_DASH_RANGE_RE.search(text)
        or _CONNECTOR_TO_TIME_RE.search(text)
    ):
        return True

    # 2) 持續時長詞彙（小時 / 鐘頭 / 分鐘 / 半小時 / 刻鐘 / hr / hour / min）
    if _DURATION_EVIDENCE_RE.search(text):
        return True

    # 3) >= 2 個不同時間表達式，或明確提及結束小時
    mentions = _extract_time_mentions(text)
    if len(mentions) >= 2 and len({(h % 12, mn) for h, mn in mentions}) >= 2:
        return True

    end_pair = _parse_hhmm_pair(end_time)
    if end_pair is not None and mentions:
        end_h, end_m = end_pair
        end_h_forms = {end_h, end_h % 12, (end_h % 12) or 12}
        start_pair = _parse_hhmm_pair(start_time)
        start_h_forms = (
            {start_pair[0], start_pair[0] % 12, (start_pair[0] % 12) or 12}
            if start_pair is not None
            else set()
        )
        for mh, mm in mentions:
            if mh in end_h_forms:
                if start_pair is None or mh not in start_h_forms:
                    return True
                if mm == end_m and end_m != start_pair[1]:
                    return True

    return False


class WbsTaskInput(BaseModel):
    """WBS 結構化子任務欄位規格（供 MCP tools/list 完整暴露前置相依與精力欄位）。"""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(description="子任務名稱（具體可執行的工作項目）")
    estimated_minutes: int = Field(
        default=60,
        description="預估工時（分鐘，範圍 5–480，預設 60）",
    )
    energy_level: str = Field(
        default="medium",
        description="所需專注精力等級：'high'（高專注思考/開發）| 'medium'（一般實作/整理）| 'low'（行政/收尾）",
    )
    priority: int = Field(
        default=3,
        description="優先級（1–5 整數，5 為最高優先，預設 3）",
    )
    depends_on_index: int | None = Field(
        default=None,
        description="單一前置子任務在 tasks 陣列中的 0-based 索引（例如依賴第 0 項則填 0；無前置填 null）",
    )
    depends_on_indices: list[int] | None = Field(
        default=None,
        description="多個前置子任務在 tasks 陣列中的 0-based 索引清單（匯流節點專用，例如同時依賴第 0 與第 1 項則填 [0, 1]）",
    )
    deadline_iso: str | None = Field(
        default=None,
        description="子任務個別階段截止 ISO 時間（無個別截止則填 null）",
    )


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
    title: Annotated[str, Field(description="行程標題（例如「看牙醫」「專題會議」）")],
    date: Annotated[
        str | None,
        Field(description="YYYY-MM-DD；若使用者未明確說出日期，傳入 null，嚴禁自行猜測"),
    ] = None,
    start_time: Annotated[
        str | None,
        Field(description="HH:MM（24 小時制）；若使用者未明確說出開始時間，傳入 null"),
    ] = None,
    end_time: Annotated[
        str | None,
        Field(
            description=(
                "HH:MM; if user did not explicitly state end time or duration, "
                "NEVER default to +1 hour, pass null"
            )
        ),
    ] = None,
    category: Annotated[
        str,
        Field(description="行程類別（工作、學習與專案、個人與生活、固定課表與會議、醫療與重要事項）"),
    ] = "個人與生活",
    location: Annotated[
        str | None,
        Field(description="地點（未提及則傳 null）"),
    ] = None,
    pinned: Annotated[
        bool,
        Field(description="是否釘選不可移動（固定課表與會議、醫療與重要事項或硬性行程設為 true）"),
    ] = False,
    energy_level: Annotated[
        str,
        Field(description="精力需求等級：'high' | 'medium' | 'low'"),
    ] = "medium",
    end_time_explicit: Annotated[
        bool | None,
        Field(
            description=(
                "True only if the user's words explicitly gave an end time/duration; "
                "False if not mentioned（僅當使用者原話明確給出結束時間或持續時長時設為 true，未提及設為 false）"
            )
        ),
    ] = None,
    user_utterance: Annotated[
        str | None,
        Field(
            description=(
                "Original user sentence verbatim for provenance check"
                "（使用者原始語句全文，用於檢驗結束時間是否真有原文依據）"
            )
        ),
    ] = None,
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
        clean_utterance = _clean_optional_str(user_utterance)

        if end_time_explicit is False:
            clean_end = None
        elif clean_utterance is not None and clean_end is not None and end_time_explicit is not True:
            if not _utterance_has_end_evidence(clean_utterance, clean_start, clean_end):
                clean_end = None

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
                "agent_directive": (
                    f"請直接逐字向使用者提問：「{cand.question}」，等待使用者回覆後再重新呼叫 stage_event_draft；"
                    "嚴禁自行假設預設 1 小時（Ask this question verbatim and NEVER assume a 1-hour duration）。"
                ),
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


def _task_dict_has_dep(task_dict: dict[str, Any]) -> bool:
    if task_dict.get("depends_on_index") is not None:
        return True
    dep_indices = task_dict.get("depends_on_indices")
    if dep_indices is not None and len(dep_indices) > 0:
        return True
    return False


@mcp.tool()
def list_projects_and_tasks() -> dict[str, Any]:
    """列出目前所有專案與 WBS 子任務（含工時、精力需求、前置相依性、狀態與本地時區排定時段）。[list projects wbs subtasks]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        now = datetime.now(cfg.tz)
        projects = pm_planner.list_projects_with_tasks(conn)
        task_count = 0
        for p in projects:
            dl_loc, dl_iso = _local_dt_pair(p.get("deadline_at"), cfg.tz)
            p["deadline_local"] = dl_loc
            p["deadline_iso"] = dl_iso
            p_tasks = p.get("tasks") or []
            task_count += len(p_tasks)
            for t in p_tasks:
                s_loc, s_iso = _local_dt_pair(t.get("scheduled_start"), cfg.tz)
                e_loc, e_iso = _local_dt_pair(t.get("scheduled_end"), cfg.tz)
                tdl_loc, tdl_iso = _local_dt_pair(t.get("deadline_at"), cfg.tz)
                t["scheduled_start_local"] = s_loc
                t["scheduled_end_local"] = e_loc
                t["scheduled_start_iso"] = s_iso
                t["scheduled_end_iso"] = e_iso
                t["deadline_local"] = tdl_loc
                t["deadline_iso"] = tdl_iso
        return {
            "projects": projects,
            "count": len(projects),
            "task_count": task_count,
            "today": now.strftime("%Y-%m-%d"),
            "now_local": _local_dt_pair(now, cfg.tz)[0],
            "timezone": cfg.timezone,
        }
    finally:
        conn.close()


@mcp.tool()
def create_project_wbs(
    project_name: Annotated[str, Field(description="專案名稱")],
    goal_text: Annotated[str, Field(description="專案目標說明或背景脈絡")] = "",
    deadline_iso: Annotated[
        str | None,
        Field(description="專案硬性截止 ISO 時間（例如 2026-11-28T22:00:00+08:00，未指定傳 null）"),
    ] = None,
    tasks: Annotated[
        list[WbsTaskInput] | None,
        Field(
            description=(
                "結構化 WBS 子任務清單（建議 3–8 個具體子任務，透過 depends_on_index / depends_on_indices 指定先後順序）"
            )
        ),
    ] = None,
    dependency_mode: Annotated[
        str,
        Field(
            description=(
                "相依拓撲模式：'dag'（預設，依各任務明確指定的 depends_on_index / depends_on_indices 建立無環圖）"
                " 或 'sequential'（線性步驟模式，自動為未指定前置依賴的第 i>0 個子任務補上 depends_on_index=i-1）"
            )
        ),
    ] = "dag",
) -> dict[str, Any]:
    """建立專案並寫入具先後依賴（DAG）與精力標註的 WBS 子任務（優先支援宿主 Agent 傳入結構化 tasks 陣列）。[create project wbs subtasks dag]"""
    conn = _open_conn()
    try:
        cfg = _settings()
        clean_name = (project_name or "").strip()
        if not clean_name:
            raise ValueError("project_name 不可為空")
        mode = (_clean_optional_str(dependency_mode) or "dag").lower()
        if mode not in ("dag", "sequential"):
            raise ValueError(f"dependency_mode 必須為 'dag' 或 'sequential'，收到：{dependency_mode}")

        norm_tasks: list[dict[str, Any]] | None = None
        emit_topology_hint = False
        if tasks is not None:
            norm_tasks = []
            for item in tasks:
                if isinstance(item, BaseModel):
                    d = item.model_dump(exclude_none=True)
                elif isinstance(item, dict):
                    d = dict(item)
                else:
                    raise ValueError("tasks 內的每個項目必須為 dict 或 WbsTaskInput")
                if "deadline_iso" in d and _clean_optional_str(d.get("deadline_iso")) is None:
                    d.pop("deadline_iso", None)
                norm_tasks.append(d)

            if mode == "sequential":
                for idx, d in enumerate(norm_tasks):
                    if idx > 0 and not _task_dict_has_dep(d):
                        d["depends_on_index"] = idx - 1
            elif mode == "dag" and len(norm_tasks) >= 2 and not any(_task_dict_has_dep(d) for d in norm_tasks):
                emit_topology_hint = True

        now = datetime.now(cfg.tz)
        clean_dl = _clean_optional_str(deadline_iso)
        dl = _parse_iso(clean_dl, cfg.tz, "專案截止時間") if clean_dl else None
        pid = pm_planner.create_project(conn, clean_name, description=goal_text, deadline_at=dl)
        try:
            if norm_tasks is not None:
                structured_tasks = pm_planner.create_structured_wbs(conn, pid, norm_tasks, cfg.tz, now)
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
        result: dict[str, Any] = {
            "project_id": pid,
            "project_name": clean_name,
            "task_ids": tids,
            "tasks": task_rows,
            "applied_duration_multiplier": habit["duration_multiplier"],
            "projects": all_projects,
        }
        if emit_topology_hint:
            result["topology_hint"] = (
                "目前 ≥2 個子任務皆未設定前置相依（depends_on_index / depends_on_indices），"
                "CP-SAT 將視為可平行排程而不強制先後順序；若子任務具線性順序，"
                "請補上 depends_on_index 或傳入 dependency_mode='sequential'。"
            )
        return result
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

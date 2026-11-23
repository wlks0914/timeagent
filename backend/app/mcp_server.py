"""MCP 入口：讓 Hermes／Antigravity／Claude 等 agent 透過標準工具呼叫確定性核心。

所有對排程與個人資料的寫入操作都經過 Guard 守門員與確認邊界：
- 讀取類（free_busy, context_sync, list_projects_and_tasks）不外流不必要的個人細項
- 行程建立（draft_event）只產生草稿，需使用者透過 Telegram 按鈕或確認 API 確認後寫入
- 排程執行（solve_schedule_cpsat）全程由 Google OR-Tools CP-SAT + Guard 保證 0 刪除

執行方式：
  本機 stdio（Hermes / Antigravity / Claude Code）：
    uv run python -m app.mcp_server
  遠端 Streamable HTTP：
    uv run python -m app.mcp_server --transport streamable-http --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer  # mcp 2.x
except ImportError:  # pragma: no cover
    from mcp.server.fastmcp import FastMCP as MCPServer  # mcp 1.x

from . import context_providers, external, habits, health, pm_planner, privacy, repo, snapshot
from .calendars import ics
from .config import settings
from .db import connect, init_db
from .ingest import service
from .memory.adapters import get_memory_provider

mcp = MCPServer("timeportal")


def _open_conn() -> sqlite3.Connection:
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(settings.db_path)
    init_db(conn)
    return conn


@mcp.tool()
def context_sync(sync_external: bool = False) -> dict[str, Any]:
    """取得目前天氣、Google 路況、Apple Health 精力曲線與習慣係數；sync_external=True 時即時向外部 API 同步。"""
    conn = _open_conn()
    try:
        now = datetime.now(settings.tz)
        sync_result = context_providers.sync_external_sources(conn, settings, now) if sync_external else None
        ctx = external.latest_context(conn, now)
        habit = habits.compute_habit_profile(conn)
        ec = health.compile_energy_curve(ctx.get("health"), chronotype=habit["chronotype"])
        return {
            "synced": sync_result,
            "context": ctx,
            "energy_curve": ec,
            "habit_profile": habit,
        }
    finally:
        conn.close()


@mcp.tool()
def free_busy(days: int = 7) -> str:
    """未來幾天的空／忙清單（不含任何行程名稱），可以直接轉給問你有沒有空的人。"""
    conn = _open_conn()
    try:
        start = datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=days))
        slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), start, days, settings.slot_minutes)
        return privacy.format_free_busy(slots, settings.tz)
    finally:
        conn.close()


@mcp.tool()
def draft_event(text: str) -> dict[str, Any]:
    """把一句話（例如「週三 14:00 開會，16:00 結束」）轉成行程草稿。不會直接寫入，需使用者確認後才寫入行事曆。"""
    conn = _open_conn()
    try:
        result = service.create_job(conn, "text", text=text)
        return result | {"next_step": "請使用者透過 Telegram 按鈕或確認 API（/api/ingest/{job_id}/confirm）確認建立。"}
    finally:
        conn.close()


@mcp.tool()
def list_projects_and_tasks() -> list[dict[str, Any]]:
    """列出目前所有專案與 WBS 子任務（含工時、精力需求、前置相依性、狀態與排定時段）。"""
    conn = _open_conn()
    try:
        return pm_planner.list_projects_with_tasks(conn)
    finally:
        conn.close()


@mcp.tool()
def create_project_wbs(
    project_name: str,
    goal_text: str,
    deadline_iso: str | None = None,
) -> dict[str, Any]:
    """建立專案並拆解為具先後依賴（DAG）與精力標註的 WBS 子任務，供 CP-SAT 聯合排程。"""
    conn = _open_conn()
    try:
        now = datetime.now(settings.tz)
        dl = datetime.fromisoformat(deadline_iso.replace("Z", "+00:00")) if deadline_iso else None
        if dl and dl.tzinfo is None:
            dl = dl.replace(tzinfo=settings.tz)
        pid = pm_planner.create_project(conn, project_name, description=goal_text, deadline_at=dl)
        tids = pm_planner.decompose_goal_to_wbs(conn, pid, goal_text, settings.tz, now)
        habit = habits.compute_habit_profile(conn)
        return {
            "project_id": pid,
            "task_ids": tids,
            "applied_duration_multiplier": habit["duration_multiplier"],
            "projects": pm_planner.list_projects_with_tasks(conn),
        }
    finally:
        conn.close()


@mcp.tool()
def solve_schedule_cpsat(horizon_days: int = 3, apply: bool = True) -> dict[str, Any]:
    """執行確定性情境感知 CP-SAT 排程：融合天氣、Google 路況、健康精力、習慣工時與 PM 相依任務，保證 0 刪除並產生連鎖風險預警。"""
    conn = _open_conn()
    try:
        now = datetime.now(settings.tz)
        ctx = external.latest_context(conn, now)
        return pm_planner.solve_unified_schedule(
            conn,
            settings.tz,
            now,
            ctx,
            horizon_days=horizon_days,
            apply=apply,
        )
    finally:
        conn.close()


@mcp.tool()
def snapshot_restore(snapshot_id: int) -> dict[str, Any]:
    """將行程恢復到指定 Git 式快照版本（不刪除快照後新增的行程，並回傳 undo_to 可隨時撤銷）。"""
    conn = _open_conn()
    try:
        return snapshot.restore(conn, snapshot_id)
    finally:
        conn.close()


@mcp.tool()
def memory_recall_and_save(
    action: str = "recall",
    query_or_content: str = "",
    namespace: str = "preferences",
    key: str = "note",
) -> dict[str, Any]:
    """存取可插拔記憶系統（recall 查詢偏好與習慣；save 儲存使用者作息偏好或專案脈絡）。"""
    conn = _open_conn()
    try:
        provider = get_memory_provider(conn)
        if action == "save":
            item = provider.remember(namespace, key, query_or_content)
            return {
                "provider": provider.name,
                "saved": {
                    "namespace": item.namespace,
                    "key": item.key,
                    "content": item.content,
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


@mcp.tool()
def export_ics_file(
    output_path: str = "data/timeagent.ics",
    days: int = 14,
    privacy_mode: bool = False,
) -> dict[str, Any]:
    """將排程結果匯出成標準 .ics 行事曆檔，可直接訂閱或匯入 Apple／Google 行事曆。"""
    conn = _open_conn()
    try:
        start = datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=days))
        payload = ics.export_ics(events, repo.load_categories(conn), privacy_mode=privacy_mode)
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        return {"output_path": str(out), "events_count": len(events), "privacy_mode": privacy_mode}
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TimePortal / TimeAgent MCP Server")
    parser.add_argument("--transport", default="stdio", choices=["stdio", "streamable-http", "sse"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)

"""TimeAgent Headless CLI 管理工具（取代網頁設定頁與控台）。

執行方式（請在 backend/ 目錄下透過 uv run 使用）：
  uv run python -m app.cli --help
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import click
from cryptography.fernet import Fernet

from . import ai_models, context_providers, crypto, external, pm_planner, repo, snapshot, visual_cards
from .calendars import ics
from .config import settings
from .db import connect, init_db
from .ingest import azure_client


def _conn() -> sqlite3.Connection:
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    c = connect(settings.db_path)
    init_db(c)
    return c


@click.group()
def cli() -> None:
    """TimeAgent Headless Agent Core CLI。"""


@cli.command()
def init() -> None:
    """初始化專案 .env（補上 Fernet 金鑰）與 SQLite 資料庫。"""
    root_env = Path(__file__).resolve().parent.parent.parent / ".env"
    example_env = root_env.with_name(".env.example")
    if not root_env.exists() and example_env.exists():
        root_env.write_text(example_env.read_text(encoding="utf-8"), encoding="utf-8")
    if root_env.exists():
        lines = root_env.read_text(encoding="utf-8").splitlines()
        updated = []
        changed = False
        for line in lines:
            if line.strip() == "TP_SECRET_KEY=":
                updated.append("TP_SECRET_KEY=" + Fernet.generate_key().decode())
                changed = True
            else:
                updated.append(line)
        if changed:
            root_env.write_text("\n".join(updated) + "\n", encoding="utf-8")
    c = _conn()
    c.close()
    click.echo(f"已完成初始化：db={settings.db_path}, memory_provider={settings.memory_provider}")


@cli.group()
def model() -> None:
    """管理加密後的 AI 模型清單（取代原 /settings 網頁）。"""


@model.command("list")
def model_list() -> None:
    c = _conn()
    try:
        rows = ai_models.list_models(c, crypto.decrypt)
        click.echo(json.dumps(rows, ensure_ascii=False, indent=2))
    finally:
        c.close()


@model.command("add")
@click.option("--name", required=True, help="顯示名稱，例如 Azure mini")
@click.option("--provider", type=click.Choice(["azure_openai", "gemini_openai", "openai_compatible"]), default="azure_openai")
@click.option("--deployment", required=True, help="部署名稱或 Model ID")
@click.option("--endpoint", required=True, help="API 端點網址")
@click.option("--api-key", required=True, help="API 金鑰（將以 Fernet 加密保存）")
@click.option("--usage", type=click.Choice(["all", "text", "image", "speech"]), default="all")
@click.option("--allow-personal/--no-personal", default=True)
@click.option("--default/--no-default", "is_default", default=False)
def model_add(name: str, provider: str, deployment: str, endpoint: str, api_key: str, usage: str, allow_personal: bool, is_default: bool) -> None:
    c = _conn()
    try:
        mid = ai_models.save(
            c,
            crypto.encrypt,
            {
                "display_name": name,
                "provider": provider,
                "deployment": deployment,
                "endpoint": endpoint,
                "usage": usage,
                "enabled": True,
                "allow_personal_data": allow_personal,
                "is_default": is_default,
            },
            api_key,
        )
        click.echo(json.dumps(ai_models.get(c, crypto.decrypt, mid), ensure_ascii=False, indent=2))
    finally:
        c.close()


@model.command("test")
@click.argument("model_id", type=int)
def model_test(model_id: int) -> None:
    c = _conn()
    try:
        row = ai_models.get_row(c, model_id)
        key = crypto.decrypt(row["api_key_enc"])
        norm = ai_models.normalize_endpoint(row["endpoint"], provider=row["provider"])
        ms = (
            azure_client.ping(norm, key, row["deployment"], row["usage"])
            if row["provider"] == "azure_openai"
            else azure_client.ping(norm, key, row["deployment"], row["usage"], provider=row["provider"])
        )
        click.echo(f"連線成功：{ms} ms")
    finally:
        c.close()


@model.command("delete")
@click.argument("model_id", type=int)
def model_delete(model_id: int) -> None:
    c = _conn()
    try:
        ai_models.delete(c, model_id)
        click.echo(f"已刪除模型 #{model_id}")
    finally:
        c.close()


@cli.command()
def sync() -> None:
    """同步真實中央氣象署 CWA 與 Google Maps Routes 路況。"""
    c = _conn()
    try:
        now = datetime.now(settings.tz)
        res = context_providers.sync_external_sources(c, settings, now)
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.command()
@click.option("--dry-run", is_flag=True, help="試算不寫入資料庫")
@click.option("--horizon", default=3, show_default=True)
@click.option("--save-card", type=click.Path(), default=None, help="將結果渲染成 PNG 圖卡存檔")
def solve(dry_run: bool, horizon: int, save_card: str | None) -> None:
    """執行情境感知 CP-SAT 聯合排程與專案風險預警。"""
    c = _conn()
    try:
        now = datetime.now(settings.tz)
        res = pm_planner.solve_unified_schedule(
            c, settings.tz, now, external.latest_context(c, now), horizon_days=horizon, apply=not dry_run
        )
        if save_card:
            Path(save_card).write_bytes(visual_cards.render_schedule_card(res, settings.tz))
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.group("snapshot")
def snap_group() -> None:
    """管理 Git 式排程快照。"""


@snap_group.command("list")
def snap_list() -> None:
    c = _conn()
    try:
        rows = c.execute("SELECT id, parent_id, kind, message, restored_from, created_at FROM snapshot ORDER BY id DESC LIMIT 20").fetchall()
        click.echo(json.dumps([dict(r) for r in rows], ensure_ascii=False, indent=2))
    finally:
        c.close()


@snap_group.command("restore")
@click.argument("snapshot_id", type=int)
def snap_restore(snapshot_id: int) -> None:
    c = _conn()
    try:
        res = snapshot.restore(c, snapshot_id)
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.command("export-ics")
@click.argument("output_path", default="data/timeagent.ics")
@click.option("--days", default=14, show_default=True)
@click.option("--privacy", is_flag=True, help="隱私模式：僅輸出類型與忙，不含行程名稱")
def export_ics_cmd(output_path: str, days: int, privacy: bool) -> None:
    """匯出標準 .ics 行事曆檔（可匯入 Apple / Google 日曆）。"""
    c = _conn()
    try:
        start = datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(c, start, start + timedelta(days=days))
        data = ics.export_ics(events, repo.load_categories(c), privacy_mode=privacy)
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        click.echo(f"已匯出 {len(events)} 筆行程至 {out}（privacy={privacy}）")
    finally:
        c.close()


if __name__ == "__main__":
    cli()

"""輕量 Telegram Bot Gateway（支援 Webhook 模式與本機 Polling 模式）。"""
from __future__ import annotations

import logging
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from . import context_providers, external, health, notify, pm_planner, privacy, repo
from .config import settings
from .db import connect, init_db
from .ingest import service

log = logging.getLogger(__name__)


def handle_telegram_message(conn: sqlite3.Connection, text: str) -> str:
    """解析使用者從 Telegram（或 iPhone/Apple Watch 轉發）送來的指令。"""
    msg = (text or "").strip()
    now = datetime.now(settings.tz)
    if not msg or msg in ("/start", "/help"):
        return (
            "時間代理人（TimeAgent）指令：\n"
            "/freebusy - 查詢未來 3 天空忙時段（不含細節）\n"
            "/status - 查看天氣、Google 路況與目前精力指數\n"
            "/solve - 執行 CP-SAT 情境感知排程＋專案風險檢查\n"
            "/health <睡眠時數> <精神1-5> - 回報今日狀態（例：/health 5.5 2）\n"
            "直接輸入自然語言（例：週五 14:00 討論專題，16:00 結束）可建立行程草稿。"
        )

    if msg.startswith("/freebusy"):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=3))
        slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), start, 3, settings.slot_minutes)
        return privacy.format_free_busy(slots, settings.tz)

    if msg.startswith("/status"):
        ctx = external.latest_context(conn, now)
        ec = health.compile_energy_curve(ctx.get("health"))
        w = ctx.get("weather", {})
        tr = ctx.get("traffic", {})
        w_line = (
            f"{w.get('location', '未知')} {w.get('condition', '')}（降雨 {w.get('rain_prob', '?')}%）"
            if w.get("status") == "ok"
            else "unknown（尚未同步或過期）"
        )
        t_line = (
            f"延誤 +{tr.get('delay_minutes', 0)} 分鐘（預估 {tr.get('duration_minutes', '?')} 分）"
            if tr.get("status") == "ok"
            else "unknown（尚未同步或過期）"
        )
        return f"【外部情境與精力】\n天氣：{w_line}\n路況：{t_line}\n健康：{ec['summary']}"

    if msg.startswith("/health"):
        parts = msg.split()
        if len(parts) < 2:
            return "用法：/health <睡眠時數> [精神1-5]，例如：/health 5.5 2"
        try:
            sleep_h = float(parts[1])
            subj = int(parts[2]) if len(parts) >= 3 else None
        except ValueError:
            return "格式錯誤，範例：/health 6.5 4"
        normalized = health.normalize_health_payload(
            {"sleep_hours": sleep_h, "subjective_energy": subj, "source_device": "telegram"}
        )
        external.record_payload(conn, "health", normalized, now, status="ok")
        ec = health.compile_energy_curve({"status": "ok", **normalized})
        return f"已更新健康狀態：{ec['summary']}"

    if msg.startswith("/solve"):
        ctx = external.latest_context(conn, now)
        res = pm_planner.solve_unified_schedule(conn, settings.tz, now, ctx, horizon_days=3, apply=True)
        lines = [
            f"CP-SAT 求解完成（{res['solve_ms']} ms，Guard={'通過' if res['guard_passed'] else '攔截'}）",
            f"移動行程：{len(res['moves'])} 筆｜衝突標記：{len(res['conflicts'])} 筆｜快照 #{res['snapshot_id']}",
        ]
        if res["risk_alerts"]:
            lines.append("⚠️ 專案連鎖風險預警：")
            for a in res["risk_alerts"][:3]:
                lines.append(f"- {a['task_title']}：{a['reason']}")
        else:
            lines.append("✅ 所有專案任務皆在安全時程內。")
        return "\n".join(lines)

    # 自然語言建立草稿（不直接寫入，需回 App 確認）
    try:
        job = service.create_job(conn, "text", text=msg)
        return (
            f"已建立行程草稿 #{job.get('job_id')}。\n"
            f"狀態：{job.get('status')}；{job.get('question') or '請打開 App 確認卡片按下「建立」。'}"
        )
    except Exception as exc:
        return f"暫時無法解析成行程草稿（{exc}）。請確認設定頁已配置可處理個資的模型，或改用 /freebusy、/status、/solve。"


def run_polling() -> None:
    """單機免公網 Webhook 的 Telegram Polling 執行器。"""
    token = settings.telegram_bot_token.strip()
    if not token:
        raise SystemExit("請先設定環境變數 TELEGRAM_BOT_TOKEN")
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    offset = 0
    log.info("Telegram Bot Polling 啟動中…")
    while True:
        try:
            resp = httpx.get(
                f"https://api.telegram.org/bot{token}/getUpdates",
                params={"timeout": 25, "offset": offset},
                timeout=35,
            )
            data: dict[str, Any] = resp.json()
            for upd in data.get("result", []):
                offset = int(upd["update_id"]) + 1
                message = upd.get("message") or {}
                chat_id = str(message.get("chat", {}).get("id", ""))
                txt = message.get("text", "")
                if not chat_id or not txt:
                    continue
                conn = connect(settings.db_path)
                try:
                    init_db(conn)
                    reply = handle_telegram_message(conn, txt)
                finally:
                    conn.close()
                notify.send_telegram(token, chat_id, reply)
        except Exception as exc:
            log.warning("Telegram polling 暫時失敗：%s", exc)
            time.sleep(3)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_polling()

"""Telegram Gateway：支援文字指令、PNG 視覺圖卡推播與 Inline Keyboard 互動確認（免開網頁）。"""
from __future__ import annotations

import json
import logging
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from . import (
    context_providers,
    external,
    habits,
    health,
    notify,
    pm_planner,
    privacy,
    repo,
    snapshot,
    visual_cards,
)
from .config import settings
from .db import connect, init_db
from .ingest import service
from .ingest.validate import to_candidates

log = logging.getLogger(__name__)


@dataclass
class TelegramReply:
    text: str
    photo_png: bytes | None = None
    reply_markup: dict[str, Any] | None = None


def _kb(rows: list[list[tuple[str, str]]]) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": cb} for label, cb in row]
            for row in rows
        ]
    }


def _status_reply(conn: sqlite3.Connection, now: datetime, prefix: str = "") -> TelegramReply:
    ctx = external.latest_context(conn, now)
    habit = habits.compute_habit_profile(conn)
    ec = health.compile_energy_curve(ctx.get("health"), chronotype=habit["chronotype"])
    png = visual_cards.render_status_card(ctx, ec, habit)
    w = ctx.get("weather", {})
    tr = ctx.get("traffic", {})
    w_line = (
        f"{w.get('location', '未知')} {w.get('condition', '')}（降雨 {w.get('rain_prob', '?')}%）"
        if w.get("status") == "ok"
        else "unknown（安全降級，不加緩衝）"
    )
    t_line = (
        f"延誤 +{tr.get('delay_minutes', 0)} 分鐘（預估 {tr.get('duration_minutes', '?')} 分）"
        if tr.get("status") == "ok"
        else "unknown（安全降級，不加緩衝）"
    )
    text = (
        (f"{prefix}\n\n" if prefix else "")
        + f"【外部情境與精力】\n天氣：{w_line}\nGoogle 路況：{t_line}\n健康：{ec['summary']}"
    )
    kb = _kb([
        [("🔄 同步 CWA/路況", "cmd:sync"), ("⚡ 執行 CP-SAT 重排", "cmd:solve")],
        [("📅 近兩日行程", "cmd:today"), ("🕒 空忙查詢", "cmd:freebusy")],
    ])
    return TelegramReply(text=text, photo_png=png, reply_markup=kb)


def _solve_reply(conn: sqlite3.Connection, now: datetime) -> TelegramReply:
    ctx = external.latest_context(conn, now)
    res = pm_planner.solve_unified_schedule(conn, settings.tz, now, ctx, horizon_days=3, apply=True)
    png = visual_cards.render_schedule_card(res, settings.tz)
    lines = [
        f"⚡ CP-SAT 求解完成（{res['solve_ms']} ms，Guard={'通過 0 刪除' if res['guard_passed'] else '攔截'}）",
        f"移動行程：{len(res['moves'])} 筆｜衝突保留：{len(res['conflicts'])} 筆｜快照 #{res['snapshot_id']}",
    ]
    for m in res["moves"][:4]:
        st_old = datetime.fromisoformat(m["old_start"]).astimezone(settings.tz).strftime("%m/%d %H:%M")
        st_new = datetime.fromisoformat(m["new_start"]).astimezone(settings.tz).strftime("%m/%d %H:%M")
        lines.append(f"• {m['title']}：{st_old} → {st_new}")
    if res["risk_alerts"]:
        lines.append("\n⚠️ 專案連鎖風險預警：")
        for a in res["risk_alerts"][:3]:
            ds = " → ".join(a["downstream_impacted"])
            lines.append(f"- [{a['project_name']}] {a['task_title']}：{a['reason']}" + (f"（波及：{ds}）" if ds else ""))
    else:
        lines.append("\n✅ 所有專案任務皆在截止時限內。")

    rows: list[list[tuple[str, str]]] = []
    if res.get("snapshot_id"):
        rows.append([(f"↩️ 恢復快照 #{res['snapshot_id']}", f"restore_snap:{res['snapshot_id']}")])
    rows.append([("📅 查看近兩日行程", "cmd:today"), ("📊 精力狀態圖卡", "cmd:status")])
    return TelegramReply(text="\n".join(lines), photo_png=png, reply_markup=_kb(rows))


def _today_reply(conn: sqlite3.Connection, now: datetime) -> TelegramReply:
    start = now.astimezone(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
    events = repo.load_events(conn, start, start + timedelta(days=2))
    cats = repo.load_categories(conn)
    if not events:
        return TelegramReply(
            text="今明兩天目前沒有行程。可直接輸入自然語言建立行程草稿，或使用 /wbs 建立專案與子任務。",
            reply_markup=_kb([[("📊 精力狀態圖卡", "cmd:status"), ("📁 檢視專案", "cmd:projects")]]),
        )
    lines = ["📅 今明兩日行程清單："]
    buttons: list[list[tuple[str, str]]] = []
    for ev in events[:8]:
        cat_name = cats[ev.category_id].name if ev.category_id in cats else ""
        st = ev.start_at.astimezone(settings.tz).strftime("%m/%d %H:%M")
        en = ev.end_at.astimezone(settings.tz).strftime("%H:%M")
        pin_mark = "📌" if ev.pinned else "▫️"
        conf_mark = " ⚠️衝突" if ev.status == "conflict" else ""
        lines.append(f"{pin_mark} [{cat_name}] {ev.title}（{st}–{en}）{conf_mark}")
        next_pin = 0 if ev.pinned else 1
        btn_label = f"{'取消釘選' if ev.pinned else '📌 釘選'}：{ev.title[:10]}"
        buttons.append([(btn_label, f"pin_ev:{ev.id}:{next_pin}")])
    return TelegramReply(text="\n".join(lines), reply_markup=_kb(buttons))


def _confirm_ingest_job(conn: sqlite3.Connection, job_id: int) -> TelegramReply:
    row = conn.execute("SELECT * FROM ingest_job WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return TelegramReply(text=f"找不到草稿 #{job_id}。")
    if row["status"] == "confirmed":
        return TelegramReply(text=f"草稿 #{job_id} 已經建立過了。")

    drafts = json.loads(row["result_json"] or "[]")
    candidates = to_candidates(drafts, settings.tz)
    ready = [c for c in candidates if c.ready and c.start_at and c.end_at]
    if not ready:
        return TelegramReply(text=row["question"] or f"草稿 #{job_id} 資訊尚不完整，請補充開始與結束時間。")

    cats = {c.name: c.id for c in repo.load_categories(conn).values()}
    with conn:
        fallback_cid = cats.get("未分類")
        if fallback_cid is None:
            fallback_cid = next(iter(cats.values()), None)
            if fallback_cid is None:
                fallback_cid = repo.insert_category(conn, "未分類", allow_reschedule=True)
                cats["未分類"] = fallback_cid
        created_titles = []
        for c in ready:
            cid = cats.get(c.category, fallback_cid)
            repo.insert_event(
                conn,
                ingest_job_id=job_id,
                category_id=cid,
                title=c.title,
                start_at=c.start_at,
                end_at=c.end_at,
                location=c.location,
            )
            created_titles.append(c.title)
        conn.execute("UPDATE ingest_job SET status = 'confirmed' WHERE id = ?", (job_id,))

    return TelegramReply(
        text=f"✅ 已正式建立 {len(created_titles)} 筆行程：{'、'.join(created_titles)}",
        reply_markup=_kb([[("⚡ 重新執行 CP-SAT 排程", "cmd:solve"), ("📅 查看行程", "cmd:today")]]),
    )


def handle_telegram_message_rich(conn: sqlite3.Connection, text: str) -> TelegramReply:
    """解析文字指令，回傳包含純文字、PNG 圖卡與 Inline 按鈕的完整回覆。"""
    msg = (text or "").strip()
    now = datetime.now(settings.tz)

    if not msg or msg in ("/start", "/help"):
        return TelegramReply(
            text=(
                "TimeAgent 時間代理人（Headless Gateway）\n"
                "/status - 產出天氣／Google 路況／24h 精力圖卡\n"
                "/solve - 執行 CP-SAT 智慧重排並附對照圖卡與風險預警\n"
                "/today - 列出今明兩日行程（可一鍵釘選）\n"
                "/freebusy - 查詢未來 3 天隱私安全空忙時段\n"
                "/health <睡眠時數> [精神1-5] - 回報體力（例：/health 5.5 2）\n"
                "/projects - 查看專案與 WBS 子任務\n"
                "/wbs <專案名> | <目標> - 建立專案並拆解 WBS DAG\n"
                "直接輸入自然語言（例：週五 14:00 開會，16:00 結束）可建立行程草稿。"
            ),
            reply_markup=_kb([
                [("📊 精力狀態圖卡", "cmd:status"), ("⚡ 執行 CP-SAT 重排", "cmd:solve")],
                [("📅 近兩日行程", "cmd:today"), ("🕒 空忙查詢", "cmd:freebusy")],
            ]),
        )

    if msg.startswith("/freebusy"):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(conn, start, start + timedelta(days=3))
        slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), start, 3, settings.slot_minutes)
        return TelegramReply(text=privacy.format_free_busy(slots, settings.tz))

    if msg.startswith("/status"):
        return _status_reply(conn, now)

    if msg.startswith("/today"):
        return _today_reply(conn, now)

    if msg.startswith("/solve"):
        return _solve_reply(conn, now)

    if msg.startswith("/projects"):
        projs = pm_planner.list_projects_with_tasks(conn)
        if not projs:
            return TelegramReply(text="目前沒有專案。可用 `/wbs 專案名 | 目標` 建立。")
        lines = ["📁 目前專案與 WBS 任務："]
        for p in projs[:4]:
            lines.append(f"\n▸ {p['name']}（{len(p['tasks'])} 項任務）")
            for t in p["tasks"][:5]:
                dep = f" (前置#{t['depends_on_task_id']})" if t.get("depends_on_task_id") else ""
                lines.append(f"  - [{t['status']}] {t['title']} · {t['estimated_minutes']}m · {t['energy_level']}{dep}")
        return TelegramReply(text="\n".join(lines), reply_markup=_kb([[("⚡ 排入時間軸", "cmd:solve")]]))

    if msg.startswith("/wbs"):
        body = msg[len("/wbs"):].strip()
        if "|" in body:
            pname, pgoal = [x.strip() for x in body.split("|", 1)]
        elif body:
            pname, pgoal = body[:24], body
        else:
            return TelegramReply(text="用法：/wbs 專案名稱 | 目標描述，例如：/wbs 專題發表 | 完成實測與影片")
        pid = pm_planner.create_project(conn, pname, description=pgoal)
        tids = pm_planner.decompose_goal_to_wbs(conn, pid, pgoal, settings.tz, now)
        return TelegramReply(
            text=f"✨ 已建立專案「{pname}」並拆解 {len(tids)} 項具相依性 DAG 的 WBS 子任務。",
            reply_markup=_kb([[("⚡ 立即 CP-SAT 排入時間軸", "cmd:solve")]]),
        )

    if msg.startswith("/health"):
        parts = msg.split()
        if len(parts) < 2:
            return TelegramReply(text="用法：/health <睡眠時數> [精神1-5]，例如：/health 5.5 2")
        try:
            sleep_h = float(parts[1])
            subj = int(parts[2]) if len(parts) >= 3 else None
        except ValueError:
            return TelegramReply(text="格式錯誤，範例：/health 6.5 4")
        normalized = health.normalize_health_payload(
            {"sleep_hours": sleep_h, "subjective_energy": subj, "source_device": "telegram"}
        )
        external.record_payload(conn, "health", normalized, now, status="ok")
        return _status_reply(conn, now, prefix="❤️ 已更新 Apple Watch／手動健康狀態！")

    # 自然語言建立草稿（不直接寫入，需按按鈕確認）
    try:
        job = service.create_job(conn, "text", text=msg)
        if job["status"] == "needs_info" or job.get("question"):
            return TelegramReply(text=f"❓ {job['question']}")
        cands = job.get("candidates") or []
        summary = "\n".join(
            f"• {c['title']}（{c['start_at']} ～ {c['end_at']}，分類：{c['category']}）"
            for c in cands
        )
        return TelegramReply(
            text=f"📝 已產生行程草稿 #{job['job_id']}（尚未寫入行事曆）：\n{summary}",
            reply_markup=_kb([[
                ("✅ 確認建立", f"confirm_job:{job['job_id']}"),
                ("❌ 取消", f"reject_job:{job['job_id']}"),
            ]]),
        )
    except Exception as exc:
        return TelegramReply(
            text=f"暫時無法解析成行程草稿（{exc}）。請先透過 CLI (`uv run python -m app.cli model add`) 設定模型，或使用 /status、/solve、/freebusy。",
        )


def handle_telegram_message(conn: sqlite3.Connection, text: str) -> str:
    """純文字相容入口。"""
    return handle_telegram_message_rich(conn, text).text


def handle_telegram_callback(conn: sqlite3.Connection, callback_data: str) -> TelegramReply:
    """處理 Inline Keyboard 按鈕回呼動作。"""
    now = datetime.now(settings.tz)
    data = (callback_data or "").strip()

    if data.startswith("cmd:"):
        cmd = data[4:]
        if cmd == "sync":
            synced = context_providers.sync_external_sources(conn, settings, now)
            return _status_reply(conn, now, prefix=f"🔄 已同步外部 API（天氣={synced['weather']}，路況={synced['traffic']}）")
        return handle_telegram_message_rich(conn, f"/{cmd}")

    if data.startswith("confirm_job:"):
        return _confirm_ingest_job(conn, int(data.split(":", 1)[1]))

    if data.startswith("reject_job:"):
        job_id = int(data.split(":", 1)[1])
        with conn:
            conn.execute("UPDATE ingest_job SET status = 'rejected' WHERE id = ?", (job_id,))
        return TelegramReply(text=f"已取消草稿 #{job_id}。")

    if data.startswith("restore_snap:"):
        snap_id = int(data.split(":", 1)[1])
        try:
            res = snapshot.restore(conn, snap_id)
        except KeyError:
            return TelegramReply(text=f"找不到快照 #{snap_id}。")
        undo_id = res["undo_to"]
        kept = len(res.get("kept_newer_event_ids") or [])
        return TelegramReply(
            text=f"↩️ 已恢復至快照 #{snap_id}（保留快照後新增的 {kept} 筆行程）。",
            reply_markup=_kb([[
                (f"🔄 撤銷恢復 (回到 #{undo_id})", f"restore_snap:{undo_id}"),
                ("📅 查看行程", "cmd:today"),
            ]]),
        )

    if data.startswith("pin_ev:"):
        _, eid_s, val_s = data.split(":", 2)
        eid, val = int(eid_s), int(val_s)
        with conn:
            conn.execute("UPDATE event SET pinned = ? WHERE id = ?", (val, eid))
        return _today_reply(conn, now)

    return TelegramReply(text=f"未知操作：{data}")


def deliver_reply(bot_token: str, chat_id: str, reply: TelegramReply) -> None:
    if reply.photo_png:
        notify.send_telegram_photo(bot_token, chat_id, reply.photo_png, caption=reply.text, reply_markup=reply.reply_markup)
    else:
        notify.send_telegram(bot_token, chat_id, reply.text, reply_markup=reply.reply_markup)


def run_polling() -> None:
    """單機免公網 Webhook 的 Telegram Polling 執行器。"""
    token = settings.telegram_bot_token.strip()
    if not token:
        raise SystemExit("請先設定環境變數 TELEGRAM_BOT_TOKEN")
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    offset = 0
    log.info("Telegram Bot Polling 啟動中（支援圖卡＋Inline 按鈕）…")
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
                conn = connect(settings.db_path)
                try:
                    init_db(conn)
                    if cb := upd.get("callback_query"):
                        cb_id = str(cb.get("id", ""))
                        chat_id = str((cb.get("message") or {}).get("chat", {}).get("id", ""))
                        reply = handle_telegram_callback(conn, str(cb.get("data", "")))
                        if cb_id:
                            notify.answer_callback_query(token, cb_id)
                        if chat_id:
                            deliver_reply(token, chat_id, reply)
                    elif message := upd.get("message"):
                        chat_id = str(message.get("chat", {}).get("id", ""))
                        txt = str(message.get("text") or "")
                        if chat_id and txt:
                            reply = handle_telegram_message_rich(conn, txt)
                            deliver_reply(token, chat_id, reply)
                finally:
                    conn.close()
        except Exception as exc:
            log.warning("Telegram polling 暫時失敗：%s", exc)
            time.sleep(3)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_polling()

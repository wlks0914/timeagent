"""Headless 核心專用測試：Pillow PNG 圖卡、ICS 往返匯出、Telegram 按鈕互動、CLI 與 MCP 工具。"""
import dataclasses
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from click.testing import CliRunner
from cryptography.fernet import Fernet

from app import cli, crypto, mcp_server, repo, telegram_bot, visual_cards
from app.calendars import ics
from app.db import connect, init_db
from conftest import TZ, at


def test_visual_cards_render_valid_png():
    ctx = {
        "weather": {"status": "ok", "location": "彰化縣", "condition": "大雨", "rain_prob": 90},
        "traffic": {"status": "ok", "delay_minutes": 20, "duration_minutes": 45},
        "health": {"status": "ok", "sleep_hours": 4.8},
    }
    ec = {
        "energy_score": 48,
        "fatigue_level": "high",
        "recovery_break_minutes": 20,
        "hourly_curve": {h: (3 if h in (9, 10) else 1) for h in range(24)},
        "summary": "精力指數 48/100",
    }
    png1 = visual_cards.render_status_card(ctx, ec, {"duration_multiplier": 1.25, "chronotype": "morning", "sample_count": 3})
    assert png1[:8] == b"\x89PNG\r\n\x1a\n" and len(png1) > 1000

    solve_res = {
        "guard_passed": True,
        "solve_ms": 12,
        "snapshot_id": 7,
        "duration_multiplier": 1.25,
        "moves": [{"title": "產學會議", "old_start": repo.to_db(at(11, 10)), "new_start": repo.to_db(at(11, 12))}],
        "conflicts": [],
        "scheduled_tasks": [{"title": "演算法調優", "status": "scheduled", "start_at": repo.to_db(at(11, 13)), "end_at": repo.to_db(at(11, 14))}],
        "risk_alerts": [{"project_name": "AI競賽", "task_title": "錄影", "reason": "超過截止時間", "downstream_impacted": ["繳交"]}],
    }
    png2 = visual_cards.render_schedule_card(solve_res, TZ)
    assert png2[:8] == b"\x89PNG\r\n\x1a\n" and len(png2) > 1000


def test_ics_export_roundtrip_and_privacy_mode(conn, cats):
    with conn:
        repo.insert_event(conn, category_id=cats["醫療"], title="看牙醫細項", start_at=at(11, 10), end_at=at(11, 11), location="彰化牙醫")
        repo.insert_event(conn, category_id=cats["上課"], title="微積分", start_at=at(11, 14), end_at=at(11, 16), pinned=True)

    events = repo.load_events(conn)
    categories = repo.load_categories(conn)

    raw_full = ics.export_ics(events, categories, privacy_mode=False)
    parsed, skipped = ics.parse(raw_full, at(11, 0), at(12, 0), TZ)
    assert skipped == 0 and len(parsed) == 2
    assert any("看牙醫細項" in p["title"] for p in parsed)

    raw_priv = ics.export_ics(events, categories, privacy_mode=True)
    text_priv = raw_priv.decode("utf-8")
    assert "看牙醫細項" not in text_priv and "彰化牙醫" not in text_priv
    assert "[醫療] 忙" in text_priv


def test_telegram_rich_commands_draft_confirm_and_restore(conn, cats, tmp_path, monkeypatch):
    cfg = dataclasses.replace(
        telegram_bot.settings,
        memory_provider="lite",
        memory_dir=str(tmp_path / "mem"),
        secret_key=Fernet.generate_key().decode(),
    )
    monkeypatch.setattr(telegram_bot, "settings", cfg)
    monkeypatch.setattr("app.config.settings", cfg)
    monkeypatch.setattr("app.ingest.service.settings", cfg)

    # 建立真實行程後測試 /health -> /wbs -> /status -> /solve -> restore_snap
    tomorrow = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    with conn:
        repo.insert_event(
            conn,
            category_id=cats["上課"],
            title="實務專題課",
            start_at=tomorrow + timedelta(hours=9),
            end_at=tomorrow + timedelta(hours=11),
            pinned=True,
        )
        repo.insert_event(
            conn,
            category_id=cats["工作"],
            title="衝突會議",
            start_at=tomorrow + timedelta(hours=10),
            end_at=tomorrow + timedelta(hours=11),
            location="台中",
        )

    assert "/demo" not in telegram_bot.handle_telegram_message_rich(conn, "/help").text

    r_health = telegram_bot.handle_telegram_message_rich(conn, "/health 4.5 2")
    assert r_health.photo_png is not None and "健康狀態" in r_health.text

    r_wbs = telegram_bot.handle_telegram_message_rich(conn, "/wbs 期末報告 | 整理量化實驗數據")
    assert "WBS" in r_wbs.text

    r_status = telegram_bot.handle_telegram_message_rich(conn, "/status")
    assert r_status.photo_png is not None and "精力" in r_status.text

    r_solve = telegram_bot.handle_telegram_message_rich(conn, "/solve")
    assert r_solve.photo_png is not None and "快照 #" in r_solve.text
    snap_cb = r_solve.reply_markup["inline_keyboard"][0][0]["callback_data"]
    assert snap_cb.startswith("restore_snap:")

    r_rest = telegram_bot.handle_telegram_callback(conn, snap_cb)
    assert "已恢復" in r_rest.text and "撤銷恢復" in r_rest.reply_markup["inline_keyboard"][0][0]["text"]

    # 測試自然語言草稿建立 + 按鈕確認寫入
    fake_extract = lambda *a, **kw: (
        [{"title": "牙醫複診", "date": "2026-11-25", "start_time": "15:00", "end_time": "16:00", "location": "診所", "category_guess": "醫療", "confidence": 0.95}],
        None,
        50,
    )
    monkeypatch.setattr("app.ingest.azure_client.extract", fake_extract)
    r_draft = telegram_bot.handle_telegram_message_rich(conn, "11/25 下午三點到四點去診所牙醫複診")
    assert "牙醫複診" in r_draft.text
    confirm_cb = r_draft.reply_markup["inline_keyboard"][0][0]["callback_data"]
    assert confirm_cb.startswith("confirm_job:")

    r_conf = telegram_bot.handle_telegram_callback(conn, confirm_cb)
    assert "已正式建立" in r_conf.text
    assert any(e.title == "牙醫複診" for e in repo.load_events(conn))


def test_cli_and_mcp_export_ics(tmp_path, monkeypatch):
    db_file = tmp_path / "cli_test.db"
    cfg = dataclasses.replace(
        cli.settings,
        db_path=str(db_file),
        secret_key=Fernet.generate_key().decode(),
        memory_provider="lite",
        memory_dir=str(tmp_path / "mem"),
    )
    monkeypatch.setattr(cli, "settings", cfg)
    monkeypatch.setattr(crypto, "settings", cfg)
    monkeypatch.setattr(mcp_server, "settings", cfg)
    monkeypatch.setattr("app.config.settings", cfg)

    # 先寫入真實類別與重疊行程資料（不依賴 Demo 種子）
    seed_conn = connect(db_file)
    init_db(seed_conn)
    tomorrow = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    with seed_conn:
        c_cls = repo.insert_category(seed_conn, "上課", pinned=True, allow_reschedule=False)
        c_wrk = repo.insert_category(seed_conn, "工作", pinned=False, allow_reschedule=True)
        repo.insert_event(seed_conn, category_id=c_cls, title="系統工程課", start_at=tomorrow + timedelta(hours=9), end_at=tomorrow + timedelta(hours=11), pinned=True)
        repo.insert_event(seed_conn, category_id=c_wrk, title="技術討論會", start_at=tomorrow + timedelta(hours=10), end_at=tomorrow + timedelta(hours=11))
    seed_conn.close()

    runner = CliRunner()
    res_add = runner.invoke(
        cli.cli,
        [
            "model", "add",
            "--name", "Gem",
            "--provider", "gemini_openai",
            "--deployment", "gemini-2.5-flash",
            "--endpoint", "https://generativelanguage.googleapis.com/v1beta/openai/",
            "--api-key", "test-key-9999",
        ],
    )
    assert res_add.exit_code == 0, res_add.output
    res_list = runner.invoke(cli.cli, ["model", "list"])
    assert res_list.exit_code == 0 and "gemini-2.5-flash" in res_list.output

    # 確認舊版 demo 與 simulate CLI 子命令皆已移除
    assert runner.invoke(cli.cli, ["demo"]).exit_code != 0
    assert runner.invoke(cli.cli, ["simulate", "storm_low_sleep"]).exit_code != 0

    card_path = tmp_path / "solve.png"
    res_solve = runner.invoke(cli.cli, ["solve", "--save-card", str(card_path)])
    assert res_solve.exit_code == 0 and card_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    ics_out = tmp_path / "mcp_export.ics"
    mcp_res = mcp_server.export_ics_file(output_path=str(ics_out), privacy_mode=True)
    assert mcp_res["events_count"] >= 2 and ics_out.exists()

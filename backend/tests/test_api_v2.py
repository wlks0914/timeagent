"""v2 Headless API 端對端測試（Headless Root / ICS 匯出 / PNG 圖卡 / Telegram Callback / Webhook / Demo）。"""
import dataclasses
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import crypto, main

OWNER = {"Authorization": "Bearer owner-secret"}
WEBHOOK = {"X-Webhook-Token": "hook-secret"}


@pytest.fixture
def client(conn, tmp_path, monkeypatch):
    new_settings = dataclasses.replace(
        main.settings,
        owner_token="owner-secret",
        webhook_token="hook-secret",
        secret_key=Fernet.generate_key().decode(),
        memory_provider="lite",
        memory_dir=str(tmp_path / "memory"),
    )
    monkeypatch.setattr(main, "settings", new_settings)
    monkeypatch.setattr(crypto, "settings", new_settings)
    monkeypatch.setattr("app.config.settings", new_settings)
    monkeypatch.setattr("app.telegram_bot.settings", new_settings)
    main.app.dependency_overrides[main.get_conn] = lambda: conn
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_headless_root_and_openapi_served(client):
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["mode"] == "headless"
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/settings").status_code == 404


def test_multi_provider_models_gemini_and_local_http(client):
    g = client.post(
        "/api/models",
        json={
            "display_name": "Gemini Flash",
            "provider": "gemini_openai",
            "deployment": "gemini-2.5-flash",
            "endpoint": "https://generativelanguage.googleapis.com/v1beta/openai/",
            "api_key": "gem-key-1234",
            "usage": "all",
        },
        headers=OWNER,
    )
    assert g.status_code == 201, g.text
    assert g.json()["provider"] == "gemini_openai"

    loc = client.post(
        "/api/models",
        json={
            "display_name": "Local Engine",
            "provider": "openai_compatible",
            "deployment": "gemma-2-9b",
            "endpoint": "http://127.0.0.1:8000/v1",
            "api_key": "local-secret-9999",
            "usage": "text",
        },
        headers=OWNER,
    )
    assert loc.status_code == 201, loc.text
    assert loc.json()["endpoint"] == "http://127.0.0.1:8000/v1"


def test_events_ics_png_card_and_telegram_callbacks(client):
    c_class = client.post(
        "/api/categories",
        json={"name": "上課", "color": "#4C78A8", "pinned": True, "allow_reschedule": False},
        headers=OWNER,
    )
    assert c_class.status_code == 201
    c_work = client.post(
        "/api/categories",
        json={"name": "工作", "color": "#E45756", "pinned": False, "allow_reschedule": True},
        headers=OWNER,
    )
    assert c_work.status_code == 201

    tomorrow = datetime.now(main.settings.tz).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    e1 = client.post(
        "/api/events",
        json={
            "category_id": c_class.json()["id"],
            "title": "人工智慧實務專題課",
            "start_at": (tomorrow + timedelta(hours=9)).isoformat(),
            "end_at": (tomorrow + timedelta(hours=11)).isoformat(),
            "location": "校區",
            "pinned": True,
        },
        headers=OWNER,
    )
    assert e1.status_code == 201
    e2 = client.post(
        "/api/events",
        json={
            "category_id": c_work.json()["id"],
            "title": "產學對齊會議",
            "start_at": (tomorrow + timedelta(hours=10)).isoformat(),
            "end_at": (tomorrow + timedelta(hours=11)).isoformat(),
            "location": "台中",
            "pinned": False,
        },
        headers=OWNER,
    )
    assert e2.status_code == 201

    # 透過健康 Webhook 送入真實生理負荷狀態
    h_resp = client.post(
        "/api/webhooks/health",
        json={"sleep_hours": 4.5, "hrv_ms": 24, "resting_hr": 79, "subjective_energy": 2},
        headers=WEBHOOK,
    )
    assert h_resp.status_code == 200
    assert h_resp.json()["energy_curve"]["fatigue_level"] == "high"

    # 確認舊版 Demo 與模擬端點皆已移除
    assert client.post("/api/demo/seed", headers=OWNER).status_code == 404
    assert client.post("/api/context/simulate", json={"scenario": "storm_low_sleep"}, headers=OWNER).status_code == 404

    # 測試 PNG 狀態圖卡
    png_resp = client.get("/api/cards/status.png", headers=OWNER)
    assert png_resp.status_code == 200
    assert png_resp.headers["content-type"] == "image/png"
    assert png_resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    # 測試原生行事曆 ICS 匯出（正常模式 vs 隱私模式）
    ics_full = client.get("/api/calendar.ics?token=owner-secret")
    assert ics_full.status_code == 200
    assert "BEGIN:VCALENDAR" in ics_full.text and "人工智慧實務專題課" in ics_full.text

    ics_priv = client.get("/api/calendar.ics?token=owner-secret&privacy=true")
    assert ics_priv.status_code == 200
    assert "人工智慧實務專題課" not in ics_priv.text and "忙" in ics_priv.text

    # 測試 Telegram webhook 文字與按鈕 callback
    tg_status = client.post("/api/telegram/webhook", json={"message": {"text": "/status", "chat": {"id": 1}}})
    assert tg_status.status_code == 200 and tg_status.json()["has_photo"] is True
    assert "inline_keyboard" in tg_status.json()["reply_markup"]

    tg_solve = client.post("/api/telegram/webhook", json={"callback_query": {"id": "cb1", "data": "cmd:solve", "message": {"chat": {"id": 1}}}})
    assert tg_solve.status_code == 200
    assert tg_solve.json()["has_photo"] is True and "CP-SAT" in tg_solve.json()["reply"]


def test_health_webhook_auth_and_memory_api(client):
    bad = client.post("/api/webhooks/health", json={"sleep_hours": 6.0})
    assert bad.status_code == 401

    ok = client.post(
        "/api/webhooks/health",
        json={
            "sleep_samples": [
                {"start": "2026-11-22T00:00:00+08:00", "end": "2026-11-22T06:00:00+08:00", "state": "asleepCore"},
                {"start": "2026-11-22T02:00:00+08:00", "end": "2026-11-22T06:30:00+08:00", "state": "asleepDeep"},
            ],
            "hrv_ms": 50,
            "steps_today": 4200,
        },
        headers=WEBHOOK,
    )
    assert ok.status_code == 200
    assert ok.json()["health"]["sleep_hours"] == 6.5

    m_post = client.post(
        "/api/memory",
        json={"namespace": "preferences", "key": "lunch", "content": "中午十二點固定吃飯不排工作"},
        headers=OWNER,
    )
    assert m_post.status_code == 201
    m_get = client.get("/api/memory?query=吃飯", headers=OWNER)
    assert m_get.status_code == 200 and len(m_get.json()["items"]) == 1

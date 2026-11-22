"""v2 完整 API 端對端測試（PWA / Webhook / Demo Seed / PM / Memory / Telegram / Multi-provider 模型）。"""
import dataclasses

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
    monkeypatch.setattr("app.habits.get_memory_provider", lambda c: main.get_memory_provider(c))
    main.app.dependency_overrides[main.get_conn] = lambda: conn
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_pwa_and_openapi_and_settings_served(client):
    assert client.get("/settings").status_code == 200
    assert "AI 模型清單" in client.get("/settings").text
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/").status_code == 200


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
            "display_name": "Local oMLX",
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


def test_demo_seed_simulate_solve_and_telegram_gateway(client):
    seed = client.post("/api/demo/seed", headers=OWNER)
    assert seed.status_code == 200 and seed.json()["seeded"] is True

    sim = client.post("/api/context/simulate", json={"scenario": "storm_low_sleep"}, headers=OWNER)
    assert sim.status_code == 200
    assert sim.json()["energy_curve"]["fatigue_level"] == "high"

    solved = client.post("/api/schedule/solve", json={"horizon_days": 3, "apply": True}, headers=OWNER)
    assert solved.status_code == 200
    body = solved.json()
    assert body["guard_passed"] is True
    assert len(body["scheduled_tasks"]) >= 3

    # Telegram 指令測試
    tg_fb = client.post("/api/telegram/webhook", json={"message": {"text": "/freebusy", "chat": {"id": 1}}})
    assert tg_fb.status_code == 200 and ("空" in tg_fb.json()["reply"] or "忙" in tg_fb.json()["reply"])

    tg_st = client.post("/api/telegram/webhook", json={"message": {"text": "/status", "chat": {"id": 1}}})
    assert tg_st.status_code == 200 and "精力指數" in tg_st.json()["reply"]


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

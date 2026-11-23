"""模型清單（設定頁）：金鑰加密後才存、回應裡永遠沒有金鑰；端點自動整理；預設只有一個。"""
import dataclasses

import httpx
import openai
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import ai_models, crypto, main

OWNER = {"Authorization": "Bearer owner-secret"}
KEY = "abcd1234efgh5678ijkl9012mnop3456"


@pytest.fixture
def client(conn, monkeypatch):
    monkeypatch.setattr(main, "settings", dataclasses.replace(main.settings, owner_token="owner-secret"))
    monkeypatch.setattr(crypto, "settings", dataclasses.replace(crypto.settings, secret_key=Fernet.generate_key().decode()))
    main.app.dependency_overrides[main.get_conn] = lambda: conn
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def add(client, name="mini", **extra):
    body = {"display_name": name, "deployment": name, "endpoint": "https://demo.openai.azure.com",
            "api_key": KEY, "usage": "all"} | extra
    resp = client.post("/api/models", json=body, headers=OWNER)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_models_api_requires_login(client):
    assert client.get("/api/models").status_code == 401
    assert client.post("/api/models", json={}).status_code == 401


def test_key_is_encrypted_and_never_returned(client, conn):
    saved = add(client)
    listed = client.get("/api/models", headers=OWNER)
    assert KEY not in listed.text and KEY not in str(saved)
    assert saved["key_hint"] == "…3456"
    blob = conn.execute("SELECT api_key_enc FROM ai_model").fetchone()[0]
    assert KEY.encode() not in blob and crypto.decrypt(blob) == KEY


@pytest.mark.parametrize("pasted", [
    "https://demo.openai.azure.com",
    "https://demo.openai.azure.com/",
    "https://demo.openai.azure.com/openai/v1/",
    " https://demo.openai.azure.com/openai/deployments/mini/chat/completions?api-version=2025-01-01-preview ",
])
def test_endpoint_is_normalized(pasted):
    assert ai_models.normalize_endpoint(pasted) == "https://demo.openai.azure.com"


def test_project_endpoint_keeps_only_the_resource():
    assert (ai_models.normalize_endpoint("https://demo.services.ai.azure.com/api/projects/my-proj")
            == "https://demo.services.ai.azure.com")


def test_bad_endpoint_and_missing_key_are_rejected(client):
    body = {"display_name": "x", "deployment": "x", "endpoint": "http://demo.openai.azure.com", "api_key": KEY}
    assert "https://" in client.post("/api/models", json=body, headers=OWNER).json()["detail"]
    body["endpoint"], body["api_key"] = "https://demo.openai.azure.com", ""
    assert client.post("/api/models", json=body, headers=OWNER).status_code == 422


def test_edit_without_key_keeps_the_old_key(client, conn):
    m = add(client)
    body = {k: m[k] for k in ("display_name", "endpoint", "usage", "enabled", "allow_personal_data", "is_default")}
    resp = client.put(f"/api/models/{m['id']}", json=body | {"deployment": "mini-v2", "api_key": ""}, headers=OWNER)
    assert resp.json()["deployment"] == "mini-v2"
    assert crypto.decrypt(conn.execute("SELECT api_key_enc FROM ai_model").fetchone()[0]) == KEY


def test_only_one_default_and_first_model_is_default(client):
    first = add(client, "mini")
    assert first["is_default"]
    add(client, "big", is_default=True)
    defaults = [m["display_name"] for m in client.get("/api/models", headers=OWNER).json() if m["is_default"]]
    assert defaults == ["big"]


def test_deleting_the_default_hands_it_to_the_first_model(client):
    add(client, "mini")
    big = add(client, "big", is_default=True)
    client.delete(f"/api/models/{big['id']}", headers=OWNER)
    left = client.get("/api/models", headers=OWNER).json()
    assert [(m["deployment"], m["is_default"]) for m in left] == [("mini", True)]


def test_reorder_sets_priority_used_by_the_router(client, conn):
    a, b, c = add(client, "a"), add(client, "b"), add(client, "c")
    resp = client.post("/api/models/order", json=[c["id"], a["id"], b["id"]], headers=OWNER)
    assert [m["deployment"] for m in resp.json()] == ["c", "a", "b"]
    from app.ingest.azure_client import pick_models
    assert [r["deployment"] for r in pick_models(conn, "text")] == ["c", "a", "b"]
    assert client.post("/api/models/order", json=[a["id"]], headers=OWNER).status_code == 422


def test_connection_test_explains_azure_errors(client, monkeypatch):
    m = add(client)
    request = httpx.Request("POST", "https://demo.openai.azure.com/openai/v1/chat/completions")

    def wrong_key(*_):
        raise openai.AuthenticationError("bad", response=httpx.Response(401, request=request), body=None)

    monkeypatch.setattr(main.azure_client, "ping", wrong_key)
    result = client.post(f"/api/models/{m['id']}/test", headers=OWNER).json()
    assert result["ok"] is False and "401" in result["message"]

    seen = []
    monkeypatch.setattr(main.azure_client, "ping", lambda endpoint, key, deployment, usage: seen.append(key) or 321)
    result = client.post("/api/models/test", json={"endpoint": "https://demo.openai.azure.com/openai/v1/",
                                                   "deployment": "mini", "model_id": m["id"]}, headers=OWNER).json()
    assert result == {"ok": True, "latency_ms": 321, "message": "連線成功（321 ms）"} and seen == [KEY]


def test_headless_root_and_no_settings_html(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["mode"] == "headless"
    assert client.get("/settings").status_code == 404

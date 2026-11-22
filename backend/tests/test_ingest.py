"""驗收 1、2、3：解析結果先成候選，缺結束時間就問；模型把握度低會自動換模型。"""
import json
from datetime import date
from types import SimpleNamespace

from app.ingest import azure_client
from app.ingest.schema import build_messages, draft_schema
from app.ingest.validate import to_candidate
from conftest import TZ, at


def test_complete_draft_is_ready():
    c = to_candidate({"title": "開會", "date": "2026-11-11", "start_time": "14:00", "end_time": "16:00",
                      "location": None, "category_guess": "工作", "confidence": 0.95}, TZ)
    assert c.ready and (c.start_at, c.end_at) == (at(11, 14), at(11, 16))


def test_missing_end_time_asks_instead_of_guessing():
    c = to_candidate({"title": "看牙醫", "date": "2026-11-06", "start_time": "14:00", "end_time": None,
                      "location": None, "category_guess": "醫療", "confidence": 0.9}, TZ)
    assert not c.ready and c.end_at is None and c.question == "「看牙醫」幾點結束？"


def test_end_before_start_asks():
    c = to_candidate({"title": "夜唱", "date": "2026-11-11", "start_time": "23:00", "end_time": "01:00",
                      "location": None, "category_guess": "休閒", "confidence": 0.9}, TZ)
    assert "跨過午夜" in c.question


def test_schema_is_strict_and_prompt_has_today():
    schema = draft_schema(["工作", "上課"])
    item = schema["schema"]["properties"]["events"]["items"]
    assert schema["strict"] and set(item["required"]) == set(item["properties"])
    assert item["properties"]["category_guess"]["enum"] == ["工作", "上課", "未分類"]
    msgs = build_messages(today=date(2026, 11, 5), tz_name="Asia/Taipei", categories=["工作"], text="明天下午看牙醫")
    assert "2026-11-05（星期四）" in msgs[0]["content"]


def _fake_client(confidence):
    content = json.dumps({"events": [{"title": "開會", "date": "2026-11-11", "start_time": "14:00",
                                      "end_time": "16:00", "location": None, "category_guess": "工作",
                                      "confidence": confidence}]})
    reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **_: reply)))


def test_low_confidence_escalates_to_next_model(conn, monkeypatch):
    for prio, name, personal in [(1, "mini", 1), (2, "third-party", 0), (3, "big", 1)]:
        conn.execute(
            """INSERT INTO ai_model (priority, display_name, provider, deployment, usage, endpoint,
                                     api_key_enc, allow_personal_data)
               VALUES (?, ?, 'azure_openai', ?, 'all', 'https://example.openai.azure.com', ?, ?)""",
            (prio, name, name, b"key", personal),
        )
    used = []

    def fake(model, _decrypt):
        used.append(model["deployment"])
        return _fake_client(0.3 if model["deployment"] == "mini" else 0.9)

    monkeypatch.setattr(azure_client, "_client", fake)
    drafts, model_id, _ = azure_client.extract(conn, bytes.decode, today=date(2026, 11, 5), tz_name="Asia/Taipei",
                                               categories=["工作"], image=b"png-bytes")
    assert used == ["mini", "big"]  # 行程內容不送到不可處理個資的模型
    assert drafts[0]["confidence"] == 0.9 and model_id == 3

    used.clear()
    azure_client.extract(conn, bytes.decode, today=date(2026, 11, 5), tz_name="Asia/Taipei",
                         categories=["工作"], text="週三 14:00 開會，16:00 結束")
    assert "third-party" not in used  # 文字輸入也一樣

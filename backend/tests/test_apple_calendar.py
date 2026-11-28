"""macOS Apple 行事曆原生連接器、DB 遷移、MCP 工具與 CLI 整合測試。"""
from __future__ import annotations

import json
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from app import cli, config, db, mcp_server, repo
from app.calendars import apple


def _use_tmp_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> config.Settings:
    db_file = tmp_path / "timeagent.db"
    cfg = config.Settings(
        db_path=str(db_file),
        memory_dir=str(tmp_path / "memory"),
        auto_export_ics=True,
    )
    monkeypatch.setattr(mcp_server, "settings", cfg)
    monkeypatch.setattr(config, "settings", cfg)
    monkeypatch.setattr(cli, "settings", cfg)
    return cfg


def test_legacy_db_migrates_calendar_source_to_allow_apple(tmp_path: Path) -> None:
    """既有舊版 DB（CHECK 不含 'apple'）在 init_db 後應自動升級並保留既有資料。"""
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE category (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL UNIQUE,
          color TEXT NOT NULL DEFAULT '#4C78A8',
          pinned INTEGER NOT NULL DEFAULT 0,
          allow_reschedule INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL
        );
        CREATE TABLE calendar_source (
          id INTEGER PRIMARY KEY,
          kind TEXT NOT NULL CHECK (kind IN ('google','caldav','ics_url','ics_file')),
          name TEXT NOT NULL,
          config_enc BLOB,
          default_category_id INTEGER REFERENCES category(id),
          sync_token TEXT,
          last_sync_at TEXT,
          last_status TEXT NOT NULL DEFAULT 'never' CHECK (last_status IN ('never','ok','error'))
        );
        INSERT INTO category (id, name, created_at) VALUES (1, '個人與生活', '2026-11-01T00:00:00+00:00');
        INSERT INTO calendar_source (id, kind, name, default_category_id, last_status)
        VALUES (10, 'ics_file', '/tmp/old.ics', 1, 'ok');
        """
    )
    conn.commit()

    db.init_db(conn)

    # 舊資料仍完整保留
    old_row = conn.execute("SELECT * FROM calendar_source WHERE id = 10").fetchone()
    assert old_row is not None
    assert old_row["kind"] == "ics_file"
    assert old_row["name"] == "/tmp/old.ics"

    # 新資料可寫入 kind='apple'
    src_id = apple.ensure_source(conn, "行事曆", 1)
    new_row = conn.execute("SELECT * FROM calendar_source WHERE id = ?", (src_id,)).fetchone()
    assert new_row is not None
    assert new_row["kind"] == "apple"
    assert new_row["name"] == "行事曆"
    conn.close()


def test_apple_jxa_list_and_fetch_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(apple, "is_supported", lambda: True)

    def fake_run(cmd, capture_output, text, timeout, check):
        assert cmd[:3] == ["osascript", "-l", "JavaScript"]
        if "--" not in cmd:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    [
                        {"name": "行事曆", "writable": True, "description": ""},
                        {"name": "台灣節日", "writable": False, "description": "Holidays"},
                    ]
                ),
                stderr="",
            )
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {
                    "calendar": "行事曆",
                    "writable": True,
                    "events": [
                        {
                            "uid": "APPLE-UID-1",
                            "title": "牙醫回診",
                            "location": "北屯診所",
                            "start_iso": "2026-11-29T02:00:00.000Z",
                            "end_iso": "2026-11-29T03:00:00.000Z",
                            "allday": False,
                        },
                        {
                            "uid": "APPLE-UID-ALLDAY",
                            "title": "假日",
                            "location": None,
                            "start_iso": "2026-11-29T00:00:00.000Z",
                            "end_iso": "2026-11-30T00:00:00.000Z",
                            "allday": True,
                        },
                    ],
                }
            ),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    cals = apple.list_calendars()
    assert len(cals) == 2
    assert cals[0]["name"] == "行事曆" and cals[0]["writable"] is True

    start = datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)
    items, skipped_all_day, writable = apple.fetch_events("行事曆", start, end)
    assert writable is True
    assert skipped_all_day == 1
    assert len(items) == 1
    assert items[0]["uid"] == "APPLE-UID-1"
    assert items[0]["title"] == "牙醫回診"
    assert items[0]["location"] == "北屯診所"


def test_apple_permission_error_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(apple, "is_supported", lambda: True)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(
            returncode=1, stdout="", stderr="execution error: Not authorized to send Apple events to Calendar. (-1743)"
        ),
    )
    with pytest.raises(apple.AppleCalendarError, match="-1743"):
        apple.list_calendars()


def test_mcp_apple_full_bidirectional_flow(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = _use_tmp_settings(monkeypatch, tmp_path)
    monkeypatch.setattr(apple, "is_supported", lambda: True)

    now = datetime.now(cfg.tz).replace(minute=0, second=0, microsecond=0)
    tomorrow = now + timedelta(days=1)

    # 模擬本機 Apple 行事曆狀態
    fake_store: dict[str, list[dict]] = {
        "行事曆": [
            {
                "uid": "UID-EXIST-1",
                "title": "本機既有行程",
                "location": "家裡",
                "start_at": tomorrow.replace(hour=9),
                "end_at": tomorrow.replace(hour=10),
            }
        ],
        "台灣節日": [],
    }
    created_calls: list[dict] = []
    updated_calls: list[dict] = []
    deleted_calls: list[tuple[str, str]] = []

    monkeypatch.setattr(
        apple,
        "list_calendars",
        lambda: [
            {"name": "行事曆", "writable": True, "description": ""},
            {"name": "台灣節日", "writable": False, "description": ""},
        ],
    )

    def fake_fetch(cal_name: str, start: datetime, end: datetime):
        writable = cal_name != "台灣節日"
        return list(fake_store.get(cal_name, [])), 0, writable

    def fake_create(cal_name: str, *, title, start_at, end_at, location=None, description=None):
        uid = f"UID-NEW-{len(created_calls) + 1}"
        entry = {
            "uid": uid,
            "title": title,
            "location": location,
            "start_at": start_at,
            "end_at": end_at,
        }
        fake_store[cal_name].append(entry)
        created_calls.append({"calendar": cal_name, **entry})
        return {"calendar": cal_name, "uid": uid, "title": title}

    def fake_update(cal_name: str, uid: str, *, title=None, start_at=None, end_at=None, location=None, update_location=False):
        updated_calls.append(
            {
                "calendar": cal_name,
                "uid": uid,
                "title": title,
                "start_at": start_at,
                "end_at": end_at,
                "location": location,
                "update_location": update_location,
            }
        )
        return {"updated": True, "calendar": cal_name, "uid": uid}

    def fake_delete(cal_name: str, uid: str):
        deleted_calls.append((cal_name, uid))
        fake_store[cal_name] = [e for e in fake_store[cal_name] if e["uid"] != uid]
        return {"deleted": True, "calendar": cal_name, "uid": uid}

    monkeypatch.setattr(apple, "fetch_events", fake_fetch)
    monkeypatch.setattr(apple, "create_event", fake_create)
    monkeypatch.setattr(apple, "update_event", fake_update)
    monkeypatch.setattr(apple, "delete_event", fake_delete)

    # 1. 列出 Apple 行事曆
    listed = mcp_server.list_apple_calendars()
    assert listed["supported"] is True
    assert listed["count"] == 2
    assert listed["default_apple_calendar"] is None

    # 唯讀日曆不可設為預設寫回
    with pytest.raises(ValueError, match="唯讀"):
        mcp_server.sync_apple_calendar("台灣節日", set_as_default=True)

    # 2. 同步可寫入日曆並設為預設寫回
    synced = mcp_server.sync_apple_calendar("行事曆", category="個人與生活", set_as_default=True)
    assert synced["imported_count"] == 1
    assert synced["default_apple_calendar"] == "行事曆"
    assert synced["missing_in_apple"] == []

    # 3. 透過鑽石閘門建立行程 -> 自動寫回預設 Apple 行事曆並連結 external_uid
    date_str = tomorrow.strftime("%Y-%m-%d")
    staged = mcp_server.stage_event_draft(
        title="與教授討論實驗",
        date=date_str,
        start_time="14:00",
        end_time="15:00",
        category="學習與專案",
        location="實驗室",
        end_time_explicit=True,
        user_utterance="明天下午兩點到三點跟教授討論實驗",
    )
    assert staged["status"] == "draft"
    assert staged["candidate"]["apple_calendar"] == "行事曆"

    confirmed = mcp_server.confirm_event_draft(staged["job_id"])
    assert confirmed["status"] == "confirmed"
    assert confirmed["apple_sync"]["synced"] is True
    assert confirmed["apple_sync"]["calendar"] == "行事曆"
    assert confirmed["apple_sync"]["uid"] == "UID-NEW-1"
    ev_id = confirmed["event_id"]

    # 4. 建立僅存本地的行程（在 stage 階段設 sync_to_apple=False，confirm 不需重複傳也能保持僅存本地）
    staged_local = mcp_server.stage_event_draft(
        title="僅存本地草稿",
        date=date_str,
        start_time="16:00",
        end_time="17:00",
        end_time_explicit=True,
        sync_to_apple=False,
    )
    assert staged_local["candidate"]["apple_calendar"] is None
    confirmed_local = mcp_server.confirm_event_draft(staged_local["job_id"])
    assert "apple_sync" not in confirmed_local
    assert len(created_calls) == 1

    # 5. 修改行程 -> 自動同步更新到 Apple 行事曆
    upd = mcp_server.update_event(
        ev_id,
        title="與教授討論實驗（改期）",
        start_iso=tomorrow.replace(hour=15, minute=0).isoformat(),
        end_iso=tomorrow.replace(hour=16, minute=0).isoformat(),
    )
    assert upd["apple_sync"]["synced"] is True
    assert updated_calls[-1]["uid"] == "UID-NEW-1"
    assert updated_calls[-1]["title"] == "與教授討論實驗（改期）"

    # 6. 外部刪除保守策略：若 Apple 端刪了 UID-EXIST-1，再次同步不得自動刪除本地行程
    fake_store["行事曆"] = [e for e in fake_store["行事曆"] if e["uid"] != "UID-EXIST-1"]
    resync = mcp_server.sync_apple_calendar("行事曆", category="個人與生活")
    assert len(resync["missing_in_apple"]) == 1
    assert resync["missing_in_apple"][0]["title"] == "本機既有行程"
    assert resync["missing_in_apple_note"] is not None

    # 7. 明確刪除並指定 sync_apple=True
    deleted = mcp_server.delete_event(ev_id, sync_apple=True)
    assert deleted["apple_sync"]["synced"] is True
    assert deleted_calls == [("行事曆", "UID-NEW-1")]


def test_cli_apple_commands(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = _use_tmp_settings(monkeypatch, tmp_path)
    monkeypatch.setattr(apple, "is_supported", lambda: True)
    monkeypatch.setattr(
        apple,
        "list_calendars",
        lambda: [{"name": "行事曆", "writable": True, "description": ""}],
    )
    tomorrow = datetime.now(cfg.tz).replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
    monkeypatch.setattr(
        apple,
        "fetch_events",
        lambda cal_name, s, e: (
            [
                {
                    "uid": "CLI-UID-1",
                    "title": "CLI 同步測試",
                    "location": None,
                    "start_at": tomorrow,
                    "end_at": tomorrow + timedelta(hours=1),
                }
            ],
            0,
            True,
        ),
    )

    runner = CliRunner()
    res_list = runner.invoke(cli.cli, ["apple-calendars"])
    assert res_list.exit_code == 0, res_list.output
    assert "行事曆" in res_list.output

    res_sync = runner.invoke(cli.cli, ["sync-apple", "行事曆", "--set-default"])
    assert res_sync.exit_code == 0, res_sync.output
    assert "同步 1 筆行程" in res_sync.output
    assert "預設寫回日曆" in res_sync.output

"""零金鑰 Host-LLM-First MCP 伺服器、設定載入、預設分類與結構化 WBS 完整測試。"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from icalendar import Calendar
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app import config, mcp_server, pm_planner, repo
from app.db import DEFAULT_CATEGORIES, connect, ensure_default_categories, init_db
from conftest import TZ, at


@pytest.fixture
def isolated_mcp(tmp_path, monkeypatch):
    """將 MCP 設定與所有檔案輸出完全隔離至 tmp_path。"""
    db_file = tmp_path / "timeagent.db"
    cfg = dataclasses.replace(
        config.settings,
        db_path=str(db_file),
        memory_provider="lite",
        memory_dir=str(tmp_path / "memory"),
        auto_export_ics=True,
        timezone="Asia/Taipei",
    )
    monkeypatch.setattr(config, "settings", cfg)
    monkeypatch.setattr(mcp_server, "settings", cfg)
    monkeypatch.setattr("app.ingest.service.settings", cfg)
    return cfg, tmp_path


# ---------- 1. config.py：預設路徑與 .env 載入 ----------

def test_config_default_data_dir_and_settings_defaults(monkeypatch, tmp_path):
    monkeypatch.delenv("TP_DATA_DIR", raising=False)
    monkeypatch.delenv("TP_DB_PATH", raising=False)
    monkeypatch.delenv("TP_MEMORY_DIR", raising=False)
    monkeypatch.delenv("TP_AUTO_EXPORT_ICS", raising=False)

    assert config._default_data_dir() == Path.home() / ".timeagent"

    custom_dir = tmp_path / "custom_ta"
    monkeypatch.setenv("TP_DATA_DIR", str(custom_dir))
    assert config._default_data_dir() == custom_dir

    fresh = config.Settings()
    assert fresh.db_path == str(custom_dir / "timeagent.db")
    assert fresh.memory_dir == str(custom_dir / "memory")
    assert fresh.auto_export_ics is True
    assert fresh.memory_provider == "lite"

    monkeypatch.setenv("TP_AUTO_EXPORT_ICS", "0")
    assert config.Settings().auto_export_ics is False


def test_config_dotenv_autoload_respects_existing_env(monkeypatch, tmp_path):
    fake_home = tmp_path / "home"
    user_env = fake_home / ".timeagent" / ".env"
    user_env.parent.mkdir(parents=True)
    user_env.write_text(
        "TP_TIMEZONE=UTC\nTP_CWA_TEST_VAR=from_user_env\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.setenv("TP_TIMEZONE", "Asia/Taipei")
    monkeypatch.delenv("TP_CWA_TEST_VAR", raising=False)

    config._load_env_files()
    assert os.environ["TP_TIMEZONE"] == "Asia/Taipei"
    assert os.environ["TP_CWA_TEST_VAR"] == "from_user_env"


# ---------- 2. db.py：init_db 不自動塞分類、ensure_default_categories 冪等 ----------

def test_init_db_leaves_categories_empty_and_ensure_seeds_five(conn):
    assert conn.execute("SELECT COUNT(*) FROM category").fetchone()[0] == 0

    cats = ensure_default_categories(conn)
    assert len(cats) == 5
    names = [c["name"] for c in cats]
    assert names == [d["name"] for d in DEFAULT_CATEGORIES]

    by_name = {c["name"]: c for c in cats}
    assert by_name["工作"]["allow_reschedule"] is True and by_name["工作"]["pinned"] is False
    assert by_name["固定課表與會議"]["pinned"] is True and by_name["固定課表與會議"]["allow_reschedule"] is False
    assert by_name["醫療與重要事項"]["pinned"] is True and by_name["醫療與重要事項"]["allow_reschedule"] is False

    # 冪等重呼不重複寫入
    cats_again = ensure_default_categories(conn)
    assert len(cats_again) == 5

    # 若資料表已有自訂分類，ensure_default_categories 不主動覆寫或補寫
    c2 = connect(":memory:")
    init_db(c2)
    with c2:
        repo.insert_category(c2, "自訂分類", allow_reschedule=True)
    existing = ensure_default_categories(c2)
    assert [c["name"] for c in existing] == ["自訂分類"]
    c2.close()


# ---------- 3. pm_planner.py：結構化 WBS DAG 驗證與通用拆解 ----------

def test_create_structured_wbs_validates_dag_and_calibrates(conn):
    now = at(11, 8)
    pid = pm_planner.create_project(conn, "學位論文初稿", deadline_at=at(15, 22))

    # 模擬過去完成任務（實際工時為預估的 1.5 倍）
    old_pid = pm_planner.create_project(conn, "舊專案")
    old_tid = pm_planner.add_project_task(conn, old_pid, "舊任務", estimated_minutes=60)
    with conn:
        conn.execute("UPDATE project_task SET status='done', actual_minutes=90 WHERE id=?", (old_tid,))

    # 故意讓 task 0 相依 task 1，驗證拓撲排序插入與工時上限夾逼
    spec = [
        {"title": "撰寫實驗章節", "estimated_minutes": 60, "energy_level": "high", "priority": 5, "depends_on_index": 1},
        {"title": "整理數據圖表", "estimated_minutes": 3, "energy_level": "medium", "priority": 4, "deadline_iso": "2026-11-12T18:00:00"},
        {"title": "全文排版校對", "estimated_minutes": 999, "energy_level": "low", "priority": 2, "depends_on_index": 0},
    ]
    created = pm_planner.create_structured_wbs(conn, pid, spec, TZ, now)
    assert len(created) == 3
    assert created[0]["depends_on_task_id"] == created[1]["task_id"]
    assert created[1]["depends_on_task_id"] is None
    assert created[2]["depends_on_task_id"] == created[0]["task_id"]

    # clamping 5..480 與校準倍率 1.5x
    assert created[1]["estimated_minutes"] == 5
    assert created[2]["estimated_minutes"] == 480
    assert created[0]["calibrated_minutes"] == 90
    assert created[1]["deadline_at"] is not None


def test_create_structured_wbs_rejects_bad_inputs_atomically(conn):
    now = at(11, 8)
    with pytest.raises(KeyError):
        pm_planner.create_structured_wbs(conn, 9999, [{"title": "x"}], TZ, now)

    pid = pm_planner.create_project(conn, "測試專案")

    for bad_spec in [
        [],
        [{"title": "  "}],
        [{"title": "超界相依", "depends_on_index": 2}],
        [{"title": "負數相依", "depends_on_index": -1}],
        [{"title": "自我相依", "depends_on_index": 0}],
        [{"title": "A", "depends_on_index": 1}, {"title": "B", "depends_on_index": 0}],
        [
            {"title": "A", "depends_on_index": 2},
            {"title": "B", "depends_on_index": 0},
            {"title": "C", "depends_on_index": 1},
        ],
        [{"title": "錯誤精力", "energy_level": "ultra"}],
    ]:
        with pytest.raises(ValueError):
            pm_planner.create_structured_wbs(conn, pid, bad_spec, TZ, now)
        assert conn.execute("SELECT COUNT(*) FROM project_task WHERE project_id = ?", (pid,)).fetchone()[0] == 0


def test_decompose_goal_to_wbs_uses_domain_neutral_templates(conn):
    now = at(11, 8)
    pid = pm_planner.create_project(conn, "搬家準備")
    tids = pm_planner.decompose_goal_to_wbs(conn, pid, "整理行李與打包", TZ, now)
    assert len(tids) == 4
    rows = conn.execute("SELECT title FROM project_task WHERE project_id = ? ORDER BY id", (pid,)).fetchall()
    titles = [r["title"] for r in rows]
    assert titles == [
        "整理行李與打包：目標盤點與規劃",
        "整理行李與打包：核心執行階段",
        "整理行李與打包：檢查修正與測試",
        "整理行李與打包：收尾整理與交付",
    ]


def test_decompose_goal_to_wbs_uses_ai_when_configured_and_falls_back_on_error(conn, monkeypatch):
    import json
    from types import SimpleNamespace
    from cryptography.fernet import Fernet
    from app import ai_models, config, crypto

    monkeypatch.setattr(crypto, "settings", SimpleNamespace(secret_key=Fernet.generate_key().decode()))
    monkeypatch.setattr(config, "settings", crypto.settings)
    ai_models.save(
        conn,
        crypto.encrypt,
        {
            "display_name": "Local AI",
            "provider": "openai_compatible",
            "deployment": "local-planner",
            "usage": "text",
            "endpoint": "http://127.0.0.1:18000/v1",
            "enabled": True,
            "allow_personal_data": True,
            "is_default": True,
        },
        "dummy-key",
    )

    class FakeCompletions:
        def __init__(self, fail: bool = False):
            self.fail = fail

        def create(self, **kwargs):
            if self.fail:
                raise RuntimeError("simulated timeout")
            payload = {
                "tasks": [
                    {"title": "蒐集文獻架構", "estimated_minutes": 45, "energy_level": "high", "priority": 5, "depends_on_indices": []},
                    {"title": "撰寫實驗章節", "estimated_minutes": 90, "energy_level": "high", "priority": 5, "depends_on_indices": [0]},
                    {"title": "繪製圖表核對", "estimated_minutes": 60, "energy_level": "medium", "priority": 4, "depends_on_indices": [0, 1]},
                ]
            }
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload, ensure_ascii=False)))])

    monkeypatch.setattr("app.ingest.azure_client._openai", lambda *a, **kw: SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(False))))
    now = at(11, 8)
    pid = pm_planner.create_project(conn, "專題實測報告")
    tids = pm_planner.decompose_goal_to_wbs(conn, pid, "撰寫 IEEE 評測報告", TZ, now)
    assert len(tids) == 3
    rows = conn.execute("SELECT id, title FROM project_task WHERE project_id = ? ORDER BY id", (pid,)).fetchall()
    assert [r["title"] for r in rows] == ["蒐集文獻架構", "撰寫實驗章節", "繪製圖表核對"]
    deps = conn.execute("SELECT depends_on_task_id FROM project_task_dep WHERE task_id = ? ORDER BY depends_on_task_id", (tids[2],)).fetchall()
    assert [d["depends_on_task_id"] for d in deps] == [tids[0], tids[1]]

    # 失敗時安全降級回 4 筆中立模板
    monkeypatch.setattr("app.ingest.azure_client._openai", lambda *a, **kw: SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(True))))
    pid2 = pm_planner.create_project(conn, "備援專案")
    tids2 = pm_planner.decompose_goal_to_wbs(conn, pid2, "備援流程", TZ, now)
    assert len(tids2) == 4


# ---------- 4. mcp_server.py：Host-LLM-First 完整工具集 ----------

def test_mcp_stage_diamond_gate_confirm_and_auto_export_ics(isolated_mcp):
    cfg, tmp_path = isolated_mcp

    cats = mcp_server.list_categories()
    assert len(cats) == 5

    # 1) 缺結束時間 -> needs_info，不碰 event 表
    missing_end = mcp_server.stage_event_draft(
        title="看牙醫",
        date="2026-11-27",
        start_time="14:00",
        category="醫療與重要事項",
    )
    assert missing_end["status"] == "needs_info"
    assert missing_end["ready"] is False
    assert "幾點結束" in missing_end["question"]
    assert mcp_server.list_events(days=365)["count"] == 0

    with pytest.raises(ValueError):
        mcp_server.confirm_event_draft(missing_end["job_id"])

    # 2) end <= start -> needs_info
    bad_range = mcp_server.stage_event_draft(
        title="夜唱",
        date="2026-11-27",
        start_time="23:00",
        end_time="01:00",
    )
    assert bad_range["status"] == "needs_info" and bad_range["ready"] is False

    # 3) 補齊欄位 -> draft（仍未寫入 event 表）
    tomorrow = (datetime.now(cfg.tz) + timedelta(days=1)).strftime("%Y-%m-%d")
    staged = mcp_server.stage_event_draft(
        title="看牙醫",
        date=tomorrow,
        start_time="14:00",
        end_time="15:30",
        category="醫療與重要事項",
        location="微笑牙醫診所",
        pinned=True,
        energy_level="high",
    )
    assert staged["status"] == "draft" and staged["ready"] is True
    assert staged["candidate"]["pinned"] is True
    assert staged["candidate"]["energy_level"] == "high"
    assert mcp_server.list_events(days=7)["count"] == 0

    # 4) confirm_event_draft -> 寫入 event + event_meta + 自動輸出 calendar.ics
    confirmed = mcp_server.confirm_event_draft(staged["job_id"])
    assert confirmed["status"] == "confirmed"
    assert confirmed["title"] == "看牙醫"
    assert confirmed["pinned"] is True
    assert confirmed["energy_level"] == "high"
    ics_file = tmp_path / "calendar.ics"
    assert confirmed["ics_path"] == str(ics_file)
    assert ics_file.exists() and "看牙醫" in ics_file.read_text(encoding="utf-8")

    # 重複 confirm 必須失敗
    with pytest.raises(ValueError):
        mcp_server.confirm_event_draft(staged["job_id"])
    with pytest.raises(KeyError):
        mcp_server.confirm_event_draft(99999)

    # 5) 舊工具 draft_event 在零金鑰模式下優雅引導使用 stage_event_draft
    fallback = mcp_server.draft_event("明天下午三點開會")
    assert fallback["status"] == "use_stage_event_draft" and fallback["ready"] is False


def test_mcp_event_crud_pin_list_and_todos(isolated_mcp):
    cfg, tmp_path = isolated_mcp
    now = datetime.now(cfg.tz)
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")

    draft = mcp_server.stage_event_draft(
        title="產品評審",
        date=tomorrow,
        start_time="10:00",
        end_time="11:30",
        category="工作",
        location="會議室 A",
        energy_level="medium",
    )
    ev_res = mcp_server.confirm_event_draft(draft["job_id"])
    eid = ev_res["event_id"]

    # 插入一筆已結束的過去行程，驗證 include_past_hours
    conn = connect(cfg.db_path)
    with conn:
        past_id = repo.insert_event(
            conn,
            category_id=1,
            title="晨間立會",
            start_at=now - timedelta(hours=4),
            end_at=now - timedelta(hours=3),
        )
    conn.close()

    upcoming = mcp_server.list_events(days=7)
    assert [e["id"] for e in upcoming["events"]] == [eid]
    with_past = mcp_server.list_events(days=7, include_past_hours=6)
    assert {e["id"] for e in with_past["events"]} == {past_id, eid}
    filtered = mcp_server.list_events(days=7, category="工作")
    assert filtered["count"] == 1 and filtered["events"][0]["title"] == "產品評審"

    # free_busy 不外流名稱
    fb = mcp_server.free_busy(days=3)
    assert "產品評審" not in fb and "忙" in fb

    # update_event & pin_event
    new_start = (now + timedelta(days=1)).replace(hour=13, minute=0, second=0, microsecond=0)
    new_end = new_start + timedelta(hours=2)
    upd = mcp_server.update_event(
        eid,
        title="產品評審（改期）",
        start_iso=new_start.isoformat(),
        end_iso=new_end.isoformat(),
        energy_level="high",
    )
    assert upd["updated"] is True
    assert upd["title"] == "產品評審（改期）"
    assert upd["energy_level"] == "high"
    assert (tmp_path / "calendar.ics").exists()

    pinned = mcp_server.pin_event(eid, pinned=True)
    assert pinned["pinned"] is True

    # delete_event
    deleted = mcp_server.delete_event(eid)
    assert deleted["deleted"] == eid
    assert mcp_server.list_events(days=7)["count"] == 0

    # manage_todos CRUD
    t_add = mcp_server.manage_todos(
        action="add",
        title="繳交電費",
        category="個人與生活",
        remind_iso=(now + timedelta(days=1)).isoformat(),
    )
    tid = t_add["todo_id"]
    t_list = mcp_server.manage_todos(action="list")
    assert t_list["count"] == 1 and t_list["todos"][0]["done"] is False

    t_done = mcp_server.manage_todos(action="complete", todo_id=tid)
    assert t_done["done"] is True
    t_del = mcp_server.manage_todos(action="delete", todo_id=tid)
    assert t_del["deleted"] == tid
    assert mcp_server.manage_todos(action="list")["count"] == 0


def test_mcp_import_and_export_ics_idempotent_and_webcal(isolated_mcp, monkeypatch):
    cfg, tmp_path = isolated_mcp
    tomorrow = (datetime.now(cfg.tz) + timedelta(days=1)).strftime("%Y%m%d")
    ics_payload = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:course-101@uni.edu\r\n"
        f"DTSTART;TZID=Asia/Taipei:{tomorrow}T090000\r\n"
        f"DTEND;TZID=Asia/Taipei:{tomorrow}T110000\r\n"
        "SUMMARY:演算法課程\r\n"
        "LOCATION:工學館 301\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    ).encode("utf-8")

    local_ics = tmp_path / "courses.ics"
    local_ics.write_bytes(ics_payload)

    res1 = mcp_server.import_ics(str(local_ics), category="固定課表與會議")
    assert res1["imported_count"] == 1
    assert res1["kind"] == "ics_file"
    assert Path(res1["ics_path"]).exists()

    # 重複匯入相同來源應冪等更新，不重複建立
    res2 = mcp_server.import_ics(str(local_ics), category="固定課表與會議")
    assert res2["source_id"] == res1["source_id"]
    assert mcp_server.list_events(days=7)["count"] == 1

    # 測試 webcal:// 轉 https:// 訂閱匯入
    requested_urls: list[str] = []

    def fake_get(url, timeout=15.0, follow_redirects=True):
        requested_urls.append(url)
        webcal_bytes = (
            ics_payload.decode("utf-8")
            .replace("course-101@uni.edu", "sub-202@uni.edu")
            .replace("演算法課程", "系務會議")
            .encode("utf-8")
        )
        return httpx.Response(200, request=httpx.Request("GET", url), content=webcal_bytes)

    monkeypatch.setattr(httpx, "get", fake_get)
    res_webcal = mcp_server.import_ics("webcal://example.com/cal.ics")
    assert requested_urls == ["https://example.com/cal.ics"]
    assert res_webcal["kind"] == "ics_url"
    assert mcp_server.list_events(days=7)["count"] == 2

    # export_ics_file 預設路徑與隱私模式
    exp_default = mcp_server.export_ics_file()
    assert exp_default["output_path"] == str(tmp_path / "calendar.ics")
    parsed_cal = Calendar.from_ical(Path(exp_default["output_path"]).read_bytes())
    assert any(c.name == "VEVENT" for c in parsed_cal.subcomponents)

    priv_path = tmp_path / "privacy.ics"
    mcp_server.export_ics_file(output_path=str(priv_path), privacy_mode=True)
    priv_text = priv_path.read_text(encoding="utf-8")
    assert "演算法課程" not in priv_text and "忙" in priv_text


def test_mcp_wbs_health_memory_cpsat_and_snapshot_flow(isolated_mcp):
    cfg, tmp_path = isolated_mcp
    now = datetime.now(cfg.tz)
    dl_iso = (now + timedelta(days=2)).replace(hour=22, minute=0, second=0, microsecond=0).isoformat()

    # 1) 儲存 chronotype 記憶（偵測 morning）
    mem_save = mcp_server.memory_recall_and_save(
        action="save",
        query_or_content="我是早鳥型，早上九點到十二點專注力最高",
        namespace="preferences",
        key="chronotype",
    )
    assert mem_save["saved"]["metadata"]["chronotype"] == "morning"

    mem_night = mcp_server.memory_recall_and_save(
        action="save",
        query_or_content="night owl 深夜專注",
        namespace="preferences",
        key="chronotype",
    )
    assert mem_night["saved"]["metadata"]["chronotype"] == "night"

    mem_rec = mcp_server.memory_recall_and_save(action="recall", query_or_content="night", namespace="preferences")
    assert len(mem_rec["items"]) >= 1

    # 2) context_sync 口頭回報睡眠與主觀精力
    ctx_res = mcp_server.context_sync(sync_external=False, sleep_hours=4.8, subjective_energy=2)
    assert ctx_res["recorded_health"]["sleep_hours"] == 4.8
    assert ctx_res["energy_curve"]["fatigue_level"] == "high"
    assert ctx_res["energy_curve"]["recovery_break_minutes"] == 20
    assert ctx_res["habit_profile"]["chronotype"] == "night"

    # 3) 建立結構化 WBS 專案並完成其中一項以校準工時
    wbs_res = mcp_server.create_project_wbs(
        project_name="專題開發",
        goal_text="完成 MCP 插件",
        deadline_iso=dl_iso,
        tasks=[
            {"title": "架構設計", "estimated_minutes": 60, "energy_level": "high", "priority": 5},
            {"title": "核心實作", "estimated_minutes": 90, "energy_level": "high", "priority": 5, "depends_on_index": 0},
            {"title": "整合測試", "estimated_minutes": 45, "energy_level": "medium", "priority": 4, "depends_on_index": 1},
        ],
    )
    assert len(wbs_res["task_ids"]) == 3

    # fallback 無 tasks 走通用拆解
    wbs_fallback = mcp_server.create_project_wbs(project_name="日常整理", goal_text="年度報稅")
    assert len(wbs_fallback["task_ids"]) == 4

    # 完成任務 0 並記錄實際工時（90 / 60 = 1.5x）
    comp = mcp_server.complete_project_task(wbs_res["task_ids"][0], actual_minutes=90)
    assert comp["status"] == "done"
    assert comp["habit_distilled"]["duration_multiplier"] == 1.5

    # 4) CP-SAT 聯合排程 + 自動匯出 ICS + 快照列表與還原
    solved = mcp_server.solve_schedule_cpsat(horizon_days=3, apply=True)
    assert solved["solved"] is True and solved["guard_passed"] is True
    assert solved["timezone"] == "Asia/Taipei"
    assert solved["snapshot_id"] is not None
    assert solved["ics_path"] == str(tmp_path / "calendar.ics")
    assert Path(solved["ics_path"]).exists()

    scheduled_items = [t for t in solved["scheduled_tasks"] if t["status"] == "scheduled"]
    assert scheduled_items
    assert scheduled_items[0]["start_local"] and "(週" in scheduled_items[0]["start_local"]
    assert scheduled_items[0]["start_iso"].endswith("+08:00")

    projects_res = mcp_server.list_projects_and_tasks()
    assert projects_res["count"] == len(projects_res["projects"]) >= 2
    assert projects_res["task_count"] >= 7
    assert projects_res["timezone"] == "Asia/Taipei"
    assert projects_res["today"] == now.strftime("%Y-%m-%d")
    assert "(週" in projects_res["now_local"]
    projects = projects_res["projects"]
    done_tasks = [t for p in projects for t in p["tasks"] if t.get("scheduled_start")]
    assert done_tasks and "(週" in done_tasks[0]["scheduled_start_local"]

    snaps = mcp_server.list_snapshots(limit=5)
    assert len(snaps) >= 1 and snaps[0]["id"] == solved["snapshot_id"]

    restored = mcp_server.snapshot_restore(solved["snapshot_id"])
    assert restored["undo_to"] is not None
    assert restored["ics_path"] == str(tmp_path / "calendar.ics")


def test_mcp_stdio_roundtrip(tmp_path):
    """實際透過 MCP stdio 子程序驗證 timeagent-mcp 工具註冊與零金鑰操作流程。"""
    backend_dir = Path(__file__).resolve().parent.parent
    env = {
        **os.environ,
        "TP_DATA_DIR": str(tmp_path),
        "TP_DB_PATH": str(tmp_path / "stdio.db"),
        "TP_MEMORY_DIR": str(tmp_path / "memory"),
        "TP_MEMORY_PROVIDER": "lite",
    }
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        cwd=str(backend_dir),
        env=env,
    )

    async def _run():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools_resp = await session.list_tools()
                tools_by_name = {t.name: t for t in tools_resp.tools}
                tool_names = set(tools_by_name)
                expected = {
                    "list_categories",
                    "list_events",
                    "free_busy",
                    "stage_event_draft",
                    "confirm_event_draft",
                    "draft_event",
                    "update_event",
                    "delete_event",
                    "pin_event",
                    "manage_todos",
                    "import_ics",
                    "export_ics_file",
                    "list_projects_and_tasks",
                    "create_project_wbs",
                    "complete_project_task",
                    "solve_schedule_cpsat",
                    "list_snapshots",
                    "snapshot_restore",
                    "context_sync",
                    "memory_recall_and_save",
                }
                assert expected <= tool_names

                # 驗證 tools/list JSON Schema 暴露來源閘門說明與 WBS 結構化欄位
                stage_schema = tools_by_name["stage_event_draft"].model_dump(by_alias=True)["inputSchema"]
                stage_props = stage_schema["properties"]
                assert "NEVER default to +1 hour, pass null" in stage_props["end_time"]["description"]
                assert "end_time_explicit" in stage_props
                assert "user_utterance" in stage_props

                wbs_schema = tools_by_name["create_project_wbs"].model_dump(by_alias=True)["inputSchema"]
                wbs_schema_str = json.dumps(wbs_schema, ensure_ascii=False)
                assert "dependency_mode" in wbs_schema["properties"]
                assert "depends_on_index" in wbs_schema_str
                assert "depends_on_indices" in wbs_schema_str

                # 空專案時 list_projects_and_tasks 回傳結構化 dict 而非空陣列
                empty_proj_res = await session.call_tool("list_projects_and_tasks", {})
                assert not empty_proj_res.is_error
                empty_proj_data = json.loads(empty_proj_res.content[0].text)
                assert empty_proj_data["projects"] == []
                assert empty_proj_data["count"] == 0
                assert empty_proj_data["task_count"] == 0
                assert empty_proj_data["timezone"] == "Asia/Taipei"

                cat_res = await session.call_tool("list_categories", {})
                assert not cat_res.is_error
                assert "工作" in str(cat_res.content)

                gate_res = await session.call_tool(
                    "stage_event_draft",
                    {"title": "牙醫複診", "date": "2026-11-28", "start_time": "15:00"},
                )
                assert not gate_res.is_error
                gate_data = json.loads(gate_res.content[0].text)
                assert gate_data["status"] == "needs_info"
                assert "agent_directive" in gate_data

                tomorrow = (datetime.now(TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
                # 驗證 stdio 下 provenance gate 攔截無原文證據的 +1h 腦補
                hallucinated_res = await session.call_tool(
                    "stage_event_draft",
                    {
                        "title": "看牙醫",
                        "date": tomorrow,
                        "start_time": "14:00",
                        "end_time": "15:00",
                        "user_utterance": "幫我記明天下午兩點看牙醫",
                    },
                )
                assert not hallucinated_res.is_error
                hallucinated_data = json.loads(hallucinated_res.content[0].text)
                assert hallucinated_data["status"] == "needs_info"
                assert hallucinated_data["candidate"]["end_time"] is None

                draft_res = await session.call_tool(
                    "stage_event_draft",
                    {
                        "title": "牙醫複診",
                        "date": tomorrow,
                        "start_time": "15:00",
                        "end_time": "16:00",
                        "category": "醫療與重要事項",
                    },
                )
                assert not draft_res.is_error
                draft_data = json.loads(draft_res.content[0].text)
                assert draft_data["status"] == "draft"

                conf_res = await session.call_tool("confirm_event_draft", {"job_id": draft_data["job_id"]})
                assert not conf_res.is_error
                conf_data = json.loads(conf_res.content[0].text)
                assert conf_data["status"] == "confirmed"
                assert (tmp_path / "calendar.ics").exists()

                # 驗證 stdio 下 create_project_wbs WbsTaskInput 與 sequential 自動串接
                wbs_stdio_res = await session.call_tool(
                    "create_project_wbs",
                    {
                        "project_name": "專題簡報",
                        "goal_text": "準備期末發表",
                        "dependency_mode": "sequential",
                        "tasks": [
                            {"title": "大綱整理", "estimated_minutes": 45, "energy_level": "high"},
                            {"title": "投影片製作", "estimated_minutes": 60, "energy_level": "medium"},
                            {"title": "潤飾演練", "estimated_minutes": 30, "energy_level": "low"},
                        ],
                    },
                )
                assert not wbs_stdio_res.is_error
                wbs_stdio_data = json.loads(wbs_stdio_res.content[0].text)
                assert len(wbs_stdio_data["tasks"]) == 3
                assert wbs_stdio_data["tasks"][1]["depends_on_task_id"] == wbs_stdio_data["tasks"][0]["task_id"]
                assert wbs_stdio_data["tasks"][2]["depends_on_task_id"] == wbs_stdio_data["tasks"][1]["task_id"]

    asyncio.run(_run())


def test_mcp_harness_generalization_null_strings_aliases_and_local_fields(isolated_mcp):
    cfg, _ = isolated_mcp
    now = datetime.now(cfg.tz)
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")

    # 1) "None" / "null" / "undefined" / "" 正規化觸發鑽石反問閘門且不寫入 event
    for bad_end in ("None", "null", "N/A", "nil", "undefined", "  "):
        res = mcp_server.stage_event_draft(
            title="牙醫門診",
            date=tomorrow,
            start_time="14:00",
            end_time=bad_end,
            location="None",
            category="醫療",
        )
        assert res["status"] == "needs_info"
        assert res["ready"] is False
        assert "幾點結束" in res["question"]
        assert res["candidate"]["end_time"] is None
        assert res["candidate"]["location"] is None
        assert res["candidate"]["category"] == "醫療與重要事項"

    bad_date = mcp_server.stage_event_draft(title="看診", date="null", start_time="10:00", end_time="11:00")
    assert bad_date["status"] == "needs_info" and "哪一天" in bad_date["question"]
    assert mcp_server.list_events(days=30)["count"] == 0

    # 2) 分類常見別名正規化 + 未知分類仍維持 ValueError
    alias_checks = [
        ("醫療", "醫療與重要事項"),
        ("上課", "固定課表與會議"),
        ("meeting", "固定課表與會議"),
        ("project", "學習與專案"),
        ("life", "個人與生活"),
        ("work", "工作"),
    ]
    for alias, expected_cat in alias_checks:
        st = mcp_server.stage_event_draft(
            title=f"測試-{alias}",
            date=tomorrow,
            start_time="09:00",
            end_time="10:00",
            category=alias,
        )
        assert st["status"] == "draft"
        assert st["candidate"]["category"] == expected_cat

    with pytest.raises(ValueError):
        mcp_server.stage_event_draft(
            title="未知測試",
            date=tomorrow,
            start_time="09:00",
            end_time="10:00",
            category="火星探險",
        )

    # 3) list_events window 含 today / now_local，update_event & create_project_wbs 容忍 "None"
    draft = mcp_server.stage_event_draft(
        title="專案對齊",
        date=tomorrow,
        start_time="15:00",
        end_time="16:00",
        location="會議室 B",
        category="meeting",
    )
    conf = mcp_server.confirm_event_draft(draft["job_id"])
    eid = conf["event_id"]
    upd = mcp_server.update_event(eid, title="None", location="null", start_iso="None", end_iso="None", category="上課")
    assert upd["title"] == "專案對齊"
    assert upd["location"] == "會議室 B"
    assert upd["category"] == "固定課表與會議"

    ev_list = mcp_server.list_events(days=7, category="null")
    assert ev_list["count"] == 1
    assert ev_list["window"]["today"] == now.strftime("%Y-%m-%d")
    assert "(週" in ev_list["window"]["now_local"]

    wbs = mcp_server.create_project_wbs(
        project_name="無截止日測試",
        deadline_iso="None",
        tasks=[{"title": "子任務一", "estimated_minutes": 30}],
    )
    assert len(wbs["task_ids"]) == 1

    # 4) list_snapshots 含 created_local 與 created_iso
    solved = mcp_server.solve_schedule_cpsat(horizon_days=2, apply=True)
    snaps = mcp_server.list_snapshots(limit=5)
    assert len(snaps) >= 1 and snaps[0]["id"] == solved["snapshot_id"]
    assert "(週" in snaps[0]["created_local"]
    assert snaps[0]["created_iso"] is not None


def test_provenance_gate_blocks_hallucinated_end_time_and_allows_explicit(isolated_mcp):
    cfg, _ = isolated_mcp
    tomorrow = (datetime.now(cfg.tz) + timedelta(days=1)).strftime("%Y-%m-%d")

    # 1) end_time_explicit=False 強制清除模型腦補的 end_time
    res_flag = mcp_server.stage_event_draft(
        title="看牙醫",
        date=tomorrow,
        start_time="14:00",
        end_time="15:00",
        category="醫療",
        end_time_explicit=False,
    )
    assert res_flag["status"] == "needs_info"
    assert res_flag["ready"] is False
    assert res_flag["candidate"]["end_time"] is None
    assert "幾點結束" in res_flag["question"]
    assert res_flag["question"] in res_flag["agent_directive"]
    assert "1-hour" in res_flag["agent_directive"] or "1 小時" in res_flag["agent_directive"]
    with pytest.raises(ValueError):
        mcp_server.confirm_event_draft(res_flag["job_id"])

    # 2) user_utterance 無結束時間或時長證據時（含「到<地點>」與 ISO 日期連字號），攔截 +1h 腦補
    for no_end_utterance in (
        "幫我記明天下午兩點看牙醫",
        "幫我記明天下午兩點到彰化牙醫看牙醫",
        f"{tomorrow} 14:00 到 301 教室討論",
    ):
        res_utt = mcp_server.stage_event_draft(
            title="看牙醫",
            date=tomorrow,
            start_time="14:00",
            end_time="15:00",
            user_utterance=no_end_utterance,
        )
        assert res_utt["status"] == "needs_info", no_end_utterance
        assert res_utt["candidate"]["end_time"] is None
        assert "agent_directive" in res_utt

    assert mcp_server.list_events(days=30)["count"] == 0

    # 3) user_utterance 具區間連接詞、時長詞或雙時間點時正常放行
    valid_cases = [
        ("明天下午兩點到三點半看牙醫", "14:00", "15:30"),
        ("明天 14:00-15:30 看牙醫", "14:00", "15:30"),
        ("明天下午兩點開會一小時", "14:00", "15:00"),
        ("明天下午兩點討論 45 分鐘", "14:00", "14:45"),
        ("明天下午兩點開始看診，三點結束", "14:00", "15:00"),
    ]
    for utt, st, en in valid_cases:
        ok = mcp_server.stage_event_draft(
            title="有效測試",
            date=tomorrow,
            start_time=st,
            end_time=en,
            user_utterance=utt,
        )
        assert ok["status"] == "draft", utt
        assert ok["ready"] is True
        assert ok["candidate"]["end_time"] == en


def test_wbs_typed_input_sequential_chaining_topology_hint_and_empty_listing(isolated_mcp):
    cfg, _ = isolated_mcp
    now = datetime.now(cfg.tz)
    dl_iso = (now + timedelta(days=3)).replace(hour=22, minute=0, second=0, microsecond=0).isoformat()

    # 1) 空狀態下 list_projects_and_tasks 回傳完整結構化 dict
    empty = mcp_server.list_projects_and_tasks()
    assert empty["projects"] == []
    assert empty["count"] == 0
    assert empty["task_count"] == 0
    assert empty["today"] == now.strftime("%Y-%m-%d")
    assert "(週" in empty["now_local"]
    assert empty["timezone"] == "Asia/Taipei"

    # 2) dependency_mode='dag' 且 >=2 任務皆無依賴時回傳 topology_hint
    flat_wbs = mcp_server.create_project_wbs(
        project_name="平行檢查",
        deadline_iso=dl_iso,
        tasks=[
            mcp_server.WbsTaskInput(title="任務 A", estimated_minutes=30, extra_unused="ignored"),
            mcp_server.WbsTaskInput(title="任務 B", estimated_minutes=30),
        ],
    )
    assert "topology_hint" in flat_wbs
    assert "sequential" in flat_wbs["topology_hint"]

    # 3) dependency_mode='sequential' 自動補齊 i-1 相依，並透過 CP-SAT 確保嚴格先後順序
    seq_wbs = mcp_server.create_project_wbs(
        project_name="順序簡報專案",
        deadline_iso=dl_iso,
        dependency_mode="sequential",
        tasks=[
            {"title": "步驟一：蒐集文獻", "estimated_minutes": 60, "energy_level": "high", "priority": 5},
            {"title": "步驟二：製作圖表", "estimated_minutes": 60, "energy_level": "medium", "priority": 4},
            {"title": "步驟三：潤飾與提交", "estimated_minutes": 45, "energy_level": "low", "priority": 3},
        ],
    )
    assert "topology_hint" not in seq_wbs
    t0, t1, t2 = seq_wbs["tasks"]
    assert t0["depends_on_task_id"] is None
    assert t1["depends_on_task_id"] == t0["task_id"]
    assert t2["depends_on_task_id"] == t1["task_id"]

    solved = mcp_server.solve_schedule_cpsat(horizon_days=3, apply=True)
    assert solved["solved"] is True and solved["guard_passed"] is True
    by_tid = {t["task_id"]: t for t in solved["scheduled_tasks"] if t["status"] == "scheduled"}
    assert datetime.fromisoformat(by_tid[t0["task_id"]]["end_iso"]) <= datetime.fromisoformat(
        by_tid[t1["task_id"]]["start_iso"]
    )
    assert datetime.fromisoformat(by_tid[t1["task_id"]]["end_iso"]) <= datetime.fromisoformat(
        by_tid[t2["task_id"]]["start_iso"]
    )

    with pytest.raises(ValueError):
        mcp_server.create_project_wbs(
            project_name="錯誤模式",
            dependency_mode="invalid_mode",
            tasks=[{"title": "單一任務"}],
        )

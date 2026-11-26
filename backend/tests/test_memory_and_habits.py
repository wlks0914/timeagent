"""可插拔記憶系統（Lite / OpenViking / Mem0 降級）與習慣工時蒸餾測試。"""
from app import habits, pm_planner
from app.memory.adapters import Mem0MemoryProvider, OpenVikingMemoryProvider
from app.memory.lite import LiteMemoryProvider


def test_lite_memory_writes_sqlite_and_markdown_and_recalls(conn, tmp_path):
    mem = LiteMemoryProvider(conn, tmp_path / "mem")
    mem.remember("preferences", "morning_peak", "早上九點到十二點專注力最高，排高耗能研究。", {"chronotype": "morning"})
    mem.remember("projects", "ai_contest", "12月1日前須完成系統與兩分鐘示範影片。")

    md_file = tmp_path / "mem" / "preferences" / "morning_peak.md"
    assert md_file.exists() and "早上九點到十二點" in md_file.read_text(encoding="utf-8")

    hits = mem.recall("專注力")
    assert len(hits) == 1 and hits[0].key == "morning_peak"


def test_external_memory_providers_fallback_gracefully_when_unreachable(conn, tmp_path):
    ov = OpenVikingMemoryProvider(conn, tmp_path / "mem_ov", "http://127.0.0.1:1")
    ov.remember("preferences", "night_rest", "晚上十點後不排高強度開發")
    hits = ov.recall("高強度")
    assert len(hits) == 1 and hits[0].key == "night_rest"

    m0 = Mem0MemoryProvider(conn, tmp_path / "mem_m0", "http://127.0.0.1:1")
    m0.remember("habits", "break", "每 90 分鐘休息 15 分鐘")
    assert len(m0.recall("休息")) == 1


def test_habit_distillation_computes_multiplier_and_creates_non_auto_suggestion(conn, tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.settings", type("S", (), {"memory_provider": "lite", "memory_dir": str(tmp_path / "m"), "openviking_url": "", "mem0_url": ""})())
    pid = pm_planner.create_project(conn, "測試專案")
    t1 = pm_planner.add_project_task(conn, pid, "寫規格", estimated_minutes=60)
    t2 = pm_planner.add_project_task(conn, pid, "寫測試", estimated_minutes=40)
    with conn:
        conn.execute("UPDATE project_task SET status='done', actual_minutes=75 WHERE id=?", (t1,))
        conn.execute("UPDATE project_task SET status='done', actual_minutes=50 WHERE id=?", (t2,))

    res = habits.distill_habits_to_memory(conn, create_suggestion=True)
    assert res["duration_multiplier"] == 1.25
    assert res["suggestion_id"] is not None

    # 確認只產生建議，不會擅自修改現有任務預估分鐘數
    row = conn.execute("SELECT estimated_minutes FROM project_task WHERE id=?", (t1,)).fetchone()
    assert row["estimated_minutes"] == 60
    sugg = conn.execute("SELECT status FROM suggestion WHERE id=?", (res["suggestion_id"],)).fetchone()
    assert sugg["status"] == "notified"


def test_openviking_uses_v05_content_write_and_scoped_prefix(conn, tmp_path, monkeypatch):
    import httpx
    from app import config

    seen: list[tuple[str, dict]] = []

    def fake_post(url, json=None, timeout=5.0):
        seen.append((url, json or {}))
        if url.endswith("/api/v1/content/write"):
            return httpx.Response(200, request=httpx.Request("POST", url), json={"status": "ok"})
        if url.endswith("/api/v1/search/find"):
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "result": {
                        "memories": [
                            {"uri": "viking://user/default/memories/timeagent/preferences/morning.md", "abstract": "早上專注高", "score": 0.91}
                        ]
                    }
                },
            )
        raise AssertionError(f"unexpected endpoint: {url}")

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(
        config,
        "settings",
        type(
            "S",
            (),
            {
                "memory_provider": "openviking",
                "memory_dir": str(tmp_path / "ov_lite"),
                "openviking_url": "http://127.0.0.1:11933",
                "openviking_namespace_prefix": "timeagent",
                "mem0_url": "",
            },
        )(),
    )

    ov = OpenVikingMemoryProvider(conn, tmp_path / "ov_lite", "http://127.0.0.1:11933", namespace_prefix="timeagent")
    item = ov.remember("preferences", "morning", "早起晨型人：09:00–12:00 專注高")
    assert item.metadata["uri"] == "viking://user/default/memories/timeagent/preferences/morning.md"
    assert seen[0][0] == "http://127.0.0.1:11933/api/v1/content/write"
    assert seen[0][1]["wait"] is True

    # 測試 habits.compute_habit_profile 在本地 memory_entry 無紀錄時透過外部 MemoryProvider 召回作息
    conn.execute("DELETE FROM memory_entry")
    conn.commit()
    hits = ov.recall("專注", namespace="preferences")
    assert len(hits) == 1 and "早上專注高" in hits[0].content
    assert seen[1][1]["target_uri"] == "viking://user/default/memories/timeagent/preferences"

    profile = habits.compute_habit_profile(conn)
    assert profile["chronotype"] == "morning"

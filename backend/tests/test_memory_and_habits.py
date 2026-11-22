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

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


def test_lite_memory_recalls_continuous_chinese_natural_language_queries(conn, tmp_path):
    mem = LiteMemoryProvider(conn, tmp_path / "mem_cjk")
    mem.remember(
        "preferences",
        "chronotype_base",
        "2026-11-01：我是典型的晨型人（morning_lark），早上 09:00 到 12:00 專注力最高，午後 13:00 到 14:30 容易想睡，只適合低專注庶務。",
    )
    mem.remember(
        "distractor",
        "monitor_cable",
        "2026-11-11：昨天新買了一條 Type-C 轉 HDMI 雙螢幕外接線，放進「進德校區實驗室三樓靠窗置物櫃」裡備用。",
    )
    mem.remember(
        "preferences",
        "medical_contrast",
        "2026-11-11：醫療注意事項——下回做醫院顯影劑／對比劑影像檢查前 4 小時務必嚴格空腹禁食，且檢查當天下午嚴禁排劇烈運動或重訓以防暈眩。",
    )
    mem.remember(
        "distractor",
        "coffee_shop_1",
        "2026-11-01：今天在校門口巷弄的藍鯨咖啡點了一杯黑糖肉桂拿鐵，店裡 Wi-Fi 密碼是 coffee888。",
    )

    chrono_hits = mem.recall("請問我的生理時鐘屬於哪種類型？哪幾個小時專注力最高？")
    assert chrono_hits and chrono_hits[0].key == "chronotype_base"

    cable_hits = mem.recall("雙螢幕轉接線放在哪裡")
    assert cable_hits and cable_hits[0].key == "monitor_cable"

    medical_hits = mem.recall("顯影劑檢查前幾小時必須空腹")
    assert medical_hits and medical_hits[0].key == "medical_contrast"

    # Empty / tokenless queries fall back cleanly to recent items[:limit]
    assert len(mem.recall("", limit=2)) == 2
    assert len(mem.recall("請問現在什麼", limit=2)) == 2


def test_lite_memory_dynamic_override_recalls_old_and_updated_rules(conn, tmp_path):
    mem = LiteMemoryProvider(conn, tmp_path / "mem_override")
    mem.remember(
        "preferences",
        "badminton_old",
        "2026-11-03：固定運動計畫是每週二晚上 19:00 到 21:00 在學生活動中心打羽球，不能跟工作重疊。",
    )
    mem.remember(
        "preferences",
        "badminton_new",
        "2026-11-18：重要作息變更！原本每週二晚上的羽球時段已經正式取消，從本週起永久改為「每週四晚上 20:00 到 22:00」在彰師體育館打羽球，週二晚上現在完全空出來可以工作或討論。",
    )
    mem.remember(
        "habits",
        "calib_python_old",
        "2026-11-04：早期統計在舊筆電做 Python 除錯與環境相依修正通常會拖延，需要 2.0 倍工時緩衝。",
    )
    mem.remember(
        "habits",
        "calib_python_new",
        "2026-11-19：工具效率更新！換用新的 test-mac 隔離測試工作流後，原本 Python 除錯要抓 2.0 倍工時，現在已大幅下降並穩定收斂為只需 1.25 倍工時緩衝即可。",
    )
    mem.remember(
        "distractor",
        "lunch_noodle",
        "2026-11-05：中午和實驗室學長去吃便當街那家番茄牛肉麵，加麵不加價很划算。",
    )

    badminton_hits = mem.recall("請問我現在固定的每週打羽球時間是星期幾、幾點到幾點？原本週二晚上還有羽球嗎？")
    badminton_keys = {item.key for item in badminton_hits}
    assert {"badminton_old", "badminton_new"}.issubset(badminton_keys)

    python_hits = mem.recall("換用新工作流後，我目前「Python 除錯任務」的工時緩衝倍率是多少？原本的 2.0 倍還適用嗎？")
    python_keys = {item.key for item in python_hits}
    assert {"calib_python_old", "calib_python_new"}.issubset(python_keys)


def test_lite_memory_distractor_non_pollution(conn, tmp_path):
    mem = LiteMemoryProvider(conn, tmp_path / "mem_distractor")
    mem.remember(
        "preferences",
        "privacy_ics_rule",
        "2026-11-17：行事曆隱私規範——匯出供外部訂閱的公開 `.ics` 行事曆時，嚴禁暴露醫療或看診細節（例如牙醫治療、身心科等標題），對外必須只顯示類別遮罩如 `[醫療與重要事項] 忙`。",
    )
    mem.remember(
        "preferences",
        "recovery_rule",
        "2026-11-20：健康防爆肝規則——當健康資料顯示連續兩晚睡眠少於 5.5 小時且 HRV 低於 35ms 時，隔天每個高專注任務之間必須強制插入 20 分鐘恢復緩衝，且當天晚上取消自主加班。",
    )
    mem.remember(
        "distractor",
        "filler_noise",
        "2026-11-01：請問今天是星期幾？現在目前有什麼咖啡或點心可以嗎？",
    )
    mem.remember(
        "distractor",
        "morning_checkin",
        "2026-11-26：早上記得把水壺裝滿 700ml 溫水帶進實驗室，提醒自己多喝水。",
    )

    ics_hits = mem.recall("請問現在如果公開 .ics 行事曆看牙醫該怎麼遮罩？")
    assert [h.key for h in ics_hits] == ["privacy_ics_rule"]

    hrv_hits = mem.recall("如果睡眠不足 5.5 小時且 HRV 只有 31ms 應該如何保護？")
    assert hrv_hits and hrv_hits[0].key == "recovery_rule"
    assert "filler_noise" not in [h.key for h in hrv_hits]


def test_compute_habit_profile_recalls_morning_from_lite_natural_language_entry(conn, tmp_path, monkeypatch):
    from app import config

    mem_dir = tmp_path / "mem_lite_habit"
    monkeypatch.setattr(
        config,
        "settings",
        type(
            "S",
            (),
            {
                "memory_provider": "lite",
                "memory_dir": str(mem_dir),
                "openviking_url": "",
                "mem0_url": "",
            },
        )(),
    )

    mem = LiteMemoryProvider(conn, mem_dir)
    mem.remember(
        "preferences",
        "morning_lark",
        "2026-11-01：我是典型的晨型人，早上 09:00 到 12:00 專注力最高。",
    )

    assert conn.execute("SELECT COUNT(*) FROM memory_entry WHERE key='chronotype'").fetchone()[0] == 0
    profile = habits.compute_habit_profile(conn)
    assert profile["chronotype"] == "morning"

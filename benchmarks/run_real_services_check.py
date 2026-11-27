#!/usr/bin/env python3
"""End-to-end real-service verification harness for TimeAgent (designed to run on test-mac).

Tests real local inference (oMLX via 127.0.0.1:18000 tunnel), real public weather (Open-Meteo),
real public road routing (OSRM), real HTTPS .ics fetch & RRULE dedup, real Apple Watch HealthKit
sleep-interval deduplication, real Pillow PNG status cards, and real SQLite/ICS persistence.

All raw inputs, HTTP requests/responses, audio/image artifacts, and DB snapshots are saved
verbatim under the output trace directory.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _dump_db(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    tables = [
        "category",
        "event",
        "event_meta",
        "project",
        "project_task",
        "project_task_dep",
        "ingest_job",
        "external_status",
        "snapshot",
        "ai_model",
    ]
    out: dict[str, list[dict[str, Any]]] = {}
    for tbl in tables:
        rows = conn.execute(f"SELECT * FROM {tbl} ORDER BY id" if tbl != "event_meta" and tbl != "project_task_dep" else f"SELECT * FROM {tbl}").fetchall()
        safe_rows = []
        for r in rows:
            d = dict(r)
            if "api_key_enc" in d:
                d["api_key_enc"] = "<ENCRYPTED_BLOB>"
            safe_rows.append(d)
        out[tbl] = safe_rows
    return out


def _make_poster_png(path: Path) -> None:
    w, h = 1200, 680
    img = Image.new("RGB", (w, h), "#F8FAFC")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 120], fill="#1E3A8A")
    font_path = "/System/Library/Fonts/STHeiti Medium.ttc"
    if not Path(font_path).exists():
        font_path = "/System/Library/Fonts/PingFang.ttc"
    f_title = ImageFont.truetype(font_path, 48)
    f_body = ImageFont.truetype(font_path, 36)
    f_small = ImageFont.truetype(font_path, 26)
    d.text((60, 34), "2026 全國 AI 專題複賽行前說明會", font=f_title, fill="#FFFFFF")
    d.rounded_rectangle([60, 160, w - 60, h - 60], radius=20, fill="#FFFFFF", outline="#CBD5E1", width=3)
    lines = [
        "活動日期：2026-12-03（週四）",
        "活動時間：13:30 - 15:30",
        "活動地點：國立彰化師範大學 教學大樓 302 室",
        "主辦分類：固定課表與會議（務必準時出席）",
    ]
    y = 220
    for ln in lines:
        d.text((100, y), ln, font=f_body, fill="#0F172A")
        y += 84
    d.text((100, 560), "請與會同學攜帶簡報檔案與測試機展示環境。", font=f_small, fill="#475569")
    img.save(path)


def _generate_mandarin_wav(wav_path: Path, text: str) -> dict[str, Any]:
    aiff_path = wav_path.with_suffix(".aiff")
    voices = ["Meijia", "Ting-Ting", "Sin-ji"]
    used_voice = None
    last_err = ""
    for v in voices:
        proc = subprocess.run(["say", "-v", v, "-o", str(aiff_path), text], capture_output=True, text=True)
        if proc.returncode == 0 and aiff_path.exists() and aiff_path.stat().st_size > 0:
            used_voice = v
            break
        last_err = proc.stderr.strip()
    if not used_voice:
        proc = subprocess.run(["say", "-o", str(aiff_path), text], capture_output=True, text=True)
        if proc.returncode != 0:
            return {"ok": False, "error": f"say failed: {last_err or proc.stderr}"}
        used_voice = "default"
    conv = subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", str(aiff_path), str(wav_path)],
        capture_output=True,
        text=True,
    )
    aiff_path.unlink(missing_ok=True)
    if conv.returncode != 0 or not wav_path.exists():
        return {"ok": False, "error": f"afconvert failed: {conv.stderr}"}
    return {"ok": True, "voice": used_voice, "bytes": wav_path.stat().st_size}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--omlx-base", default="http://127.0.0.1:18000/v1")
    ap.add_argument("--text-model", default="Qwen3.8-27B-oQ8h-mtp:nothink")
    ap.add_argument("--asr-model", default="Qwen3-ASR-1.7B")
    ap.add_argument("--api-key", default=os.environ.get("NCUT_API_KEY") or os.environ.get("OMLX_API_KEY") or "omlx")
    ap.add_argument("--work-dir", default="/tmp/real_services_run")
    ap.add_argument("--trace-dir", default=str(REPO_ROOT / "benchmarks" / "results" / "raw_traces" / "real_services"))
    args = ap.parse_args()

    work = Path(args.work_dir)
    if work.exists():
        shutil.rmtree(work)
    (work / "memory").mkdir(parents=True, exist_ok=True)
    trace = Path(args.trace_dir)
    if trace.exists():
        shutil.rmtree(trace)
    trace.mkdir(parents=True, exist_ok=True)

    # Configure isolated runtime BEFORE importing app modules
    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    owner_token = "real-test-owner-token"
    webhook_token = "real-test-webhook-token"

    os.environ["TP_DATA_DIR"] = str(work)
    os.environ["TP_DB_PATH"] = str(work / "timeagent.db")
    os.environ["TP_MEMORY_PROVIDER"] = "lite"
    os.environ["TP_MEMORY_DIR"] = str(work / "memory")
    os.environ["TP_SECRET_KEY"] = secret_key
    os.environ["TP_OWNER_TOKEN"] = owner_token
    os.environ["TP_WEBHOOK_TOKEN"] = webhook_token
    os.environ["TP_RUN_SCHEDULER"] = "0"
    os.environ["TP_WEATHER_PROVIDER"] = "open_meteo"
    os.environ["TP_TRAFFIC_PROVIDER"] = "osrm"

    from fastapi.testclient import TestClient
    from app import config, crypto, db, main as fastapi_main, pm_planner, telegram_bot
    from app.calendars import ics

    cfg = dataclasses.replace(
        config.settings,
        db_path=str(work / "timeagent.db"),
        secret_key=secret_key,
        owner_token=owner_token,
        webhook_token=webhook_token,
        run_scheduler=False,
        memory_provider="lite",
        memory_dir=str(work / "memory"),
        weather_provider="open_meteo",
        traffic_provider="osrm",
    )
    config.settings = cfg
    fastapi_main.settings = cfg
    crypto.settings = cfg
    telegram_bot.settings = cfg

    conn = db.connect(cfg.db_path)
    db.init_db(conn)
    db.ensure_default_categories(conn)
    fastapi_main.app.dependency_overrides[fastapi_main.get_conn] = lambda: conn
    client = TestClient(fastapi_main.app)

    OWNER = {"Authorization": f"Bearer {owner_token}"}
    WEBHOOK = {"X-Webhook-Token": webhook_token}

    report: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "omlx_base": args.omlx_base,
        "text_model": args.text_model,
        "asr_model": args.asr_model,
        "work_dir": str(work),
        "steps": {},
    }

    def save_step(name: str, payload: Any) -> None:
        report["steps"][name] = payload
        (trace / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # 0. Register real oMLX text/vision model & ASR model + ping
    r_add_txt = client.post(
        "/api/models",
        json={
            "display_name": f"Endpoint {args.text_model}",
            "provider": "openai_compatible",
            "deployment": args.text_model,
            "endpoint": args.omlx_base,
            "api_key": args.api_key,
            "usage": "all",
            "allow_personal_data": True,
            "is_default": True,
        },
        headers=OWNER,
    )
    r_add_asr = client.post(
        "/api/models",
        json={
            "display_name": f"Endpoint {args.asr_model}",
            "provider": "openai_compatible",
            "deployment": args.asr_model,
            "endpoint": args.omlx_base,
            "api_key": args.api_key,
            "usage": "speech",
            "allow_personal_data": True,
            "is_default": False,
        },
        headers=OWNER,
    )
    ping_txt = client.post(f"/api/models/{r_add_txt.json()['id']}/test", headers=OWNER).json()
    ping_asr = client.post(f"/api/models/{r_add_asr.json()['id']}/test", headers=OWNER).json()
    save_step("00_model_setup_and_ping", {
        "text_model": r_add_txt.json(),
        "asr_model": r_add_asr.json(),
        "ping_text": ping_txt,
        "ping_asr": ping_asr,
    })

    # 1. Real Text Ingest (complete vs missing end_time Diamond Gate)
    t0 = time.perf_counter()
    txt_full_req = {"text": "明天下午兩點半到四點跟指導教授在研究室開論文進度會議"}
    r_full = client.post("/api/ingest/text", json=txt_full_req, headers=OWNER)
    txt_full_ms = round((time.perf_counter() - t0) * 1000, 1)
    full_data = r_full.json()
    confirm_res = None
    if r_full.status_code == 200 and full_data.get("status") == "draft" and full_data.get("candidates"):
        c0 = full_data["candidates"][0]
        cats = {c["name"]: c["id"] for c in client.get("/api/categories", headers=OWNER).json()}
        cid = cats.get(c0["category"], cats["工作"])
        r_conf = client.post(
            f"/api/ingest/{full_data['job_id']}/confirm",
            json=[{
                "title": c0["title"],
                "category_id": cid,
                "start_at": c0["start_at"],
                "end_at": c0["end_at"],
                "location": c0.get("location"),
            }],
            headers=OWNER,
        )
        confirm_res = {"status_code": r_conf.status_code, "body": r_conf.json()}

    t1 = time.perf_counter()
    txt_miss_req = {"text": "週六早上十點去牙醫診所洗牙"}
    r_miss = client.post("/api/ingest/text", json=txt_miss_req, headers=OWNER)
    txt_miss_ms = round((time.perf_counter() - t1) * 1000, 1)
    save_step("01_text_ingest", {
        "complete": {"request": txt_full_req, "status_code": r_full.status_code, "latency_ms": txt_full_ms, "response": full_data, "confirm": confirm_res},
        "missing_end_time": {"request": txt_miss_req, "status_code": r_miss.status_code, "latency_ms": txt_miss_ms, "response": r_miss.json()},
    })

    # 2. Real Poster Screenshot VLM Ingest
    poster_path = trace / "02_poster_input.png"
    _make_poster_png(poster_path)
    t2 = time.perf_counter()
    with poster_path.open("rb") as fp:
        r_img = client.post("/api/ingest/image", files={"file": ("poster.png", fp, "image/png")}, headers=OWNER)
    img_ms = round((time.perf_counter() - t2) * 1000, 1)
    save_step("02_image_vlm_ingest", {
        "image_file": poster_path.name,
        "status_code": r_img.status_code,
        "latency_ms": img_ms,
        "response": r_img.json(),
    })

    # 3. Real Mandarin Voice Synthesis -> ASR STT -> Structured Draft
    wav_path = trace / "03_voice_input.wav"
    synth_info = _generate_mandarin_wav(wav_path, "明天早上十點到十二點在實驗室開專題會議")
    voice_resp_data: Any = None
    voice_status = None
    voice_ms = 0.0
    if synth_info.get("ok"):
        for _attempt in range(3):
            time.sleep(6)
            t3 = time.perf_counter()
            with wav_path.open("rb") as fp:
                r_voice = client.post("/api/ingest/voice", files={"file": ("voice_input.wav", fp, "audio/wav")}, headers=OWNER)
            voice_ms = round((time.perf_counter() - t3) * 1000, 1)
            voice_status = r_voice.status_code
            voice_resp_data = r_voice.json()
            if voice_status == 200 or "429" not in str(voice_resp_data):
                break
    save_step("03_voice_asr_ingest", {
        "synthesis": synth_info,
        "status_code": voice_status,
        "latency_ms": voice_ms,
        "response": voice_resp_data,
    })

    # 4. Real AI WBS Decomposition + Joint CP-SAT Solve
    time.sleep(6)
    dl_iso = (datetime.now(cfg.tz).replace(hour=22, minute=0, second=0, microsecond=0) + timedelta(days=3)).isoformat()
    r_proj = client.post("/api/projects", json={"name": "全國AI競賽決賽簡報籌備", "description": "複賽展示與簡報準備", "deadline_at": dl_iso}, headers=OWNER)
    pid = r_proj.json()["id"]
    t4 = time.perf_counter()
    r_dec = client.post(
        f"/api/projects/{pid}/decompose",
        json={"goal_text": "籌備 2026 全國 AI 專題創意競賽複賽三分鐘展示影片與技術口試簡報"},
        headers=OWNER,
    )
    dec_ms = round((time.perf_counter() - t4) * 1000, 1)
    t5 = time.perf_counter()
    r_solve = client.post("/api/schedule/solve", json={"horizon_days": 4, "apply": True}, headers=OWNER)
    solve_ms = round((time.perf_counter() - t5) * 1000, 1)
    save_step("04_ai_wbs_decompose_and_cpsat", {
        "project": r_proj.json(),
        "decompose_latency_ms": dec_ms,
        "decompose_response": r_dec.json(),
        "solve_latency_ms": solve_ms,
        "solve_response": r_solve.json(),
    })

    # 5. Real Public HTTPS .ics Fetch (Apple iCloud Taiwan Holidays) + RRULE Dedup
    pub_url = "https://calendars.icloud.com/holidays/tw_zh.ics"
    t6 = time.perf_counter()
    pub_resp = httpx.get(pub_url, headers={"User-Agent": "TimeAgent/2.2"}, timeout=15.0, follow_redirects=True)
    pub_resp.raise_for_status()
    pub_bytes = pub_resp.content
    fetch_ics_ms = round((time.perf_counter() - t6) * 1000, 1)
    (trace / "05_public_tw_holidays.ics").write_bytes(pub_bytes)
    start_ics = datetime.now(cfg.tz).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=60)
    end_ics = start_ics + timedelta(days=425)
    parsed_pub, skipped_pub_allday = ics.parse(pub_bytes, start_ics, end_ics, cfg.tz)

    # Also test timed weekly RRULE .ics upsert + idempotency
    tomorrow = datetime.now(cfg.tz).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    rrule_cal = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//TimeAgent RealTest//ZH\r\n"
        "BEGIN:VEVENT\r\nUID:real-rrule-course-01\r\n"
        f"DTSTART;TZID=Asia/Taipei:{(tomorrow + timedelta(hours=10)).strftime('%Y%m%dT%H%M%S')}\r\n"
        f"DTEND;TZID=Asia/Taipei:{(tomorrow + timedelta(hours=12)).strftime('%Y%m%dT%H%M%S')}\r\n"
        "RRULE:FREQ=WEEKLY;COUNT=3\r\nSUMMARY:人工智慧演算法專題\r\nLOCATION:教學大樓T402\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    ).encode("utf-8")
    (trace / "05_rrule_course.ics").write_bytes(rrule_cal)
    cats_map = {c["name"]: c["id"] for c in client.get("/api/categories", headers=OWNER).json()}
    with conn:
        src_id = conn.execute(
            "INSERT INTO calendar_source (kind, name, config_enc) VALUES ('ics_url', '實測課表', ?)",
            (b"{}",),
        ).lastrowid
    rrule_items, _ = ics.parse(rrule_cal, tomorrow - timedelta(days=1), tomorrow + timedelta(days=30), cfg.tz)
    before_ev = conn.execute("SELECT COUNT(*) FROM event").fetchone()[0]
    ics.upsert(conn, src_id, cats_map["固定課表與會議"], rrule_items)
    after_first_ev = conn.execute("SELECT COUNT(*) FROM event").fetchone()[0]
    ics.upsert(conn, src_id, cats_map["固定課表與會議"], rrule_items)
    after_second_ev = conn.execute("SELECT COUNT(*) FROM event").fetchone()[0]
    save_step("05_real_ics_import_and_dedup", {
        "public_url": pub_url,
        "public_bytes": len(pub_bytes),
        "public_fetch_ms": fetch_ics_ms,
        "public_timed_events": len(parsed_pub),
        "public_skipped_allday": skipped_pub_allday,
        "rrule_expanded_count": len(rrule_items),
        "event_count_before": before_ev,
        "event_count_after_first_upsert": after_first_ev,
        "event_count_after_repeat_upsert": after_second_ev,
        "rrule_instances": [{"uid": x["uid"], "title": x["title"], "start": str(x["start_at"]), "end": str(x["end_at"])} for x in rrule_items],
    })

    # 6. Real Open-Meteo Weather + Real OSRM Traffic + Real HealthKit Webhook + PNG Status Card + ICS Export
    t7 = time.perf_counter()
    r_ctx = client.post("/api/context/sync", headers=OWNER)
    ctx_ms = round((time.perf_counter() - t7) * 1000, 1)
    r_health = client.post(
        "/api/webhooks/health",
        json={
            "sleep_samples": [
                {"start": (tomorrow - timedelta(hours=1)).isoformat(), "end": (tomorrow + timedelta(hours=4)).isoformat(), "state": "asleepCore"},
                {"start": (tomorrow + timedelta(hours=2)).isoformat(), "end": (tomorrow + timedelta(hours=5)).isoformat(), "state": "asleepDeep"},
                {"start": (tomorrow + timedelta(hours=5)).isoformat(), "end": (tomorrow + timedelta(hours=5, minutes=20)).isoformat(), "state": "awake"},
            ],
            "hrv_ms": 31.5,
            "resting_hr": 77.0,
            "steps_today": 8420,
            "subjective_energy": 3,
            "source_device": "iphone_apple_watch_test",
        },
        headers=WEBHOOK,
    )
    r_png = client.get("/api/cards/status.png", headers=OWNER)
    (trace / "06_status_card.png").write_bytes(r_png.content)
    r_ics_full = client.get(f"/api/calendar.ics?days=30&token={owner_token}")
    r_ics_priv = client.get(f"/api/calendar.ics?days=30&privacy=true&token={owner_token}")
    (trace / "06_exported_full.ics").write_bytes(r_ics_full.content)
    (trace / "06_exported_privacy.ics").write_bytes(r_ics_priv.content)
    save_step("06_real_sensors_health_png_ics", {
        "context_sync_latency_ms": ctx_ms,
        "context_sync": r_ctx.json(),
        "health_webhook": r_health.json(),
        "status_png_bytes": len(r_png.content),
        "exported_full_ics_bytes": len(r_ics_full.content),
        "exported_privacy_ics_bytes": len(r_ics_priv.content),
    })

    # 7. Final DB snapshot
    db_dump = _dump_db(conn)
    save_step("07_final_sqlite_dump", db_dump)
    (trace / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    conn.close()
    print(f"[DONE] Real services verification complete. Traces saved to {trace}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

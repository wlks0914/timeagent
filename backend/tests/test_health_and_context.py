"""健康區間去重、精力曲線編譯、外部狀態過期與天氣／Google 路況複合緩衝測試。"""
from datetime import timedelta
from types import SimpleNamespace

import httpx

from app import context_providers, external, health, repo, rescheduler
from conftest import TZ, at


def test_merge_sleep_samples_deduplicates_watch_and_iphone_and_excludes_awake():
    samples = [
        {"start": "2026-11-22T23:00:00+08:00", "end": "2026-11-23T03:00:00+08:00", "state": "asleepCore"},
        # 與上面重疊 2 小時的 iPhone 記錄
        {"start": "2026-11-23T01:00:00+08:00", "end": "2026-11-23T05:00:00+08:00", "state": "asleepDeep"},
        # 清醒不計入睡眠
        {"start": "2026-11-23T05:00:00+08:00", "end": "2026-11-23T05:30:00+08:00", "state": "awake"},
        {"start": "2026-11-23T05:30:00+08:00", "end": "2026-11-23T06:30:00+08:00", "state": "asleepREM"},
    ]
    normalized = health.normalize_health_payload({"sleep_samples": samples, "hrv_ms": 48})
    assert normalized["sleep_hours"] == 7.0
    assert normalized["hrv_ms"] == 48.0


def test_compile_energy_curve_fatigue_and_unknown_fallback():
    unknown_ec = health.compile_energy_curve({"status": "unknown"})
    assert unknown_ec["is_fallback"] is True
    assert unknown_ec["fatigue_level"] == "unknown"
    assert unknown_ec["recovery_break_minutes"] == 0

    tired_ec = health.compile_energy_curve(
        {"status": "ok", "sleep_hours": 4.5, "hrv_ms": 24.0, "resting_hr": 80, "subjective_energy": 2},
        chronotype="morning",
    )
    assert tired_ec["is_fallback"] is False
    assert tired_ec["fatigue_level"] == "high"
    assert tired_ec["recovery_break_minutes"] == 20
    assert tired_ec["energy_score"] < 55


def test_health_staleness_is_16h_while_weather_is_2h(conn):
    t0 = at(11, 6)
    external.record_payload(conn, "health", {"sleep_hours": 7.5}, t0, status="ok")
    external.record_payload(conn, "weather", {"rain_prob": 80}, t0, status="ok")

    ctx_after_4h = external.latest_context(conn, t0 + timedelta(hours=4))
    assert ctx_after_4h["health"]["status"] == "ok"
    assert ctx_after_4h["weather"]["status"] == "unknown"

    ctx_after_17h = external.latest_context(conn, t0 + timedelta(hours=17))
    assert ctx_after_17h["health"]["status"] == "unknown"


def test_buffers_combine_weather_and_google_traffic_ignoring_unknown(conn, cats):
    ev_out = repo.insert_event(conn, category_id=cats["工作"], title="出門開會", start_at=at(11, 10), end_at=at(11, 11), location="台中")
    ev_in = repo.insert_event(conn, category_id=cats["工作"], title="線上會議", start_at=at(11, 14), end_at=at(11, 15), location=None)
    events = repo.load_events(conn)

    ctx = {
        "weather": {"status": "ok", "rain_prob": 85},   # +10m
        "traffic": {"status": "ok", "delay_minutes": 20},  # +20m
        "bus": {"status": "unknown", "delay_minutes": 99},  # unknown -> 忽略
    }
    bufs = rescheduler.buffers_from_context(events, ctx)
    assert bufs == {ev_out: 30}
    assert ev_in not in bufs


def test_cwa_and_google_routes_parsers(monkeypatch):
    def fake_get(url, params=None, timeout=10.0):
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "records": {
                    "location": [
                        {
                            "locationName": "彰化縣",
                            "weatherElement": [
                                {"elementName": "Wx", "time": [{"parameter": {"parameterName": "短暫陣雨"}}]},
                                {"elementName": "PoP", "time": [{"parameter": {"parameterName": "80"}}]},
                                {"elementName": "MinT", "time": [{"parameter": {"parameterName": "19"}}]},
                                {"elementName": "MaxT", "time": [{"parameter": {"parameterName": "24"}}]},
                            ],
                        }
                    ]
                }
            },
        )

    def fake_post(url, json=None, headers=None, timeout=10.0):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"routes": [{"duration": "2400s", "staticDuration": "1500s", "distanceMeters": 18500}]},
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(httpx, "post", fake_post)

    w = context_providers.fetch_cwa_weather("demo-cwa-key", "彰化縣")
    assert w["rain_prob"] == 80 and w["condition"] == "短暫陣雨"

    tr = context_providers.fetch_google_routes_traffic("demo-google-key", "彰化師大", "台中車站")
    assert tr["delay_minutes"] == 15 and tr["duration_minutes"] == 40 and tr["distance_km"] == 18.5


def test_open_meteo_and_osrm_providers_and_sync_dispatch(conn, monkeypatch):
    calls: list[str] = []

    def fake_get(url, params=None, headers=None, timeout=10.0):
        calls.append(url)
        if "open-meteo.com" in url:
            return httpx.Response(
                200,
                request=httpx.Request("GET", url),
                json={
                    "current": {"temperature_2m": 22.4, "precipitation_probability": 75, "weather_code": 61},
                    "hourly": {"precipitation_probability": [40, 75, 60], "temperature_2m": [19.2, 22.4, 24.8]},
                },
            )
        if "project-osrm.org" in url:
            return httpx.Response(
                200,
                request=httpx.Request("GET", url),
                json={"routes": [{"duration": 1560.0, "distance": 19400.0}]},
            )
        raise AssertionError(f"unexpected url: {url}")

    monkeypatch.setattr(httpx, "get", fake_get)
    cfg = SimpleNamespace(
        weather_provider="open_meteo",
        traffic_provider="osrm",
        cwa_api_key="",
        cwa_location="彰化縣",
        weather_lat=24.0818,
        weather_lon=120.5584,
        google_routes_api_key="",
        default_origin="國立彰化師範大學",
        default_destination="台中車站",
    )
    now = at(11, 8)
    synced = context_providers.sync_external_sources(conn, cfg, now)
    assert synced == {"weather": "ok", "traffic": "ok"}
    assert any("open-meteo.com" in u for u in calls)
    assert any("project-osrm.org" in u for u in calls)

    ctx = external.latest_context(conn, now)
    assert ctx["weather"]["provider"] == "open_meteo" and ctx["weather"]["rain_prob"] == 75
    assert ctx["traffic"]["provider"] == "osrm" and ctx["traffic"]["duration_minutes"] == 26
    assert ctx["traffic"]["distance_km"] == 19.4

"""真實外部情境 API 串接：中央氣象署 CWA Open Data + Google Maps Routes API v2。"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

import httpx

from . import external

CWA_ENDPOINT = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-C0032-001"
GOOGLE_ROUTES_ENDPOINT = "https://routes.googleapis.com/directions/v2:computeRoutes"


def _parse_proto_seconds(duration_str: str | None) -> int:
    if not duration_str:
        return 0
    raw = duration_str.strip().rstrip("s")
    return int(round(float(raw)))


def fetch_cwa_weather(api_key: str, location_name: str = "彰化縣", timeout_s: float = 10.0) -> dict[str, Any]:
    """呼叫中央氣象署一般天氣預報（今明 36 小時），解析降雨機率與氣溫。"""
    if not api_key:
        raise ValueError("尚未設定 CWA_API_KEY")
    resp = httpx.get(
        CWA_ENDPOINT,
        params={"Authorization": api_key, "locationName": location_name, "format": "JSON"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    data = resp.json()
    locations = data.get("records", {}).get("location") or []
    if not locations:
        raise ValueError(f"CWA 回傳查無地區：{location_name}")
    loc = locations[0]
    elements = {el["elementName"]: el["time"] for el in loc.get("weatherElement", []) if el.get("time")}

    def _first_param(el_name: str, default: str = "") -> str:
        slots = elements.get(el_name) or []
        if not slots:
            return default
        return str(slots[0].get("parameter", {}).get("parameterName", default))

    return {
        "location": loc.get("locationName", location_name),
        "condition": _first_param("Wx", "多雲"),
        "rain_prob": int(_first_param("PoP", "0") or 0),
        "min_temp_c": int(_first_param("MinT", "20") or 20),
        "max_temp_c": int(_first_param("MaxT", "26") or 26),
        "provider": "cwa",
    }


def fetch_google_routes_traffic(
    api_key: str,
    origin: str,
    destination: str,
    travel_mode: str = "DRIVE",
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """呼叫 Google Maps Routes API v2，計算即時車流造成的塞車延誤分鐘數。"""
    if not api_key:
        raise ValueError("尚未設定 GOOGLE_ROUTES_API_KEY")
    body = {
        "origin": {"address": origin},
        "destination": {"address": destination},
        "travelMode": travel_mode,
        "routingPreference": "TRAFFIC_AWARE",
        "languageCode": "zh-TW",
        "units": "METRIC",
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters",
    }
    resp = httpx.post(GOOGLE_ROUTES_ENDPOINT, json=body, headers=headers, timeout=timeout_s)
    resp.raise_for_status()
    routes = resp.json().get("routes") or []
    if not routes:
        raise ValueError("Google Routes API 查無可用路線")
    r0 = routes[0]
    live_sec = _parse_proto_seconds(r0.get("duration"))
    static_sec = _parse_proto_seconds(r0.get("staticDuration") or r0.get("duration"))
    delay_min = max(0, int(round((live_sec - static_sec) / 60.0)))
    return {
        "origin": origin,
        "destination": destination,
        "travel_mode": travel_mode,
        "duration_minutes": max(1, int(round(live_sec / 60.0))),
        "static_duration_minutes": max(1, int(round(static_sec / 60.0))),
        "delay_minutes": delay_min,
        "distance_km": round((r0.get("distanceMeters") or 0) / 1000.0, 2),
        "provider": "google_routes",
    }


def sync_external_sources(conn: sqlite3.Connection, cfg: Any, now: datetime) -> dict[str, str]:
    """同步天氣與 Google 即時路況；任一金鑰缺失或請求失敗皆標為 unknown 而不中斷系統。"""
    weather_status = external.record(
        conn,
        "weather",
        lambda: fetch_cwa_weather(cfg.cwa_api_key, cfg.cwa_location),
        now,
    )
    traffic_status = external.record(
        conn,
        "traffic",
        lambda: fetch_google_routes_traffic(cfg.google_routes_api_key, cfg.default_origin, cfg.default_destination),
        now,
    )
    return {"weather": weather_status, "traffic": traffic_status}


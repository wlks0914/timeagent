"""真實外部情境 API 串接：中央氣象署 CWA／Open-Meteo 即時氣象 ＋ Google Maps Routes v2／OSRM 即時路網。"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

import httpx

from . import external

CWA_ENDPOINT = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-C0032-001"
OPEN_METEO_ENDPOINT = "https://api.open-meteo.com/v1/forecast"
GOOGLE_ROUTES_ENDPOINT = "https://routes.googleapis.com/directions/v2:computeRoutes"
OSRM_ROUTE_ENDPOINT = "https://router.project-osrm.org/route/v1/driving"
NOMINATIM_ENDPOINT = "https://nominatim.openstreetmap.org/search"

_WMO_CODES: dict[int, str] = {
    0: "晴朗",
    1: "大致晴朗",
    2: "局部多雲",
    3: "陰天",
    45: "起霧",
    48: "濃霧",
    51: "微細毛雨",
    53: "毛雨",
    55: "較強毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    80: "短暫陣雨",
    81: "陣雨",
    82: "強陣雨",
    95: "雷雨",
}

_KNOWN_COORDS: dict[str, tuple[float, float]] = {
    "國立彰化師範大學": (24.0818, 120.5584),
    "彰師大": (24.0818, 120.5584),
    "彰化縣": (24.0818, 120.5584),
    "彰化車站": (24.0816, 120.5385),
    "台中車站": (24.1368, 120.6850),
    "臺中車站": (24.1368, 120.6850),
    "臺中市": (24.1477, 120.6736),
    "台中市": (24.1477, 120.6736),
    "國立臺南大學": (22.9852, 120.2073),
    "台南大學": (22.9852, 120.2073),
    "台北車站": (25.0478, 121.5170),
    "臺北車站": (25.0478, 121.5170),
}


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


def fetch_open_meteo_weather(
    location_name: str = "彰化縣",
    lat: float = 24.0818,
    lon: float = 120.5584,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """免 API Key 呼叫真實 Open-Meteo 氣象預報 API，取得即時氣溫與降雨機率。"""
    resp = httpx.get(
        OPEN_METEO_ENDPOINT,
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,precipitation_probability,weather_code",
            "hourly": "precipitation_probability,temperature_2m",
            "forecast_days": 1,
            "timezone": "Asia/Taipei",
        },
        timeout=timeout_s,
    )
    resp.raise_for_status()
    data = resp.json()
    cur = data.get("current") or {}
    hourly = data.get("hourly") or {}
    probs = [int(p) for p in (hourly.get("precipitation_probability") or []) if p is not None]
    temps = [float(t) for t in (hourly.get("temperature_2m") or []) if t is not None]
    cur_prob = cur.get("precipitation_probability")
    rain_prob = int(cur_prob) if cur_prob is not None else (max(probs[:12]) if probs else 0)
    code = int(cur.get("weather_code") or 0)
    cur_temp = cur.get("temperature_2m")
    return {
        "location": location_name,
        "latitude": lat,
        "longitude": lon,
        "condition": _WMO_CODES.get(code, f"WMO-{code}"),
        "rain_prob": max(0, min(100, rain_prob)),
        "current_temp_c": round(float(cur_temp), 1) if cur_temp is not None else None,
        "min_temp_c": int(round(min(temps))) if temps else 20,
        "max_temp_c": int(round(max(temps))) if temps else 26,
        "provider": "open_meteo",
    }


def _resolve_place_coords(place: str, timeout_s: float = 10.0) -> tuple[float, float]:
    key = place.strip()
    if key in _KNOWN_COORDS:
        return _KNOWN_COORDS[key]
    for known, coords in _KNOWN_COORDS.items():
        if known in key or key in known:
            return coords
    resp = httpx.get(
        NOMINATIM_ENDPOINT,
        params={"q": key, "format": "json", "limit": 1},
        headers={"User-Agent": "TimeAgent/2.2"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    hits = resp.json() or []
    if not hits:
        raise ValueError(f"無法解析地點座標：{place}")
    return float(hits[0]["lat"]), float(hits[0]["lon"])


def fetch_osrm_traffic(
    origin: str,
    destination: str,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """免 API Key 呼叫公開 OSRM 真實路網引擎，取得實際公路行車距離與預估通勤分鐘數。"""
    lat1, lon1 = _resolve_place_coords(origin, timeout_s=timeout_s)
    lat2, lon2 = _resolve_place_coords(destination, timeout_s=timeout_s)
    resp = httpx.get(
        f"{OSRM_ROUTE_ENDPOINT}/{lon1:.5f},{lat1:.5f};{lon2:.5f},{lat2:.5f}",
        params={"overview": "false"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    routes = resp.json().get("routes") or []
    if not routes:
        raise ValueError("OSRM 查無可用行車路線")
    r0 = routes[0]
    dur_min = max(1, int(round(float(r0.get("duration") or 0.0) / 60.0)))
    return {
        "origin": origin,
        "destination": destination,
        "travel_mode": "DRIVE",
        "duration_minutes": dur_min,
        "static_duration_minutes": dur_min,
        "delay_minutes": 0,
        "distance_km": round(float(r0.get("distance") or 0.0) / 1000.0, 2),
        "provider": "osrm",
    }


def sync_external_sources(conn: sqlite3.Connection, cfg: Any, now: datetime) -> dict[str, str]:
    """同步天氣與即時路況；依設定選擇 CWA／Open-Meteo 與 Google Routes／OSRM，失敗皆標 unknown。"""
    weather_mode = str(getattr(cfg, "weather_provider", "cwa") or "cwa").strip().lower()
    traffic_mode = str(getattr(cfg, "traffic_provider", "google_routes") or "google_routes").strip().lower()

    if weather_mode == "open_meteo":
        weather_fn = lambda: fetch_open_meteo_weather(
            getattr(cfg, "cwa_location", "彰化縣"),
            float(getattr(cfg, "weather_lat", 24.0818)),
            float(getattr(cfg, "weather_lon", 120.5584)),
        )
    else:
        weather_fn = lambda: fetch_cwa_weather(cfg.cwa_api_key, cfg.cwa_location)

    if traffic_mode == "osrm":
        traffic_fn = lambda: fetch_osrm_traffic(cfg.default_origin, cfg.default_destination)
    else:
        traffic_fn = lambda: fetch_google_routes_traffic(
            cfg.google_routes_api_key, cfg.default_origin, cfg.default_destination
        )

    weather_status = external.record(conn, "weather", weather_fn, now)
    traffic_status = external.record(conn, "traffic", traffic_fn, now)
    return {"weather": weather_status, "traffic": traffic_status}


"""健康資料標準化與 24 小時精力曲線編譯器（Apple Watch / iOS 捷徑 Webhook）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

ASLEEP_STATES = {"asleep", "asleepcore", "asleepdeep", "asleeprem", "core", "deep", "rem"}
IGNORE_STATES = {"awake", "inbed", "in_bed"}


def _parse_dt(value: str) -> datetime:
    normalized = value.strip().replace("Z", "+00:00")
    return datetime.fromisoformat(normalized)


def merge_sleep_samples(samples: list[dict[str, Any]]) -> float:
    """合併 Apple Watch 與 iPhone 重疊的睡眠樣本區間，回傳實際睡眠時數（排除 awake/inBed）。"""
    intervals: list[tuple[float, float]] = []
    for sample in samples:
        state = str(sample.get("state") or "asleep").strip().lower().replace(" ", "")
        if state in IGNORE_STATES:
            continue
        if sample.get("state") and state not in ASLEEP_STATES:
            continue
        start_raw = sample.get("start") or sample.get("start_at")
        end_raw = sample.get("end") or sample.get("end_at")
        if not start_raw or not end_raw:
            continue
        start_ts = _parse_dt(str(start_raw)).timestamp()
        end_ts = _parse_dt(str(end_raw)).timestamp()
        if end_ts > start_ts:
            intervals.append((start_ts, end_ts))

    if not intervals:
        return 0.0

    intervals.sort()
    merged: list[list[float]] = []
    for s, e in intervals:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    total_seconds = sum(e - s for s, e in merged)
    return round(total_seconds / 3600.0, 2)


def normalize_health_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """將 iOS 捷徑或手動打卡的資料轉為統一健康快照格式。"""
    out: dict[str, Any] = {}
    if payload.get("sleep_hours") is not None:
        out["sleep_hours"] = round(max(0.0, min(24.0, float(payload["sleep_hours"]))), 2)
    elif payload.get("sleep_samples"):
        out["sleep_hours"] = merge_sleep_samples(list(payload["sleep_samples"]))

    for key in ("hrv_ms", "resting_hr", "steps_today", "active_kcal", "subjective_energy"):
        if payload.get(key) is not None:
            out[key] = float(payload[key]) if key in ("hrv_ms", "resting_hr") else int(payload[key])

    if payload.get("recorded_at"):
        out["recorded_at"] = str(payload["recorded_at"])
    out["source_device"] = str(payload.get("source_device") or "iphone_apple_watch")
    return out


def compile_energy_curve(health_ctx: dict[str, Any] | None, chronotype: str = "balanced") -> dict[str, Any]:
    """將健康狀態編譯成 24 小時精力曲線 E(t) ∈ {1:低, 2:中, 3:高}。

    當健康來源為 unknown 或無資料時，回傳保守中性曲線且不主動插入強制休息。
    """
    base_curve = {h: 2 for h in range(24)}
    if chronotype == "morning":
        peak_hours, dip_hours = {8, 9, 10, 11}, {14, 15, 21, 22}
    elif chronotype == "night":
        peak_hours, dip_hours = {15, 16, 19, 20, 21}, {8, 9, 13}
    else:
        peak_hours, dip_hours = {9, 10, 11, 15, 16}, {13, 14, 21, 22}

    for h in peak_hours:
        base_curve[h] = 3
    for h in dip_hours:
        base_curve[h] = 1

    if not health_ctx or health_ctx.get("status") != "ok":
        return {
            "is_fallback": True,
            "energy_score": 70,
            "fatigue_level": "unknown",
            "recovery_break_minutes": 0,
            "hourly_curve": base_curve,
            "summary": "尚未收到近期健康同步，依一般預設作息排程。",
        }

    score = 78
    sleep_h = health_ctx.get("sleep_hours")
    hrv = health_ctx.get("hrv_ms")
    resting_hr = health_ctx.get("resting_hr")
    subj = health_ctx.get("subjective_energy")
    steps = health_ctx.get("steps_today")

    if sleep_h is not None:
        if sleep_h < 5.0:
            score -= 32
        elif sleep_h < 6.0:
            score -= 20
        elif sleep_h < 7.0:
            score -= 8
        elif sleep_h >= 7.5:
            score += 8

    if hrv is not None:
        if hrv < 28:
            score -= 16
        elif hrv < 40:
            score -= 6
        elif hrv >= 55:
            score += 6

    if resting_hr is not None and resting_hr >= 78:
        score -= 8

    if subj is not None:
        score += (int(subj) - 3) * 10

    if steps is not None and steps > 16000:
        score -= 6

    score = max(15, min(100, int(round(score))))
    curve = dict(base_curve)

    if score < 55:
        fatigue_level = "high"
        recovery_break = 20
        for h in range(24):
            if h in {9, 10}:
                curve[h] = 2
            elif curve[h] >= 2:
                curve[h] = 1 if h >= 13 else 2
    elif score < 72:
        fatigue_level = "moderate"
        recovery_break = 10
        for h in range(24):
            if h in {15, 16, 19, 20} and curve[h] == 3:
                curve[h] = 2
    else:
        fatigue_level = "low"
        recovery_break = 0

    sleep_txt = f"睡眠 {sleep_h} 小時" if sleep_h is not None else "未提供睡眠"
    return {
        "is_fallback": False,
        "energy_score": score,
        "fatigue_level": fatigue_level,
        "recovery_break_minutes": recovery_break,
        "hourly_curve": curve,
        "summary": f"精力指數 {score}/100（疲勞度：{fatigue_level}，{sleep_txt}，高專注後緩衝 {recovery_break} 分鐘）",
    }

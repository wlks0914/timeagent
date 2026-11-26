"""使用者習慣統計與工時校準係數蒸餾（只產生建議與校準參數，不擅自修改設定）。"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter
from typing import Any

from . import config, repo
from .memory.adapters import get_memory_provider


def compute_habit_profile(conn: sqlite3.Connection) -> dict[str, Any]:
    """統計實際完成任務工時偏差與常被後移的時段，並支援外部記憶提供者召回作息偏好。"""
    completed = conn.execute(
        """SELECT estimated_minutes, actual_minutes
           FROM project_task
           WHERE actual_minutes IS NOT NULL AND actual_minutes > 0 AND estimated_minutes > 0"""
    ).fetchall()

    if completed:
        ratios = [r["actual_minutes"] / r["estimated_minutes"] for r in completed]
        raw_mult = sum(ratios) / len(ratios)
        duration_multiplier = round(max(0.8, min(1.8, raw_mult)), 2)
    else:
        # 若記憶系統已有手動設定的校準係數則沿用，否則維持 1.0
        duration_multiplier = 1.0
        row = conn.execute(
            "SELECT metadata_json FROM memory_entry WHERE namespace = 'habits' AND key = 'duration_calibration'"
        ).fetchone()
        if row and row["metadata_json"]:
            try:
                duration_multiplier = float(json.loads(row["metadata_json"]).get("duration_multiplier", 1.0))
            except (TypeError, ValueError):
                duration_multiplier = 1.0

    moves = conn.execute(
        "SELECT old_start, new_start FROM reschedule_change WHERE kind = 'move' AND old_start IS NOT NULL"
    ).fetchall()
    delayed_hours: Counter[int] = Counter()
    for m in moves:
        try:
            old_dt = repo.from_db(m["old_start"])
            new_dt = repo.from_db(m["new_start"])
            if new_dt > old_dt:
                delayed_hours[old_dt.hour] += 1
        except Exception:
            continue

    top_delayed_hour = delayed_hours.most_common(1)[0][0] if delayed_hours else None

    chronotype = "balanced"
    pref_row = conn.execute(
        "SELECT metadata_json FROM memory_entry WHERE namespace = 'preferences' AND key = 'chronotype'"
    ).fetchone()
    if pref_row and pref_row["metadata_json"]:
        try:
            chronotype = str(json.loads(pref_row["metadata_json"]).get("chronotype", "balanced"))
        except (TypeError, ValueError):
            chronotype = "balanced"
    elif getattr(config.settings, "memory_provider", "lite") != "lite":
        try:
            hits = get_memory_provider(conn).recall("生理節律 作息 chronotype 早起 夜貓", namespace="preferences", limit=3)
            for h in hits:
                meta_ct = (h.metadata or {}).get("chronotype")
                if meta_ct in ("morning", "night", "balanced"):
                    chronotype = str(meta_ct)
                    break
                txt = str(h.content or "")
                if any(k in txt for k in ("早起", "晨型", "早上", "上午")):
                    chronotype = "morning"
                    break
                if any(k in txt for k in ("夜貓", "深夜", "晚上", "熬夜")):
                    chronotype = "night"
                    break
        except Exception:
            pass

    return {
        "sample_count": len(completed),
        "duration_multiplier": duration_multiplier,
        "move_count": len(moves),
        "top_delayed_hour_utc": top_delayed_hour,
        "chronotype": chronotype,
    }


def distill_habits_to_memory(conn: sqlite3.Connection, create_suggestion: bool = True) -> dict[str, Any]:
    """將統計到的工時偏差與常延後時段寫入記憶系統，並依需要產生只通知不自動套用的建議（驗收 21）。"""
    profile = compute_habit_profile(conn)
    provider = get_memory_provider(conn)
    summary = (
        f"任務工時校準係數為 {profile['duration_multiplier']}x（樣本數 {profile['sample_count']}）；"
        f"累積自動移動 {profile['move_count']} 次，生理節律：{profile['chronotype']}。"
    )
    provider.remember(
        "habits",
        "duration_calibration",
        summary,
        metadata={
            "duration_multiplier": profile["duration_multiplier"],
            "sample_count": profile["sample_count"],
            "chronotype": profile["chronotype"],
        },
    )

    suggestion_id = None
    if create_suggestion and (profile["duration_multiplier"] >= 1.15 or profile["move_count"] >= 2):
        if profile["duration_multiplier"] >= 1.15:
            body = (
                f"觀察到近期專案任務平均實際耗時約為預估的 {profile['duration_multiplier']} 倍，"
                "建議未來預留緩衝時間（已套用於排程預測，不會擅自修改原始任務設定）。"
            )
        else:
            body = f"觀察到近期有 {profile['move_count']} 筆行程被重排往後移，建議調整高專注時段配置。"
        with conn:
            suggestion_id = conn.execute(
                "INSERT INTO suggestion (body, evidence_json, status, created_at) VALUES (?, ?, 'notified', ?)",
                (body, json.dumps(profile, ensure_ascii=False), repo.to_db(repo.now_utc())),
            ).lastrowid

    return profile | {"suggestion_id": suggestion_id, "memory_provider": provider.name}

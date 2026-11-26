"""PNG 視覺圖卡渲染（Pillow）：供 Telegram Gateway 與 CLI 輸出即時圖表，無需網頁前端。"""
from __future__ import annotations

import io
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = (
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/NotoSansTC-Regular.otf",
)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _truncate(text: str, max_len: int = 38) -> str:
    text = text.strip()
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def render_status_card(
    context: dict[str, Any],
    energy_curve: dict[str, Any],
    habit_profile: dict[str, Any],
) -> bytes:
    """繪製外部感知（CWA 天氣、Google 路況）、Apple Watch 精力指數與 24h 精力曲線 PNG。"""
    w, h = 920, 520
    img = Image.new("RGB", (w, h), "#F4F6FA")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(26)
    f_sub = _load_font(16)
    f_h2 = _load_font(19)
    f_body = _load_font(16)
    f_sm = _load_font(13)

    wx = context.get("weather") or {}
    tr = context.get("traffic") or {}
    hl = context.get("health") or {}
    wx_provider = wx.get("provider", "cwa")
    tr_provider = tr.get("provider", "google_routes")
    wx_short = "Open-Meteo" if wx_provider == "open_meteo" else "氣象署 CWA"
    tr_short = "OSRM 路網" if tr_provider == "osrm" else "Google Routes"

    # 頂部橫幅
    draw.rectangle([0, 0, w, 78], fill="#1E4E86")
    draw.text((28, 16), "TimeAgent 情境感知與精力戰情卡", fill="#FFFFFF", font=f_title)
    draw.text((28, 49), f"Headless Agent Core · {wx_short} × {tr_short} × Apple Watch × 記憶校準", fill="#CFE0F5", font=f_sm)

    # 四張指標卡
    wx_val = f"{wx.get('location', '')} {wx.get('condition', '')} ({wx.get('rain_prob', 0)}%)" if wx.get("status") == "ok" else "unknown（安全降級）"
    tr_val = f"延誤 +{tr.get('delay_minutes', 0)} 分（約 {tr.get('duration_minutes', '?')} 分）" if tr.get("status") == "ok" else "unknown（不加緩衝）"
    fatigue = energy_curve.get("fatigue_level", "unknown")
    hl_val = f"{energy_curve.get('energy_score', 70)}/100（{fatigue}）"
    sleep_info = f"睡眠 {hl.get('sleep_hours', '?')}h" if hl.get("status") == "ok" and hl.get("sleep_hours") is not None else "待同步"
    hb_val = f"工時 {habit_profile.get('duration_multiplier', 1.0)}x（{habit_profile.get('chronotype', 'balanced')}）"

    wx_card_title = "Open-Meteo 氣象預報" if wx_provider == "open_meteo" else "CWA 氣象預報"
    tr_card_title = "OSRM 路況預估" if tr_provider == "osrm" else "Google Routes 路況"
    tr_card_sub = "OSRM 路網行車距離與時間" if tr_provider == "osrm" else "TRAFFIC_AWARE 即時延誤"

    cards = [
        (wx_card_title, _truncate(wx_val, 22), "降雨 ≥70% 自動加 10m 緩衝", "#2E6DB4"),
        (tr_card_title, _truncate(tr_val, 22), tr_card_sub, "#1D7F6E"),
        ("Apple Watch 精力", _truncate(hl_val, 20), f"{sleep_info} · 緩衝 {energy_curve.get('recovery_break_minutes', 0)}m", "#C44536" if fatigue == "high" else "#1E4E86"),
        ("記憶與習慣校準", _truncate(hb_val, 22), f"已完成 {habit_profile.get('sample_count', 0)} 筆實測樣本", "#6B4E9B"),
    ]

    card_w = 206
    for idx, (label, val, sub, accent) in enumerate(cards):
        x0 = 28 + idx * (card_w + 13)
        y0, x1, y1 = 96, x0 + card_w, 206
        draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill="#FFFFFF", outline="#DCE3EE", width=1)
        draw.rectangle([x0, y0, x0 + 5, y1], fill=accent)
        draw.text((x0 + 14, y0 + 12), label, fill="#5A657A", font=f_sm)
        draw.text((x0 + 14, y0 + 38), val, fill="#131C2E", font=f_body)
        draw.text((x0 + 14, y0 + 74), _truncate(sub, 24), fill="#6C778C", font=f_sm)

    # 24 小時精力曲線區域
    cx0, cy0, cx1, cy1 = 28, 224, w - 28, 492
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=12, fill="#FFFFFF", outline="#DCE3EE", width=1)
    draw.text((cx0 + 18, cy0 + 14), "24 小時精力曲線 E(t)（供 CP-SAT 媒合高專注任務）", fill="#131C2E", font=f_h2)
    draw.text((cx0 + 18, cy0 + 42), _truncate(str(energy_curve.get("summary", "")), 72), fill="#5A657A", font=f_sub)

    curve = energy_curve.get("hourly_curve") or {}
    bar_area_x = cx0 + 26
    bar_bottom = cy1 - 42
    max_bar_h = 135
    bar_w = 25
    gap = 9
    colors = {3: "#1E4E86", 2: "#5B92C9", 1: "#CBD7E6"}

    for hour in range(24):
        lvl = int(curve.get(hour, curve.get(str(hour), 2)))
        lvl = max(1, min(3, lvl))
        bh = int((lvl / 3.0) * max_bar_h)
        bx0 = bar_area_x + hour * (bar_w + gap)
        by0 = bar_bottom - bh
        draw.rounded_rectangle([bx0, by0, bx0 + bar_w, bar_bottom], radius=4, fill=colors[lvl])
        if hour % 2 == 0:
            draw.text((bx0 + 4, bar_bottom + 8), f"{hour:02d}", fill="#5A657A", font=f_sm)

    # 圖例
    lx = cx1 - 245
    ly = cy0 + 16
    for lvl, name in [(3, "高專注"), (2, "一般"), (1, "低負荷")]:
        draw.rectangle([lx, ly + 4, lx + 12, ly + 16], fill=colors[lvl])
        draw.text((lx + 16, ly), name, fill="#5A657A", font=f_sm)
        lx += 75

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_schedule_card(
    solve_result: dict[str, Any],
    tz: tzinfo,
    title: str = "TimeAgent CP-SAT 智慧重排摘要",
) -> bytes:
    """繪製重排摘要、移動前後時間、衝突保留與專案連鎖風險預警 PNG。"""
    moves = solve_result.get("moves") or []
    conflicts = solve_result.get("conflicts") or []
    tasks = solve_result.get("scheduled_tasks") or []
    alerts = solve_result.get("risk_alerts") or []

    rows_needed = max(len(moves), 1) + len(conflicts) + min(len(tasks), 5) + len(alerts) * 2
    w = 920
    h = max(460, min(1100, 250 + rows_needed * 36))
    img = Image.new("RGB", (w, h), "#F4F6FA")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(25)
    f_h2 = _load_font(18)
    f_body = _load_font(15)
    f_sm = _load_font(13)

    # 頂部橫幅
    draw.rectangle([0, 0, w, 76], fill="#1E4E86")
    draw.text((26, 15), title, fill="#FFFFFF", font=f_title)
    guard_txt = "Guard 通過 (0 刪除 / 釘選不動)" if solve_result.get("guard_passed") else "Guard 攔截"
    snap = solve_result.get("snapshot_id")
    meta_line = f"求解耗時：{solve_result.get('solve_ms', 0)} ms ｜ {guard_txt}" + (f" ｜ 快照 #{snap}" if snap else "")
    draw.text((26, 48), meta_line, fill="#CFE0F5", font=f_sm)

    y = 94

    def _fmt(iso_str: str | None) -> str:
        if not iso_str:
            return "—"
        dt = datetime.fromisoformat(iso_str).astimezone(tz)
        return dt.strftime("%m/%d %H:%M")

    # 1. 連鎖風險預警區塊（有風險時優先置頂顯眼展示）
    if alerts:
        box_h = 38 + len(alerts) * 52
        draw.rounded_rectangle([26, y, w - 26, y + box_h], radius=10, fill="#FFF1F1", outline="#D9534F", width=2)
        draw.text((42, y + 10), f"PM 工作夥伴連鎖風險預警（{len(alerts)} 項）", fill="#A61D24", font=f_h2)
        ay = y + 38
        for a in alerts[:4]:
            ds = " → ".join(a.get("downstream_impacted") or [])
            line1 = f"• [{a.get('project_name', '')}] {a.get('task_title', '')}：{_truncate(str(a.get('reason', '')), 42)}"
            draw.text((44, ay), line1, fill="#7A1318", font=f_body)
            if ds:
                draw.text((58, ay + 22), _truncate(f"連帶受影響下游：{ds}", 58), fill="#B03030", font=f_sm)
            ay += 50
        y += box_h + 14

    # 2. 個人行程移動與衝突
    sched_h = 46 + max(len(moves) + len(conflicts), 1) * 32
    draw.rounded_rectangle([26, y, w - 26, y + sched_h], radius=10, fill="#FFFFFF", outline="#DCE3EE", width=1)
    draw.text((42, y + 12), f"行程調整明細（移動 {len(moves)} 筆 · 衝突保留 {len(conflicts)} 筆）", fill="#131C2E", font=f_h2)
    sy = y + 44
    if not moves and not conflicts:
        draw.text((44, sy), "既定個人行程無衝突，全部維持原時段。", fill="#5A657A", font=f_body)
    for m in moves[:6]:
        txt = f"• {m['title']}：{_fmt(m['old_start'])} → {_fmt(m['new_start'])}（已自動避開衝突與緩衝）"
        draw.text((44, sy), _truncate(txt, 66), fill="#1E4E86", font=f_body)
        sy += 30
    for c in conflicts[:4]:
        draw.text((44, sy), _truncate(f"• [衝突保留不刪除] {c['title']}", 64), fill="#C43131", font=f_body)
        sy += 30
    y += sched_h + 14

    # 3. 專案 WBS 排入時間軸
    if tasks:
        t_h = 46 + min(len(tasks), 5) * 30
        draw.rounded_rectangle([26, y, w - 26, y + t_h], radius=10, fill="#FFFFFF", outline="#DCE3EE", width=1)
        draw.text((42, y + 12), f"專案子任務聯合排程（共 {len(tasks)} 項，工時係數 {solve_result.get('duration_multiplier', 1.0)}x）", fill="#131C2E", font=f_h2)
        ty = y + 44
        for t in tasks[:5]:
            st = t.get("status", "")
            color = "#157347" if st == "scheduled" else "#C43131"
            when = f"{_fmt(t.get('start_at'))}~{_fmt(t.get('end_at'))}" if t.get("start_at") else "未排入"
            draw.text((44, ty), _truncate(f"• [{st}] {t['title']}  ({when})", 66), fill=color, font=f_body)
            ty += 28

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

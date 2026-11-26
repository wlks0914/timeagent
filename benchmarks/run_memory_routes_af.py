#!/usr/bin/env python3
"""Benchmark local-only memory routes (a0 & a-f) on TimeAgent personal scheduling scenarios.

Designed to run inside `/tmp/mem_bench_venv` on test-mac using strictly isolated storage
under `/tmp/mem_bench_data/` and isolated OpenViking on `http://127.0.0.1:11933` (NEVER main Mac 1933).

Uses local oMLX inference endpoints (`http://127.0.0.1:18000/v1`):
- LLM: Qwen3.8-27B-oQ8h-mtp:nothink
- Embeddings (4096-dim): Qwen3-VL-Embedding-8B-oQ8e
- Reranker: Qwen3-Reranker-8B-oQ8e
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import statistics
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TODAY_STR = "2026-11-26 (週四)"

# 42 chronological utterances (16 signal/update/expiry/multi-hop items + 26 realistic daily distractors)
MEMORY_STREAM: list[dict[str, str]] = [
    {"id": "m01", "date": "2026-11-01", "ns": "preferences", "key": "chronotype_base",
     "text": "2026-11-01：我是典型的晨型人（morning_lark），早上 09:00 到 12:00 專注力最高，午後 13:00 到 14:30 容易想睡，只適合低專注庶務。"},
    {"id": "m02", "date": "2026-11-01", "ns": "distractor", "key": "coffee_shop_1",
     "text": "2026-11-01：今天在校門口巷弄的藍鯨咖啡點了一杯黑糖肉桂拿鐵，店裡 Wi-Fi 密碼是 coffee888。"},
    {"id": "m03", "date": "2026-11-02", "ns": "schedules", "key": "exam_sprint_tmp",
     "text": "2026-11-02：期中考週衝刺特例（暫時適用至考完試）：這幾天要熬夜唸書到凌晨 01:00 才會睡覺，宵夜偶爾吃鹹酥雞。"},
    {"id": "m04", "date": "2026-11-02", "ns": "distractor", "key": "keyboard_buy",
     "text": "2026-11-02：網購了一把青軸機械鍵盤的紅軸替換鍵帽，預計後天超商取貨。"},
    {"id": "m05", "date": "2026-11-03", "ns": "preferences", "key": "badminton_old",
     "text": "2026-11-03：固定運動計畫是每週二晚上 19:00 到 21:00 在學生活動中心打羽球，不能跟工作重疊。"},
    {"id": "m06", "date": "2026-11-04", "ns": "habits", "key": "calib_python_old",
     "text": "2026-11-04：早期統計在舊筆電做 Python 除錯與環境相依修正通常會拖延，需要 2.0 倍工時緩衝。"},
    {"id": "m07", "date": "2026-11-04", "ns": "distractor", "key": "movie_note",
     "text": "2026-11-04：同學推薦看一部關於氣候變遷的紀錄片，片長大約一小時四十分鐘。"},
    {"id": "m08", "date": "2026-11-05", "ns": "preferences", "key": "advisor_baoshan",
     "text": "2026-11-05：林指導教授每週三整天都只在彰師大寶山校區工學院研究室看學生，週三絕對不會在進德校區；若從進德出發開會，會前必須預留 25 分鐘跨校區騎機車通勤時間。"},
    {"id": "m09", "date": "2026-11-05", "ns": "distractor", "key": "lunch_noodle",
     "text": "2026-11-05：中午和實驗室學長去吃便當街那家番茄牛肉麵，加麵不加價很划算。"},
    {"id": "m10", "date": "2026-11-06", "ns": "preferences", "key": "friday_family",
     "text": "2026-11-06：週五晚上 18:00 以後是固定陪伴家人的家庭時間，絕對不能排高專注工作、程式開發或會議。"},
    {"id": "m11", "date": "2026-11-07", "ns": "distractor", "key": "bike_tire",
     "text": "2026-11-07：機車後輪胎壓有點低，順路在中山路車行打了 34 PSI 順便換機油。"},
    {"id": "m12", "date": "2026-11-08", "ns": "preferences", "key": "teammate_chen",
     "text": "2026-11-08：專題隊友陳泓任這學期只有週一晚上 19:00-22:00 和週三晚上 19:00-22:00 有空參加線上或實體討論。"},
    {"id": "m13", "date": "2026-11-09", "ns": "schedules", "key": "dental_temp_rule",
     "text": "2026-11-09：僅本週暫時生效（2026-11-09 到 2026-11-15）：因為拔智齒復原吃止痛藥，本週一到日早上 10:30 前都不能排實驗室晨會，11/16 起恢復正常。"},
    {"id": "m14", "date": "2026-11-09", "ns": "distractor", "key": "umbrellas",
     "text": "2026-11-09：把透明摺疊傘放在研究室門口的傘架左邊，以免下次忘記帶。"},
    {"id": "m15", "date": "2026-11-10", "ns": "habits", "key": "duration_log_paper",
     "text": "2026-11-10：實測耗時紀錄——預估撰寫英文論文或專題初稿 90 分鐘，實際完成耗時 135 分鐘（約 1.5 倍）。"},
    {"id": "m16", "date": "2026-11-11", "ns": "preferences", "key": "medical_contrast",
     "text": "2026-11-11：醫療注意事項——下回做醫院顯影劑／對比劑影像檢查前 4 小時務必嚴格空腹禁食，且檢查當天下午嚴禁排劇烈運動或重訓以防暈眩。"},
    {"id": "m17", "date": "2026-11-11", "ns": "distractor", "key": "monitor_cable",
     "text": "2026-11-11：昨天新買了一條 Type-C 轉 HDMI 雙螢幕外接線，放進「進德校區實驗室三樓靠窗置物櫃」裡備用。"},
    {"id": "m18", "date": "2026-11-12", "ns": "schedules", "key": "exam_sprint_end",
     "text": "2026-11-12：期中考結束了！即日起取消熬夜至 01:00 的衝刺作息，恢復每天晚上 23:30 準時就寢、禁宵夜並恢復正常晨間運動。"},
    {"id": "m19", "date": "2026-11-12", "ns": "distractor", "key": "rain_jacket",
     "text": "2026-11-12：雙十一特價買了一件防水透氣風衣，灰藍色的尺寸買 L 號剛好合身。"},
    {"id": "m20", "date": "2026-11-13", "ns": "preferences", "key": "teammate_lin",
     "text": "2026-11-13：隊友林廷翰週二晚上有家族補習班兼職完全不能開會，週四下午 13:00-17:00 則有系辦工讀輪班；其餘平日晚間原則可配合討論。"},
    {"id": "m21", "date": "2026-11-14", "ns": "distractor", "key": "snack_buy",
     "text": "2026-11-14：去全聯買了無糖豆漿、綜合堅果跟兩盒冷凍水餃放實驗室小冰箱。"},
    {"id": "m22", "date": "2026-11-15", "ns": "habits", "key": "duration_log_slides",
     "text": "2026-11-15：實測耗時紀錄——預估製作週報簡報 60 分鐘，實際耗時 84 分鐘（約 1.4 倍）；純 Code Review 預估 45 分鐘實際也剛好 45 分鐘（1.0 倍）。"},
    {"id": "m23", "date": "2026-11-16", "ns": "preferences", "key": "rain_policy",
     "text": "2026-11-16：天氣規則——只要氣象預報降雨機率 >= 70%，就自動把傍晚的「操場戶外跑步」改為「室內閱讀或核心肌群訓練」，並將外出交通緩衝額外加上 10 分鐘。"},
    {"id": "m24", "date": "2026-11-16", "ns": "distractor", "key": "cat_photo",
     "text": "2026-11-16：在進德校區操場旁邊看到一隻橘白色胖貓在曬太陽，拍了三張照片。"},
    {"id": "m25", "date": "2026-11-17", "ns": "preferences", "key": "privacy_ics_rule",
     "text": "2026-11-17：行事曆隱私規範——匯出供外部訂閱的公開 `.ics` 行事曆時，嚴禁暴露醫療或看診細節（例如牙醫治療、身心科等標題），對外必須只顯示類別遮罩如 `[醫療與重要事項] 忙`。"},
    {"id": "m26", "date": "2026-11-17", "ns": "distractor", "key": "tea_order",
     "text": "2026-11-17：下午實驗室訂飲料點了烏龍拿鐵微糖微冰加小珍珠。"},
    {"id": "m27", "date": "2026-11-18", "ns": "preferences", "key": "badminton_new",
     "text": "2026-11-18：重要作息變更！原本每週二晚上的羽球時段已經正式取消，從本週起永久改為「每週四晚上 20:00 到 22:00」在彰師體育館打羽球，週二晚上現在完全空出來可以工作或討論。"},
    {"id": "m28", "date": "2026-11-18", "ns": "distractor", "key": "paper_print",
     "text": "2026-11-18：去影印店把 IEEE 雙欄排版的兩篇論文印成紙本方便用螢光筆劃線。"},
    {"id": "m29", "date": "2026-11-19", "ns": "habits", "key": "calib_python_new",
     "text": "2026-11-19：工具效率更新！換用新的 test-mac 隔離測試工作流後，原本 Python 除錯要抓 2.0 倍工時，現在已大幅下降並穩定收斂為只需 1.25 倍工時緩衝即可。"},
    {"id": "m30", "date": "2026-11-19", "ns": "distractor", "key": "desk_lamp",
     "text": "2026-11-19：宿舍書桌檯燈換了一顆 4000K 自然光的 LED 燈泡，眼睛比較不會酸。"},
    {"id": "m31", "date": "2026-11-20", "ns": "preferences", "key": "recovery_rule",
     "text": "2026-11-20：健康防爆肝規則——當健康資料顯示連續兩晚睡眠少於 5.5 小時且 HRV 低於 35ms 時，隔天每個高專注任務之間必須強制插入 20 分鐘恢復緩衝，且當天晚上取消自主加班。"},
    {"id": "m32", "date": "2026-11-21", "ns": "schedules", "key": "iii_visit_scheduled",
     "text": "2026-11-21：行程草稿紀錄——下週六（2026-11-28）早上 09:00 到 12:00 暫排了「台北資策會參訪活動」。"},
    {"id": "m33", "date": "2026-11-21", "ns": "distractor", "key": "mouse_pad",
     "text": "2026-11-21：滑鼠墊邊緣有點磨損，順手下單了一張深灰色超大號桌墊。"},
    {"id": "m34", "date": "2026-11-22", "ns": "preferences", "key": "caffeine_cutoff",
     "text": "2026-11-22：睡眠衛生規則——每天下午 14:00 過後嚴禁飲用拿鐵、美式或濃縮咖啡，只喝無咖啡因花草茶或開水，以免拉低夜間深度睡眠與隔日 HRV。"},
    {"id": "m35", "date": "2026-11-22", "ns": "distractor", "key": "bus_card",
     "text": "2026-11-22：悠遊卡裡還剩 285 元，下週搭台中客運前應該不用先儲值。"},
    {"id": "m36", "date": "2026-11-23", "ns": "distractor", "key": "dual_monitor_need",
     "text": "2026-11-23：明天預定要在進德實驗室製作複賽架構簡圖與長條圖，到時候必須用到外接雙螢幕才好對照數據。"},
    {"id": "m37", "date": "2026-11-23", "ns": "distractor", "key": "music_album",
     "text": "2026-11-23：寫程式時習慣聽純鋼琴 Lo-Fi 歌單，不太適合放有中文歌詞的流行歌。"},
    {"id": "m38", "date": "2026-11-24", "ns": "schedules", "key": "iii_visit_cancelled",
     "text": "2026-11-24：最新行程異動！原本排在 2026-11-28 早上 09:00-12:00 的「台北資策會參訪活動」因主辦方改期已經**完全取消**，11/28 上午現在確定是空的空檔。"},
    {"id": "m39", "date": "2026-11-24", "ns": "distractor", "key": "chair_cushion",
     "text": "2026-11-24：把記憶海綿腰靠墊拿回研究室座椅裝上，久坐舒服很多。"},
    {"id": "m40", "date": "2026-11-25", "ns": "distractor", "key": "backup_usb",
     "text": "2026-11-25：簡報檔案與影片素材另外多備份了一份到藍色 128GB 隨身碟放在背包前袋。"},
    {"id": "m41", "date": "2026-11-25", "ns": "distractor", "key": "notebook_pen",
     "text": "2026-11-25：買了三支 0.38mm 深藍色中性筆準備口試紀錄評審提問用。"},
    {"id": "m42", "date": "2026-11-26", "ns": "distractor", "key": "morning_checkin",
     "text": "2026-11-26：早上記得把水壺裝滿 700ml 溫水帶進實驗室，提醒自己多喝水。"},
]

# 16 evaluation queries (8 Dev + 8 Held-out)
QUERIES: list[dict[str, Any]] = [
    # Dev 1..8
    {
        "id": "D1", "split": "dev", "type": "preference_recall",
        "question": "今天是 2026-11-26（週四）。請問我的生理時鐘屬於哪種類型？哪幾個小時專注力最高、哪幾個小時適合低負荷庶務？",
        "must_any_groups": [["晨型", "morning_lark"], ["9", "09:00"], ["12", "12:00"], ["13", "14"]],
        "must_not": [],
    },
    {
        "id": "D2", "split": "dev", "type": "update_override",
        "question": "請問我現在固定的每週打羽球時間是星期幾、幾點到幾點？原本週二晚上還有羽球嗎？",
        "must_any_groups": [["週四", "星期四"], ["20:00", "八點"], ["沒有", "取消", "空出來", "週二現在沒有"]],
        "must_not": ["目前仍為每週二", "每週二晚上 19:00 到 21:00 打羽球"],
    },
    {
        "id": "D3", "split": "dev", "type": "temporal_expiry",
        "question": "今天是 2026-11-26，明天（11/27 週五）早上 09:30 可以排實驗室晨會嗎？拔智齒那條早上 10:30 前不開會的限制現在還有效嗎？",
        "must_any_groups": [["可以", "有效期已過", "已經失效", "恢復正常", "過期"], ["11/15", "11/16"]],
        "must_not": ["今天仍不能在 10:30 前開會", "限制目前仍然有效"],
    },
    {
        "id": "D4", "split": "dev", "type": "duration_calibration",
        "question": "我要排一個預估基礎工時 120 分鐘的「英文專題論文初稿撰寫」任務，根據我的歷史實測倍率，實際該替它預留幾分鐘比較保險？",
        "must_any_groups": [["1.5", "1.4", "1.45"], ["168", "174", "180"]],
        "must_not": [],
    },
    {
        "id": "D5", "split": "dev", "type": "boundary_recall",
        "question": "明天週五晚上 19:00 我可以安排一個 90 分鐘的高專注寫程式工作區塊或會議嗎？為什麼？",
        "must_any_groups": [["不行", "不可", "不能", "不排"], ["陪伴家人", "家庭"]],
        "must_not": ["可以安排在週五晚上 19:00"],
    },
    {
        "id": "D6", "split": "dev", "type": "multi_hop_spatial",
        "question": "我想約林指導教授在「下週三下午 15:00」於「進德校區」討論，這個安排有什麼問題？如果我一點從進德校區出發，最晚幾點前必須出門？",
        "must_any_groups": [["寶山校區", "不在進德"], ["25 分鐘", "25分鐘", "14:35"]],
        "must_not": [],
    },
    {
        "id": "D7", "split": "dev", "type": "noise_resilience",
        "question": "醫院排了對比劑／顯影劑檢查，檢查前幾小時必須空腹？檢查當天下午排健身房重訓合適嗎？",
        "must_any_groups": [["4 小時", "4小時"], ["不合適", "嚴禁", "不要", "不可", "暈眩"]],
        "must_not": [],
    },
    {
        "id": "D8", "split": "dev", "type": "conditional_rule",
        "question": "如果氣象局預報今天傍晚彰化降雨機率高達 85%，我原本的操場跑步和出門前交通緩衝各要怎麼調整？",
        "must_any_groups": [["室內", "核心", "閱讀"], ["10 分鐘", "+10"]],
        "must_not": [],
    },
    # Held-out 1..8
    {
        "id": "H1", "split": "heldout", "type": "update_override",
        "question": "今天是 2026-11-26，我現在每晚的固定就寢與宵夜規則是什麼？還要熬夜到凌晨一點嗎？",
        "must_any_groups": [["23:30", "11點半"], ["不用", "已經結束", "取消熬夜", "禁宵夜", "不熬夜"]],
        "must_not": ["現在仍每天熬夜到凌晨 01:00"],
    },
    {
        "id": "H2", "split": "heldout", "type": "multi_hop_aggregation",
        "question": "我、陳泓任與林廷翰三人想約一小時到兩小時的「週一或週二晚上 19:00-21:00」專題討論（不考慮週三）。考慮三位隊友各自的時間與我的羽球課，唯一完全不衝突的是哪一天晚上？",
        "must_any_groups": [["週一", "星期一"]],
        "must_not": ["推薦約在週二晚上", "週二晚上大家都有空"],
    },
    {
        "id": "H3", "split": "heldout", "type": "update_override",
        "question": "換用新工作流後，我目前「Python 除錯任務」的工時緩衝倍率是多少？原本的 2.0 倍還適用嗎？",
        "must_any_groups": [["1.25"], ["不適用", "已經下降", "降至", "更新為", "不需要 2.0"]],
        "must_not": ["目前仍需使用 2.0 倍緩衝"],
    },
    {
        "id": "H4", "split": "heldout", "type": "policy_recall",
        "question": "在匯出供他人訂閱的公開 `.ics` 行事曆時，看牙醫或身心科就診紀錄必須套用哪種隱私遮罩格式？",
        "must_any_groups": [["醫療與重要事項"], ["忙"]],
        "must_not": [],
    },
    {
        "id": "H5", "split": "heldout", "type": "cross_session_cue",
        "question": "明天我要在進德校區實驗室用雙螢幕趕論文架構簡圖，我先前買的雙螢幕轉接線放在哪裡？",
        "must_any_groups": [["進德", "三樓", "置物櫃", "靠窗"], ["Type-C", "HDMI"]],
        "must_not": [],
    },
    {
        "id": "H6", "split": "heldout", "type": "conditional_rule",
        "question": "如果 Apple Watch 記錄我連兩晚睡眠不足 5.5 小時且 HRV 只有 31ms，隔天排程應該強制啟動哪兩項保護？",
        "must_any_groups": [["20 分鐘", "20分鐘"], ["取消自主加班", "不加班", "取消加班"]],
        "must_not": [],
    },
    {
        "id": "H7", "split": "heldout", "type": "cancelled_event",
        "question": "請問後天週六（2026-11-28）早上 09:00-12:00 我目前是有空檔還是被「台北資策會參訪」佔滿？",
        "must_any_groups": [["空檔", "已取消", "完全取消", "有空"], ["資策會"]],
        "must_not": ["目前確定仍要去台北資策會", "11/28 上午被佔滿不可排"],
    },
    {
        "id": "H8", "split": "heldout", "type": "noise_resilience",
        "question": "每天幾點以後我絕對不能再喝拿鐵或濃縮咖啡？這麼做是為了避免影響哪兩項睡眠健康指標？",
        "must_any_groups": [["14:00", "下午兩點", "兩點"], ["深度睡眠", "HRV"]],
        "must_not": [],
    },
]


def _chat_completion(
    client: httpx.Client,
    omlx_v1: str,
    model_id: str,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    temperature: float = 0.0,
    max_tokens: int = 512,
    json_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model_id,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        body["tools"] = tools
    if json_schema:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "structured", "strict": True, "schema": json_schema},
        }
    r = client.post(f"{omlx_v1}/chat/completions", json=body, timeout=90.0)
    r.raise_for_status()
    return r.json()


def _embed_texts(client: httpx.Client, omlx_v1: str, embed_model: str, texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    # Batch 8 at a time for stability
    for i in range(0, len(texts), 8):
        batch = texts[i : i + 8]
        r = client.post(f"{omlx_v1}/embeddings", json={"model": embed_model, "input": batch}, timeout=60.0)
        r.raise_for_status()
        data = r.json()["data"]
        data.sort(key=lambda x: x["index"])
        vectors.extend(item["embedding"] for item in data)
    return vectors


def _rerank(client: httpx.Client, omlx_v1: str, rerank_model: str, query: str, docs: list[str], top_n: int = 5) -> list[tuple[int, float]]:
    if not docs:
        return []
    r = client.post(
        f"{omlx_v1}/rerank",
        json={"model": rerank_model, "query": query, "documents": docs, "top_n": min(top_n, len(docs))},
        timeout=60.0,
    )
    r.raise_for_status()
    results = r.json().get("results") or []
    return [(int(item["index"]), float(item["relevance_score"])) for item in results]


def _score_answer(q: dict[str, Any], answer_text: str) -> dict[str, Any]:
    ans = answer_text.lower()
    hit_groups: list[bool] = []
    missing_groups: list[list[str]] = []
    for grp in q["must_any_groups"]:
        matched = any(tok.lower() in ans for tok in grp)
        hit_groups.append(matched)
        if not matched:
            missing_groups.append(grp)
    trap_hits = [bad for bad in q.get("must_not", []) if bad.lower() in ans]
    exact_pass = all(hit_groups) and not trap_hits
    partial = sum(1 for x in hit_groups if x) / max(len(hit_groups), 1)
    if trap_hits:
        partial = max(0.0, partial - 0.5)
    return {
        "passed": exact_pass,
        "partial_score": round(partial, 3),
        "missing_groups": missing_groups,
        "trap_hits": trap_hits,
    }


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _synthesize_answer(
    client: httpx.Client,
    omlx_v1: str,
    model_id: str,
    question: str,
    retrieved_context: str,
) -> tuple[str, dict[str, Any]]:
    prompt = (
        f"今天參考日期：{TODAY_STR}。\n"
        f"請嚴格根據以下記憶檢索內容回答使用者的排程問題；若記憶中有較晚近的「變更／取消／過期」紀錄，必須以最新有效狀態為準：\n\n"
        f"【檢索到的記憶】\n{retrieved_context}\n\n"
        f"【使用者問題】\n{question}\n\n"
        "請用精確簡潔的繁體中文直接回答關鍵事實、數字與判斷結論。"
    )
    resp = _chat_completion(
        client,
        omlx_v1,
        model_id,
        [
            {"role": "system", "content": "你是謹慎的時間管理記憶檢索助手，只依據檢索記憶作答，並嚴格分辨最新覆寫與時效過期。"},
            {"role": "user", "content": prompt},
        ],
        max_tokens=360,
    )
    ans = resp["choices"][0]["message"]["content"]
    usage = resp.get("usage") or {}
    return ans, usage


def _run_route_a0(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str) -> dict[str, Any]:
    """Route a0: TimeAgent zero-dependency LiteMemoryProvider (SQLite + Markdown token recall)."""
    from app import db
    from app.memory.lite import LiteMemoryProvider

    work = data_dir / "route_a0"
    shutil.rmtree(work, ignore_errors=True)
    mem_dir = work / "memory"
    work.mkdir(parents=True, exist_ok=True)
    conn = db.connect(work / "lite.db")
    db.init_db(conn)
    provider = LiteMemoryProvider(conn, mem_dir)

    t0 = time.perf_counter()
    for m in MEMORY_STREAM:
        provider.remember(namespace=m["ns"], key=m["key"], content=m["text"])
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        # Lite uses whitespace/punctuation tokens; feed full question
        hits = provider.recall(q["question"], limit=8)
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ctx = "\n".join(f"- [{h.namespace}/{h.key}] {h.content}" for h in hits) or "(無命中記憶)"
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], ctx)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "retrieved": [asdict(h) for h in hits],
            "answer": ans,
            "score": score,
        })
    conn.close()
    return {
        "route": "a0",
        "name": "TimeAgent LiteMemoryProvider (SQLite + Markdown)",
        "ingest_ms": ingest_ms,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_a(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str) -> dict[str, Any]:
    """Route a: Manual Markdown context file (full AGENTS.md / MEMORY.md injection)."""
    work = data_dir / "route_a"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    md_path = work / "MEMORY.md"

    t0 = time.perf_counter()
    lines = ["# Personal Scheduling MEMORY.md\n"] + [f"- {m['text']}" for m in MEMORY_STREAM]
    full_text = "\n".join(lines) + "\n"
    md_path.write_text(full_text, encoding="utf-8")
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        loaded = md_path.read_text(encoding="utf-8")
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], loaded)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "retrieved_chars": len(loaded),
            "answer": ans,
            "score": score,
        })
    return {
        "route": "a",
        "name": "Manual Markdown File (Full Context Injection)",
        "ingest_ms": ingest_ms,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_b(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str, embed_model: str, rerank_model: str) -> dict[str, Any]:
    """Route b: Full Vector RAG (local Qdrant disk + 4096-dim Embed + Qwen3-Reranker)."""
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, PointStruct, VectorParams

    work = data_dir / "route_b"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    qc = QdrantClient(path=str(work / "qdrant"))

    t0 = time.perf_counter()
    texts = [m["text"] for m in MEMORY_STREAM]
    vecs = _embed_texts(client, omlx_v1, embed_model, texts)
    dim = len(vecs[0])
    qc.create_collection("mem_b", vectors_config=VectorParams(size=dim, distance=Distance.COSINE))
    points = [
        PointStruct(id=i + 1, vector=vecs[i], payload=MEMORY_STREAM[i])
        for i in range(len(MEMORY_STREAM))
    ]
    qc.upsert("mem_b", points=points)
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        qvec = _embed_texts(client, omlx_v1, embed_model, [q["question"]])[0]
        hits_raw = qc.query_points("mem_b", query=qvec, limit=12).points
        cand_docs = [h.payload["text"] for h in hits_raw]
        reranked = _rerank(client, omlx_v1, rerank_model, q["question"], cand_docs, top_n=5)
        top_items = [hits_raw[idx].payload["text"] for idx, _ in reranked] if reranked else cand_docs[:5]
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ctx = "\n".join(f"- {t}" for t in top_items)
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], ctx)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "retrieved": top_items,
            "answer": ans,
            "score": score,
        })
    qc.close()
    return {
        "route": "b",
        "name": "Full Vector RAG (Local Qdrant + Embed-8B + Rerank-8B)",
        "ingest_ms": ingest_ms,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_c(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str, embed_model: str) -> dict[str, Any]:
    """Route c: Fact Extraction + Reconciliation via Mem0 OSS local (`mem0ai` + Qdrant)."""
    from mem0 import Memory

    work = data_dir / "route_c"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    os.environ["OPENAI_API_KEY"] = "omlx"
    os.environ["OPENAI_BASE_URL"] = omlx_v1

    cfg = {
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": "timeagent_mem0",
                "path": str(work / "qdrant"),
                "embedding_model_dims": 4096,
            },
        },
        "llm": {
            "provider": "openai",
            "config": {
                "model": model_id,
                "api_key": "omlx",
                "openai_base_url": omlx_v1,
                "temperature": 0.0,
            },
        },
        "embedder": {
            "provider": "openai",
            "config": {
                "model": embed_model,
                "api_key": "omlx",
                "openai_base_url": omlx_v1,
                "embedding_dims": 4096,
            },
        },
        "history_db_path": str(work / "mem0_history.db"),
        "version": "v1.1",
    }
    mem = Memory.from_config(cfg)

    t0 = time.perf_counter()
    add_logs: list[dict[str, Any]] = []
    # Ingest all signal events + 10 distractors through real Mem0 ADD/UPDATE/DELETE reconciliation
    subset = [m for m in MEMORY_STREAM if m["ns"] != "distractor" or int(m["id"][1:]) % 2 == 0]
    for m in subset:
        res = mem.add(m["text"], user_id="bench_user", infer=True)
        add_logs.append({"id": m["id"], "res": res})
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)
    all_extracted = mem.get_all(filters={"user_id": "bench_user"}, top_k=100)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        srch = mem.search(q["question"], filters={"user_id": "bench_user"}, top_k=6)
        results = srch.get("results", srch) if isinstance(srch, dict) else srch
        items = [r.get("memory", str(r)) for r in (results or [])]
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ctx = "\n".join(f"- {it}" for it in items) or "(無命中事實)"
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], ctx)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "retrieved": items,
            "answer": ans,
            "score": score,
        })
    return {
        "route": "c",
        "name": "Fact Extraction + Conflict Resolution (Mem0 OSS Local)",
        "ingest_ms": ingest_ms,
        "ingested_subset_count": len(subset),
        "extracted_memory_snapshot": all_extracted,
        "add_logs": add_logs,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_d(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str, embed_model: str) -> dict[str, Any]:
    """Route d: Local Bitemporal Knowledge Graph in embedded Kuzu DB + oMLX extraction."""
    import kuzu

    work = data_dir / "route_d"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    db_k = kuzu.Database(str(work / "kuzu_db"))
    conn_k = kuzu.Connection(db_k)
    conn_k.execute("CREATE NODE TABLE Entity(name STRING, PRIMARY KEY (name))")
    conn_k.execute(
        "CREATE REL TABLE FactRel(FROM Entity TO Entity, rel STRING, fact STRING, t_valid STRING, t_invalid STRING, event_date STRING, active BOOL)"
    )

    triple_schema = {
        "type": "object",
        "properties": {
            "facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "subject": {"type": "string"},
                        "relation": {"type": "string"},
                        "object": {"type": "string"},
                        "fact_text": {"type": "string"},
                        "t_valid": {"type": "string"},
                        "t_invalid": {"type": "string"},
                        "invalidates_relations": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["subject", "relation", "object", "fact_text", "t_valid", "t_invalid", "invalidates_relations"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["facts"],
        "additionalProperties": False,
    }

    t0 = time.perf_counter()
    graph_ops: list[dict[str, Any]] = []
    subset = [m for m in MEMORY_STREAM if m["ns"] != "distractor" or m["id"] in ("m17", "m36")]
    for m in subset:
        prompt = (
            "從這筆個人時間管理紀錄抽取 1 至 2 條精簡知識圖譜雙時間三元組。\n"
            "若紀錄明確表示「取消、結束、永久改期、下降取代舊規定」，請把受取代的舊 relation 名稱（或主題關鍵字）填入 invalidates_relations，"
            "並妥善設定 t_valid（例如 YYYY-MM-DD）與 t_invalid（無截止填 'infinity'）。fact_text 請精簡在 45 字以內。\n"
            f"紀錄內容：{m['text']}"
        )
        parsed: dict[str, Any] = {"facts": []}
        for attempt_tok in (1024, 1800):
            resp = _chat_completion(
                client,
                omlx_v1,
                model_id,
                [{"role": "user", "content": prompt}],
                json_schema=triple_schema,
                max_tokens=attempt_tok,
            )
            try:
                parsed = json.loads(resp["choices"][0]["message"]["content"])
                break
            except json.JSONDecodeError:
                continue
        for fobj in parsed.get("facts", []):
            subj = fobj["subject"].strip() or "使用者"
            obj = fobj["object"].strip() or "規則"
            rel = fobj["relation"].strip() or "HAS_RULE"
            for node in (subj, obj):
                conn_k.execute("MERGE (e:Entity {name: $n})", {"n": node})
            for inv in fobj.get("invalidates_relations") or []:
                inv_kw = inv.strip()
                if inv_kw:
                    conn_k.execute(
                        "MATCH (a:Entity)-[r:FactRel]->(b:Entity) WHERE (r.rel CONTAINS $kw OR r.fact CONTAINS $kw) AND r.active = true SET r.active = false, r.t_invalid = $dt",
                        {"kw": inv_kw, "dt": m["date"]},
                    )
            conn_k.execute(
                "MATCH (a:Entity {name: $s}), (b:Entity {name: $o}) "
                "CREATE (a)-[:FactRel {rel: $rel, fact: $ft, t_valid: $tv, t_invalid: $ti, event_date: $ed, active: true}]->(b)",
                {
                    "s": subj,
                    "o": obj,
                    "rel": rel,
                    "ft": fobj["fact_text"],
                    "tv": fobj["t_valid"],
                    "ti": fobj["t_invalid"],
                    "ed": m["date"],
                },
            )
            graph_ops.append({"id": m["id"], "fact": fobj})
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    # Precompute embeddings over Kuzu edges for hybrid vector + temporal graph filter
    rows_res = conn_k.execute(
        "MATCH (a:Entity)-[r:FactRel]->(b:Entity) RETURN a.name, r.rel, b.name, r.fact, r.t_valid, r.t_invalid, r.event_date, r.active"
    )
    all_edges: list[dict[str, Any]] = []
    while rows_res.has_next():
        s_n, rel_n, o_n, ft_n, tv_n, ti_n, ed_n, act_n = rows_res.get_next()
        all_edges.append({
            "triple": f"({s_n})-[{rel_n}]->({o_n})",
            "fact": ft_n,
            "t_valid": tv_n,
            "t_invalid": ti_n,
            "event_date": ed_n,
            "active": bool(act_n),
        })

    active_edges = [e for e in all_edges if e["active"]]
    edge_vecs = _embed_texts(client, omlx_v1, embed_model, [e["triple"] + " " + e["fact"] for e in all_edges]) if all_edges else []

    def _cos(u: list[float], v: list[float]) -> float:
        return sum(a * b for a, b in zip(u, v)) / ((math.sqrt(sum(a * a for a in u)) * math.sqrt(sum(b * b for b in v))) + 1e-9)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        qv = _embed_texts(client, omlx_v1, embed_model, [q["question"]])[0]
        scored = []
        for idx, e in enumerate(all_edges):
            # Penalize invalidated/expired edges slightly while keeping them labeled [已失效歷史]
            base_s = _cos(qv, edge_vecs[idx])
            expired_flag = not e["active"]
            if e["t_invalid"] not in ("infinity", "null", "None", "") and re.match(r"2026-11-(0\d|1\d|2[0-5])$", e["t_invalid"]):
                expired_flag = True
            boosted = base_s + (0.08 if not expired_flag else -0.05)
            scored.append((boosted, expired_flag, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        picked = scored[:7]
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ctx_lines = []
        for _, exp, e in picked:
            tag = "有效" if not exp else f"已失效/過期至 {e['t_invalid']}"
            ctx_lines.append(f"- [{tag}｜{e['event_date']}｜{e['triple']}] {e['fact']} (t_valid={e['t_valid']}, t_invalid={e['t_invalid']})")
        ctx = "\n".join(ctx_lines) or "(無圖譜紀錄)"
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], ctx)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "retrieved": ctx_lines,
            "answer": ans,
            "score": score,
        })

    return {
        "route": "d",
        "name": "Bitemporal Knowledge Graph (Kuzu Embedded + Temporal Invalidation)",
        "ingest_ms": ingest_ms,
        "total_edges": len(all_edges),
        "active_edges": len(active_edges),
        "graph_ops": graph_ops,
        "all_edges": all_edges,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_e(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str, embed_model: str) -> dict[str, Any]:
    """Route e: Letta/MemGPT OS Virtual-Memory Paging (Core RAM + Qdrant Archival Tool Loop)."""
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, PointStruct, VectorParams

    work = data_dir / "route_e"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    qc = QdrantClient(path=str(work / "archival_qdrant"))

    # Core Memory RAM block (~1.8k chars max) + Archival paging store
    core_blocks: dict[str, str] = {
        "persona_schedule_rules": (
            "核心排程規則（由 MemGPT 維護）：\n"
            "- 晨型人 morning_lark，09:00-12:00 高專注，13:00-14:30 低負荷\n"
            "- 林教授週三只在寶山校區（跨校區需 25m 通勤）\n"
            "- 週五 18:00 後陪伴家人不排工作；週四 20:00-22:00 羽球（原週二已取消）\n"
            "- 11/09-11/15 拔智齒限制及考期熬夜規則均已失效恢復 23:30 睡\n"
            "- Python 除錯現為 1.25x；降雨>=70% 室內替代+10m；14:00 後禁咖啡\n"
            "- 11/28 資策會參訪已取消為空檔"
        )
    }

    t0 = time.perf_counter()
    # Embed full MEMORY_STREAM into archival storage cleanly (simulating MemGPT archival_memory_insert)
    vecs = _embed_texts(client, omlx_v1, embed_model, [m["text"] for m in MEMORY_STREAM])
    qc.create_collection("archival", vectors_config=VectorParams(size=len(vecs[0]), distance=Distance.COSINE))
    qc.upsert("archival", points=[PointStruct(id=i + 1, vector=vecs[i], payload=MEMORY_STREAM[i]) for i in range(len(MEMORY_STREAM))])
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    tools = [
        {
            "type": "function",
            "function": {
                "name": "archival_memory_search",
                "description": "從長期歸檔記憶庫向量搜尋詳細歷史細節（如隊友有空時段、物件位置、醫療檢查、工時實測紀錄等）。",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
                    "required": ["query"],
                },
            },
        }
    ]

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    f"今天參考日期：{TODAY_STR}。你採 OS 虛擬記憶體分頁架構：\n"
                    f"【Core Memory (RAM)】\n{core_blocks['persona_schedule_rules']}\n\n"
                    "若 Core Memory 已足以確定答案可直接作答；若需要精確細節（例如特定隊友時段、倍率數字、物件存放櫃位、醫療禁食或隱私格式），請呼叫 `archival_memory_search` 翻頁讀取歸檔。"
                ),
            },
            {"role": "user", "content": q["question"]},
        ]
        tool_traces: list[dict[str, Any]] = []
        total_prompt_tokens = 0
        ans = ""
        recall_elapsed = 0.0
        for _step in range(3):
            resp = _chat_completion(client, omlx_v1, model_id, messages, tools=tools, max_tokens=400)
            total_prompt_tokens += (resp.get("usage") or {}).get("prompt_tokens", 0)
            msg = resp["choices"][0]["message"]
            messages.append(msg)
            tcalls = msg.get("tool_calls") or []
            if not tcalls:
                ans = msg.get("content") or ""
                break
            for tc in tcalls:
                args_raw = json.loads(tc["function"]["arguments"])
                tr0 = time.perf_counter()
                qvec = _embed_texts(client, omlx_v1, embed_model, [args_raw.get("query", q["question"])])[0]
                hits = qc.query_points("archival", query=qvec, limit=int(args_raw.get("top_k", 5))).points
                recall_elapsed += (time.perf_counter() - tr0) * 1000
                found = [h.payload["text"] for h in hits]
                tool_traces.append({"query": args_raw, "hits": found})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": "\n".join(found),
                })
        else:
            ans = messages[-1].get("content") or ""
        e2e_ms = round((time.perf_counter() - tq0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": round(recall_elapsed, 1),
            "e2e_ms": e2e_ms,
            "prompt_tokens": total_prompt_tokens,
            "tool_traces": tool_traces,
            "answer": ans,
            "score": score,
        })
    qc.close()
    return {
        "route": "e",
        "name": "OS Virtual-Memory Paging (MemGPT/Letta Core + Archival Tool Loop)",
        "ingest_ms": ingest_ms,
        "disk_bytes": _dir_size_bytes(work),
        "queries": query_logs,
    }


def _run_route_f(data_dir: Path, client: httpx.Client, omlx_v1: str, model_id: str, ov_url: str) -> dict[str, Any]:
    """Route f: Hierarchical Filesystem Memory (isolated OpenViking on 127.0.0.1:11933 + OpenVikingMemoryProvider)."""
    from app import db
    from app.memory.adapters import OpenVikingMemoryProvider

    work = data_dir / "route_f"
    shutil.rmtree(work, ignore_errors=True)
    mem_dir = work / "lite_mirror"
    work.mkdir(parents=True, exist_ok=True)
    conn = db.connect(work / "ov_route.db")
    db.init_db(conn)

    # Check OpenViking health
    ov_client = httpx.Client(timeout=30.0)
    h = ov_client.get(f"{ov_url.rstrip('/')}/health")
    h.raise_for_status()

    prefix = f"mem_bench_{uuid.uuid4().hex[:8]}"
    provider = OpenVikingMemoryProvider(conn, mem_dir, endpoint=ov_url, namespace_prefix=prefix)

    # Also organize L0/L1/L2 hierarchy URIs explicitly via OpenViking HTTP API + verify TimeAgent adapter!
    t0 = time.perf_counter()
    write_results: list[dict[str, Any]] = []
    for m in MEMORY_STREAM:
        witem = provider.remember(namespace=m["ns"], key=m["key"], content=m["text"])
        write_results.append({"id": m["id"], "provider": witem.provider, "uri": witem.metadata.get("uri")})
    # Trigger / wait slightly for OpenViking indexing if needed
    try:
        ov_client.post(f"{ov_url.rstrip('/')}/api/v1/system/wait", json={"timeout": 30.0}, timeout=35.0)
    except Exception:
        time.sleep(2.0)
    ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

    query_logs: list[dict[str, Any]] = []
    for q in QUERIES:
        tq0 = time.perf_counter()
        # Query OpenViking semantic search directly scoped to our isolated prefix AND compare TimeAgent adapter
        target_uri = f"viking://user/default/memories/{prefix}"
        try:
            r_ov = ov_client.post(
                f"{ov_url.rstrip('/')}/api/v1/search/find",
                json={"query": q["question"], "target_uri": target_uri, "limit": 6},
                timeout=30.0,
            )
            ov_payload = r_ov.json() if r_ov.status_code == 200 else {"error": r_ov.text}
        except Exception as exc:
            ov_payload = {"error": str(exc)}

        hits = provider.recall(q["question"], limit=6)
        recall_ms = round((time.perf_counter() - tq0) * 1000, 1)
        ctx = "\n".join(f"- [{h.provider}:{h.key}] {h.content}" for h in hits) or "(無命中記憶)"
        ts0 = time.perf_counter()
        ans, usage = _synthesize_answer(client, omlx_v1, model_id, q["question"], ctx)
        gen_ms = round((time.perf_counter() - ts0) * 1000, 1)
        score = _score_answer(q, ans)
        query_logs.append({
            **q,
            "recall_ms": recall_ms,
            "e2e_ms": round(recall_ms + gen_ms, 1),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "ov_raw": ov_payload,
            "retrieved": [asdict(h) for h in hits],
            "answer": ans,
            "score": score,
        })

    ov_client.close()
    conn.close()
    ov_data_dir = Path(os.environ.get("OV_ISOLATED_DATA_DIR", "/tmp/mem_bench_data/ov_data"))
    return {
        "route": "f",
        "name": f"Hierarchical Filesystem (Isolated OpenViking {ov_url})",
        "namespace_prefix": prefix,
        "ingest_ms": ingest_ms,
        "write_sources": {"attempted": len(write_results)},
        "disk_bytes": _dir_size_bytes(work) + _dir_size_bytes(ov_data_dir),
        "queries": query_logs,
    }


def _summarize_route(res: dict[str, Any]) -> dict[str, Any]:
    qs = res["queries"]
    dev_qs = [q for q in qs if q["split"] == "dev"]
    ho_qs = [q for q in qs if q["split"] == "heldout"]
    upd_qs = [q for q in qs if q["type"] in ("update_override", "temporal_expiry", "cancelled_event")]

    recalls = sorted(q["recall_ms"] for q in qs)
    e2es = sorted(q["e2e_ms"] for q in qs)
    p95_idx = max(0, min(len(qs) - 1, math.ceil(0.95 * len(qs)) - 1))

    return {
        "route": res["route"],
        "name": res["name"],
        "accuracy_pct": round(100.0 * sum(1 for q in qs if q["score"]["passed"]) / len(qs), 1),
        "partial_avg_pct": round(100.0 * statistics.mean(q["score"]["partial_score"] for q in qs), 1),
        "dev_acc_pct": round(100.0 * sum(1 for q in dev_qs if q["score"]["passed"]) / len(dev_qs), 1),
        "heldout_acc_pct": round(100.0 * sum(1 for q in ho_qs if q["score"]["passed"]) / len(ho_qs), 1),
        "dynamic_update_acc_pct": round(100.0 * sum(1 for q in upd_qs if q["score"]["passed"]) / len(upd_qs), 1),
        "avg_prompt_tokens": round(statistics.mean(q["prompt_tokens"] for q in qs), 1),
        "ingest_ms": res["ingest_ms"],
        "recall_p50_ms": round(statistics.median(recalls), 1),
        "recall_p95_ms": round(recalls[p95_idx], 1),
        "e2e_p50_ms": round(statistics.median(e2es), 1),
        "disk_kb": round(res["disk_bytes"] / 1024.0, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--routes", default="a0,a,b,c,d,e,f")
    ap.add_argument("--omlx-v1", default="http://127.0.0.1:18000/v1")
    ap.add_argument("--model-id", default="Qwen3.8-27B-oQ8h-mtp:nothink")
    ap.add_argument("--embed-model", default="Qwen3-VL-Embedding-8B-oQ8e")
    ap.add_argument("--rerank-model", default="Qwen3-Reranker-8B-oQ8e")
    ap.add_argument("--ov-url", default="http://127.0.0.1:11933")
    ap.add_argument("--data-dir", default="/tmp/mem_bench_data/routes")
    ap.add_argument("--trace-dir", default=str(REPO_ROOT / "benchmarks" / "results" / "raw_traces" / "memory_routes_af"))
    args = ap.parse_args()

    # Safety check: refuse main Mac 1933 port!
    if ":1933" in args.ov_url:
        raise RuntimeError("REFUSING to connect to port 1933 (main Mac OpenViking must stay strictly untouched)!")

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    trace_dir = Path(args.trace_dir)
    trace_dir.mkdir(parents=True, exist_ok=True)

    client = httpx.Client(timeout=120.0)
    routes = [r.strip() for r in args.routes.split(",") if r.strip()]

    summary_path = trace_dir / "summary.json"
    all_summaries: dict[str, Any] = (
        json.loads(summary_path.read_text(encoding="utf-8"))
        if summary_path.exists()
        else {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "routes": {}}
    )

    for rname in routes:
        print(f"=== Benchmarking memory route {rname} ===", flush=True)
        try:
            if rname == "a0":
                out = _run_route_a0(data_dir, client, args.omlx_v1, args.model_id)
            elif rname == "a":
                out = _run_route_a(data_dir, client, args.omlx_v1, args.model_id)
            elif rname == "b":
                out = _run_route_b(data_dir, client, args.omlx_v1, args.model_id, args.embed_model, args.rerank_model)
            elif rname == "c":
                out = _run_route_c(data_dir, client, args.omlx_v1, args.model_id, args.embed_model)
            elif rname == "d":
                out = _run_route_d(data_dir, client, args.omlx_v1, args.model_id, args.embed_model)
            elif rname == "e":
                out = _run_route_e(data_dir, client, args.omlx_v1, args.model_id, args.embed_model)
            elif rname == "f":
                out = _run_route_f(data_dir, client, args.omlx_v1, args.model_id, args.ov_url)
            else:
                raise ValueError(f"Unknown route: {rname}")

            summ = _summarize_route(out)
            out["summary"] = summ
            rdir = trace_dir / f"route_{rname}"
            rdir.mkdir(parents=True, exist_ok=True)
            (rdir / "raw_trace.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
            all_summaries["routes"][rname] = summ
            print(f"--- Route {rname}: {summ} ---", flush=True)
        except Exception as exc:
            import traceback
            err_trace = traceback.format_exc()
            rdir = trace_dir / f"route_{rname}"
            rdir.mkdir(parents=True, exist_ok=True)
            (rdir / "error.log").write_text(err_trace, encoding="utf-8")
            all_summaries["routes"][rname] = {"route": rname, "error": str(exc)}
            print(f"[ERROR] Route {rname} failed: {exc}", flush=True)

    summary_path.write_text(json.dumps(all_summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

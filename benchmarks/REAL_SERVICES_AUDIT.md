# TimeAgent 真實服務稽核與實測報告（Real Services Audit）

**最新 v2.3 實測日期**：2026-11-27（[raw_traces/real_services_v2/](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/)）  
**歷史 v2.2 基線日期**：2026-11-26（`test-mac` + 本地 `oMLX` `Qwen3.8-27B-oQ8h-mtp:nothink` / `Qwen3-ASR-1.7B`，[raw_traces/real_services/](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/)）  
**v2.3 測試環境**：本機 macOS arm64、Python 3.12，`uv` 沙盒隔離 `/tmp/real_services_v2/`；遠端公開 OpenAI 相容端點 `https://mm.ncut.edu.tw/api/v1`（文字／VLM：`up/mistral-small-4`，語音：`up/whisper-1`；未寫入任何原始金鑰至程式庫或報告）  
**隔離邊界**：全程未觸碰 OpenViking 1933 埠或使用者 `~/.timeagent`。

---

## 零、v2.3 新一輪真實服務端到端驗證摘要（2026-11-27）

| 步驟 | 實測項目 | v2.3 實測結果（`up/mistral-small-4` + `up/whisper-1`） | 端到端耗時 | 原始佐證檔案 |
|---|---|---|---|---|
| Step 0 | 模型註冊與連線探測 | Text `up/mistral-small-4` 與 ASR `up/whisper-1` Ping 皆 `ok=true` | Text `226 ms` / ASR `573 ms` | [00_model_setup_and_ping.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/00_model_setup_and_ping.json) |
| Step 1 | 自然語言抽取 + 閘門 | 完整句與缺結束時間句均觸發 `needs_info` 反問保護（註：`up/mistral-small-4` 對完整句回傳 `end_at: null`，系統安全攔截未誤寫入） | `66,149.6 ms` / `17,298.2 ms` | [01_text_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/01_text_ingest.json) |
| Step 2 | 活動海報截圖 VLM 擷取 | 準確辨識 `2026 全國 AI 專題複賽行前說明會`（`2026-12-03 13:30`，彰師大教學大樓 302 室，`conf=0.98`，`needs_info`） | `287.0 ms` | [02_poster_input.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/02_poster_input.png) · [02_image_vlm_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/02_image_vlm_ingest.json) |
| Step 3 | 真實國語音檔 ASR + 抽取 | `Meijia` 16kHz WAV（`142,928 B`）合成成功；送 `up/mistral-small-4` 抽取時遇上游限流 HTTP `400 / 429`（無可用部署冷卻中），如實保留失敗紀錄 | `3,515.6 ms` | [03_voice_input.wav](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/03_voice_input.wav) · [03_voice_asr_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/03_voice_asr_ingest.json) |
| Step 4 | AI WBS 拆解 + CP-SAT 求解 | 模型產出含自我相依（`depends_on_index=5`）觸發安全回退至 4 項 DAG WBS，由 CP-SAT 無衝突排入並建立 **v2 快照 `#1`** | WBS `8,384.1 ms` / CP-SAT `27.8 ms`（求解 `24 ms`） | [04_ai_wbs_decompose_and_cpsat.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/04_ai_wbs_decompose_and_cpsat.json) |
| Step 5 | 公開 `.ics` + 週期課表去重 | iCloud 台灣節日 `.ics` 解壓 `57,331 B`（略過 67 筆全天事件）；`RRULE` 展開 3 週重複寫入冪等（`4 -> 7 -> 7`） | HTTPS `220.5 ms` | [05_public_tw_holidays.ics](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/05_public_tw_holidays.ics) · [05_real_ics_import_and_dedup.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/05_real_ics_import_and_dedup.json) |
| Step 6 | 真實感測 + Watch + PNG + ICS | Open-Meteo（`彰化縣 陰天 11% 20.3°C`）+ OSRM（`16.94 km / 23 min`）；Watch 睡眠 `6.0h` 精力 `64/100`；圖卡 `73,075 B`；雙版本 `.ics`（`2,015 B` / 隱私遮罩 `1,513 B`） | Context Sync `2,237.3 ms` | [06_real_sensors_health_png_ics.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/06_real_sensors_health_png_ics.json) · [06_status_card.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/06_status_card.png) |
| Step 7 | SQLite 完整狀態與匯出檢視 | 完整保留 v2 快照 JSON（含 `events`、`event_meta`、`project_tasks`）與加密遮罩匯出 | — | [07_final_sqlite_dump.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/07_final_sqlite_dump.json) · [06_exported_privacy.ics](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services_v2/06_exported_privacy.ics) |

---

## 一、全系統真實服務 vs 虛擬／降級／鍵控模組盤點表（v2.2 基線）

| 模組／功能 | 稽核前狀態（預設無金鑰／舊實作） | 實質升級後狀態（Commit 2 + Commit 3） | 實測驗證結論 |
|---|---|---|---|
| **推論引擎（文字／VLM／JSON Schema）** | 支援 `azure_openai`、`gemini_openai`、`openai_compatible`，需手動註冊模型 | 真實介接本地 `oMLX`（`/v1/chat/completions`、`response_format` JSON Schema 嚴格輸出），使用 `Qwen3.8-27B-oQ8h-mtp:nothink` | **真實服務通過**（Ping 6,137 ms；完整文字擷取 12,111.5 ms；缺結束時間 6,900.0 ms；海報 VLM 13,119.0 ms） |
| **語音轉文字（ASR）** | 原程式碼設定 `whisper-1` / `azure_speech` | 真實介接 `oMLX /v1/audio/transcriptions` 搭配 `Qwen3-ASR-1.7B`；輸入音檔以 macOS 內建繁中語音 `say -v Meijia` + `afconvert` 合成 16kHz WAV（見下方備註） | **真實服務通過**（ASR Ping 9,101 ms；WAV 142,928 B；ASR+結構化擷取總耗時 10,150.8 ms） |
| **PM WBS Goal 分解** | `pm_planner.decompose_goal_to_wbs()` 原先寫死 4 步驟規則樣板，**未實際呼叫模型** | 新增 `_decompose_goal_with_ai()`，經 `azure_client.pick_models()` 呼叫真實 LLM 產出 3–8 項含 DAG 與精力標籤之 WBS，無模型時才回退規則樣板 | **真實服務通過**（33,720.6 ms 生成 6 項具 DAG 依賴與 `high`/`medium`/`low` 標籤之子任務） |
| **氣象感測** | 僅支援 `CWA_API_KEY`，未設定時回傳 `unknown` 降級 | 新增免金鑰真實服務 `Open-Meteo`（預設或 `TP_WEATHER_PROVIDER=open_meteo`），實時讀取彰化縣天氣與降雨機率；有 `CWA_API_KEY` 時自動使用氣象署 | **真實服務通過**（真實抓回 `彰化縣 陰天`, rain_prob `7%`, `22.3°C`, 區間 `19–23°C`） |
| **路況與通勤時間感測** | 僅支援 `GOOGLE_ROUTES_API_KEY`，未設定時回傳 `unknown` | 新增免金鑰真實服務 `OSRM`（`TP_TRAFFIC_PROVIDER=osrm`），對台灣地名進行真實路網行車距離與分鐘數查詢；有 Google 金鑰時自動切換 `TRAFFIC_AWARE` | **真實服務通過**（真實算出「國立彰化師範大學 → 台中車站」`16.94 km` / `23 min`，總同步耗時 1,394.4 ms） |
| **公開 `.ics` 行事曆與 RRULE 去重** | 原有邏輯已實作，但未對公開 HTTPS gzip `.ics` 做端對端驗證 | 驗證 `https://calendars.icloud.com/holidays/tw_zh.ics`（`httpx` 自動解壓縮 gzip，57,331 B，190.7 ms，正確略過 67 筆全天事件）；以週期課程 `RRULE:FREQ=WEEKLY;COUNT=3` 展開 3 筆並驗證重複 upsert 不重複寫入 | **真實服務通過**（SQLite `event` 筆數 `7 -> 10 -> 10` 冪等去重成功） |
| **Apple Watch HealthKit Webhook** | `/api/webhooks/health` 已是真實演算法，但需實測多區間重疊睡眠去重 | 實測同時傳入重疊 `asleepCore`（5h）與 `asleepDeep`（3h）與 `awake`（20m），正確聯集去重為 `6.0 h` 淨睡眠，並依 `hrv_ms=31.5`、`resting_hr=77.0` 計算精力 `64/100（moderate）` 與 `10m` 恢復緩衝 | **真實服務通過** |
| **CP-SAT 聯合求解器與零刪除守門** | `OR-Tools CP-SAT` 原即真實求解 | 聯合 1 筆已確認會議與 6 項 AI 生成 WBS DAG 子任務求解，建立快照 `#1` 並寫入 `event` 與 `event_meta` | **真實服務通過**（求解 `380 ms`、端到端 API `388.2 ms`、`guard_passed=true`） |
| **PNG 視覺圖卡渲染 (`visual_cards.py`)** | 原標題寫死 `CWA 氣象預報` / `Google Routes 路況`，且長字串 `64/100（疲勞：moderate)` 微超出卡片右框線（已保留 [v1 原始圖卡](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_status_card_v1_before_label_fix.png)） | 改為依 `provider` 動態顯示 `Open-Meteo 氣象預報` / `OSRM 路況預估` 或 CWA / Google Routes，並精簡精力文字避免溢框，經單元測試 92 passed 與視覺重繪確認無溢框 | **已修復並重測通過**（新版 [06_status_card.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_status_card.png)，73,193 B） |
| **外部記憶橋接 (`OpenVikingMemoryProvider`)** | 原呼叫無效端點 `/api/v1/memories`，寫入與命名空間未對齊 OpenViking v0.5.5+ | 修正為 `/api/v1/content/write`（帶 `target_uri=viking://user/default/memories/{prefix}/...`）、`/api/v1/search/find`（限定 `target_uri` 作用域），且 `habits.py` 加入外部記憶回溯與 Lite 安全降級 | **單元測試已驗證**；真實獨立 OpenViking（11933 埠）端到端實測將與記憶路線 `a–f` 於 [MEMORY_ROUTES_AF_REPORT.md](file:///Users/wlk/timeagent/benchmarks/MEMORY_ROUTES_AF_REPORT.md) 一併完成 |

---

## 二、仍待外部帳號金鑰或屬死碼／骨架之項目（誠實揭露）

1. **金鑰控管之商業感測與通訊服務**（程式已實作，因無測試金鑰／Token 改以公開替代服務實測或留待上線填入 `.env`）：
   - `CWA_API_KEY`：中央氣象署開放資料授權碼（本實測以免金鑰 `open_meteo` 取代驗證）。
   - `GOOGLE_ROUTES_API_KEY`：Google Routes API 即時路況即時延誤（本實測以免金鑰 `osrm` 驗證路網估算）。
   - `TELEGRAM_BOT_TOKEN`：Telegram Bot `run_polling()` 長輪詢（`test_headless_gateway.py` 已驗證指令與 inline callback 邏輯，實網 Bot 輪詢需獨立測試用 Bot Token）。
2. **`backend/app/calendars/google.py`**：僅包含 `fetch(access_token, start, end)` 函式，系統內尚未實作 Google OAuth 2.0 授權登入流程與自動刷新 Token 排程（目前實際可運作的外部行事曆同步路徑為 `.ics` 訂閱網址與本機匯出）。
3. **`backend/app/proxy_action.py`**：定義了 `proposed -> executed / cancelled` 狀態機，但目前尚無內建對外部系統（如實際代發 Slack / Email / Webhook 通知）的執行器呼叫端，定位為「待審批代理動作稽核表」。
4. **`oMLX` `/v1/audio/speech` TTS 探測現象**：初步探測 `Qwen3-TTS-12Hz-1.7B-CustomVoice` 若未顯式指定 `voice` 參數會回傳 HTTP 500，因此語音真實入帳測試使用 macOS 內建 `say -v Meijia` 產出真實中文人聲 WAV 再送交 `oMLX Qwen3-ASR-1.7B` 辨識。另觀察到 `Qwen3-ASR-1.7B` 輸出簡體中文逐字稿（`明天早上十点到十二点，在实验室开专题会议。`），後段 `Qwen3.8-27B:nothink` 仍可準確抽取時間與分類（`10:00-12:00`, `工作`）。

---

## 三、真實服務端到端實測數據與原始佐證清單

| 步驟 | 實測項目 | 關鍵實測結果 | 端到端耗時 | 原始佐證檔案 |
|---|---|---|---|---|
| Step 0 | 模型註冊與連線探測 | Text+VLM `27B:nothink` 與 ASR `Qwen3-ASR-1.7B` Ping 皆 `ok=true` | Text 6,137 ms / ASR 9,101 ms | [00_model_setup_and_ping.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/00_model_setup_and_ping.json) |
| Step 1 | 自然語言抽取 + Diamond 閘門 | 完整句抽取為 `14:30-16:00 論文進度會議` (`conf=0.98`) 並確認寫入；缺結束時間句被攔截為 `needs_info`（`「牙醫診所洗牙」幾點結束？`） | 12,111.5 ms / 6,900.0 ms | [01_text_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/01_text_ingest.json) |
| Step 2 | 活動海報截圖 VLM 擷取 | 準確辨識 `2026 全國 AI 專題複賽行前說明會`（`2026-12-03 13:30-15:30`，國立彰化師範大學 教學大樓 302 室，`conf=1.0`） | 13,119.0 ms | [02_poster_input.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/02_poster_input.png) · [02_image_vlm_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/02_image_vlm_ingest.json) |
| Step 3 | 真實國語音檔 ASR + 抽取 | `Meijia` 合成 142,928 B 16kHz WAV -> `Qwen3-ASR-1.7B` -> `10:00-12:00 实验室专题会议` (`conf=0.95`) | 10,150.8 ms | [03_voice_input.wav](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/03_voice_input.wav) · [03_voice_asr_ingest.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/03_voice_asr_ingest.json) |
| Step 4 | AI WBS 拆解 + CP-SAT 求解 | 生成 6 項 DAG 任務並無衝突排入 2 日時窗；CP-SAT 建立快照 `#1` | WBS 33,720.6 ms / CP-SAT 388.2 ms | [04_ai_wbs_decompose_and_cpsat.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/04_ai_wbs_decompose_and_cpsat.json) |
| Step 5 | 公開 `.ics` + 週期課表去重 | iCloud 台灣節日 `.ics` 解壓 57,331 B（67 筆全天事件略過）；RRULE 展開 3 週重複寫入冪等（`7 -> 10 -> 10`） | HTTPS 190.7 ms | [05_public_tw_holidays.ics](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/05_public_tw_holidays.ics) · [05_real_ics_import_and_dedup.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/05_real_ics_import_and_dedup.json) |
| Step 6 | 真實感測 + Watch + PNG + ICS | Open-Meteo + OSRM 同步成功；Watch 睡眠 6.0h 精力 64/100；動態標籤圖卡 73,193 B；雙版本 `.ics`（2,373 B / 隱私遮罩 2,093 B） | Context Sync 1,394.4 ms | [06_real_sensors_health_png_ics.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_real_sensors_health_png_ics.json) · [06_status_card.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_status_card.png) · [06_status_card_v1_before_label_fix.png](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_status_card_v1_before_label_fix.png) |
| Step 7 | SQLite 完整狀態與匯出檢視 | 完整保留 10 個資料表快照（加密欄位已遮罩）及完整／隱私遮罩 `.ics` 成品 | — | [07_final_sqlite_dump.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/07_final_sqlite_dump.json) · [06_exported_privacy.ics](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/real_services/06_exported_privacy.ics) |

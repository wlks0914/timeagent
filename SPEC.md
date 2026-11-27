# TimeAgent（時間代理人／時間管理入口）系統規格書

> 版本：v2.3（承續 v2.2 Serverless-Stdio Plugin & Host-LLM-First 基礎，完成跨 8 平台與核心 v2 定稿）  
> 日期：2026-11-27  
> 適用目標：2026 全國 AI 專題創意競賽（資電領域組）＆ 國立彰化師範大學 115 年百萬專題探索計畫

---

## 1. 系統核心定位

**TimeAgent** 是一套**免手動開伺服器、零額外 LLM 金鑰、可跨 Harness 掛載的「確定性情境感知時間與專案排程插件」**。  
本系統刻意**不自建行事曆網頁前端**，使用者直接在熟悉的 AI Agent 對話入口（Antigravity、Hermes Agent、Claude Code、Claude Desktop、Cursor、Codex CLI、Pi、DSH）與原生行事曆（Apple Calendar / Google Calendar）中操作；整體採用 **Host-LLM-First ＋ Neuro-Symbolic 混合架構**：

1. **宿主 AI 語意與拆解層（Host Agent ＋ Portable Skills ＋ 常駐 Rules）**：直接運用宿主模型的語意理解能力解析行程欄位、依領域知識將專案目標拆解為具相依性 DAG 的 WBS 子任務、紀錄作息偏好並以清楚的 Markdown 介面呈現確認卡與戰情報告。
2. **確定性數學求解與守門層（Serverless-Stdio MCP ＋ OR-Tools CP-SAT ＋ Guard ＋ Snapshot v2）**：由宿主 Agent 按需透過 `stdio` 拉起 `timeagent-mcp`，將行程狀態、外部感測與專案相依圖轉譯為硬性數學約束，保證 **0 刪除任何行程、不動釘選或未授權類型、排不下只標記衝突並產出下游連鎖風險預警與 v2 雙向原子快照**。

---

## 2. Serverless-Stdio Plugin 與跨 Harness 入口設計

### 2.1 本機資料目錄與零設定預設
- 執行環境：Python >= 3.10（推薦 3.12），由 `uv` 管理獨立虛擬環境 `backend/.venv`，於 `backend/pyproject.toml` 暴露兩個入口命令：`timeagent`（CLI）與 `timeagent-mcp`（MCP Server）。
- 預設家目錄資料位置（`~/.timeagent/`，可透過 `.env` 或環境變數覆寫）：
  - `TP_DB_PATH`：預設 `~/.timeagent/timeagent.db`（SQLite WAL）
  - `TP_MEMORY_DIR`：預設 `~/.timeagent/memory`（預設 `TP_MEMORY_PROVIDER=lite`）
  - `TP_AUTO_EXPORT_ICS`：預設 `1`，寫入、重排或還原快照後自動匯出 30 日標準行事曆至 `~/.timeagent/calendar.ics`
- 5 個預設類別（由 `ensure_default_categories(conn)` 於初次連接時自動備妥）：
  1. `工作`（`#2E6DB4`，`pinned=0`，`allow_reschedule=1`）
  2. `學習與專案`（`#6B4E9B`，`pinned=0`，`allow_reschedule=1`）
  3. `個人與生活`（`#1D7F6E`，`pinned=0`，`allow_reschedule=1`）
  4. `固定課表與會議`（`#C44536`，`pinned=1`，`allow_reschedule=0`）
  5. `醫療與重要事項`（`#B85D19`，`pinned=1`，`allow_reschedule=0`）

### 2.2 Native Plugin Bundle 與 Portable Skills
- `plugin.json`：標準 Antigravity Plugin 清單（`name`, `displayName`, `description`, `version`, `suggestedPrompts`）。
- `mcp_config.json`：插件內嵌 `stdio` 設定（`uv --directory backend run timeagent-mcp`）。
- `rules/AGENTS.md`：宿主 Agent 常駐規則（禁止傾倒原始 JSON、強制鑽石反問與確認卡閘門、嚴禁 LLM 心算排程、對外隱私保護）。
- Portable Skills（同步維護於 `skills/` 與 `.agents/skills/`）：
  - `time-assistant-pipeline/SKILL.md`
  - `pm-partner-wbs/SKILL.md`
  - `habit-memory-curator/SKILL.md`

### 2.3 Host-LLM-First MCP 工具集（共 20 個確定性工具）
| 分類 | MCP 工具名稱 | 核心職責與安全契約 |
| --- | --- | --- |
| **查詢與隱私** | `list_categories`、`list_events`、`free_busy` | 讀取類別與本地時區行程；`free_busy` 僅輸出空／忙時段，絕不外洩名稱 |
| **鑽石確認閘門** | `stage_event_draft`、`confirm_event_draft`、`draft_event` | 缺日期／起訖時間回傳 `needs_info` 與問題不寫入；齊全回 `draft` 供確認；`confirm_event_draft` 同意後才寫入並同步 `.ics` |
| **編修與待辦** | `update_event`、`delete_event`、`pin_event`、`manage_todos` | 明確指令下的行程異動、釘選鎖定與不佔時段待辦管理 |
| **行事曆同步** | `import_ics`、`export_ics_file` | 匯入本機／`https://`／`webcal://` `.ics`（RRULE 展開與 UID 去重），匯出標準或 `--privacy` `.ics` |
| **PM WBS DAG** | `list_projects_and_tasks`、`create_project_wbs`、`complete_project_task` | 支援宿主 Agent 傳入結構化任務陣列（寫入 `project_task` 與 `project_task_dep` 多前置匯流表並進行 DAG 環路攔截）；回報 `actual_minutes` 蒸餾習慣 |
| **求解與快照** | `solve_schedule_cpsat`、`list_snapshots`、`snapshot_restore` | 統一 CP-SAT＋Guard 0 刪除求解；v2 快照同時備份與還原 `event`、`event_meta` 與 `project_task` 狀態，支援雙向撤銷 |
| **情境與記憶** | `context_sync`、`memory_recall_and_save` | 支援對話式回報 `sleep_hours` / `subjective_energy`；存取 `preferences` / `habits` / `projects` 記憶（預設 `LiteMemoryProvider` v2） |

### 2.4 本機記憶與雙向原子快照架構（v2 核心升級）
- **純本地 Hybrid CJK BM25 記憶引擎（`LiteMemoryProvider` v2，`backend/app/memory/lite.py`）**：
  - 全程僅用 Python 標準函式庫（`re`、`math`、`unicodedata`、`sqlite3`），零外部向量庫或模型依賴，同步索引於 SQLite `memory_entry` 與可審計 Markdown 檔案樹。
  - `recall()` 實作 **Hybrid CJK 2/3-gram ＋ ASCII／數字單位／`HH:MM` 時刻 BM25**（`k1 = 1.5, b = 0.75`）：正規化 NFKC、萃取 ASCII 識別子與複合時間／單位變體（權重 `1.5`）、自動剝除中文疑問語氣詞（如「請問」「哪裡」「哪些」「什麼」）、對連續漢字區段產生 2-gram（`1.0`）與 3-gram（`1.4`），並以全語料庫 IDF 與 `1.6x` `namespace`/`key` TF 加權排序；同時使 `habits.compute_habit_profile(conn)` 在 `lite` 模式下也能召回自然語言儲存之作息偏好（16 題繁中檢索測試召回達 `16/16`）。
- **原子雙向快照 v2（`snapshot.py`）**：
  - `take()` 序列化版本化 JSON（`{"version": 2, "events": [...], "event_meta": [...], "project_tasks": [...]}`），同時保存 `event`、`event_meta`（`energy_level`、`is_outdoor`、`project_task_id`）及 `project_task`（`status`、`scheduled_event_id`），並向下相容舊版清單格式快照。
  - `restore(conn, snapshot_id)` 先建立包含完整現行狀態之 `undo_to` 快照，再還原快照時之事件、中繼資料與專案任務狀態（自動驗證 `scheduled_event_id` 是否存在於 `event`）；針對快照之後新增的事件，僅清理未釘選之求解器自動生成專案事件（`pinned = 0 AND project_task_id IS NOT NULL`）以避免重排後產生重複 `[專案]` 事件，同時完整保留所有使用者手動新建或已釘選行程（回傳於 `kept_newer_event_ids`），且還原 `undo_to` 可無損恢復專案事件與任務狀態。

### 2.5 本機管理 CLI（`timeagent`）
- `init`：建立資料目錄、`.env` `TP_SECRET_KEY`、初始化資料庫＋5 個預設類別＋初始 `calendar.ics`。
- `doctor [--json]`：檢查 Python >= 3.10、核心套件、資料庫統計、`.ics` 狀態、`memory_provider`、`uv` 路徑，以及選配整合降級狀態。
- `install [--target antigravity|hermes|claude-code|claude-desktop|cursor|codex|pi|dsh|all] [--dry-run] [--force]`：支援 8 大 AI Agent 平台（自動建立 Antigravity Plugin 軟連結、冪等同步 `skills/` 與標記化規範至 Hermes / DSH / Codex / Pi / Claude Code，並輸出帶真實絕對路徑的 MCP 設定與 TypeScript 橋接擴充）。
- `import-ics` / `export-ics` / `events`：終端機端匯入、隱私匯出與近期行程檢視。
- `sync` / `solve` / `snapshot list|restore` / `model`：外部感測同步、手動求解＋PNG 圖卡輸出、快照管理與選配加密模型設定（僅 Telegram／FastAPI Webhook 需要）。

### 2.6 選配周邊入口（Headless Gateway）
- **Telegram Gateway (`python -m app.telegram_bot`) ＋ FastAPI (`app.main:app`)**：於需要行動端圖卡（Pillow PNG）、Inline 按鈕互動或 Apple Watch iOS 捷徑 Webhook（`POST /api/webhooks/health`）時才需啟動，與插件共用同一份 SQLite 資料庫與確定性核心。

---

## 3. 外部感知與數學約束契約

| 感知維度 | 來源與機制 | `unknown` 降級保護 | 編譯進 CP-SAT 的規則 |
| --- | --- | --- | --- |
| **天氣** | 支援免金鑰公開即時氣象 **`Open-Meteo`**（`TP_WEATHER_PROVIDER=open_meteo`）與選配金鑰 **中央氣象署 CWA** Open Data `F-C0032-001`（`TP_WEATHER_PROVIDER=cwa`、`CWA_API_KEY`，`config.py` 預設值） | 逾時（>2 小時）、未設定金鑰或失敗標 `unknown` | 降雨機率 `>= 70%` 且行程含 `location` → 自動加 `10` 分鐘出門緩衝 |
| **路況** | 支援免金鑰公開路網 **`OSRM`**（`TP_TRAFFIC_PROVIDER=osrm`）與選配金鑰 **Google Maps Routes API v2**（`TP_TRAFFIC_PROVIDER=google_routes`、`GOOGLE_ROUTES_API_KEY`，`config.py` 預設值） | 逾時（>2 小時）、未設定金鑰或失敗標 `unknown` | `delay_minutes = max(0, 即時耗時 - 無壅塞耗時)`，對有 `location` 行程加上對應分鐘前置緩衝 |
| **健康與體力** | 對話式回報 `context_sync(sleep_hours, subjective_energy)` ＋ iPhone/Apple Watch `POST /api/webhooks/health`（含 `sleep_samples` 重疊去重） | >16 小時未更新標 `unknown`，回復中性曲線、不插強制休息 | 編譯 24h 精力曲線 `hourly_curve`（`E(h) ∈ {1,2,3}`），以 4 切片偏移總和 `E_sum ∈ [4,12]` 與 `AddAllowedAssignments` 配對；高疲勞時高專注任務後強制插入恢復緩衝 |
| **使用者習慣** | 從 `reschedule_change`、已完成 `project_task` 實測與 `LiteMemoryProvider` v2 召回作息計算 | 樣本不足時維持 `multiplier = 1.0` | 依實際／預估比例計算 `duration_multiplier`（`[0.8, 1.8]`）動態校準工期；高頻延後時段只產生「建議通知」，不擅自改動 |

---

## 4. PM 工作夥伴與連鎖風險預警

1. **多前置匯流資料模型**：`project` ＋ `project_task`（含 `estimated_minutes`、`actual_minutes`、`energy_level`、`priority`、`depends_on_task_id`、`deadline_at`、`scheduled_event_id`）＋ **`project_task_dep`**（`(task_id, depends_on_task_id)` 複合主鍵多前置匯流表，完整表達平行與匯流型 DAG）。
2. **結構化拓撲檢核**：透過 `create_structured_wbs` 在寫入資料庫前驗證索引合法性並偵測依賴環路（DAG Cycle Detection），確保無環拓撲依賴。
3. **統一求解（Unified CP-SAT）**：個人既定行程與尚未完成之專案子任務在同一個時間軸聯合求解（預設作息窗 `07:00–23:00`；個人事件 5 分鐘格點，專案任務 15 分鐘主網格＋5 分鐘對齊事件邊界）；支援 `deterministic_time_s` 自適應決定性預算（`<= 30` 項任務維持 `0.20 s`，`> 30` 項大型 DAG 擴展為 `min(2.40, round(0.015 * n, 3))`）；嚴格滿足 `end(前置任務) <= start(後置任務)` 與 `Guard` 零刪除不變量（通過 103 項 pytest 與 `--exhaustive` 100% 公開基準：`NATURAL PLAN 1,000/1,000`、`PSPLIB 960/960`、`SCHEDBench 400/400` 求解及 `run_public_llm_e2e.py` 端到端對照）。
4. **連鎖風險預警（Cascade Risk Alert）**：當突發事件（暴雨塞車、睡眠不足、臨時插入行程）導致上游任務無法排入或超過 `deadline_at` 時，自動沿相依圖向後追蹤 `downstream_impacted` 下游任務鏈，產生嚴重度分類、延遲原因與可執行處置建議。

---

## 5. 雙軌合規策略

- **2026 全國 AI 專題創意競賽版本**：嚴格遵守競賽禁用中國／中資模型與介接工具規定；插件本體零額外金鑰依賴，預設 `TP_MEMORY_PROVIDER=lite`（100% 本地運行）；選配遠端文字／語音／圖片解析（Telegram／Webhook 入口）預設支援 **Microsoft Azure OpenAI / Google Gemini** 等國際合規端點。
- **115 年彰師大百萬專題探索與個人日常版**：保留可插拔記憶 Adapter 介面，使用者可視需要於本機 `.env` 切換至 `mem0` 或 `openviking` 服務（不可達時自動安全降級回 `lite`）。

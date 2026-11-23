# TimeAgent（時間代理人／時間管理入口 v2.0）純 Headless Agent Core 規格書

> 版本：v2.1（純 Headless Agent Core 定稿版）  
> 日期：2026-11-23  
> 適用目標：2026 全國 AI 專題創意競賽（資電領域組）＆ 國立彰化師範大學 115 年百萬專題探索計畫

---

## 1. 系統核心定位

**TimeAgent** 是一套**純 Headless、可跨 Harness 掛載的「確定性情境感知時間與專案排程核心」**。  
本系統刻意**不自建行事曆網頁前端**，使用者繼續在原本熟悉的對話入口（Hermes、Telegram、Antigravity、Claude Code）與原生行事曆（Apple Calendar / Google Calendar）中操作；後端透過 **Neuro-Symbolic 混合架構**提供硬性數學保證：

1. **AI 語意與結構化層（LLM ＋ Portable Skills）**：負責多模態行程擷取（文字／截圖／語音 → Structured Outputs 草稿）、專案目標 WBS 拆解與依賴推論、習慣偏好理解與說明潤飾。
2. **確定性數學求解與守門層（Google OR-Tools CP-SAT ＋ Guard）**：負責將外部環境感知與專案約束轉為硬性數學限制與最佳化目標，確保**不刪除任何行程、不動釘選或未授權類型、排不下標記衝突並主動預警**。

---

## 2. 純 Headless 運作與入口設計（本機 `uv` 虛擬環境直跑；容器打包延後處理）

現階段聚焦於本機 `backend/.venv`（Python 3.12，`uv` 管理）直跑與真實介面串接，待核心功能驗證完備後再進行容器化封裝：

- **確定性引擎（`backend/app/`）**：
  - Python 3.12 ＋ FastAPI ＋ SQLite (WAL，存於 `./data/timeportal.db`)
  - Google OR-Tools CP-SAT 求解器 ＋ Guard 守門員 ＋ Git 式快照引擎
  - 外部感知整合（CWA 天氣、Google Maps Routes API、Apple Health Webhook）
  - 可插拔記憶介面（內建 `LiteMemoryProvider`；可切換 `mem0` 或 `openviking`）
- **四大標準入口（無需 Web 前端）**：
  1. **MCP Server (`python -m app.mcp_server`)**：提供 9 個確定性 MCP 工具，掛載至 Hermes / Antigravity / Claude Code，搭配 `.agents/skills/`。
  2. **Telegram Gateway (`python -m app.telegram_bot` ＋ `/api/telegram/webhook`)**：支援自然語言草稿、Inline Keyboard 按鈕確認／釘選／快照恢復，以及 Pillow 即時繪製的 **PNG 戰情／重排圖卡**。
  3. **原生行事曆訂閱與匯出（`/api/calendar.ics` ＋ `export-ics` CLI）**：標準 RFC 5545 `.ics`（支援 `privacy=true` 僅輸出類型＋忙），直接寫回 iPhone / Apple Watch / Mac 原生行事曆。
  4. **本機管理 CLI (`python -m app.cli`)**：透過終端機完成初始化、AI 模型金鑰加密設定（取代 `/settings` 網頁）、手動試算與匯出圖卡。

---

## 3. 外部感知與數學約束契約

| 感知維度 | 來源與機制 | `unknown` 降級保護 | 編譯進 CP-SAT 的規則 |
| --- | --- | --- | --- |
| **天氣** | 中央氣象署 Open Data `F-C0032-001` | 逾時（>2 小時）或失敗標 `unknown` | 降雨機率 `>= 70%` 且行程含 `location` → 自動加 `10` 分鐘出門緩衝 |
| **路況** | Google Maps Routes API v2 (`TRAFFIC_AWARE`) | 逾時（>2 小時）或失敗標 `unknown` | `delay_minutes = max(0, 即時耗時 - 無壅塞耗時)`，對有 `location` 行程加上對應分鐘前置緩衝 |
| **健康與體力** | iPhone + Apple Watch 透過 iOS 捷徑定時打 `POST /api/webhooks/health`（支援原始 `sleep_samples` 重疊去重）＋ Telegram `/health` | >16 小時未更新標 `unknown`，回復中性曲線、不插強制休息 | 轉譯為 24h 精力曲線 `E(t) ∈ {1,2,3}`；高疲勞時高專注任務後強制插入恢復緩衝，且高精力需求任務優先配對 `E(t)=3` |
| **使用者習慣** | 從 `reschedule_change` 與已完成 `project_task` 實測計算 | 樣本不足時維持 `multiplier = 1.0` | 依實際／預估比例計算 `duration_multiplier`（`0.8–1.8`）動態校準工期；高頻延後時段只產生「建議通知」，不擅自改動 |

---

## 4. PM 工作夥伴與連鎖風險預警

1. **專案資料模型**：`project` ＋ `project_task`（含 `estimated_minutes`、`energy_level`、`priority`、`depends_on_task_id`、`deadline_at`、`scheduled_event_id`）。
2. **統一求解（Unified CP-SAT）**：個人既定行程與尚未完成之專案子任務在同一個時間軸聯合求解；嚴格滿足 `end(前置任務) <= start(後置任務)` 的 DAG 拓撲先後約束。
3. **連鎖風險預警（Cascade Risk Alert）**：當突發事件（暴雨塞車、睡眠不足、臨時插入行程）導致上游任務無法排入或超過 `deadline_at` 時，自動沿相依圖向後追蹤受影響的下游任務，產生嚴重度分類、延遲原因與可執行處置建議。

---

## 5. 雙軌合規策略

- **2026 全國 AI 專題創意競賽版本（12/01 繳件）**：遵守競賽禁用中國／中資模型與介接工具規定，預設值與對外交付內容一律使用 **Microsoft Azure OpenAI / Google Gemini** ＋ **Lite Memory**（競賽展示材料將於核心功能完成後再製作）。
- **115 年彰師大百萬專題探索與個人日常版（12/10 結案）**：保留可插拔介面，個人本機環境可透過 `.env` 切換連接宿主机 oMLX 與 OpenViking 記憶庫。

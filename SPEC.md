# TimeAgent（時間代理人／時間管理入口 v2.0）系統規格書

> 版本：v2.0（定稿執行版）  
> 日期：2026-11-22  
> 適用目標：2026 全國 AI 專題創意競賽（資電領域組）＆ 國立彰化師範大學 115 年百萬專題探索計畫

---

## 1. 系統核心定位

**TimeAgent** 是一套**跨 Harness 可掛載的「確定性情境感知時間與專案排程核心」**。  
與一般依賴大型語言模型（LLM）猜測時間的對話助理不同，TimeAgent 採用 **Neuro-Symbolic 混合架構**：

1. **AI 語意與結構化層（LLM ＋ Portable Skills）**：負責多模態行程擷取（文字／截圖／語音 → Structured Outputs 草稿）、專案目標 WBS 拆解與依賴推論、習慣偏好理解與說明文字潤飾。
2. **確定性數學求解與守門層（Google OR-Tools CP-SAT ＋ Guard）**：負責將外部環境感知與專案約束轉為硬性數學限制與最佳化目標，確保**不刪除任何行程、不動釘選或未授權類型、排不下標記衝突並主動預警**。

---

## 2. 模組化容器與部署邊界

為適配「已經有在用 Agent 的進階使用者」與「從零部署的雲端／家庭節點」，系統採 **Docker Core ＋ 選配 Profiles** 設計：

- **必裝核心容器（`app`：`timeagent-core`）**：
  - Python 3.12 ＋ FastAPI ＋ SQLite (WAL，掛載至宿主机 `./data/timeportal.db`)
  - Google OR-Tools CP-SAT 求解器 ＋ Guard 守門員 ＋ Git 式快照引擎
  - 外部感知整合（CWA 天氣、Google Maps Routes API、Apple Health Webhook）
  - 可插拔記憶介面（內建 `LiteMemoryProvider`；可對接外部服務）
  - React + TypeScript PWA 戰情室（由 FastAPI 靜態託管）＋ `/settings` 模型設定頁
  - 雙對外標準介面：**MCP Server**（`stdio` / `streamable-http`）＋ **OpenAPI 3.1 REST**
- **選配／容器外元件**：
  - **Agent Harness（預設在容器外）**：使用者既有的 Hermes、Antigravity、Claude Code、ChatGPT Actions、DSH、Pi 直接掛載 MCP 或 OpenAPI 與 `.agents/skills/`；無外部 Agent 者可使用內建 PWA 或 Telegram Bot Gateway。
  - **本地／雲端 AI（Mac 放容器外，Linux/VM 可開 `--profile local-ai`）**：支援 Azure OpenAI、Google Gemini（OpenAI 相容端點），或本機推理服務（如 oMLX／Ollama）。
  - **記憶系統（預設內建 `lite`，可接外掛）**：支援 `lite`（SQLite＋可審計 Markdown 樹）、`mem0`（`--profile memory-mem0`）與外部 `openviking`。
  - **外網安全通道（`--profile tunnel`）**：`cloudflared`（Cloudflare Tunnel）提供免開 Port HTTPS 連線，方便家用主機接收 iPhone 捷徑 Webhook 與遠端操作。

---

## 3. 外部感知與數學約束契約

| 感知維度 | 來源與機制 | `unknown` 降級保護 | 編譯進 CP-SAT 的規則 |
| --- | --- | --- | --- |
| **天氣** | 中央氣象署 Open Data `F-C0032-001` | 逾時（>2 小時）或失敗標 `unknown` | 降雨機率 `>= 70%` 且行程含 `location` → 自動加 `10` 分鐘出門緩衝 |
| **路況** | Google Maps Routes API v2 (`TRAFFIC_AWARE`) | 逾時（>2 小時）或失敗標 `unknown` | `delay_minutes = max(0, 即時耗時 - 無壅塞耗時)`，對有 `location` 行程加上對應分鐘前置緩衝 |
| **健康與體力** | iPhone + Apple Watch 透過 iOS 捷徑定時打 `POST /api/webhooks/health`（支援原始 `sleep_samples` 重疊去重）＋ PWA 模擬滑桿 | >16 小時未更新標 `unknown`，回復中性曲線、不插強制休息 | 轉譯為 24h 精力曲線 `E(t) ∈ {1,2,3}`；高疲勞時高專注任務後強制插入恢復緩衝，且高精力需求任務優先配對 `E(t)=3` |
| **使用者習慣** | 從 `reschedule_change` 與已完成 `project_task` 實測計算 | 樣本不足時維持 `multiplier = 1.0` | 依實際／預估比例計算 `duration_multiplier`（`0.8–1.8`）動態校準工期；高頻延後時段只產生「建議通知」，不擅自改動 |

---

## 4. PM 工作夥伴與連鎖風險預警

1. **專案資料模型**：`project` ＋ `project_task`（含 `estimated_minutes`、`energy_level`、`priority`、`depends_on_task_id`、`deadline_at`、`scheduled_event_id`）。
2. **統一求解（Unified CP-SAT）**：個人既定行程與尚未完成之專案子任務在同一個時間軸聯合求解；嚴格滿足 `end(前置任務) <= start(後置任務)` 的 DAG 拓撲先後約束。
3. **連鎖風險預警（Cascade Risk Alert）**：當突發事件（暴雨塞車、睡眠不足、臨時插入行程）導致上游任務無法排入或超過 `deadline_at` 時，自動沿相依圖向後追蹤受影響的下游任務，產生嚴重度分類、延遲原因與可執行處置建議（拆小、轉派或調整截止日）。

---

## 5. 雙軌合規策略

- **2026 全國 AI 專題創意競賽版本（12/01 繳件）**：遵守競賽禁用中國／中資模型與介接工具規定，預設值、Demo 腳本、Benchmark 報告與前端說明一律使用 **Microsoft Azure OpenAI / Google Gemini** ＋ **Lite Memory**（及歐美合規本地模型如 Llama／Gemma 示範選項）。
- **115 年彰師大百萬專題探索與個人日常版（12/10 結案）**：完整保留可插拔介面，在本人本機環境可透過 `.env` 切換為連接宿主机 oMLX 與 OpenViking 記憶庫，並完整呈現雙平台串接實測數據。

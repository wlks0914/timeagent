# TimeAgent（時間代理人）

**免手動開伺服器、免額外設定 LLM API 金鑰、純本機確定性時間與專案排程插件。**

TimeAgent 採用 **Serverless-Stdio MCP Plugin** 架構：你的 AI 助手（Antigravity、Hermes Agent、Claude Code、Claude Desktop、Cursor、Codex CLI、Pi、DSH）負責自然語言理解與專案拆解，並在需要時自動透過 `stdio` 拉起 TimeAgent 核心；所有排程計算由 **Google OR-Tools CP-SAT + Guard 守門員** 確定性執行，保證 **0 刪除行程、不動釘選與固定課表、每次變動自動產生 Git 式可撤銷快照**，並即時匯出標準 `.ics` 同步至 Apple / Google 行事曆。

> 📖 **完整操作與各平台教學**：請見 **[使用者手冊（docs/USER_GUIDE.md）](docs/USER_GUIDE.md)** ｜ 系統設計詳情請見 **[架構規格書（SPEC.md）](SPEC.md)**

---

## 30 秒極速開始（macOS）

### 1. 確認已安裝 `uv`
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"   # 新環境若尚未將 ~/.local/bin 加入 PATH，請執行這行或重開終端機
```

### 2. 安裝依賴與初始化
```bash
cd backend
uv sync --python 3.12
uv run timeagent init
uv run timeagent doctor
```

初始化完成後，系統會在本機家目錄建立：
- `~/.timeagent/timeagent.db`（SQLite WAL 資料庫與 5 個預設類別：`工作`、`學習與專案`、`個人與生活`、`固定課表與會議`、`醫療與重要事項`）
- `~/.timeagent/memory/`（預設 `TP_MEMORY_PROVIDER=lite` v2，純本機 Hybrid CJK 2/3-gram + ASCII/時間 BM25 記憶儲存，無外部模型依賴）
- `~/.timeagent/calendar.ics`（標準 RFC 5545 行事曆檔，每次行程確認、重排或恢復快照後自動更新）

### 3. 掛載到你的 AI Agent 平台
先預覽所有 8 大支援平台（`Antigravity / Hermes / Claude Code / Claude Desktop / Cursor / Codex CLI / Pi / DSH`）的安裝指令與絕對路徑設定（不修改系統檔案）：
```bash
uv run timeagent install --target all --dry-run
```
若要一鍵建立 **Antigravity Plugin** 軟連結（`~/.gemini/config/plugins/timeagent`）：
```bash
uv run timeagent install --target antigravity
```
也可針對單一平台執行安裝（`--target antigravity|hermes|claude-code|claude-desktop|cursor|codex|pi|dsh`）。
> ℹ️ 專案根目錄的 [mcp_config.json](mcp_config.json) 採用相對於插件目錄的 `backend` 路徑（供 Antigravity Plugin 自動載入）；若要在 Hermes、Claude Desktop、Cursor、Codex CLI、Pi 或 DSH 等獨立設定檔掛載，請使用 `timeagent install` 產生的本機**絕對路徑**設定。

---

## 推薦開場白（Starter Prompts）

裝好插件後，直接複製以下任一句給你的 AI 助手即可開始：

1. **查行程與隱私空忙**：`幫我查看未來三天行程，並整理可對外分享的空忙時段`
2. **專案 WBS 拆解與風險審查**：`幫我把這個新專案拆成 WBS 子任務並排進本週行程，檢查有沒有延期風險`
3. **體力與情境動態重排**：`我昨晚只睡 5 小時、今天精神普通，請重新最佳化接下來三天的排程`

---

## Apple / Google 行事曆連動

- **匯入現有課表或外部日曆**（本機 `.ics` 檔、`https://` 或 `webcal://` 訂閱連結，支援重複行程展開與去重）：
  ```bash
  cd backend
  uv run timeagent import-ics ~/Downloads/school.ics --category "固定課表與會議"
  ```
  或直接在對話中請 AI 呼叫 `import_ics`。
- **同步輸出至 Apple / Google 日曆**：
  每次新增、重排或恢復快照後，系統會自動更新 `~/.timeagent/calendar.ics`。你也可以手動匯出或產出隱藏行程標題的隱私版：
  ```bash
  cd backend
  uv run timeagent export-ics --privacy
  ```

---

## 專案目錄結構、成品與測試地圖

### 1. 插件與核心成品
- **插件清單與 MCP 入口**：[plugin.json](plugin.json)、[mcp_config.json](mcp_config.json)
- **常駐規範與可攜式 Skills**：[rules/AGENTS.md](rules/AGENTS.md)、`skills/` 與 `.agents/skills/`（同步維護 `time-assistant-pipeline`、`pm-partner-wbs`、`habit-memory-curator` 三份標準 `SKILL.md`）
- **核心後端 (`backend/app/`)**：Serverless-Stdio MCP Server（20 個確定性工具，[mcp_server.py](backend/app/mcp_server.py)）、CP-SAT 聯合求解與 CPM/DARC 診斷（[pm_planner.py](backend/app/pm_planner.py)、[rescheduler.py](backend/app/rescheduler.py)）、零刪除守門與 v2 雙向快照（[guard.py](backend/app/guard.py)、[snapshot.py](backend/app/snapshot.py)）、Hybrid CJK n-gram BM25 記憶（[memory/lite.py](backend/app/memory/lite.py)）、多前置匯流資料庫（[db.py](backend/app/db.py)）、免金鑰與金鑰情境感測（[context_providers.py](backend/app/context_providers.py)）、CLI 與選配 Gateway（[cli.py](backend/app/cli.py)、[main.py](backend/app/main.py)、[telegram_bot.py](backend/app/telegram_bot.py)）
- **本機執行期目錄 (`~/.timeagent/`)**：`timeagent.db`（SQLite WAL）、`memory/`（`LiteMemoryProvider` Markdown＋索引）、`calendar.ics`（30 日自動匯出）

### 2. 競賽／計畫／答辯正式文件成品
- **正式報告書（`.docx` ＋ `.md`）**：
  - [2026_全國AI專題創意競賽_作品說明書_時間代理人.docx](docs/reports/2026_全國AI專題創意競賽_作品說明書_時間代理人.docx)（[對應 Markdown](docs/reports/2026_全國AI專題創意競賽_作品說明書_時間代理人.md)）
  - [115年百萬專題探索成果報告書_時間代理人.docx](docs/reports/115年百萬專題探索成果報告書_時間代理人.docx)（[對應 Markdown](docs/reports/115年百萬專題探索成果報告書_時間代理人.md)）
- **IEEE 論文級理論研讀與複賽答辯技術手冊**：
  - [IEEE_TimeAgent_Study_and_Defense_Guide.docx](docs/IEEE_TimeAgent_Study_and_Defense_Guide.docx)（[對應 Markdown](docs/IEEE_TimeAgent_Study_and_Defense_Guide.md)，含 OMML 數學推導、22 篇文獻導讀、附錄 A 合規答辯稿與附錄 B 測試機實驗室實測）
- **300-DPI 論文圖表與組裝腳本**：`docs/reports/figures/`（`fig1_architecture.png`–`fig4_workflow_demo.png`）、[scripts/generate_report_figures.py](scripts/generate_report_figures.py)、[scripts/build_competition_reports.py](scripts/build_competition_reports.py)、[scripts/build_ieee_study_guide.py](scripts/build_ieee_study_guide.py)

### 3. 單元測試與五大基準測試
- **單元與整合測試（`backend/tests/`）**：**103 項 pytest** 全數通過，涵蓋 MCP 工具、鑽石閘門、零刪除守門、v2 快照回滾、CJK BM25 召回、DAG 相依（含 60 任務多前置與大型資料集解析）、`.ics` 互通與 8 平台 CLI 安裝。
- **五大基準腳本、報告與原始紀錄（`benchmarks/` 與 `benchmarks/results/`）**：
  1. **內部 24 情境雙切分五輪基準**：[run_benchmark.py](benchmarks/run_benchmark.py) ｜ [EXPERIMENT_LOG.md](benchmarks/EXPERIMENT_LOG.md)（Overall `98.39`、Hard Gate `7/7`、3 連跑 SHA256 一致）
  2. **外部三大公開論文資料集（100% 無抽樣全量 ＋ Live LLM 端到端）**：[public_benchmarks.py](benchmarks/public_benchmarks.py) ｜ [run_public_llm_e2e.py](benchmarks/run_public_llm_e2e.py) ｜ [PUBLIC_BENCHMARK_REPORT.md](benchmarks/PUBLIC_BENCHMARK_REPORT.md)（`NATURAL PLAN` 1,000/1,000、`PSPLIB` 960/960 (`480 j30 + 480 j60`)、`SCHEDBench` 400/400 `RCPSP-SM`，以及 Live LLM `NL -> MCP/CP-SAT` 對照）
  3. **七大本機記憶路線（`a0` ＋ `a–f`）**：[run_memory_routes_af.py](benchmarks/run_memory_routes_af.py) ｜ [MEMORY_ROUTES_AF_REPORT.md](benchmarks/MEMORY_ROUTES_AF_REPORT.md)（含 `a0 v2` CJK BM25 `16/16` 召回、`93.8%` Raw Acc）
  4. **五大 AI Agent Harness 實機驗證**：[run_multi_harness_omlx.py](benchmarks/run_multi_harness_omlx.py) ｜ [MULTI_HARNESS_OMLX_REPORT.md](benchmarks/MULTI_HARNESS_OMLX_REPORT.md) ＋ [DSH_COMPATIBILITY_REPORT.md](benchmarks/DSH_COMPATIBILITY_REPORT.md)
  5. **真實外部服務與端側模型稽核**：[run_real_services_check.py](benchmarks/run_real_services_check.py) ｜ [REAL_SERVICES_AUDIT.md](benchmarks/REAL_SERVICES_AUDIT.md)

### 4. 研究文獻庫與官方範本
- **文獻庫 (`papers/`)**：依五大研究主軸收錄 **22 篇原版 PDF ＋ 22 份 `*_zh-TW.md` 繁中精要導讀與逐段全文翻譯 ＋ 128 張 200 DPI 原論文圖片**（索引見 [papers/README.md](papers/README.md)）。
- **官方競賽／計畫範本 (`rules_and_templates/`)**：保留 2026 全國 AI 專題創意競賽與 115 年彰師大百萬專題探索原始規範文件與 `.docx` 官方範本（唯讀來源）。

---

## 延伸文件與選配整合

- **[📖 完整使用者手冊（docs/USER_GUIDE.md）](docs/USER_GUIDE.md)**：從零安裝、八大 AI 平台掛載、對話閘門實戰、WBS 專案排程、快照還原與排錯指南。
- **[📐 系統架構規格書（SPEC.md）](SPEC.md)**：v2.3 Serverless-Stdio Plugin 架構、20 個 MCP 工具、`LiteMemoryProvider` v2、v2 快照與數學約束契約。
- **[⌚ Apple Watch / iOS 捷徑健康同步](docs/ios_shortcuts_health_setup.md)**（選配）：免付費開發者帳號，自動去重睡眠階段並編譯 24 小時精力曲線。
- **[🤖 Telegram Bot 與 API Gateway 設定](docs/hermes_telegram_setup.md)**（選配）：需要 PNG 視覺圖卡推播或行動端按鈕確認時才需啟用。

---

## 開發與測試

```bash
cd backend
uv sync --python 3.12 --group dev

# 1. 全套自動化單元與整合測試（103 passed）
uv run pytest -q

# 2. 內部 24 情境（12 Dev + 12 Held-out）完整評測
uv run python ../benchmarks/run_benchmark.py --split all

# 3. 外部三大公開學術資料集 100% 全量驗證（NATURAL PLAN / PSPLIB 960 / SCHEDBench 400）
uv run python ../benchmarks/public_benchmarks.py --exhaustive

# 4. Live LLM 端到端自然語言 -> MCP/CP-SAT 公開基準對照
uv run python ../benchmarks/run_public_llm_e2e.py --omlx-v1 https://mm.ncut.edu.tw/api/v1 --model-id up/mistral-small-4
```

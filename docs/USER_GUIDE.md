# TimeAgent 使用者完全手冊

歡迎使用 **TimeAgent（時間代理人）**！這份手冊將帶你在 3 分鐘內完成安裝，並一步步上手對話排程、專案 WBS 拆解、動態重排與行事曆同步。

---

## 目錄
1. [核心特色與免啟動理念](#1-核心特色與免啟動理念)
2. [3 分鐘從零安裝（macOS）](#2-3-分鐘從零安裝macos)
3. [各 AI Agent 平台掛載指南](#3-各-ai-agent-平台掛載指南)
4. [原生行事曆雙向連動（Apple / Google）](#4-原生行事曆雙向連動apple--google)
5. [日常對話實戰手冊](#5-日常對話實戰手冊)
6. [專案拆解（WBS DAG）與動態重排／快照撤銷](#6-專案拆解wbs-dag與動態重排快照撤銷)
7. [選配進階能力](#7-選配進階能力)
8. [常見問題與 `timeagent doctor` 排錯手冊](#8-常見問題與-timeagent-doctor-排錯手冊)

---

## 1. 核心特色與免啟動理念

### 為什麼不用手動開伺服器？
傳統工具需要另外啟動一個常駐網頁伺服器、記住 Port 號，還容易忘記開或遇到埠號衝突。TimeAgent 採用 **MCP（Model Context Protocol）本機 `stdio` 插件架構**：當你打開 Antigravity、Hermes、Claude Code、Claude Desktop、Cursor、Codex CLI、Pi 或 DSH 開始對話時，宿主 Agent 會自動按需拉起 `timeagent-mcp`，對話結束即自動回收，真正做到**零背景常駐負擔**。

### 為什麼不用再額外設定 LLM API Key？
在 **Host-LLM-First** 設計下，語言理解、多模態輸入解析、領域知識專案拆解全部直接由**你正在使用的 AI 助手（Host Agent）** 完成，不需另外購買或填寫第二組金鑰（核心預設 `TP_MEMORY_PROVIDER=lite` v2 採用純本機 Hybrid CJK 2/3-gram + ASCII/時間 BM25 檢索與 SQLite WAL 儲存，繁體中文自然語言長句不需空白切詞即可精準召回，零外部模型依賴）。

### 確定性 CP-SAT ＋ Guard 零刪除保障
語言模型擅長語意理解，但不該用來算時間表。TimeAgent 把所有數學計算交給 **Google OR-Tools CP-SAT 求解器** 與 **Guard 守門員**：
- **絕不刪除行程**：任何重排都不可能刪掉你的任何事件；真的排不下只會標記 `[⚠️衝突]` 留在原位並提醒你。
- **不動釘選與未授權類別**：`固定課表與會議`、`醫療與重要事項` 或手動釘選的事件絕對不動。
- **反問閘門（Diamond Gate）**：你沒說清楚結束時間（例如「週三下午兩點看牙醫」），AI 必須先問你幾點結束，**嚴禁擅自猜測 +1 小時**；建立行程前必須先讓你看確認卡片並同意才寫入。
- **Git 式時光快照**：每次重排前自動拍下完整快照，隨時一句話恢復原狀，恢復本身也可再撤銷。

---

## 2. 3 分鐘從零安裝（macOS）

### 步驟 1｜安裝 `uv` 套件管理工具
若尚未安裝 `uv`，打開終端機執行：
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"
uv --version
```
> 💡 **全新 Mac 注意**：官方安裝腳本會把 `uv` 裝在 `~/.local/bin/uv`。若執行 `uv --version` 出現 `command not found`，請執行上方 `source "$HOME/.local/bin/env"`（或重開一個終端機視窗，並確認 `~/.zshrc` 有加入 `export PATH="$HOME/.local/bin:$PATH"`）。

### 步驟 2｜下載專案並同步 Python 3.12 環境
```bash
git clone https://github.com/wlks0914/timeagent.git timeagent
cd timeagent/backend
uv sync --python 3.12
```
> 若為私人倉庫且尚未在本機登入 GitHub，可先執行 `gh auth login` 後改用 `gh repo clone wlks0914/timeagent timeagent`，或於 `git clone` 時輸入 GitHub 帳號與 Personal Access Token。  
> 若系統尚未安裝 Python 3.12，`uv` 會自動下載獨立版 Python 3.12 並建立 `backend/.venv`，不會污染系統原本的 Python。

### 步驟 3｜初始化資料目錄與預設類別
```bash
cd backend
uv run timeagent init
```
`timeagent init` 會自動完成以下事項：
1. 建立 `~/.timeagent/` 資料夾與 `~/.timeagent/timeagent.db`（SQLite WAL 模式）。
2. 初始化 **5 個預設類別**：
   - `工作`（可彈性重排）
   - `學習與專案`（可彈性重排）
   - `個人與生活`（可彈性重排）
   - `固定課表與會議`（預設釘選、不可重排）
   - `醫療與重要事項`（預設釘選、不可重排）
3. 匯出初始的標準行事曆 `~/.timeagent/calendar.ics`。
4. 若專案根目錄有 `.env.example` 則建立 `.env` 並自動補上隨機 Fernet 加密金鑰 `TP_SECRET_KEY`。

### 步驟 4｜執行健康檢查
```bash
uv run timeagent doctor
```
正常情況下會看到 Python >= 3.10、核心套件（`ortools`、`mcp`、`icalendar`）、資料庫、`.ics` 與 `TP_MEMORY_PROVIDER=lite` 皆為 `[OK]`；而 CWA 天氣、Google Routes 路況與 Telegram Bot 會顯示為：
> `選配：未設定（自動安全降級，不影響核心功能）`

這代表核心排程與 AI 插件已經 **100% 準備就緒**！如需給程式讀取，也可執行 `uv run timeagent doctor --json`。

---

## 3. 各 AI Agent 平台掛載指南

你可以先執行預覽指令，讓 CLI 自動偵測本機真實的 `uv` 絕對路徑與 `backend/` 絕對路徑，印出所有 **8 大平台**（`antigravity`、`dsh`、`hermes`、`codex`、`pi`、`claude-code`、`claude-desktop`、`cursor`）設定（完全不會修改任何家目錄檔案）：
```bash
cd backend
uv run timeagent install --target all --dry-run
```

### A. Antigravity Plugin（一鍵軟連結安裝）
執行以下指令建立插件連結（`~/.gemini/config/plugins/timeagent -> <你的專案根目錄>`）：
```bash
cd backend
uv run timeagent install --target antigravity
```
若先前已存在舊連結或目錄要覆蓋，可加上 `--force`。接著到 Antigravity 的 **Customizations** 頁面確認 `timeagent` 插件為啟用狀態即可。
- **為什麼專案裡的 `mcp_config.json` 寫 `"backend"` 相對路徑？**
  因為 Antigravity 載入插件包時，會以插件目錄（`~/.gemini/config/plugins/timeagent/`）作為基準目錄，而 `plugin.json`、`rules/AGENTS.md` 與 `skills/` 會自動一併生效；若改用其他獨立設定檔的平台，則應採用 `timeagent install` 印出的**絕對路徑**。

### B. Hermes Agent
1. 執行 `uv run timeagent install --target hermes` 自動同步 `skills/` 至 `~/.hermes/skills/` 與常駐規範至 `~/.hermes/AGENTS.md`（保留既有內容），並印出帶本機絕對路徑的 YAML 設定。
2. 將以下片段貼入 `~/.hermes/config.yaml`（注意 Hermes 使用 **`mcp_servers:`** snake_case 欄位）：
   ```yaml
   mcp_servers:
     timeagent:
       command: "/Users/<你的帳號>/.local/bin/uv"
       args:
         - "--directory"
         - "/Users/<你的帳號>/timeagent/backend"
         - "run"
         - "timeagent-mcp"
       enabled: true
   ```

### C. Claude Code
執行以下指令自動同步 `~/.claude/skills/` 與 `~/.claude/CLAUDE.md`，並註冊 stdio MCP Server：
```bash
cd backend && uv run timeagent install --target claude-code
claude mcp add timeagent -- uv --directory /Users/<你的帳號>/timeagent/backend run timeagent-mcp
```
> 若 GUI 環境找不到 `uv`，請把 `uv` 換成 `which uv` 或 `~/.local/bin/uv` 的絕對路徑（`timeagent install --target claude-code` 會幫你印好）。

### D. Claude Desktop / Cursor
執行 `uv run timeagent install --target claude-desktop` 或 `--target cursor`，將輸出的 `mcpServers` JSON 貼入對應設定檔：
- **Claude Desktop**：`~/Library/Application Support/Claude/claude_desktop_config.json`
- **Cursor**：`~/.cursor/mcp.json`

```json
{
  "mcpServers": {
    "timeagent": {
      "command": "/Users/<你的帳號>/.local/bin/uv",
      "args": [
        "--directory",
        "/Users/<你的帳號>/timeagent/backend",
        "run",
        "timeagent-mcp"
      ]
    }
  }
}
```

### E. Codex CLI / Pi Agent / DSH (Cordis Harness)
以上三款終端／Harness 平台皆可透過 `timeagent install` 一鍵完成 Skills 與規則同步及設定產生：
- **Codex CLI**：執行 `uv run timeagent install --target codex`，自動同步 `~/.codex/skills/`、`~/.codex/AGENTS.md` 並冪等寫入 `~/.codex/config.toml` 的 `[mcp_servers.timeagent]` 區塊。
- **Pi Agent**：執行 `uv run timeagent install --target pi`，自動同步 `~/.pi/agent/skills/`、`~/.pi/agent/AGENTS.md` 並產製 `~/.pi/agent/extensions/timeagent-mcp.ts` stdio TypeBox 橋接擴充。
- **DSH（Cordis Harness）**：執行 `uv run timeagent install --target dsh`，自動同步 `~/.dsh/skills/`、`~/.dsh/AGENTS.md`，並印出 `~/.dsh/profiles/desktop/cordis.patch.yml` 的 `mcp-timeagent` Patch YAML 片段。

---

## 4. 原生行事曆雙向連動（Apple / Google）

### 匯入現有課表與外部日曆
TimeAgent 支援兩種匯入方式（支援重複規則 `RRULE` 自動展開、重複匯入自動更新去重，並自動略過沒有明確起訖時刻的全天行程）：
1. **終端機 CLI 匯入**：
   ```bash
   cd backend
   # 匯入本機 .ics 檔案（例如學校課表或 Apple 日曆匯出檔）
   uv run timeagent import-ics ~/Downloads/classes.ics --category "固定課表與會議" --days 30
   # 或匯入訂閱網址（支援 https:// 與 webcal://）
   uv run timeagent import-ics "webcal://example.com/calendar.ics" --category "固定課表與會議"
   ```
2. **直接在對話請 AI 匯入**：
   > 「幫我把 `~/Downloads/classes.ics` 匯入成固定課表與會議」

匯入後可用終端機檢視未來行程：
```bash
uv run timeagent events --days 7
```

### 自動匯出 `~/.timeagent/calendar.ics` 並連回 Apple / Google Calendar
每當你透過 MCP 確認新增行程、修改／刪除／釘選、匯入、執行 CP-SAT 重排或恢復快照時，TimeAgent 都會自動把最新 30 天的排程寫回：
`~/.timeagent/calendar.ics`

- **Apple Calendar（macOS 行事曆 App）**：
  - 單次匯入：打開「行事曆」App → 檔案 → 匯入 → 選擇 `~/.timeagent/calendar.ics`。
  - 若想用網址自動訂閱更新（選配）：啟動 FastAPI 後，在「行事曆」新增行事曆訂閱 `http://127.0.0.1:8088/api/calendar.ics?token=<你的 TP_OWNER_TOKEN>`（若只要顯示「忙／類型」不顯示標題，加上 `&privacy=true`）。
- **Google Calendar**：
  - 前往 Google 日曆網頁版「設定 → 匯入與匯出」，上傳 `~/.timeagent/calendar.ics`。
- **輸出純隱私分享檔**：
  ```bash
  uv run timeagent export-ics ~/Desktop/public_busy.ics --privacy
  ```
  隱私模式下，每筆事件僅保留 `[類別名稱] 忙`，結構上完全不寫入標題與地點。

---

## 5. 日常對話實戰手冊

### 5.1 查詢行程與對外分享空忙
- **查自己行程**：
  > 「我未來三天有哪些行程？」（AI 呼叫 `list_events`）
- **查給別人看的空檔**：
  > 「幫我整理本週一到週五什麼時候有空可以給專題指導教授約討論，不要顯示我的私人行程」
  AI 只會呼叫 `free_busy`，輸出格式如：
  `11/27（五）09:00–12:00 空`、`11/27（五）14:00–16:00 忙`，絕不外洩「看牙醫」等隱私名稱。

### 5.2 新增行程 ＋ 缺結束時間反問閘門（Diamond Gate）
試著故意不講結束時間：
> **你**：「幫我記一下明天下午兩點去彰化牙醫看牙醫」  
> **AI**（呼叫 `stage_event_draft` 觸發反問閘門）：「「看牙醫」幾點結束？」  
> **你**：「大概三點半結束，幫我釘選起來」  
> **AI**（更新草稿並顯示確認卡片）：  
> - 標題：看牙醫  
> - 時間：明天 14:00–15:30  
> - 類別：醫療與重要事項（📌 已釘選，重排不移動）  
> - 地點：彰化牙醫  
> 「請確認是否正式寫入行事曆？」  
> **你**：「確認」  
> **AI**（呼叫 `confirm_event_draft`）：「已寫入並同步更新 `~/.timeagent/calendar.ics`！」

### 5.3 改時間、釘選、刪除與類別保護
- **修改**：`把週四的組會改到下午四點到五點`（`update_event`）
- **釘選／解鎖**：`把明天的讀書會釘選固定`（`pin_event`）
- **刪除**：`刪除週五晚上的臨時聚餐`（`delete_event` — 只有你明確要求才會刪除）
- **預設保護規則**：`固定課表與會議` 與 `醫療與重要事項` 整類預設禁止重排（`allow_reschedule=0`），`工作`、`學習與專案`、`個人與生活` 才允許系統依狀況調度。

### 5.4 待辦管理（不佔用時間塊）
> 「幫我記一個待辦：週五前繳交專題申請表」（AI 呼叫 `manage_todos(action="add", ...)`）  
> 「列出我還沒做完的待辦，把繳交申請表標記完成」（`manage_todos(action="list" / "done")`）

### 5.5 口頭回報睡眠、體力與個人作息習慣
即使沒有戴 Apple Watch，在對話中直接告訴 AI 你的生理狀態也會立刻套用到排程精力曲線：
> 「我昨晚只睡 4.5 小時，今天精神大概只有 2 分（滿分 5 分）」
AI 會呼叫 `context_sync(sleep_hours=4.5, subjective_energy=2)`，重算精力分數與疲勞等級（例如進入高疲勞模式，高專注任務後自動插入 20 分鐘恢復緩衝）。

若你想讓系統長期記住偏好：
> 「記住我是晨型人，早上九點到十二點專注力最高」
AI 會透過 `memory_recall_and_save` 寫入本機 `LiteMemoryProvider` v2 記憶庫（`preferences` 命名空間）；內建 Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25 檢索引擎會在後續提問（例如「請問我的生理時鐘屬於哪種類型？」）免空白切詞精準召回並自動調整 24 小時精力高峰時段。

---

## 6. 專案拆解（WBS DAG）與動態重排／快照撤銷

### 6.1 實例對話：把目標拆成具相依性的 WBS 任務
> **你**：「我下週三晚上十點前要交『資料科學期末簡報』，幫我拆成任務並排進這幾天，順便檢查會不會來不及」  
> **AI 流程**：
> 1. 先讀取你的習慣係數（`memory_recall_and_save`）與現有行程。
> 2. 依簡報製作領域拆出 4–5 個具先後相依性（DAG）的具體任務，例如：
>    - `整理實驗數據與圖表`（90 分，high，priority 5）
>    - `撰寫簡報大綱與故事線`（60 分，high，priority 5，依賴第 0 項）
>    - `製作投影片與視覺排版`（120 分，medium，priority 4，依賴第 1 項）
>    - `講稿演練與時間控制`（45 分，low，priority 3，依賴第 2 項）
> 3. 呼叫 `create_project_wbs` 寫入相依性 DAG，接著呼叫 `solve_schedule_cpsat` 與個人行程聯合求解。

### 6.2 看懂排程結果與連鎖風險預警
AI 會呈現清楚的 Markdown 報告，包含：
- **移動前後對照表**：哪些彈性個人行程被移動、移動原因、是否有 `[⚠️衝突]` 行程被原位保留。
- **精力曲線配對**：高難度任務（`high`）優先安排在精力高峰（`E(t)=3`），高疲勞時自動安插恢復緩衝。
- **連鎖風險預警（`risk_alerts`）**：若因為固定課表太滿、睡眠不足緩衝或天氣塞車導致某項關鍵任務逾期或排不進可用時段，報告會明確指出：
  - 受阻任務與 bottleneck 原因
  - `downstream_impacted`（沿 DAG 波及到的後續任務鏈）
  - 可執行建議（例如將 120 分鐘拆成兩段、調整非關鍵會議或延後截止日）。

### 6.3 一鍵快照恢復與反悔（Snapshot v2）
每次 `solve_schedule_cpsat` 都會回傳一個 `snapshot_id`（例如 `#7`）。如果對重排結果不滿意：
> 「幫我恢復到重排前的快照 #7」
AI 呼叫 `snapshot_restore(7)`，透過 **Snapshot v2** 同步將 `event`、`event_meta` 與 **`project_task` 排程狀態（`status` / `scheduled_event_id`）** 一併還原到快照當下——系統會精準清理快照後由求解器自動產生且未釘選的 `[專案]` 行程（避免後續重排重複產生），同時**完整保留快照之後你手動新建的個人或已釘選行程（`kept_newer_event_ids`）**，且回傳 `undo_to` 編號讓恢復操作本身也能無損撤銷！

### 6.4 工時自我校準
當某個專案子任務完成時，告訴 AI 實際花了多久：
> 「『整理實驗數據與圖表』做完了，實際花了 120 分鐘」
AI 會呼叫 `complete_project_task(task_id, actual_minutes=120)`，更新你的歷史 `duration_multiplier`（`0.8x–1.8x`），未來估算新專案工期時便會自動校準得更貼近真實節奏。

---

## 7. 選配與免金鑰外部進階能力

以上核心功能**完全不需要任何外部 API 金鑰**即可正常運作；若想啟用真實外部氣象與路況感測、穿戴裝置健康整合或行動端通知，可在 `.env`（或 `~/.timeagent/.env`）補充以下設定：

1. **免金鑰即時氣象與路網感測（`Open-Meteo` ＋ `OSRM`）**：不需申請任何 API 金鑰，在 `.env` 加入 `TP_WEATHER_PROVIDER=open_meteo` 與 `TP_TRAFFIC_PROVIDER=osrm` 即可透過公開氣象預報與真實公路路網計算即時降雨機率與通勤分鐘數。
2. **中央氣象署 CWA 即時天氣**（選配金鑰：`CWA_API_KEY`、`CWA_LOCATION`，預設 `TP_WEATHER_PROVIDER=cwa`）：當降雨機率 `>= 70%` 時，對有地點的彈性行程自動加 `10` 分鐘出門緩衝。
3. **Google Maps Routes API v2 即時路況**（選配金鑰：`GOOGLE_ROUTES_API_KEY`、`TP_DEFAULT_ORIGIN`、`TP_DEFAULT_DESTINATION`，預設 `TP_TRAFFIC_PROVIDER=google_routes`）：計算即時車流延誤分鐘數並於行程前預留交通緩衝。
4. **Apple Watch ＋ iOS 捷徑健康自動化**：自動合併 iPhone/Apple Watch 重疊睡眠階段、抓取 HRV 與步數。設定步驟請見 **[ios_shortcuts_health_setup.md](./ios_shortcuts_health_setup.md)**。
5. **Telegram Bot（PNG 視覺圖卡＋按鈕確認）**：若希望出門在外透過 Telegram 接收精力圖卡與按鈕重排，可啟動 Telegram Polling 與選配 AI 模型（支援 Azure OpenAI / Google Gemini / OpenAI 相容端點）。設定步驟請見 **[hermes_telegram_setup.md](./hermes_telegram_setup.md)**。

---

## 8. 常見問題與 `timeagent doctor` 排錯手冊

| 現象 | 原因與解法 |
| --- | --- |
| 終端機找不到 `uv` | 執行 `source "$HOME/.local/bin/env"`，或確認 `~/.local/bin` 已加入 `~/.zshrc` 的 `PATH`。 |
| GUI Agent（Cursor / Claude Desktop）回報找不到 `uv` | GUI App 不一定讀取 `.zshrc`，請執行 `cd backend && uv run timeagent install --target <平台> --dry-run`，複製輸出中帶**絕對路徑**（例如 `/Users/.../.local/bin/uv`）的設定貼回設定檔。 |
| `timeagent doctor` 顯示資料庫未初始化 | 執行 `cd backend && uv run timeagent init` 即可建立 `~/.timeagent/timeagent.db` 與預設 5 個類別。 |
| 外部天氣／路況顯示 `unknown` | 正常安全降級機制！未填金鑰、斷網或資料超過 2 小時未同步時，系統不猜測緩衝，可照常排程。 |
| Antigravity 已有舊軟連結無法覆蓋 | 執行 `cd backend && uv run timeagent install --target antigravity --force`。 |
| `.ics` 匯入後全天活動沒出現 | 系統刻意略過沒有具體起訖時刻的全天行程，並於回傳訊息告知略過筆數，避免誤佔可用時段。 |
| 想備份或重置本機資料 | 資料庫、記憶與匯出日曆皆集中於 `~/.timeagent/`。備份只需複製 `~/.timeagent/timeagent.db`；重置則刪除後重跑 `uv run timeagent init`。 |

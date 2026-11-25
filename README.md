# TimeAgent（時間代理人）

**免手動開伺服器、免額外設定 LLM API 金鑰、純本機確定性時間與專案排程插件。**

TimeAgent 採用 **Serverless-Stdio MCP Plugin** 架構：你的 AI 助手（Antigravity、Hermes Agent、Claude Code、Claude Desktop、Cursor）負責自然語言理解與專案拆解，並在需要時自動透過 `stdio` 拉起 TimeAgent 核心；所有排程計算由 **Google OR-Tools CP-SAT + Guard 守門員** 確定性執行，保證 **0 刪除行程、不動釘選與固定課表、每次變動自動產生 Git 式可撤銷快照**，並即時匯出標準 `.ics` 同步至 Apple / Google 行事曆。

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
- `~/.timeagent/memory/`（預設 `TP_MEMORY_PROVIDER=lite`，100% 本地隱私儲存，無外部模型依賴）
- `~/.timeagent/calendar.ics`（標準 RFC 5545 行事曆檔，每次行程確認或重排會自動更新）

### 3. 掛載到你的 AI Agent 平台
先預覽所有平台（Antigravity / Hermes / Claude Code / Claude Desktop / Cursor）的安裝指令與絕對路徑設定（不修改系統檔案）：
```bash
uv run timeagent install --target all --dry-run
```
若要一鍵建立 **Antigravity Plugin** 軟連結（`~/.gemini/config/plugins/timeagent`）：
```bash
uv run timeagent install --target antigravity
```
> ℹ️ 專案根目錄的 `mcp_config.json` 採用相對於插件目錄的 `backend` 路徑（供 Antigravity Plugin 自動載入）；若要在 Hermes、Claude Desktop 或 Cursor 等獨立設定檔掛載，請使用 `timeagent install` 產生的本機**絕對路徑**設定。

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

## 延伸文件與選配整合

- **[📖 完整使用者手冊（docs/USER_GUIDE.md）](docs/USER_GUIDE.md)**：從零安裝、五大平台掛載、對話閘門實戰、WBS 專案排程、快照還原與排錯指南。
- **[📐 系統架構規格書（SPEC.md）](SPEC.md)**：v2.2 Serverless-Stdio Plugin 架構、20 個 MCP 工具與數學約束契約。
- **[⌚ Apple Watch / iOS 捷徑健康同步](docs/ios_shortcuts_health_setup.md)**（選配）：免付費開發者帳號，自動去重睡眠階段並編譯 24 小時精力曲線。
- **[🤖 Telegram Bot 與 API Gateway 設定](docs/hermes_telegram_setup.md)**（選配）：需要 PNG 視覺圖卡推播或行動端按鈕確認時才需啟用。

---

## 開發與測試

```bash
cd backend
uv sync --python 3.12 --group dev
uv run pytest -q
```

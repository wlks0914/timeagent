# Hermes、Telegram、CLI 與原生行事曆串接指南（Headless Agent Core）

本文件說明如何在 **Python 3.12 (`uv` 虛擬環境)** 下，於本機直接執行 **TimeAgent 純 Headless 核心**（無須網頁前端與容器），並串接 Hermes、Telegram Bot（含圖卡與按鈕）、iPhone／Apple Watch 捷徑與原生行事曆。

---

## 一、建立 `uv` 虛擬環境與初始化

後端一律使用 `uv` 管理的獨立虛擬環境 `backend/.venv`（Python 3.12）：

```bash
cd /Users/wlk/timeagent/backend
uv venv --python 3.12
uv sync --python 3.12 --group dev
uv run python -m app.cli init
```

新增加密 AI 模型設定（取代舊版網頁設定頁）：

```bash
cd /Users/wlk/timeagent/backend
uv run python -m app.cli model add \
  --name "Gemini Flash" \
  --provider gemini_openai \
  --deployment gemini-2.5-flash \
  --endpoint "https://generativelanguage.googleapis.com/v1beta/openai/" \
  --api-key "<你的金鑰>" \
  --default
```

常用 CLI 指令：`uv run python -m app.cli sync`、`solve --save-card card.png`、`snapshot list`、`export-ics out.ics`。

---

## 二、啟動 API／Webhook 服務（避開 8000 埠，例如用 8088）

```bash
cd /Users/wlk/timeagent/backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8088 --env-file ../.env
```

- 服務資訊：`http://127.0.0.1:8088/`（JSON）
- OpenAPI 文件：`http://127.0.0.1:8088/docs`
- Apple / Google 行事曆 `.ics` 訂閱：`http://127.0.0.1:8088/api/calendar.ics?token=<TP_OWNER_TOKEN>`（隱私僅看類型加 `&privacy=true`）

---

## 三、掛載 MCP Server 與 Portable Skills 到 Hermes

### 本機 `stdio`（Hermes 與 TimeAgent 跑在同一台 Mac，推薦）
建議直接執行 `cd /Users/wlk/timeagent/backend && uv run timeagent install --target hermes`，可自動同步 Portable Skills 至 `~/.hermes/skills/` 與常駐規範至 `~/.hermes/AGENTS.md`，並印出帶真實絕對路徑的設定。

或在 Hermes 設定檔（`~/.hermes/config.yaml`）手動加入 MCP Server（**共 20 個確定性工具**，含 `export_ics_file`、`snapshot_restore`、`memory_recall_and_save` 等）：

```yaml
mcp_servers:
  timeagent:
    command: "/Users/wlk/.local/bin/uv"   # 可改為 `which uv` 之實際絕對路徑
    args:
      - "--directory"
      - "/Users/wlk/timeagent/backend"
      - "run"
      - "timeagent-mcp"
    enabled: true
    env:
      TP_DB_PATH: "~/.timeagent/timeagent.db"
      TP_TIMEZONE: Asia/Taipei
      TP_MEMORY_PROVIDER: lite   # 預設 lite（Hybrid CJK BM25，100% 本地合規）；個人自用可切為 openviking
```

同時專案根目錄下的 `skills/`（與 `.agents/skills/` 同步）已提供 3 份 Portable Skills（`time-assistant-pipeline`、`pm-partner-wbs`、`habit-memory-curator`），請確保複製至 `~/.hermes/skills/`：

```bash
mkdir -p ~/.hermes/skills && cp -R /Users/wlk/timeagent/skills/* ~/.hermes/skills/
```

---

## 四、啟動 Telegram Gateway（支援 PNG 圖卡＋Inline 按鈕）

1. 在 `.env` 填入 `@BotFather` 取得的 `TELEGRAM_BOT_TOKEN`。
2. 啟動 Polling（無須公網網址）：
   ```bash
   cd /Users/wlk/timeagent/backend
   uv run python -m app.telegram_bot
   ```
3. 支援指令與按鈕互動：
   - `/status`：回傳 **24 小時精力曲線＋天氣路況 PNG 圖卡** 與同步／重排按鈕
   - `/solve`：執行 CP-SAT 聯合求解，回傳 **移動前後對照＋連鎖風險預警 PNG 圖卡** 與 `[↩️ 恢復快照]` 按鈕
   - `/today`：列出近兩日行程並附 `[📌 釘選]` 切換按鈕
   - `/wbs <專案> | <目標>`、`/projects`、`/health <睡眠> [精神]`、`/freebusy`
   - 直接傳自然語言句子建立草稿，並由 `[✅ 確認建立]` / `[❌ 取消]` 按鈕把關寫入。

# Hermes、Antigravity 與 Telegram 串接指南

本文件說明如何在 **Python 3.12 (`uv venv`)** 環境下，把 **TimeAgent 確定性時間與專案排程核心** 掛載到你既有的 Agent Harness（Hermes、Antigravity、Claude Code）與 Telegram。

---

## 一、建立與啟動 `uv` 虛擬環境（單機開發必看）

後端一律使用 `uv` 管理的獨立虛擬環境 `backend/.venv`（Python 3.12），不污染系統全域 Python：

```bash
cd /Users/wlk/timeagent/backend
uv venv --python 3.12          # 建立或重置虛擬環境
uv sync --python 3.12 --group dev
```

啟動核心 API ＋ PWA 網頁（預設埠號 `8000`）：

```bash
cd /Users/wlk/timeagent
cp -n .env.example .env        # 首次使用請複製並填入 TP_OWNER_TOKEN、TP_SECRET_KEY 與 API Key
cd /Users/wlk/timeagent/backend
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 二、掛載 MCP Server 到 Hermes / Antigravity / Claude Code

### 方式 A：本機 `stdio`（Hermes 與 TimeAgent 跑在同一台 Mac，推薦）
在 Hermes 的 MCP 設定（`~/.hermes/config.yaml` 或對應 MCP 設定檔）中加入：

```yaml
mcpServers:
  timeportal:
    command: uv
    args:
      - --directory
      - /Users/wlk/timeagent/backend
      - run
      - python
      - -m
      - app.mcp_server
    env:
      TP_DB_PATH: /Users/wlk/timeagent/data/timeportal.db
      TP_TIMEZONE: Asia/Taipei
      TP_MEMORY_PROVIDER: openviking   # 個人自用可切為 openviking；全國賽展示請維持 lite
```

### 方式 B：遠端 `streamable-http`（Agent 與 Docker 容器在不同主機）
在主機或容器執行：

```bash
cd /Users/wlk/timeagent/backend
uv run python -m app.mcp_server --transport streamable-http --host 0.0.0.0 --port 8001
```

---

## 三、掛載 Portable Skills（`.agents/skills/`）

專案根目錄下的 `.agents/skills/` 已包含 3 份依 Google ADK 模式設計的可攜式技能：
- `time-assistant-pipeline`：外部同步 → 草稿反問 → CP-SAT 排程 → 快照回報
- `pm-partner-wbs`：WBS DAG 拆解與專案連鎖風險審查
- `habit-memory-curator`：個人作息偏好與工時校準記憶

Antigravity 會自動讀取專案內的 `.agents/skills/*/SKILL.md`；若要給 Hermes 使用，也可將該目錄複製或匯入個人記憶技能庫。

---

## 四、連接 Telegram Bot（手機＋Apple Watch 遠端遙控與接收預警）

1. 在 Telegram 找 `@BotFather` 執行 `/newbot`，取得 `TELEGRAM_BOT_TOKEN` 並填入 `.env`。
2. **無須公網 IP 的最穩啟動方式（Polling 模式）**：
   ```bash
   cd /Users/wlk/timeagent/backend
   uv run python -m app.telegram_bot
   ```
3. **若有開 Cloudflare Tunnel 公網 HTTPS**：將 Telegram Webhook 指向 `https://<你的網域>/api/telegram/webhook`。
4. 支援指令：`/freebusy`、`/status`、`/solve`、`/health 5.5 2`，或直接傳送自然語言句子建立草稿。

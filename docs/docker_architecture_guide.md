# 容器化部署與架構邊界說明（Docker Compose Profiles）

為了讓**「已經有自己慣用 Agent 的玩家」**不用重裝重複軟體，同時讓**「從零開始的新手或評審環境」**能一行啟動，本系統將元件明確切分為「**1 個必裝核心盒**」與「**3 個選配開關（Profiles）**」。

---

## 一、哪些放容器內？哪些放容器外？

```
┌─────────────────────────── 使用者本機 / 雲端環境（容器外） ───────────────────────────┐
│  • 既有 Agent Harness：Hermes / Antigravity / Claude Code / ChatGPT Actions / DSH    │
│  • 宿主机原生本地 AI（Mac 推薦放外面才能用 Metal GPU）：oMLX / Ollama / LM Studio     │
│  • 既有的個人記憶庫（選用）：本機 OpenViking (127.0.0.1:1933)                         │
│  • 實體硬碟資料夾：./data/timeportal.db ＋ ./data/memory/（隨時可備份到個人雲端）       │
└──────────────────────────────▲──────────────────────────────┬────────────────────────┘
                               │ 標準插座：MCP / OpenAPI / HTTP │ 掛載資料夾 ./data
┌──────────────────────────────┴──────────────────────────────▼────────────────────────┐
│  必裝核心容器：app (timeagent-core)                                                    │
│  • FastAPI + React PWA 戰情室 + /settings 模型設定頁                                   │
│  • Google OR-Tools CP-SAT 求解器 + Guard 守門員 + Git 式快照引擎                       │
│  • 外部感知編譯器（CWA 天氣 + Google Routes 路況 + Apple Health 精力曲線）             │
│  • 內建 Lite Memory 引擎（免外掛即開即用）                                              │
└──────────────────────────────────────────────────────────────────────────────────────┘
  選配外掛容器（缺哪個再開）：
  • --profile tunnel      → cloudflared（家裡主機免開 Router Port 自動變 HTTPS）
  • --profile memory-mem0 → Qdrant 向量庫（給想啟用向量增強記憶的使用者）
  • --profile local-ai    → Ollama 容器（Linux/雲端主機沒裝模型引擎時使用）
```

---

## 二、啟動指令速查

### 1. 本機開發模式（推薦在 Mac 上用 `uv` 虛擬環境直接跑）
```bash
cd /Users/wlk/timeagent/backend
uv venv --python 3.12 && uv sync --group dev
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2. 標準單機 Docker 模式（只開核心盒，接你原本的 Agent / oMLX / 雲端 API）
```bash
cd /Users/wlk/timeagent
cp -n .env.example .env
docker compose up -d --build
```

### 3. 家用主機＋外網安全連線模式（讓 iPhone 捷徑、Telegram、ChatGPT 隨時連回家）
```bash
docker compose --profile tunnel up -d --build
```

### 4. 全功能 Linux／雲端 VM 一鍵全包模式（含向量記憶＋本地模型容器）
```bash
docker compose --profile tunnel --profile memory-mem0 --profile local-ai up -d --build
```

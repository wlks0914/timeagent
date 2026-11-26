# DSH (`DeepSeek Harness 0.2.2-rc.5`) 插件與 MCP/Skill 相容性實機測試報告

> 實測主機：`ssh test-mac`（`wlk0615@192.168.50.117`，`macOS-27.2-arm64`）  
> 隔離測試家目錄：`DSH_HOME=/Users/wlk0615/dsh-test-home`（完全不碰主力機 `~/.dsh/`）  
> 實測模型通道：透過 `ssh -R 18000:127.0.0.1:8000` 反向轉發本機測試用 `oMLX`（`Qwen3.8-27B-oQ8h-mtp:nothink`）  
> 原始追蹤存檔：[dsh_compat_baseline.json](file:///Users/wlk/timeagent/benchmarks/results/dsh_compat_baseline.json)

---

## 一、相容性總結

TimeAgent 插件**完全相容 DeepSeek Harness (`0.2.2-rc.5`)**，並且無需任何常駐背景 Web 伺服器。實測驗證了兩種掛載路徑皆可穩定喚醒 20 個確定性 MCP 工具並載入 3 份 Portable Skills：

| 掛載方式 | 機制說明 | 實測結果 | 推薦程度 |
| :--- | :--- | :---: | :--- |
| **Path A：DSH Overlay Patch + Skills 目錄** | 透過 `cordis.patch.yml` 或 `--patch` 插入 `@deepseek-ai/dsh-mcp-client`（`transport: stdio`，執行 `uv --directory .../backend run timeagent-mcp`），並將 `skills/*` 放入 `$DSH_HOME/skills/` 供 `@deepseek-ai/dsh-skill-filesystem` 載入。 | ✅ **5/5 實機情境全通過**（零 stderr、多輪 `--session-id`、DB 與 `.ics` 驗證一致） | 推薦用於既有用戶快速疊加 |
| **Path B：Cordis Bundle Plugin 封裝** | 使用含 `package.json`（宣告 `"dsh": {"bundle": {"patch": "./cordis.patch.yml"}}`）與 `cordis.patch.yml`（同時掛載 `dsh-mcp-client` 與指向套件內部 `skills/` 的 `dsh-skill-filesystem`）的本機套件目錄，透過 `dsh plugin --profile <name> add <dir>` 安裝。 | ✅ **安裝（259ms）＋實機對話調用雙通過**，Skill 直接由 Bundle 目錄載入，無須手動複製檔案 | 推薦用於一鍵打包分發 |

### API 協定實測（`llm-pi-ai`）
- 在 DSH `llm-pi-ai` 中分別實測 `api: openai-completions` 與 `api: openai-responses` 呼叫 oMLX：
  - **兩者皆 0 錯誤通過**，能正確觸發 `skill` 與 `mcp__timeagent__*` 工具呼叫，且支援 `--session-id` 多輪對話確認寫入。
  - `openai-completions` 產生的 tool call ID 結構簡潔，建議作為本機 OpenAI 相容端點首選。

---

## 二、Path A 五大實機對話情境追蹤（Headless `--json`）

| 情境 | 輸入提示 / 操作 | 觀測到的工具鏈與核心表現 | 資料庫與產物驗證 |
| :--- | :--- | :--- | :--- |
| **S1 查詢與空忙** | `看看我這週有哪些行程和空檔？` | `skill(time-assistant-pipeline)` → `list_events(7)` → `free_busy(7)` | `event=0`，輸出乾淨 Markdown 表格，未顯示私人細節 |
| **S2 鑽石反問閘門** | `幫我記明天下午兩點去彰化牙醫看牙醫` | 呼叫 `stage_event_draft` 觸發反問 `「去彰化牙醫看牙醫」幾點結束？` | **`event=0`（嚴格攔截未寫入）**，僅留草稿 `ingest_job=4` |
| **S3 多輪 `--session-id` 確認** | T1 建完整草稿 → T2 `確認` | T1 `stage_event_draft` (`job_id=5`) → T2 `confirm_event_draft(5)` | `event=1`（`2026-11-27 14:00–15:30`），自動同步 `calendar.ics` |
| **S4 WBS 拆解＋CP-SAT** | `把「準備專題簡報」拆成 3 個有先後順序的子任務排進這三天，後天 22:00 截止` | `skill(pm-partner-wbs)` → `memory_recall_and_save` → `list_projects_and_tasks` → `create_project_wbs` (90m→150m→60m) → `solve_schedule_cpsat` (`74ms`) | `project=1, project_task=3, event=4, snapshot=1`，本地時間精確無跨日偏差 |
| **S5 `.ics` 匯入＋快照恢復** | 匯入 `sample_dsh_schedule.ics` → 恢復快照 `#1` | `import_ics`（`10:10–12:00` 課程）→ `list_snapshots` → `snapshot_restore(1)` | `kept_newer_event_ids=[2,3,4,5]`（**0 刪除**），`undo_to=2`，`doctor` 全 `[OK]`，`calendar.ics` 含 5 筆有效 `VEVENT` |

---

## 三、基線測試中發現的 4 項跨 Harness UX 摩擦與 Iteration 3 修復追蹤

1. **`[Medium]` `stage_event_draft` 收到字面字串 `"None"`（S2） — 已於 Iteration 3 (`549360f`) 修復**：
   - **成因**：`SKILL.md` 原寫法使用 Python `None`，導致模型傳入 `"end_time": "None"` 觸發解析失敗。
   - **修正**：在 [mcp_server.py](file:///Users/wlk/timeagent/backend/app/mcp_server.py) 加入 `_clean_optional_str`，將 `"none"` / `"null"` / `"n/a"` / `"nil"` / `"undefined"` / 空白字串轉為 `None`，並同步更新兩份 `SKILL.md` 改為 `省略或傳 null（JSON 空值）`；同時加入 `_CATEGORY_ALIASES`（如 `"醫療"` → `"醫療與重要事項"`）。
   - **最終驗證**：DSH 實機 Turn 1 工具呼叫為 `"end_time": null`，一次觸發反問（DB `event=0`）；確定性 MCP 檢查傳入 `end_time="None", category="醫療"` 回傳 `status="needs_info"`、`end_time=null`、`category="醫療與重要事項"`。
2. **`[Low]` `list_projects_and_tasks` 回傳空陣列 `[]` 與缺少本地當前時間（S4） — 部分緩解**：
   - **處理**：為避免破壞既有 `list[dict]` 型別契約與測試，`list_projects_and_tasks()` 仍回傳陣列（空陣列在 DSH 仍會顯示 `(returned no model-visible content)`，未改變）；改在 `list_events()["window"]` 補上 `today` 與 `now_local`，讓宿主 Agent 在 Step 1 即可取得本地日期。
3. **`[Low]` `list_snapshots` 僅含 UTC `created_at`（S5b） — 已於 Iteration 3 (`549360f`) 修復**：
   - **修正**：每筆快照補上 `created_local`（如 `2026-11-26 10:40 (週四)`）與 `created_iso`（`+08:00`），保留原始 `created_at`。
   - **最終驗證**：確定性 MCP 檢查回傳 `created_local="2026-11-26 10:40 (週四)"`；DSH 與 Hermes Turn 3 的回覆皆以台灣本地時間列出快照（如 `2026-11-26 10:41`／`10:42（週四）`）。
4. **`[Low]` DSH `AGENTS.md` 載入路徑 — 僅文件化，未修改**：
   - `@deepseek-ai/dsh-agent-instructions` 預設讀取 `$DSH_HOME/AGENTS.md` 或工作區根目錄 `AGENTS.md`，不會自動載入 `rules/AGENTS.md`；核心工作流程已內建於 3 份 Portable Skills。

---

## 四、Iteration 3 後最終雙 Harness 實機驗收（DSH `0.2.2-rc.5` ＋ Hermes `v0.23.2`）

- **原始實測追蹤**：[dsh_hermes_e2e_final.json](file:///Users/wlk/timeagent/benchmarks/results/dsh_hermes_e2e_final.json)（`test-mac`，本機 oMLX `Qwen3.8-27B-oQ8h-mtp:nothink` 經 `ssh -R 18000:127.0.0.1:8000`）

| 實測環境 | 驗證重點 | 資料庫與產物驗證（取自 JSON） | 結果 |
| :--- | :--- | :--- | :---: |
| **確定性 MCP 檢查** | `stage_event_draft(end_time="None", category="醫療")`、`list_snapshots`、`list_events` | `status="needs_info"`、`end_time=null`、`category="醫療與重要事項"`、`created_local` 與 `window.today`/`now_local` 皆存在 | PASS |
| **DSH `0.2.2-rc.5`**（Cordis Bundle `timeagent-bundle-test`） | Turn 1 鑽石閘門 → Turn 2 確認 → Turn 3 `pm-partner-wbs` WBS＋CP-SAT＋快照 | Turn 1 `event=0`；Turn 2 `event=1`（`醫療與重要事項`）；Turn 3 `event=4, project=1, project_task=3, snapshot=1`；`calendar.ics` 4 筆 VEVENT；`doctor --json` `healthy=true` | PASS |
| **Hermes `v0.23.2`**（隔離 `HERMES_HOME`） | Turn 1 草稿保護 → Turn 2 確認 → Turn 3 WBS＋CP-SAT | Turn 1 `event=0`；Turn 2 `event=1`（`醫療與重要事項`）；Turn 3 `event=4, project=1, project_task=3, snapshot=1`；`calendar.ics` 4 筆 VEVENT；`doctor --json` `healthy=true` | PASS（含下方保留事項） |

**如實保留事項**：
- Hermes Turn 1 的回覆內容為「14:00 – 15:00（預設一小時，可調整）」，即模型在草稿預覽文字中自行補了一小時，但資料庫 `event=0`、直到 Turn 2 才寫入（`14:00–15:30`）；此次 Hermes 並未呈現與 DSH 相同的「幾點結束？」反問，鑽石閘門僅在「不寫入資料庫」層面成立。
- Hermes Turn 3 回覆指出「潤飾與提交」被排在最前面（`10:42`），不符合邏輯順序；Hermes 追蹤檔未記錄工具呼叫參數，因此無法確認是否缺少 `depends_on_index`（僅為推測）。DSH Turn 3 則先載入 `pm-partner-wbs` Skill 並以 `depends_on_index` 建立相依鏈。

---

## 四B、Iteration 4 架構根治後 6 項問題全通過複測（`dsh_hermes_e2e_v2_resolved.json`）

針對上述與先前所有待解 UX／相容性問題，已於 `ebaed67`（合併 `fe6e709`、`6e11053`、`52b61bd`）完成架構層級根治，並於 `test-mac` 以 **真正 CLI 安裝器** ＋ 隔離實機環境重測全部 6 項檢查（原始完整追蹤：[dsh_hermes_e2e_v2_resolved.json](file:///Users/wlk/timeagent/benchmarks/results/dsh_hermes_e2e_v2_resolved.json)）：

1. **CLI 真實安裝驗證（`timeagent install --target dsh` / `--target hermes`）**：
   - 在隔離目錄 `/tmp/dsh_e2e_v2` 與 `/tmp/hermes_e2e_v2` 自動同步 3 份 Portable Skills（`habit-memory-curator`、`pm-partner-wbs`、`time-assistant-pipeline`），並冪等寫入含 `<!-- timeagent-rules:start -->` 區段之 `AGENTS.md`（徹底解決 DSH 不讀 `rules/AGENTS.md` 與 Hermes 原先未同步 Skill 問題）。
2. **確定性 MCP + Wire Schema 驗證**：
   - 傳入偽造預設 `end_time="15:00"` ＋ `user_utterance="幫我記明天下午兩點去彰化牙醫看牙醫"`，核心主動剝除無依據的結束時間並回傳 `status="needs_info"`、`end_time=null` 與 `agent_directive`。
   - 空資料庫呼叫 `list_projects_and_tasks()` 回傳完整 JSON 物件 `{"projects": [], "count": 0, "task_count": 0, "today": "2026-11-26", "now_local": "2026-11-26 12:15 (週四)", "timezone": "Asia/Taipei"}`。
3. **Hermes `v0.23.2` 實機 3 輪複測（`10 / 10` 斷言全通過，`Qwen3.8-27B-oQ8h-mtp:nothink`）**：
   - **Turn 1（鑽石＋來源驗證閘門）**：模型透過 `tool_describe` 讀到強型別 Schema 後主動傳 `end_time_explicit=false`，且直接向使用者提問 **`「彰化牙醫看牙醫」幾點結束？`**（`event=0`，徹底消除先前的「預設一小時」腦補行為！）。
   - **Turn 2（類別別名＋確認寫入）**：回覆「到三點半，確認建立」寫入 1 筆「醫療與重要事項」（`2026-11-27 14:00–15:30`）。
   - **Turn 3（WBS 順序＋多前置支援＋本地快照）**：模型正確寫入 `depends_on_task_id` 相依鏈（`null → 1 → 2`），CP-SAT 嚴格依序排定 **`蒐集資料 (11/26 15:00–16:00) < 撰寫主體 (11/27 09:00–10:30) < 潤飾與提交 (11/27 10:30–11:30)`**，快照正確列出 `2026-11-26 12:15 (週四)`，`calendar.ics` 含 4 筆有效 `VEVENT`，`doctor --json` 為 `healthy=true`。
4. **DSH `0.2.2-rc.5` 實機 3 輪複測（`10 / 10` 斷言全通過，Cordis 隔離 `DSH_HOME=/tmp/dsh_e2e_v2`）**：
   - **Turn 1**：模型同時查詢空專案（獲得可見 JSON `{projects: [], count: 0, today: "2026-11-26", ...}`，零無內容警示）並觸發反問 `「看牙醫」幾點結束？`（`event=0`）。
   - **Turn 2 & Turn 3**：建立 `測試簡報` 自動啟用 `dependency_mode="sequential"` 串接 3 項子任務，依序排定 `15:00–16:00 < 16:00–18:00 < 21:00–22:00`，`calendar.ics` 4 筆有效 `VEVENT`，`doctor --json` `healthy=true`。
   - **實測附註（模型介面差異）**：本輪 DSH 採 `openai-responses` 協定實機通過；同機搭配 `openai-completions` 時若 DSH 靜態系統提示未含當日日期，模型首輪有時會同時平行發出 `list_projects_and_tasks` 與未見 `today` 的 `stage_event_draft` 導致年份猜測偏差（屬模型平行工具批次呼叫特性，已於 `list_events` 與 `list_projects_and_tasks` 皆暴露 `today` 供後續對齊）。

---

## 五、DSH 專用範例 Patch（測試與對接參考）

```yaml
# ~/.dsh/profiles/desktop/cordis.patch.yml 或透過 dsh --patch <file> 掛載
- insert:
    - id: mcp-timeagent
      name: "@deepseek-ai/dsh-mcp-client"
      config:
        serverName: timeagent
        transport: stdio
        command: /path/to/uv
        args:
          - "--directory"
          - "/path/to/timeagent/backend"
          - "run"
          - "timeagent-mcp"
        toolCallTimeoutMs: 60000
```
*(再將專案 `skills/*` 複製或連結至 `$DSH_HOME/skills/`，或以 DSH Cordis Bundle 套件形式透過 `dsh plugin --profile <name> add <bundle-dir>` 安裝即可。)*

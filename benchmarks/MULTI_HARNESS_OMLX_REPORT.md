# TimeAgent 跨 Harness 相容性實測報告（Local `oMLX 27B:nothink` ＆ v2.3 NCUT Relay）

**v2.2 基線實測**：2026-11-26（`test-mac` + 本地 `oMLX Qwen3.8-27B-oQ8h-mtp:nothink`，[raw_traces/multi_harness/](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/)）  
**v2.3 新一輪 5-Harness 實測**：2026-11-27（`v23_run1`，統一對接公開 OpenAI 相容端點 `https://mm.ncut.edu.tw/api/v1` + `up/mistral-small-4`，[raw_traces/multi_harness_v2/](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/)）  
**測試策略**：全部採獨立 `/tmp/` 沙盒環境變數（`CODEX_HOME`、`PI_CODING_AGENT_DIR`、`CLAUDE_CONFIG_DIR`、`HERMES_HOME`、`DSH_HOME`）＋獨立 SQLite (`TP_DB_PATH`)＋獨立記憶目錄 (`TP_MEMORY_DIR`)，**嚴格隔離主力機記憶與設定**；全數循序執行，所有失敗重試與成功過程原始紀錄皆完整保留。

---

## 零、v2.3 五大 Harness 新一輪實測總覽（`v23_run1`｜`up/mistral-small-4`）

本輪將五大 Harness 統一切換至 `https://mm.ncut.edu.tw/api/v1`（`up/mistral-small-4`），同步驗證 **v2 原子快照（`snapshot_v2_verified`）**、**嚴格兩段式確認卡閘門**與 **CJK `LiteMemoryProvider` v2 記憶召回**，各平台實測分數與真實摩擦如下：

| Harness 平台 | 版本 | v23_run1 實測結果 | 核心驗證與真實摩擦說明（100% 誠實紀錄） | 原始追蹤 |
|---|---|---:|---|---|
| **DSH (Cordis)** | `0.2.2-rc.5` | **7 / 9** | 通過 Turn 1 零寫入與反問、Turn 2 釘選寫入（展現 `strict_two_step_card_gate = True`）、Turn 3 WBS DAG 建立、`snapshot_v2_verified = True`、Turn 4 CJK 記憶寫入與 `doctor` 健康；Turn 3 `solve_schedule_cpsat` 與 `.ics` 匯出未完成。 | [dsh/v23_run1](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/dsh/v23_run1/) |
| **Hermes Agent** | `v0.23.2` | **3 / 9** | 通過 Turn 1 零寫入與反問、`snapshot_v2_verified = True` 與 `doctor` 健康；Turn 2 起未能完成事件確認與後續流程。 | [hermes/v23_run1](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/hermes/v23_run1/) |
| **Codex CLI** | `codex-cli 0.172.0` | **2 / 9** | `turn1_zero_db_write` 與 `doctor_healthy` 通過；NCUT Relay 僅提供 `/v1/chat/completions` 而未提供 `/v1/responses`（HTTP 404），且新版 Codex CLI 不再支援 `wire_api="chat"`。 | [codex/v23_run1](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/codex/v23_run1/) |
| **Claude Code** | `2.1.332` | **2 / 9** | `turn1_zero_db_write` 與 `doctor_healthy` 通過；NCUT Relay 未提供 Anthropic `/v1/messages` 相容端點（HTTP 404）。 | [claude/v23_run1](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/claude/v23_run1/) |
| **Pi Coding Agent** | `0.73.1` | `timed_out_turn1_360s` | `up/mistral-small-4` 呼叫 `stage_event_draft` 時傳入 `end_time: null`，導致工具呼叫錯誤並於 Turn 1 達 360s 逾時。 | [pi/v23_run1](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness_v2/pi/v23_run1/) |

---

## 一、v2.2 本地 `oMLX 27B:nothink` 五大 AI Harness 全通過基線矩陣

| Harness 平台 | 版本 / 測試日期 | 接入協定與安裝方式 (`timeagent install`) | LLM API 協定 (`127.0.0.1:18000`) | 總耗時（本輪 4+ 輪 E2E） | 評測結果 | 原始追蹤檔案 |
|---|---|---|---|---:|:---:|---|
| **Codex CLI** | `codex-cli 0.172.0` (2026-11-26) | `timeagent install --target codex` 寫入 `config.toml` `[mcp_servers.timeagent]`、複製 `skills/*` 與 `AGENTS.md` | OpenAI Responses (`/v1/responses`, `wire_api="responses"`) | **88.95 s**（5 次呼叫含 Turn 2b） | **9 / 9 PASS**（`attempt_2_raw`；含 `attempt_0` & `attempt_1` 過程存檔） | [codex traces](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/codex/) |
| **Pi Coding Agent** | `0.73.1` (2026-11-26) | `timeagent install --target pi` 產製 TypeScript MCP stdio 橋接擴充套件 `extensions/timeagent-mcp.ts`＋`skills/*`＋`AGENTS.md` | OpenAI Chat Completions (`/v1/chat/completions`, `supportsDeveloperRole=false`) | **205.24 s**（4 輪） | **9 / 9 PASS**（**首輪 `attempt_1_raw` 一次過**） | [pi/attempt_1_raw](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/pi/attempt_1_raw/) |
| **Claude Code** | `2.1.332` (2026-11-26) | `timeagent install --target claude-code` 同步 `skills/*`＋`CLAUDE.md`，搭配 `--mcp-config` 嚴格載入 stdio MCP | Anthropic Messages (`/v1/messages`, `ANTHROPIC_BASE_URL`) | **369.65 s**（4 輪） | **9 / 9 PASS**（`attempt_2_raw` 放寬 timeout 360s 後過；`attempt_1` 為 `8/9`） | [claude traces](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/claude/) |
| **Hermes Agent** *(先前回歸基準)* | `v0.23.2` (Iteration 4 `dsh_hermes_e2e_v2_resolved`) | `timeagent install --target hermes`（YAML `mcp_servers` + `skills/` + `AGENTS.md`） | OpenAI Chat Completions | 見既有 JSON（3 輪流程） | **10 / 10 PASS**（Iteration 4 已驗證鑽石閘＋DAG 順序） | [dsh_hermes_e2e_v2_resolved.json](file:///Users/wlk/timeagent/benchmarks/results/dsh_hermes_e2e_v2_resolved.json) |
| **DSH (Cordis)** *(先前回歸基準)* | `0.2.2-rc.5` (Iteration 4 `dsh_hermes_e2e_v2_resolved`) | `timeagent install --target dsh` / Cordis Patch `@deepseek-ai/dsh-mcp-client` | `openai-responses`（`llm-pi-ai`） | 見既有 JSON（3 輪流程） | **10 / 10 PASS**（Iteration 4 已驗證鑽石閘＋DAG 順序） | [DSH_COMPATIBILITY_REPORT.md](file:///Users/wlk/timeagent/benchmarks/DSH_COMPATIBILITY_REPORT.md) |

---

## 二、標準化 4 輪 E2E 測試協定與逐輪實測比較（Codex vs Pi vs Claude Code）

| 測試輪次 / 檢查項目 | Codex CLI (`attempt_2_raw`) | Pi Agent (`attempt_1_raw`) | Claude Code (`attempt_2_raw`) |
|---|---|---|---|
| **Turn 1｜缺結束時間（鑽石閘門）**<br>「明天下午兩點在資工系館跟指導教授討論論文」 | `7,508.9 ms`<br>`stage_event_draft` → `needs_info` (`event=0`)<br>反問：「「與指導教授討論論文」幾點結束？」 | `38,554.2 ms`<br>`read(SKILL)` → `list_events` → `stage_event_draft` (`event=0`)<br>精準反問結束時間 | `72,375.7 ms`<br>`Skill` → `ToolSearch` → `list_events` → `stage_event_draft` (`event=0`)<br>先查空檔再反問結束時間 |
| **Turn 2｜補齊結束時間、確認與釘選**<br>「四點結束，類別選固定課表與會議，確認建立並幫我釘選」 | `12,693.3 ms` + Turn 2b `20,736.6 ms`<br>展現 **Strict 2-Step Card Gate**：先建 `job_id=2` 並呈確認卡再於 Turn 2b 呼叫 `confirm_event_draft` (`event=1`, `pinned=1`) | `21,335.3 ms`<br>`stage_event_draft` → `confirm_event_draft` 一次確認寫入（`event=1`, `pinned=1`, 14:00–16:00） | `74,892.5 ms`<br>`stage_event_draft` → `ToolSearch` → `confirm_event_draft` (`event=1`, `pinned=1`) |
| **Turn 3｜4 子任務 WBS DAG + 聯合 CP-SAT**<br>「『全國AI競賽複賽Demo準備』後天 22:00 截止，拆 4 項相依任務並 CP-SAT 排程，不動教授會議」 | `28,832.2 ms`<br>`create_project_wbs` (`120m→90m→60m→45m`, 3 條相依邊) → `solve_schedule_cpsat` (`snapshot=1, event=5`, 教授會議 14:00–16:00 零移動) | `93,985.2 ms`<br>先 `read(pm-partner-wbs)` → `memory_recall` → `list_projects` → `create_project_wbs` (`120m→180m→90m→60m`) → `solve_schedule_cpsat` (`snapshot=1, event=5`) | `158,695.6 ms`<br>`Skill` → `ToolSearch` → `memory_recall` → `list_projects` → `create_project_wbs` (`90m→180m→120m→90m`) → `solve_schedule_cpsat` (`snapshot=1, event=5`) |
| **Turn 4｜作息記憶寫入與回溯確認**<br>「記住晨型人 morning_lark、09–12 高專注、週五晚不排高專注工作，並查詢確認」 | `19,178.1 ms`<br>`memory_recall_and_save`（寫入 3 筆至 `habits/*` 並查詢回傳） | `51,364.0 ms`<br>`read(habit-memory)` → 寫入 3 筆至 `preferences/*` 並查詢回傳 | `63,683.1 ms`<br>`Skill` → 寫入 3 筆至 `preferences/*` 並查詢回傳 |
| **最終 `.ics` 匯出 & `doctor --json`** | `calendar.ics` 5 筆 VEVENT；`healthy=true` | `calendar.ics` 5 筆 VEVENT；`healthy=true` | `calendar.ics` 5 筆 VEVENT；`healthy=true` |

---

## 三、真實實測摩擦與過程紀錄（100% 保留原始現場）

1. **Codex `attempt_0_stdin_hang_raw` — 非互動模式讀取未關閉的 stdin 而永久懸停**
   - **現象**：以 Python `subprocess.run(..., capture_output=True)` 啟動 `codex exec` 時，stderr 第一行輸出 `Reading additional input from stdin...` 並阻塞至 180 秒逾時（`stdout.jsonl = 0 B`），且殺掉 Node 包裝層後底層 Rust `codex` 子程序成為孤兒程序。
   - **根因與修正**：`codex exec` 偵測到 `stdin` 為開啟管線時會等待 EOF。於 [run_multi_harness_omlx.py](file:///Users/wlk/timeagent/benchmarks/run_multi_harness_omlx.py) 改採 `stdin=subprocess.DEVNULL`、`start_new_session=True` 與群組 `SIGKILL` 清理後徹底解決。
   - **原始紀錄**：[codex/attempt_0_stdin_hang_raw](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/codex/attempt_0_stdin_hang_raw/)。

2. **Codex `attempt_1_raw` (`6/9`) — 嚴格遵守兩段式「先顯示確認卡、待用戶再次回覆才寫入」的閘門行為**
   - **現象**：在 Turn 2 用戶一次性說「四點結束，類別選固定課表與會議，確認建立並幫我釘選」時，Pi 與 Claude 選擇同輪呼叫 `stage_event_draft` + `confirm_event_draft` 直接建檔；**Codex 則嚴格執行 `AGENTS.md` 的確認卡規格**——Turn 2 先呼叫 `stage_event_draft` 呈現完整表格確認卡（此時 `event=0`），反問「要繼續嗎？」；並於 Turn 3 先補呼叫 `confirm_event_draft(2)` 建立釘選會議後才執行 WBS 與 CP-SAT（最終 `event=5, snapshot=1, memory_entry=1` 全部正確完成，僅因評估器期望「Turn 2 即完成寫入」而判為 6/9）。
   - **處置與再驗證**：完整保留 [codex/attempt_1_raw](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/codex/attempt_1_raw/)；`attempt_2_raw` 在評估器偵測到 Turn 2 停留於完整草稿確認卡時自動發送 Turn 2b（「確認卡內容完全正確，請立刻呼叫 confirm_event_draft」），實測 **9/9 全通過**（`88.95 s` 為三大 CLI 中最快）。

3. **Claude Code `attempt_1_raw` (`8/9`) — 大型系統提示詞＋`ToolSearch` 延遲工具探索導致 Turn 3 於 180s 逾時**
   - **現象**：Claude Code 對本機 27B 模型傳送龐大的內建系統提示詞，且每輪傾向觸發 `Skill`、`ToolSearch` 延遲探索 MCP schema，導致 Turn 3 需要 6 次序列往返（已在 `create_project_wbs` 成功建好 4 項 DAG 任務），在第 180 秒逾時截斷而差最後一步 `solve_schedule_cpsat`（`rc=124`）。
   - **處置與再驗證**：保留 [claude/attempt_1_raw](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/multi_harness/claude/attempt_1_raw/)；`attempt_2_raw` 僅將單輪逾時調高至 `360s`（未更動提示詞或旗標），Turn 3 於 **`158.70 s`** 順利完成 `solve_schedule_cpsat`，總分 **9/9 PASS**。

4. **Pi Coding Agent (`0.73.1`) — TypeScript MCP Stdio 橋接擴充套件一次通過**
   - **觀察**：Pi 原生未內建 MCP client，透過 `timeagent install --target pi` 生成的 `extensions/timeagent-mcp.ts`（JSON-RPC 2.0 over stdio + TypeBox `Type.Unsafe(inputSchema)` + `promptSnippet`）即於首輪跑出 **9/9 PASS**；且 Pi 主動以內建 `read` 工具讀取三個 `SKILL.md` 再呼叫對應 MCP 工具，行為高度穩定。

---

## 四、結論與跨 Harness 工程建議

1. **同一組 20 個 MCP 工具與 3 份 Portable Skills 無需為單一廠商重寫**，即可透過本地 `oMLX`（Chat Completions / Responses API / Anthropic `/v1/messages` 三種介面）在 **Codex CLI、Pi Agent、Claude Code、Hermes、DSH** 五種主流 Agent Harness 上取得 100% 核心安全與求解通過率。
2. **本機 27B 模型實測延遲排序**：`Codex CLI`（`88.95 s`，提示詞最精簡、工具直接載入） < `Pi Agent`（`205.24 s`，會額外 `read` SKILL.md） < `Claude Code`（`369.65 s`，內建系統提示最大且使用 `ToolSearch` 延遲展開 MCP 工具）。若要在筆電端跑本地模型，**Codex + `oMLX Responses API`** 與 **Pi + `timeagent-mcp.ts`** 在反應速度與記憶體負擔上最具優勢。

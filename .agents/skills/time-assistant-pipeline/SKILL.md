---
name: time-assistant-pipeline
description: >
  當使用者要求「安排行程」「記下行事曆」「今天／本週改怎麼排」「查詢行程或空檔」或遇到突發狀況需要重新規劃時間時使用。
  由宿主 Agent 解析語意欄位並透過確定性 MCP 工具執行：先查詢現況與健康精力，經缺結束時間反問與確認卡閘門建立行程，最後呼叫 CP-SAT 求解器產出零刪除重排與快照。
metadata:
  pattern: pipeline
  steps: "5"
---

# 時間代理人確定性排程管線（Time Assistant Pipeline）

嚴格依序執行以下 5 步驟，**嚴禁跳步、嚴禁由 LLM 自行心算加減時間或決定最終排程**，且禁止將原始 JSON 直接傾倒給使用者：

## Step 1｜查詢目前行程與情境精力
- 先呼叫 `list_events(days=7)`（依需求調整天數）了解現有行程，必要時以 `list_categories()` 確認可用的 5 個預設類別（`工作`、`學習與專案`、`個人與生活`、`固定課表與會議`、`醫療與重要事項`）。
- 若涉及重排、天氣／路況或健康體力狀態，呼叫 `context_sync(sync_external=False)`（只有在使用者明確要求刷新即時天氣或路況時才傳 `sync_external=True`）。
- 若使用者在對話中提到睡眠或疲勞（例如「昨晚只睡 5 小時」「今天精神不好」），立即透過 `context_sync(sleep_hours=..., subjective_energy=...)` 寫入最新狀態並重算 24 小時精力曲線（`subjective_energy` 為 `1` 到 `5` 整數）。
- 若任一外部來源（`weather` / `traffic` / `health`）為 `unknown`，明確告知使用者系統已採安全降級處理，不做猜測緩衝。

## Step 2｜草稿擷取與鑽石來源驗證閘門（Diamond & Provenance Gate）
- 宿主 Agent 先從使用者自然語言解析結構化欄位：`title`、`date`（`YYYY-MM-DD`）、`start_time`（`HH:MM`）、`end_time`（`HH:MM`）、`category`、`location`、`pinned`（`固定課表與會議`／`醫療與重要事項`或重要行程設為 `True`）、`energy_level`（`high` | `medium` | `low`），並**一併傳入 `end_time_explicit` 與 `user_utterance`** 呼叫 `stage_event_draft(...)`：
  - `user_utterance`：傳入使用者當輪原始語句全文（供核心驗證結束時間是否有原文依據）。
  - `end_time_explicit`：僅當使用者原話明確說出結束時間或持續時長（如「兩點到三點半」「開會一小時」）時設為 `true`；若未提及結束時間或時長（如「明天下午兩點看牙醫」），必須將 `end_time` 傳 `null` 且 `end_time_explicit=false`，**絕對不可自行腦補「+1 小時」**。
- 若回傳 `status == "needs_info"`，必須遵照 `agent_directive`，立即用親切清晰的中文逐字向使用者提出 `question`（例如「「看牙醫」幾點結束？」）並等待回覆，嚴禁假設預設 1 小時或偷跑輸出確認卡片。
- 當 `status == "draft"`（`ready == True`）時，向使用者呈現清楚的 **Markdown 確認卡片**（標題、日期與時間、類別、地點、是否釘選、精力等級），**必須獲得使用者明確同意後**，才可呼叫 `confirm_event_draft(job_id)` 正式寫入並同步 `.ics`。

## Step 3｜對外分享的隱私空忙查詢
- 當使用者詢問「什麼時候有空可以約會議／傳給朋友」時，**只呼叫 `free_busy(days)`**。
- 回覆時僅提供「日期、時段、空／忙」，絕對不得洩漏私人行程名稱、醫療細節或地點。

## Step 4｜行程編修、釘選、Apple 行事曆雙向同步、匯入與待辦管理
- **本機 macOS Apple 行事曆（原生免設定、免 OAuth）**：
  - 查詢這台 Mac 有哪些 Apple 行事曆：呼叫 `list_apple_calendars()`。
  - 從指定 Apple 行事曆拉取行程進 TimeAgent：呼叫 `sync_apple_calendar(calendar_name, category="個人與生活", days_ahead=30, set_as_default=False)`（若使用者希望之後新增行程預設寫回該日曆可設 `set_as_default=True`；外部刪除採零刪除保守策略，只會列在 `missing_in_apple` 請使用者決定）。
  - 新增行程同步寫入指定 Apple 行事曆：在 `stage_event_draft(..., apple_calendar="<日曆名稱>")` 標明目標日曆並在確認卡片顯示，使用者同意後呼叫 `confirm_event_draft(job_id, apple_calendar="<日曆名稱>")`。
  - **嚴禁繞過 TimeAgent 直接執行 `osascript` / AppleScript 操作 Apple 行事曆**，以免行程漏進 TimeAgent 資料庫與 CP-SAT 排程器。
- 修改既有行程：呼叫 `update_event(event_id, ...)`（若該行程連結 Apple 行事曆會自動同步寫回）。
- 刪除既有行程（僅限使用者明確指定刪除）：呼叫 `delete_event(event_id, sync_apple=False|True)`。
- 鎖定或解鎖行程：呼叫 `pin_event(event_id, pinned=True|False)`。
- 匯入課表或外部日曆：呼叫 `import_ics(source, category="固定課表與會議", days_ahead=30)`（支援本機 `.ics` 路徑、`https://` 或 `webcal://`）。
- 不佔用時間區塊的提醒事項：呼叫 `manage_todos(action="list"|"add"|"done"|"delete", ...)`。

## Step 5｜確定性 CP-SAT 求解與戰情回報
- 任何排程最佳化或衝突重排都必須呼叫 `solve_schedule_cpsat(horizon_days=3, apply=True)`（或依需求調整 `horizon_days`）。
- 確認回傳 `guard_passed == True`（釘選與未授權重排類別不動、排不下僅標記 `conflict` 絕不刪除）。
- 呈現行程與重排時間時，**一律直接採用工具回傳的 `start_local` / `end_local`（含本地日期與星期）**，不可自行心算轉換 UTC 時區。

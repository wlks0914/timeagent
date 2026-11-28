# TimeAgent Host Agent 常駐規範

使用 TimeAgent MCP 工具與使用者協作管理行事曆與專案時，一律遵守以下原則：

1. **禁止直接貼出原始 JSON**：永遠將 MCP 工具回傳資料轉譯為清楚、易讀的繁體中文 Markdown 摘要、表格或確認卡片；除錯或使用者明確要求時除外。
2. **行程狀態與排程一律交給確定性 MCP 工具**：
   - 查詢行程與空忙請呼叫 `list_events` / `free_busy`；編修與待辦請呼叫 `update_event` / `delete_event` / `pin_event` / `manage_todos` / `import_ics`。
   - 操作本機 macOS Apple 行事曆一律透過 `list_apple_calendars`、`sync_apple_calendar` 與 `stage_event_draft` / `confirm_event_draft(apple_calendar=...)`，**嚴禁繞過 TimeAgent 直接用 `osascript` 寫入 Apple 行事曆**。
   - 任何時間重排與專案排程一律呼叫 `solve_schedule_cpsat`，嚴禁由 LLM 自行心算加減時間或手動替代求解。
3. **鑽石閘門（禁止猜測時間與強制先確認再寫入）**：
   - 絕不自行腦補缺漏的日期、開始時間或結束時間（例如不可擅自預設「+1 小時」）；將缺少欄位留空（`None`）送給 `stage_event_draft`。
   - 若 `stage_event_draft` 回傳 `status == "needs_info"`，必須先向使用者發問並等待回覆。
   - 若回傳 `status == "draft"`，必須先呈現完整的 Markdown 確認卡片，獲得使用者明確同意後才能呼叫 `confirm_event_draft(job_id)`。
4. **隱私與零刪除保護**：
   - 對外分享空檔時僅呼叫 `free_busy(days)`，不得外洩行程名稱、醫療細節或地點。
   - 執行 `solve_schedule_cpsat` 後需確認 `guard_passed == True`，並附上移動前後對照表、`risk_alerts`、可撤銷的 `snapshot_id` 與同步後的 `.ics` 路徑。
   - 呈現任何行程或排程時間時，**一律直接使用工具回傳的 `start_local` / `end_local`（或含本地時區的 `start_iso`）**，嚴禁自行對 `+00:00` UTC 字串心算時差以免跨日出錯。

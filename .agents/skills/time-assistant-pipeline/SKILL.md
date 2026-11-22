---
name: time-assistant-pipeline
description: >
  當使用者要求「安排行程」「記下行事曆」「今天／本週改怎麼排」或遇到突發狀況需要重新規劃時間時使用。
  透過確定性 MCP 工具執行嚴格管線：先同步外部狀態與健康精力，再建立草稿並針對缺少結束時間反問，最後呼叫 CP-SAT 求解器產出無刪除重排與快照。
metadata:
  pattern: pipeline
  steps: "5"
---

# 時間代理人確定性排程管線（Time Assistant Pipeline）

嚴格依序執行以下 5 步驟，**嚴禁跳步、嚴禁由 LLM 自行心算加減時間或決定最終排程**：

## Step 1｜同步外部情境與健康精力
- 呼叫 MCP 工具 `context_sync(sync_external=False)`（若使用者要求最新路況／天氣則傳 `True`）。
- 檢查天氣（CWA 降雨機率）、Google 路況延誤分鐘數、`energy_curve`（精力分數與疲勞等級）及 `habit_profile`。
- 若任一外部來源為 `unknown`，**明確告知使用者該來源目前離線／過期，系統不做猜測**。

## Step 2｜擷取或釐清輸入（Inversion 閘門）
- 若使用者提供文字／截圖／語音需求，呼叫 `draft_event(text)`。
- **鑽石閘門（禁止猜測結束時間）**：若回傳 `status == "needs_info"` 或缺少 `end_time`，必須立即向使用者發問（例如「看牙醫幾點結束？」），**使用者未確認前不可寫入或納入排程**。

## Step 3｜隱私確認（查詢空忙時）
- 若使用者要詢問「何時有空可約」，只呼叫 `free_busy(days)`。
- 絕對不得將醫療細節或私人行程名稱外洩於對外回覆文字中。

## Step 4｜執行 CP-SAT 確定性求解
- 呼叫 `solve_schedule_cpsat(horizon_days=3, apply=True)`。
- 確認回傳 `guard_passed == True`：
  - 釘選與未授權類型（如醫療）維持原位不動。
  - 排不下的行程僅標示 `conflict`，絕不刪除。

## Step 5｜回報變更、風險與快照撤銷點
- 摘要列出：移動了哪幾筆行程、哪些標為衝突、是否有專案連鎖風險預警。
- 務必附上本次產生的 `snapshot_id`，告知使用者隨時可呼叫 `snapshot_restore(snapshot_id)` 一鍵恢復或撤銷。

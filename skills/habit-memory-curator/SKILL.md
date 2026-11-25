---
name: habit-memory-curator
description: >
  當使用者提到個人作息偏好（例如「早上九點到十二點專注力最高」「我是夜貓子」「週五晚上不工作」）、回報睡眠時數與當下精神狀態、回報任務實際耗時，或詢問系統記住了哪些習慣時使用。
metadata:
  pattern: tool-wrapper
  domain: timeagent-memory
---

# 個人作息、體力與習慣記憶管理（Habit & Memory Curator）

## 1. 記憶命名空間規範（`memory_recall_and_save`）
存取長期作息與偏好時一律呼叫 `memory_recall_and_save`，遵守以下命名空間：
- `preferences`：個人作息偏好與生理節律。儲存生理節律時使用 `key="chronotype"`，內容明確包含 `morning`（晨型人）、`night`（夜貓型）或 `balanced`（均衡型），以便後端編譯 24 小時精力曲線峰值。
- `habits`：從真實完成紀錄與重排歷史統計出的工時校準係數（`duration_multiplier`）與常延後時段。
- `projects`：特定專案背景脈絡、常見風險點與交付標準。

## 2. 對話式睡眠與精力回報（`context_sync`）
- 當使用者在對話中提及昨晚睡眠時數或今日主觀精力（例如「我昨晚只睡 4.5 小時，精神只有 2 分」「今天睡飽 8 小時很有精神」），立即呼叫：
  `context_sync(sync_external=False, sleep_hours=..., subjective_energy=...)`（`subjective_energy` 範圍 `1`–`5`）。
- 隨後清楚回報最新的精力分數（`energy_score`）、疲勞等級（`fatigue_level`）與高專注後是否會插入恢復緩衝（`recovery_break_minutes`）。

## 3. 任務完成與實際工時校準（`complete_project_task`）
- 當使用者回報某項 WBS 子任務已完成與實際花費分鐘數（例如「簡報初稿做完了，花了 90 分鐘」），先用 `list_projects_and_tasks()` 確認 `task_id`，再呼叫：
  `complete_project_task(task_id=..., actual_minutes=...)`。
- 回覆更新後的狀態與最新的 `duration_multiplier`（`0.8`–`1.8` 倍區間），說明這將如何優化後續專案工期預估。

## 4. 安全與可審計規則
1. **不可繞過 Guard 硬性規則**：記憶與習慣只影響「工時預測校準」與「精力曲線配對偏好」，絕對不能繞過 `Guard` 去移動釘選／固定行程或刪除任何行程。
2. **只建議不擅改**：若偵測到習慣偏差（例如實際工時平均高於預估 `1.15` 倍以上），向使用者提出建議，絕不擅自覆寫原始類別權限或未確認的任務設定。
3. **透明可查**：查詢或報告已記錄的習慣時，清楚引用 `namespace/key` 與 `updated_at`。

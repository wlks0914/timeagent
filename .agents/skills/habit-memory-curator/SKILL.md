---
name: habit-memory-curator
description: >
  當使用者提到個人作息偏好（例如「早上九點到十二點專注力最高」「週五晚上不工作」）、回報實際任務耗時，或詢問系統記住了哪些習慣時使用。
metadata:
  pattern: tool-wrapper
  domain: timeagent-memory
---

# 個人作息與習慣記憶管理（Habit & Memory Curator）

## 記憶命名空間規範
存取記憶時一律呼叫 `memory_recall_and_save`，遵守以下固定分類：
- `preferences`：作息偏好與生理節律（如 `chronotype`：`morning` / `night` / `balanced`、固定休息規則）。
- `habits`：從真實完成與重排紀錄統計出的工時校準係數（`duration_multiplier`）與常延後時段。
- `projects`：特定專案背景脈絡、常見風險點與交付標準。

## 安全與可審計規則
1. **不可覆蓋硬性規則**：記憶只影響「工時預測校準」與「精力曲線配對偏好」，絕對不能讓記憶繞過 `Guard` 去移動釘選行程或刪除行程。
2. **只建議不擅改**：若偵測到習慣異常（例如工時普遍低估超過 1.15 倍），通知使用者並留待確認，不擅自改寫原本的任務定義。
3. **透明可查**：回覆使用者時清楚引用記憶的 `namespace/key` 與更新時間（`updated_at`）。

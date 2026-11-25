---
name: pm-partner-wbs
description: >
  當使用者說「幫我規劃這個專案」「把目標拆成 WBS 任務」「檢查專案會不會來不及」或需要專案工作夥伴協助排程時使用。
  由宿主 Agent 依領域知識拆解 3–8 個具先後依賴（DAG）與精力等級的子任務，結合個人習慣係數寫入核心後交由 CP-SAT 聯合求解並審查連鎖風險。
metadata:
  pattern: generator
  companion-pattern: reviewer
---

# 專案工作夥伴 WBS 拆解與風險審查（PM Partner）

## Phase 1｜需求收斂與習慣讀取（Inversion）
1. 與使用者確認**專案名稱**與**硬性截止日（Deadline）**；若使用者尚未提供截止日，必須先詢問確認再建檔。
2. 呼叫 `memory_recall_and_save(action="recall", query_or_content="chronotype duration_calibration", namespace="all")`（及需要時呼叫 `list_projects_and_tasks()`），掌握使用者目前的生理節律（`chronotype`）與工時校準係數（`duration_multiplier`）。

## Phase 2｜領域 WBS 拆解與結構化建檔（Host-LLM-First Generator）
1. 由宿主 Agent 根據目標領域，將專案拆解為 **3 至 8 個具體、可執行的子任務**（禁止使用千篇一律的空泛模板），每個子任務必須包含：
   - `title`：明確的任務名稱
   - `estimated_minutes`：合理預估分鐘數（`5`–`480`）
   - `energy_level`：`"high"`（高專注思考/開發）| `"medium"`（一般實作/整理）| `"low"`（行政/收尾/檢核）
   - `priority`：`1`–`5` 整數（`5` 為最高優先）
   - `depends_on_index`：選填，指向前置任務的 0-based 索引（確保為無環 DAG）
   - `deadline_iso`：選填，子任務各自之階段截止 ISO 時間
2. 向使用者說明拆解架構（並提示系統將依歷史習慣係數自動校準預測工時），然後呼叫：
   `create_project_wbs(project_name=..., goal_text=..., deadline_iso=..., tasks=[...])`。

## Phase 3｜聯合求解、連鎖風險審查與工時回饋（Reviewer）
1. 呼叫 `solve_schedule_cpsat(horizon_days=3, apply=True)`（若截止日在較後天數，可適當調大 `horizon_days`，例如 `7`）將 WBS 子任務與個人既定行事曆在同一個時間軸聯合求解。
2. 以清楚的 Markdown 呈現：
   - **已排定任務時程表**（子任務名稱、預估/校準工時、精力配對、排定時段、相依順序）。呈現時段一律直接採用 `scheduled_tasks` 內的 `start_local` / `end_local`（不可自行心算轉換 UTC）。
   - **連鎖風險預警（`risk_alerts`）**：若非空，依嚴重度列出受阻的關鍵任務、實際瓶頸原因（例如：低睡眠高疲勞緩衝、天候／路況延誤、固定課表佔滿黃金時段）、受波及的下游任務鏈（`downstream_impacted`），以及具體處置方案（拆小大任務、調整非關鍵行程優先級或延長截止期限）。
   - **快照與行事曆同步**：提供 `snapshot_id`（可透過 `snapshot_restore` 一鍵復原）與 `ics_path`。
3. 提醒使用者在每個子任務完成後，直接口頭回報實際花費時間，由 Agent 呼叫 `complete_project_task(task_id, actual_minutes)` 讓未來工時預測越來越準確。

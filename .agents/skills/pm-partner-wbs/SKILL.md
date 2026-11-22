---
name: pm-partner-wbs
description: >
  當使用者說「幫我規劃這個專案」「把目標拆成 WBS 任務」「檢查專案會不會來不及」或要擔任專案工作夥伴時使用。
  結合個人作息習慣、健康精力與時間軸限制，拆解具相依性 DAG 的子任務並進行連鎖風險審查。
metadata:
  pattern: generator
  companion-pattern: reviewer
---

# 專案工作夥伴 WBS 拆解與風險審查（PM Partner）

## Phase 1｜需求收斂（Inversion）
1. 確認目標名稱與硬性截止日（Deadline）；若使用者未提供截止日，先詢問後再建檔。
2. 呼叫 `memory_recall_and_save(action="recall", query_or_content="chronotype 習慣", namespace="habits")` 讀取使用者的實測工時校準係數（`duration_multiplier`）。

## Phase 2｜WBS 生成（Generator）
1. 呼叫 `create_project_wbs(project_name, goal_text, deadline_iso)` 建立具拓撲依賴（`depends_on_task_id`）與精力分級（`high` / `medium` / `low`）的 WBS 任務鏈。
2. 主動向使用者揭露「已套用個人習慣係數校準預測工時」（例如原本預估 60 分鐘、依歷史偏差校準為 75 分鐘）。

## Phase 3｜聯合求解與連鎖風險審查（Reviewer）
1. 呼叫 `solve_schedule_cpsat(horizon_days=3, apply=True)` 將 WBS 子任務直接與個人既定行事曆合併求解。
2. 若 `risk_alerts` 非空，依嚴重度列出：
   - 受阻的關鍵路徑任務（Critical Task）與實際原因（如：低睡眠高疲勞緩衝＋暴雨路況延誤導致無足夠連續空檔）。
   - 受波及的下游任務鏈（`downstream_impacted`）。
   - 具體可選處置方案：拆分大任務為 45 分鐘小塊、調整非關鍵會議優先級，或放寬特定類型的重排授權。

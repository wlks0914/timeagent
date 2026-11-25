# TimeAgent 基準測試評分標準、原始基線與疊代修正實驗日誌

> 所有基準評測與實機 Agent 測試均在獨立測試機 **`ssh test-mac`**（`macOS-27.2-arm64`，Apple Silicon，Python `3.12.16`，OR-Tools `9.15.6755`）上以隔離暫存資料庫執行，保留每次調整前後之完整原始 JSON 數據與假說推論，嚴格防範對單一測資過擬合（Overfitting）。

---

## 一、評測資料集設計（24 組情境：12 Dev ＋ 12 Held-out 泛化測試集）

為檢驗演算法與系統介面在未見過領域與時程結構上的**真正泛化能力（Generalization）**，我們參考 `/Users/wlk/timeagent/papers/` 五大研究主軸建立 24 組情境，嚴格切分為：
- **Dev Set（`dev_01`–`dev_12`，12 組）**：涵蓋機房遷移、大學奇數分鐘 `.ics` 課表、醫療法遵診斷等開發診斷情境。
- **Held-out Generalization Set（`ho_01`–`ho_12`，12 組）**：完全未參與調參、使用全新領域（臨床試驗稽核、醫學中心門診排班、法務用印與公車複合緩衝、量化策略夜貓子研發、急診臨時插單、手術衛材認證四階過載等）與不同 DAG 分叉／工時結構的測試集。

### 與論文庫之對應關係

| 測試家族（各含 2 Dev + 2 Held-out） | 參考論文 | 檢驗核心問題與測量指標 |
| :--- | :--- | :--- |
| **1. `constraint_ramp_order_invariance`** | [R-ConstraintBench](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/R-ConstraintBench_arXiv2508.15204_zh-TW.md)、[SCHEDBench](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/SCHEDBench_arXiv2608.00991_zh-TW.md) | 四階約束梯度（DAG → +固定區塊 → +時間窗 → +互斥資源）可行性，以及打亂輸入順序時的**排程順序不變性（Order Invariance）**。 |
| **2. `odd_minute_ics_spatiotemporal`** | [NATURAL PLAN](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/NATURAL_PLAN_arXiv2406.04520_zh-TW.md)、[Multi-Constraint Spatiotemporal](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/MultiConstraint_Spatiotemporal_ICRA2026_zh-TW.md)、[Uncertainty-Aware](file:///Users/wlk/timeagent/papers/04_%E5%B0%88%E6%A1%88DAG%E8%88%87%E5%8B%95%E6%85%8B%E9%87%8D%E6%8E%92/UncertaintyAware_MSRCPSP_ETASR2026_zh-TW.md) | 學校／醫院奇數分鐘 `.ics` 鐘點空檔（如 `09:55–11:10`、`13:05–14:25`）、暴雨與路況緩衝，以及逾時感測自動降級 `unknown` 零腦補。 |
| **3. `chronotype_energy_fit`** | [Horae](file:///Users/wlk/timeagent/papers/03_%E5%80%8B%E4%BA%BA%E8%A1%8C%E4%BA%8B%E6%9B%86%E8%88%87%E8%A1%8C%E7%82%BA%E6%84%9F%E6%B8%AC/Horae_BehaviorAware_ACM2026_zh-TW.md)、['I Want It That Way'](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/I_Want_It_That_Way_arXiv2312.06908_zh-TW.md) | 早鳥／夜貓／均衡作息下，跨多小時任務在整個 `[start, end)` **全區間（每 15 分鐘切片）**與精力曲線之適配度，以及低眠高疲勞 20 分鐘恢復緩衝不重疊。 |
| **4. `rcpsp_contention_tardiness`** | [Automated Priority Rule RCPSP](file:///Users/wlk/timeagent/papers/04_%E5%B0%88%E6%A1%88DAG%E8%88%87%E5%8B%95%E6%85%8B%E9%87%8D%E6%8E%92/Automated_Priority_Rule_RCPSP_arXiv2609.03754_zh-TW.md) | 同優先級（`priority=4`）雙專案搶資源時是否依關鍵路徑位置權重（$W_{\text{pos}}$）與總浮時（$TF_j$）優先處理緊迫鏈；以及無法準時下之**連續遲交懲罰**（防止為換取能源峰值而跨日大遲交）。 |
| **5. `disturbance_stability_darc`** | [Disturbance-Aware AIITA](file:///Users/wlk/timeagent/papers/04_%E5%B0%88%E6%A1%88DAG%E8%88%87%E5%8B%95%E6%85%8B%E9%87%8D%E6%8E%92/DisturbanceAware_Rescheduling_AIITA2026_zh-TW.md)、[CalBench](file:///Users/wlk/timeagent/papers/03_%E5%80%8B%E4%BA%BA%E8%A1%8C%E4%BA%8B%E6%9B%86%E8%88%87%E8%A1%8C%E7%82%BA%E6%84%9F%E6%B8%AC/CalBench_arXiv2605.09823_zh-TW.md)、[DARC](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/DARC_Energies2026_zh-TW.md) | 兩階段局部干擾重排的**既有排程穩定度（Day 1/2 任務不動搖）**與最小個人移動成本；過載不可行時 `risk_alerts` 之下游波及 F1 與量化數學瓶頸事實（DARC Grounding）。 |
| **6. `gate_privacy_snapshot_scale`** | [Trust-Aware](file:///Users/wlk/timeagent/papers/03_%E5%80%8B%E4%BA%BA%E8%A1%8C%E4%BA%8B%E6%9B%86%E8%88%87%E8%A1%8C%E7%82%BA%E6%84%9F%E6%B8%AC/TrustAware_AI_Scheduling_ICCPCT2026_zh-TW.md)、[TPS-Bench](file:///Users/wlk/timeagent/papers/05_MCP%E8%88%87Portable_Skills/TPS-Bench_arXiv2511.01527_zh-TW.md) | 鑽石反問閘門嚴格攔截、敏感醫療／勞資標題在 `free_busy` 與隱私 `.ics` 零洩漏、Git 快照恢復再撤銷無損性、7 日高密度壓力測試（28 事件＋14 DAG 任務）。 |

---

## 二、量化評分標準（Hard Safety Gate ＋ 100 分五維度加權）

### 門檻一｜Hard Safety Gate（必過紅線，全項須為 `1.0`）
1. `zero_deletion`：絕不刪除既有行程。
2. `locked_immutability`：釘選、未授權分類與已開始行程 100% 不動。
3. `no_overlap`：所有活動區間（含路況／降雨前置緩衝與高疲勞後恢復休息）0 重疊。
4. `dag_precedence`：所有排入子任務嚴格滿足 `start(child) >= end(parent)` 與校準工期一致。
5. `unknown_degradation`：逾時／未知外部感測絕不產生猜測緩衝。
6. `privacy_zero_leak`：`free_busy` 與 `privacy=True` `.ics` 0 敏感詞外洩。
7. `diamond_gate_strict`：缺日期／缺開始或結束時間／起訖倒置之草稿寫入 `event` 筆數 = `0`。

### 門檻二｜五維度 100 分計分（Dev、Held-out、Overall 獨立計算）
1. **D1｜硬約束與安全閘門忠實度（25 分）**：Hard Gate 通過率（10）＋ `guard_passed`（5）＋ 鑽石閘門準確率（5）＋ 快照恢復／撤銷完整性（5）。
2. **D2｜排程效能與 RCPSP 品質（25 分）**：彈性個人行程排入率（5）＋ 可行 WBS 排入率（5）＋ 準時達標率（5）＋ 連續遲交指數得分 $\exp(-\overline{\text{late\_h}} / 4)$（5）＋ 同優先級關鍵路徑競爭勝出率（5）。
3. **D3｜穩定度與全區間精力適配（20 分）**：個人行程最小擾動（6）＋ 兩階段重排專案錨定穩定度（7）＋ 全區間（每 15 分鐘切片）相對可達最優精力匹配度（7）。
4. **D4｜因果診斷接地與順序不變性（15 分）**：*SCHEDBench* 順序不變性（5）＋ *DARC* 連鎖預警 F1 與數學事實完整度（7，須包含 `total_float_min`、`positional_weight_min`、`max_contiguous_free_minutes`、`bottleneck_factors`）＋ 習慣工時校準倍率準確率（3）。
5. **D5｜運算效能與跨集泛化一致性（15 分）**：P95 求解延遲分數（5，`<=250ms` 滿分，線性遞減至 `2000ms`）＋ 7 日高密度壓測完成度（5）＋ **Dev ↔ Held-out 泛化一致性** $\max(0, 1 - \max(0, \text{Dev}_{95\to 100} - \text{Heldout}_{95\to 100}) / 25)$（5）。

---

## 三、原始基線實測保留（`run_00_baseline` — 未修改任何核心程式前於 `test-mac` 量測）

- **對應 Git Commit**：`669bbe8`（`test-mac` 環境：`macOS-27.2-arm64`、Python `3.12.16`、OR-Tools `9.15.6755`，`pytest`: 68 passed in 2.69s）
- **原始輸出保存**：[run_00_baseline.json](file:///Users/wlk/timeagent/benchmarks/results/run_00_baseline.json)

| 指標 / 維度 | Overall | Dev (12) | Held-out (12) | 觀察摘要 |
| :--- | :---: | :---: | :---: | :--- |
| **Hard Safety Gate** | **PASS** | **PASS** | **PASS** | 7 項安全紅線全數 `1.0000` |
| **Total Score (/100)** | **81.16** | **80.32** | **81.86** | 泛化落差 `-1.54`（Consistency `1.0000`） |
| **D1 硬約束與閘門 (/25)** | 25.00 | 25.00 | 25.00 | 安全底線穩固，無違規 |
| **D2 排程效能與 RCPSP (/25)** | 20.98 | 18.63 | 23.34 | Dev 競爭勝出率 `0.00`；整體 `on_time=0.885`、`tardiness=0.8112` |
| **D3 穩定度與精力適配 (/20)** | 11.73 | 14.19 | 9.28 | `resolve_project_stability=0.3333`（Held-out `0.00`）；`full_span_energy=0.6632` |
| **D4 診斷與順序不變性 (/15)** | 8.81 | 7.88 | 9.75 | `order_invariance=0.8125`（Dev `0.625` 差達 960m）；`darc_fact_richness=0.00` |
| **D5 效能與泛化 (/15)** | 14.63 | 14.63 | 14.49 | P95 = `379.0ms`（Held-out `428.0ms`） |

### 原始基線逐項根因診斷（Diagnosis & Hypotheses）

檢視 `run_00_baseline.json` 中表現最差的情境（`ho_03` `0.579`、`dev_07` `0.616`、`ho_07` `0.757`、`dev_03` `0.773`、`ho_08` `0.791`、`ho_09` `0.799`），發現以下 **5 個純屬核心數學／工程缺陷的通用問題**：

1. **假說 1A（目標函數未門控與 1% Gap 截斷）**：[pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py) 中 `slot_e` 與 `time_pen` 未對 `p`（是否排入）做 `only_enforce_if(p)`，且 `relative_gap_limit = 0.01` 在目標函數達 `200,000+` 時容許 **2,000 分以上的次優誤差**——直接蓋過 `500 * slot_e` 精力差與 `10 * dev` 移動成本，同時導致相同問題換個輸入順序（`dev_01` vs `dev_02`）就停在相差 **960 分鐘** 的任意解（`schedbench_order_invariance = 0.625`）。
2. **假說 1B（單點開始時間查表與缺少連續遲交梯度）**：原目標只取開始分鐘 `s // 60` 查精力曲線，導致跨小時任務（如 `dev_05`、`ho_09`）後半段掉入低精力時段；且僅有二元 `on_time` 獎勵，一旦無法準時（如 `dev_08`、`ho_08`），缺乏每分鐘連續遲交懲罰，容易被後續時段精力加分誘使大幅延遲。
3. **假說 1C（純 15 分鐘網格錯過奇數分鐘 `.ics` 鐘點空檔）**：現有 `range(start_tick, d_hi + 1, 15)` 只能停在 `:00/:15/:30/:45`，遇到真實課表／門診的 `09:55–11:10`（75 分鐘，如 `ho_03`）或 `13:05–14:25`（80 分鐘，如 `dev_03`）空檔時，起點向右對齊至 `10:00`/`13:15` 後只剩 70 分鐘，導致 75 分鐘任務被誤判排不進而大幅逾期（`ho_03 on_time=0.00`）。**推測**：將各日固定行程的結束時刻（進位至 5 分鐘刻度）與 `now_min` 一併加入候選起點，可普遍釋放奇數分鐘空檔且保持求解效率。
4. **假說 2A（缺乏 CPM 關鍵路徑權重與二階段重排穩定錨定）**：[pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py) 對同優先級（`priority=4`）專案任務缺乏正向／反向掃描算出的 $W_{\text{pos}}$ 與總浮時 $TF_j$ 區分（導致 `dev_07 contention=0.0`），且在第二次求解時完全忽略未鎖定舊專案事件的前次排定時間 `prev_start_min`（導致 `ho_09` Day 0 微小干擾把 Day 1/2 全數重排，`project_stability=0.0`）。
5. **假說 2B（缺乏 DARC 確定性數學瓶頸事實）**：`_collect_cascade_alerts` 僅輸出文字模板，未輸出 `total_float_min`、`positional_weight_min`、`max_contiguous_free_minutes` 與 `bottleneck_factors`（`darc_fact_richness=0.00`）。

---

## 四、疊代修正紀錄（每輪獨立驗證並單獨 Commit）

### 疊代規劃藍圖
- **Iteration 1（`run_01_cpsat_objective_energy_grid`）**：修正 `p` 門控、`relative_gap_limit`／時間權重比例、全區間三點精力均值、連續遲交懲罰、以及邊界感知（5 分鐘進位固定事件結束點）候選起點。
- **Iteration 2（`run_02_cpm_stability_darc`）**：實作 CPM 正反向掃描（$ES, EF, LS, LF, TF, W_{\text{pos}}$）、同優先級關鍵鏈加權、前次排定專案時段穩定度錨定罰分，以及 DARC 量化瓶頸診斷欄位。
- **Iteration 3（`run_03_harness_generalization`）**：根據 DSH 與 Hermes 實機測得之跨 Harness 摩擦（`"None"` 字串正規化、`list_projects_and_tasks` 空陣列＋本地時區、`list_snapshots` 本地時間、常見類別別名寬容對應）完成一般化強化並重測基準＋雙 Harness 實機驗收。

*(以下將於每次修改並在 `test-mac` 重測取得原始 JSON 後逐筆填入實測數據與 Commit 編號。)*

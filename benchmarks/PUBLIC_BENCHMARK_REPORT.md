# TimeAgent 外部公開論文資料集驗證報告

> **100% 全量無抽樣重測（`main` `--exhaustive`）**：`macOS-27.2.1-arm64`｜Python `3.14.7`｜OR-Tools `9.15.6755`｜Workers `6`｜**`1082.36s`**（[public_benchmarks_full_100pct.json](file:///Users/wlk/timeagent/benchmarks/results/public_benchmarks_full_100pct.json)）  
> **Live LLM 端到端基準（NCUT A100 Relay `up/mistral-small-4`）**：`macOS-27.2.1-arm64`｜`temperature=0.0`｜**`834.59s`**（[public_llm_e2e_27b.json](file:///Users/wlk/timeagent/benchmarks/results/public_llm_e2e_27b.json)）  
> **歷史基線留存（`test-mac` 抽樣版）**：`macOS-27.2.1-arm64`｜Python `3.12.16`｜OR-Tools `9.15.6755`｜Commit `ebaed67`｜**`170.42s`**（[public_benchmarks_testmac.json](file:///Users/wlk/timeagent/benchmarks/results/public_benchmarks_testmac.json)）  
> **測試腳本**：[public_benchmarks.py](file:///Users/wlk/timeagent/benchmarks/public_benchmarks.py) ｜ [run_public_llm_e2e.py](file:///Users/wlk/timeagent/benchmarks/run_public_llm_e2e.py)

---

## 一、評測範圍、原始資料集總量與執行速度總覽（100% 無抽樣全量）

| 資料集 | 原始下載歸檔總量（Raw Archive Totals） | TimeAgent 實測範圍（Evaluated Scope） | 核心實測結果 | 求解延遲與運算預算 |
| :--- | :--- | :--- | :--- | :--- |
| **NATURAL PLAN** (`calendar_scheduling.json`) | 單檔 **`1,000`** 題會議排程（註：論文另含 `trip_planning` 1,600 題與 `meeting_planning` 1,000 題屬旅遊／空間路徑規劃，非行事曆範疇） | **全量 `1,000 / 1,000` 題**（`parse_rate = 1.000`） | Hard Feasibility **`1.000`** (`1000/1000`)<br>Preference **`1.000`** (`1000/1000`)<br>Exact Golden **`0.921`** (`921/1000`)<br>（對照內建 Gemini-1.5-Pro 5-shot：`0.599 / 0.582 / 0.489`） | `1,000` 次求解<br>`--exhaustive`：P50 `1.0ms` / P95 `3.0ms` / Mean `1.37ms`<br>單執行緒基線：P50 `0.0ms` / P95 `1.0ms` / Mean `0.12ms` |
| **PSPLIB** (`rcpsp-baterias-main.tar.gz`) | 壓縮檔共 **`960`** 份 `.dzn`（`480 j30` ＋ `480 j60`）＋ **`15`** 份 `.dat`（`10 j30` ＋ `5 j60`） | **100% 全量 `960 / 960` 份 `.dzn`**（`480 j30` ＋ `480 j60`，涵蓋全部 48+48 ProGen 群組）＋ **`15 / 15` `.dat` 交叉驗證**；單人 `capacity = 1` | **全排入 `1.0000`** (`960/960`)<br>**全前驅邊滿足 `1.0000`** (`960/960`)<br>**零重疊 / Guard `1.0000`** (`960/960`)<br>**雙次位元一致 `1.0000`** (`960/960`) | `1,920` 次求解（自適應 `det_budget`）<br>`j30`：P50 `547.0ms` / P95 `660.0ms`<br>`j60`：P50 `2280.0ms` / P95 `2655.05ms`<br>合併：P50 `1059.5ms` / P95 `2616.0ms` |
| **SCHEDBench** (`SCHEDBench-v1.jsonl`) | 全集 **`1,132` 筆**，跨 **6 大排程家族**：`RCPSP-SM` 400、`RCPSP-MM` 300、`JSPLib` 262、`NSPLib` 80、`INRC` 69、`ITC` 21 | **100% 全量 `400 / 400` 筆 `RCPSP-SM`**（`j30/j60/j90/j120` 各 100 筆，各 3 輪共 `1,200` 次求解） | 解析 **`1.0000`** (`400/400`)<br>**全排入且 DAG 合法 `0.9625`** (`385/400`)<br>**雙次決定性 `1.0000`** (`400/400`)<br>**Canonical Relabel `0.9800`** (`392/400`) | `1,200` 次求解（`<=30`：`0.20s`；`>30`：`min(2.40, 0.015*n)`）<br>`j30`: 85/100（P50 `833.5ms`）<br>`j60/j90/j120`: **各 100/100**（P50 `2204.5 / 3533.0 / 5684.5ms`） |

- **自適應決定性預算與執行速度**：
  - `solve_unified_schedule(...)` 支援 `deterministic_time_s`：對 `<= 30` 項任務維持 `0.20s`（確保內部 24 情境與 `j30` SHA256 100% 位元不變）；對 `> 30` 項大型 DAG 自動擴展為 `min(2.40, round(0.015 * n, 3))`（`j60 = 0.90s`、`j90 = 1.35s`、`j120 = 1.80s`），求解迴圈內維持 **0 次 LLM 自回歸推論呼叫**。
  - `--exhaustive` 使用 `ProcessPoolExecutor(workers=6)` 跨題平行求解（各 worker 內部仍強制 `num_search_workers=1`、`random_seed=42`），在 `1082.36s`（約 18 分鐘）內完成全部 `1,000 + 960×2 + 400×3 = 4,120` 次求解。

---

## 二、原始公開檔案來源與 SHA256 查核

| 資料集 | 來源 URL | 檔案大小 | SHA256 |
| :--- | :--- | :---: | :--- |
| **NATURAL PLAN** (`calendar_scheduling.json`) | `https://raw.githubusercontent.com/google-deepmind/natural-plan/main/data/calendar_scheduling.json` | `6,660,095 B` | `3f34ff275b22202e16f750560f39805860378ba30f4e15cd80cf37986bcd484d` |
| **PSPLIB** (`rcpsp-baterias-main.tar.gz`) | `https://codeload.github.com/Otavio-Novais/rcpsp-baterias/tar.gz/refs/heads/main` | `2,219,418 B` | `b1589eedcdf7cc42c1818a2b301133f07fa901e9b13310311dac34052d1c8305` |
| **SCHEDBench** (`SCHEDBench-v1.jsonl`) | `https://huggingface.co/datasets/SCHEDBench/SCHEDBench/resolve/main/SCHEDBench-v1.jsonl` | `31,529,587 B` | `c413f3c1c514decd46acbfd4b6706451c7cc58a39903264601ae64ceb50cfce2` |

---

## 三、Google DeepMind `NATURAL PLAN` — Calendar Scheduling（1,000 / 1,000 全量）

- **對應論文**：*NATURAL PLAN: Benchmarking LLMs on Natural Language Planning*（`arXiv:2406.04520`）
- **評測設定與方法誠實說明**：
  - 使用確定性正規解析器讀取 `calendar_scheduling.json` 之 `prompt_0shot` 最後一段 `TASK:`（**1,000 / 1,000 全部解析成功，`parse_rate = 1.000`**），將各參與者的既有會議與不可排時段轉成 SQLite 釘選事件，交由 TimeAgent 真實管線（`create_structured_wbs` + `solve_unified_schedule` + `Guard`）求解，再使用 DeepMind 官方 `_parse_response` 規範比對 `golden_plan`；同批對照資料集內建的 `Gemini-1.5-Pro 5-shot`（`pred_5shot_pro`）預測。
  - **範疇與公平性備註**：`NATURAL PLAN` 論文另包含 `trip_planning`（1,600 題）與 `meeting_planning`（1,000 題），二者屬於多城市旅遊與空間交通路線規劃，非 TimeAgent 鎖定的行事曆排程任務，故本基準全量評測與日曆直接對應的 `calendar_scheduling`（`1,000 / 1,000`）。本實驗檢驗「結構化約束進入 TimeAgent CP-SAT 核心後之精確度與延遲」，其中文字→結構轉換由確定性解析器完成（純端到端自然語言仍取決於宿主 LLM 的欄位萃取能力）。僅當題目明確要求「earliest availability」時設定對應最早可用結束線；其餘未限定偏好的題目依 TimeAgent 精力曲線擇優。

| 指標 (`n = 1,000`) | **TimeAgent Core (CP-SAT)** | Gemini-1.5-Pro (5-shot 內建基線) |
| :--- | :---: | :---: |
| **合法可行率（Hard Feasibility）** | **`1.000` (`1000 / 1000`)** | `0.599` (`599 / 1000`) |
| **偏好滿足率（Preference Satisfaction）** | **`1.000` (`1000 / 1000`)** | `0.582` (`582 / 1000`) |
| **完全符合官方解答（Exact Golden Match）** | **`0.921` (`921 / 1000`)** | `0.489` (`489 / 1000`) |
| **合法有效但因同等空檔擇優不同於 Golden** | `0.079` (`79 / 1000`) | `0.110` (`110 / 1000`) |
| **Guard 0 刪除護欄通過率** | `1.000` | — |
| **求解延遲（P50 / P95 / Max / Mean）** | `main`: `0.0ms` / `1.0ms` / `3.0ms` / **`0.12ms`**<br>`test-mac`: `0.0ms` / `1.0ms` / `3.0ms` / `0.33ms` | — |

- **人數與天數擴展性對照**（Gemini 1.5 Pro 在 5–6 人時可行率跌至 `0.47`/`0.41`，TimeAgent 全部維持 `1.000`）：
  - `num_people = 2 / 3 / 4 / 5 / 6 / 7`：TimeAgent 可行率皆 **`1.000`**（Exact Match `0.888 / 0.840 / 0.990 / 0.960 / 1.000 / 0.980`）；Gemini 1.5 Pro 可行率為 `0.686 / 0.740 / 0.510 / 0.470 / 0.410 / 0.430`。
  - `num_days = 1 / 2 / 3 / 4 / 5`：TimeAgent 可行率皆 **`1.000`**（Exact Match `0.9383 / 0.880 / 0.900 / 0.860 / 0.940`）；Gemini 1.5 Pro 可行率為 `0.5667 / 0.730 / 0.660 / 0.570 / 0.630`。
- **79 筆不同於 Golden 的原因**：100% 均為 `prefer_earliest = false` 的題目中，存在多個完全合法的替代時段，TimeAgent 依預設精力曲線避開午間低谷（如改排 `9:30–10:00` 而非 `14:30–15:00`），可行性與偏好滿足度均為 `100%`。

---

## 四、`PSPLIB` 全量 `960 / 960`（`480 j30 + 480 j60`）＋ `15/15 .dat` 基準

- **對應論文**：*Automated Priority Rule RCPSP*（`arXiv:2609.03754`）、*R-ConstraintBench*（`arXiv:2508.15204`）
- **100% 全量覆蓋與模型範圍說明**：
  - `rcpsp-baterias-main.tar.gz` 歸檔總計包含 **`960` 份 `.dzn`（`480 j30` ＋ `480 j60`）** 與 **`15` 份 `.dat`（`10 j30` ＋ `5 j60`）**。評測端完成 **`15 / 15` 同名 `.dat` 與 `.dzn` 交叉驗證**後，對 **全部 `960 / 960` 份 `.dzn`** 各求解兩次（共 **`1,920` 次求解**；`1 unit = 15m`、作息窗 `07:00–23:00`）。
  - **重要限制**：因 TimeAgent 面向個人單一行事曆排程（同一時間僅能執行 1 項任務，`capacity = 1`），本基準刻意不建模 PSPLIB 的多人／多機可再生資源上限（`R1..R4`），專門檢驗極複雜**多前置匯流 DAG（`depends_on_indices`）**與重試決定性。
- **實測結果（`multi_parent_engine_mode = "native"`，`--exhaustive`）**：
  - **`j30` 全量（`n = 480`，`960` 次求解）**：全排入 **`1.0000` (`480/480`)**、全前驅邊滿足 **`1.0000`**、零重疊 / Guard **`1.0000`**、雙次位元一致 **`1.0000`**；工作完工比 `5.5407`（P50 `5.67`）；延遲 `p50 = 547.0ms` / `p95 = 660.0ms` / `mean = 554.79ms`。
  - **`j60` 全量（`n = 480`，`960` 次求解）**：全排入 **`1.0000` (`480/480`)**、全前驅邊滿足 **`1.0000`**、零重疊 / Guard **`1.0000`**、雙次位元一致 **`1.0000`**；工作完工比 `6.7509`（P50 `6.78`）；延遲 `p50 = 2280.0ms` / `p95 = 2655.05ms` / `mean = 2248.44ms`（受惠於自適應 `det_budget = 0.90s`）。
  - **合併總計（`n = 960`，`1,920` 次求解）**：全排入 **`1.0000` (`960/960`)**、全前驅邊滿足 **`1.0000`**、零重疊 / Guard **`1.0000`**、雙次位元一致 **`1.0000`**；合併延遲 `p50 = 1059.5ms` / `p95 = 2616.0ms` / `mean = 1401.61ms`。

---

## 五、`SCHEDBench`（`arXiv:2608.00991`）`RCPSP-SM` 100% 全量 `400 / 400` 求解實測

- **資料結構發現與誠實備註**：
  - 公開 `SCHEDBench-v1.jsonl` 全集共含 **`1,132` 筆實例，橫跨 6 大排程問題家族**：`RCPSP-SM`（400）、`RCPSP-MM`（300，多模式）、`JSPLib`（262，零工車間）、`NSPLib`（80，護理人員排班）、`INRC`（69，國際護理排班競賽）、`ITC`（21，大學排課）。
  - 本評測針對與專案單模式相依最直接對應之全部 **`400 / 400` 筆 `RCPSP-SM`** 實例（`j30/j60/j90/j120` 各 100 筆，`multi_variant_group_count = 0`）執行 **100% 全量 3 輪求解**（`r_orig_1`、`r_orig_2`、`r_canon`，共 **`1,200` 次求解**；同樣跳過多資源向量，只保留任務工時與前驅 DAG）。
- **分規模與總體實測結果（`--exhaustive`）**：
  - **全 400 筆總體（`n = 400`，`1,200` 次求解）**：解析 **`1.0000` (`400/400`)**、全排入且 DAG 合法 **`0.9625` (`385/400`)**、零重疊 **`1.0000` (`400/400`)**、雙次重跑決定性 **`1.0000` (`400/400`)**、Canonical Relabel 不變性 **`0.9800` (`392/400`)**；延遲 `p50 = 2686.0ms` / `p95 = 6109.35ms` / `mean = 3078.84ms`。
  - **`j30` (`n = 100`, `det_budget = 0.20s`)**：全排入 **`0.8500` (`85/100`)**、雙次決定性 **`1.0000`**、Canonical Relabel **`1.0000` (`100/100`)**、P50 `833.5ms` / P95 `951.05ms`（15 題受限於 `0.20s` 決定性預算與 18 天搜尋空間未排滿）。
  - **`j60` (`n = 100`, `det_budget = 0.90s`)**：全排入 **`1.0000` (`100/100`)**、雙次決定性 **`1.0000`**、Canonical Relabel **`0.9800` (`98/100`)**、P50 `2204.5ms` / P95 `2515.55ms`。
  - **`j90` (`n = 100`, `det_budget = 1.35s`)**：全排入 **`1.0000` (`100/100`)**、雙次決定性 **`1.0000`**、Canonical Relabel **`0.9900` (`99/100`)**、P50 `3533.0ms` / P95 `4354.10ms`。
  - **`j120` (`n = 100`, `det_budget = 1.80s`)**：全排入 **`1.0000` (`100/100`)**、雙次決定性 **`1.0000`**、Canonical Relabel **`0.9500` (`95/100`)**、P50 `5684.5ms` / P95 `6678.25ms`。

---

## 六、Live LLM 端到端自然語言 → TimeAgent MCP/CP-SAT vs. 純 LLM 直排對照（`public_llm_e2e_27b.json`）

- **測試腳本與設定**：[run_public_llm_e2e.py](file:///Users/wlk/timeagent/benchmarks/run_public_llm_e2e.py)，針對公開 HTTPS OpenAI 相容端點 `https://mm.ncut.edu.tw/api/v1`（`up/mistral-small-4`，`temperature = 0.0`，**LLM → CP-SAT 路徑全程零正規解析器**，加設 2s 間隔與 8 次重試後 **HTTP 429 錯誤數 = 0**，總耗時 `834.59s`）。
- **Suite 1：`NATURAL PLAN` Calendar Scheduling（分層抽取 `n = 60`，`num_people = 2..7` 各 10 題）**：
  - `pred_5shot_pro`（資料集內建基線）：Hard Feasibility **`0.6000` (`36/60`)**、Preference **`0.6000` (`36/60`)**、Exact Golden **`0.5333` (`32/60`)**。
  - `pure_local_27b_direct`（純 LLM 直接由 `prompt_0shot` 輸出時段）：Parse `0.9833 (59/60)`、Hard Feasibility **`0.4833` (`29/60`)**、Preference **`0.3833` (`23/60`)**、Exact Golden **`0.3333` (`20/60`)**（`p50 = 541.05ms`）。
  - `timeagent_27b_mcp_cpsat`（LLM JSON Schema 抽取欄位 → 隔離 DB + `create_structured_wbs` + `solve_unified_schedule` + `Guard`）：JSON 合法率 **`1.0000` (`60/60`)**、Guard 通過率 **`0.9667` (`58/60`)**、Hard Feasibility **`0.8333` (`50/60`)**、Preference **`0.7833` (`47/60`)**、Exact Golden **`0.7333` (`44/60`)**（相較純 LLM 直排大幅提升 **`+35.0%` 可行率與 `+40.0%` Exact Match**；`extract p50 = 3318.3ms`、`solve p50 = 1.0ms`）。
- **Suite 2：`SCHEDBench` `RCPSP-SM` 自然語言（`n = 24`，涵蓋 24 種 `j30` 句型模板）**：
  - `pure_local_27b_direct`：JSON 合法 `24/24`，但 `all_scheduled = 0.4583 (11/24)`、**前驅相依合法率 `0.0000` (`0/24`)**、**零重疊率 `0.0000` (`0/24`)**。
  - `timeagent_27b_mcp_cpsat`：JSON 合法 `24/24`，但未經 few-shot／確定性解析器輔助下，LLM 自長篇自然語言模板萃取 30 節點 DAG 邊之 `dag_extraction_accuracy = 0.0000 (0/24)`、`guard_pass_rate = 0/24`（下層求解器如實拒絕／未幻覺硬排，印證長篇工業排程仍需結構化前處理或分段互動確認）。

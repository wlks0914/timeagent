# TimeAgent 外部公開論文資料集驗證報告

> **最新全量下載重測（`main`）**：`macOS-27.2.1-arm64`｜Python `3.12.13`｜OR-Tools `9.15.6755`｜Commit `d5efe8e`｜**`125.79s`**（自官方 URL 全數重新下載並通過 SHA256 驗證後求解）  
> **歷史基線留存（`test-mac`）**：`macOS-27.2-arm64`｜Python `3.12.16`｜OR-Tools `9.15.6755`｜Commit `ebaed67`｜**`170.42s`**（[public_benchmarks_testmac.json](file:///Users/wlk/timeagent/benchmarks/results/public_benchmarks_testmac.json)）  
> **測試腳本**：[public_benchmarks.py](file:///Users/wlk/timeagent/benchmarks/public_benchmarks.py)

---

## 一、評測範圍、原始資料集總量與執行速度總覽

| 資料集 | 原始下載歸檔總量（Raw Archive Totals） | TimeAgent 實測範圍（Evaluated Scope） | 核心實測結果 | 求解延遲與運算預算 |
| :--- | :--- | :--- | :--- | :--- |
| **NATURAL PLAN** (`calendar_scheduling.json`) | 單檔 **`1,000`** 題會議排程（註：論文另含 `trip_planning` 1,600 題與 `meeting_planning` 1,000 題屬旅遊／空間路徑規劃，非行事曆範疇） | **全量 `1,000 / 1,000` 題**（`parse_rate = 1.000`） | Hard Feasibility **`1.000`** (`1000/1000`)<br>Preference **`1.000`** (`1000/1000`)<br>Exact Golden **`0.921`** (`921/1000`)<br>（對照內建 Gemini-1.5-Pro 5-shot：`0.599 / 0.582 / 0.489`） | `1,000` 次求解<br>`main`：P50 `0.0ms` / P95 `1.0ms` / Mean **`0.12ms`**<br>`test-mac`：P50 `0.0ms` / P95 `1.0ms` / Mean `0.33ms` |
| **PSPLIB** (`rcpsp-baterias-main.tar.gz`) | 壓縮檔共 **`960`** 份 `.dzn`（`480 j30` ＋ `480 j60`）＋ **`15`** 份 `.dat`（`10 j30` ＋ `5 j60`） | 分層抽樣 **`60` 組 `j30` 30 任務 DAG**（全部 `10` `.dat` ＋ 涵蓋全部 `48` ProGen 群組之 `50` `.dzn`，交叉核對 `10/10` 一致）；單人 `capacity = 1` | `30/30` 排入 **`1.000`** (`60/60`)<br>全前驅邊滿足 **`1.000`** (`60/60`)<br>零重疊 / Guard **`1.000`** (`60/60`)<br>雙次位元一致 **`1.000`** (`60/60`) | `120` 次求解<br>`main`：P50 `349.5ms` / P95 `422.2ms` / Mean `359.65ms`<br>`test-mac`：P50 `524.0ms` / P95 `633.8ms` / Mean `531.27ms` |
| **SCHEDBench** (`SCHEDBench-v1.jsonl`) | 全集 **`1,132` 筆**，跨 **6 大排程家族**：`RCPSP-SM` 400、`RCPSP-MM` 300、`JSPLib` 262、`NSPLib` 80、`INRC` 69、`ITC` 21 | 解析全集 **`400 / 400` 筆 `RCPSP-SM`**（`j30/j60/j90/j120` × 100）；分層抽樣求解 **`50` 筆 `j30`**（共 `150` 次求解） | `400` 筆解析 **`1.000`** (`400/400`)<br>雙次決定性 **`1.000`** (`50/50`)<br>Canonical Relabel **`1.000`** (`50/50`)<br>全排入且 DAG 合法 **`0.84`** (`42/50`) | `150` 次求解（`max_deterministic_time = 0.20s`）<br>`main`：P50 `477.5ms` / P95 `624.0ms` / Mean `477.31ms`<br>`test-mac`：P50 `697.0ms` / P95 `730.4ms` / Mean `654.97ms` |

- **為何全套三資料集僅需約 2–3 分鐘（`125.79s` @ `main` / `170.42s` @ `test-mac`）？**
  - 本基準驗證「結構化約束進入 TimeAgent 確定性核心後的精確度、DAG 相依與位元決定性」，前置文字→約束由**確定性正規／結構化解析器**完成，直接送入 **C++ Google OR-Tools CP-SAT** 求解器（單次求解鎖定 `max_deterministic_time = 0.20s`、`num_search_workers = 1`），**求解迴圈內完全沒有 LLM 自回歸推論呼叫（0 LLM inference calls）**。
  - 相較之下，純 LLM 論文實測需逐題由語言模型自回歸生成數百至數千個 Token（每題動輒數秒以上），而 TimeAgent 將語意解析留給前端對話層，核心排程本身於毫秒級完成。
- **跨環境重測一致性**：`main @ d5efe8e` 從官方來源重新下載全部三個原始檔並通過 SHA256 查核後，在 `125.79s` 內完成全部 `1,000 + 60×2 + 50×3 = 1,270` 次求解與 `400` 筆解析；所有正確率、可行率、位元一致率與不變性指標與先前 `test-mac @ ebaed67`（`170.42s`）**100% 完全相同**。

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

## 四、`PSPLIB j30` 標準 RCPSP 多前置 DAG 基準（自 `960 .dzn + 15 .dat` 分層抽樣 60 題 `j30`）

- **對應論文**：*Automated Priority Rule RCPSP*（`arXiv:2609.03754`）、*R-ConstraintBench*（`arXiv:2508.15204`）
- **抽樣與模型範圍說明**：
  - `rcpsp-baterias-main.tar.gz` 歸檔總計包含 `960` 份 `.dzn`（`480 j30` ＋ `480 j60`）與 `15` 份 `.dat`（`10 j30` ＋ `5 j60`）。評測端交叉驗證 `10/10` 組同名 `.dat` 與 `.dzn` 完全一致後，依確定性分層規則選出全部 `10` 組 `ampl/data/j30*.dat`＋涵蓋全部 `48` 個 ProGen 群組之 `50` 組 `rko/Instances/RCPSP/j30/*.dzn`＝共 **60 組獨立 `j30`（30 任務）高複雜度 DAG**（`1 unit = 15m`、18 天 `07:00–23:00` 行事曆）。
  - **重要限制**：因 TimeAgent 面向個人單一行事曆排程（同一時間僅能執行 1 項任務，`capacity = 1`），本基準刻意不建模 PSPLIB 的多人／多機可再生資源上限（`R1..R4`），專門檢驗極複雜**多前置匯流 DAG（`depends_on_indices`）**與重試決定性。
- **實測結果（`multi_parent_engine_mode = "native"`）**：
  - **30/30 任務全數排入率**：**`1.000` (`60 / 60`)**
  - **全部前驅 DAG 邊嚴格滿足率 (`start(v) >= end(u)`)**：**`1.000` (`60 / 60`)**
  - **區間 0 重疊／Guard 通過率**：**`1.000` (`60 / 60`)**
  - **雙次重跑位元完全一致率（Two-run Bit Identical）**：**`1.000` (`60 / 60`)**
  - **工作完工時間／平行關鍵路徑理論下界平均比值**：`5.6819`（P50 比值 `5.73`；單人純總工時／平行下界理論極限為 `3.2554`）
  - **求解延遲 (`120` 次求解)**：
    - `main @ d5efe8e`：`p50 = 349.5ms`、`p95 = 422.2ms`、`max = 446.0ms`、`mean = 359.65ms`。
    - `test-mac @ ebaed67`（歷史基線）：`p50 = 524.0ms`、`p95 = 633.8ms`、`max = 669.0ms`、`mean = 531.27ms`。

---

## 五、`SCHEDBench`（`arXiv:2608.00991`）全集 1,132 筆家族拆解與 400 筆解析／50 筆不變性實測

- **資料結構發現與誠實備註**：
  - 公開 `SCHEDBench-v1.jsonl` 全集共含 **`1,132` 筆實例，橫跨 6 大排程問題家族**：`RCPSP-SM`（400）、`RCPSP-MM`（300，多模式）、`JSPLib`（262，零工車間）、`NSPLib`（80，護理人員排班）、`INRC`（69，國際護理排班競賽）、`ITC`（21，大學排課）。
  - 本評測針對與專案單模式相依最直接對應之全部 **`400` 筆 `RCPSP-SM`** 實例（`j30/j60/j90/j120` 各 100 筆）檢驗完整解析覆蓋率；檢查發現其 `source_instance` 各自獨立（`multi_variant_group_count = 0`），因此依規範回報 **`400 / 400` 全數解析覆蓋率**＋針對分層抽取的 **`50` 筆 `j30` 實例**執行 3 輪（`150` 次求解）之雙次決定性與「重命名＋亂序重編碼（Canonical Relabel）」不變性驗證（同樣跳過多資源向量，只保留任務工時與前驅 DAG）。
- **實測結果**：
  - **全 400 筆 `RCPSP-SM` 多模板句型解析成功率**：**`1.000` (`400 / 400`)**
  - **雙次重跑決定性完全一致率**：**`1.000` (`50 / 50`)**
  - **標準化重命名＋順序打亂後排程完全一致率（Canonical Relabel Invariance）**：**`1.000` (`50 / 50`)**
  - **50 題全排入且 DAG 全合法比率**：**`0.84` (`42 / 50`)**（備註：8 題未全部排滿 30 任務，與目前對 30 任務 18 天搜尋空間施加 `max_deterministic_time = 0.20` 運算預算有關；此處如實保留原始比率 `42/50`）
  - **求解延遲 (`150` 次求解)**：
    - `main @ d5efe8e`：`p50 = 477.5ms`、`p95 = 624.0ms`、`max = 716.0ms`、`mean = 477.31ms`。
    - `test-mac @ ebaed67`（歷史基線）：`p50 = 697.0ms`、`p95 = 730.4ms`、`max = 862.0ms`、`mean = 654.97ms`。

# 透過大型語言模型增強決策支援之干擾感知閉環動態重排框架

- **英文原題**：*Disturbance-Aware Closed-Loop Rescheduling for Airport Ground Operations Via LLM-Enhanced Decision Support*
- **作者**：JiaXin Guo, HongWei Guo, BingQian Li, YanLiu Huang, Can Zhu, YuanHang Zou（北京理工大學機械與車輛學院）
- **出處／年份**：*2026 6th International Conference on Artificial Intelligence and Industrial Technology Applications (AIITA 2026)*（IEEE 2026）
- **DOI / 連結**：`10.1109/AIITA69518.2026.11567235`（NCUE Jumper 入藏號：`edseee.11567235`；IEEE 閉源會議論文，已由 Jumper 擷取完整書目與摘要）

---

## 一、完整摘要繁體中文翻譯

複雜作業環境下的排程（如機場地面保障作業）由於任務、多類資源與空間移動限制之間存在高度耦合，且頻繁面臨各種外部突發干擾（frequent disruptions），一直是排程領域的重大挑戰。傳統方法要麼假設環境完全確定不變，要麼在遭遇干擾時依賴全局重新求解（full rescheduling），這不僅帶來高昂的計算開銷，更導致**排程穩定性極差（poor schedule stability）**。

為解決上述問題，本文提出一套**干擾感知閉環重排框架（Disturbance-Aware Closed-Loop Rescheduling Framework）**，將「**外部干擾感知（disturbance perception）**」、「**影響等級評估（impact evaluation）**」與「**自適應重排（adaptive scheduling）**」整合為一體：
1. **選擇性重排機制（Selective Rescheduling Mechanism）**：先對外部突發干擾進行影響等級分類；
2. **部分排程凍結策略（Partial Schedule Freezing Strategy）**：結合滑動時間窗機制（time-window scheme），**凍結未受影響或已進入鎖定窗的任務**，將重排調整範圍嚴格限制在必要的局部時間窗內；
3. **LLM 語意介面（LLM as a Semantic Interface）**：引入大型語言模型，將非結構化的現場突發狀況描述（unstructured disturbance information）轉譯為排程器可讀取的結構化參數輸入；
4. **確定性排程求解與閉環驗證**：在結構化干擾參數與凍結約束下快速產生可行重排方案。

實驗結果證明，本閉環框架能有效化解突發衝突，並在顯著提升運算效率的同時產出**高度穩定、低擾動的重排計畫（stable rescheduling plans）**。

---

## 二、核心方法：外部干擾語意轉譯 ＋ 部分排程凍結（Partial Schedule Freezing）

1. **三階段閉環管線（Perceive → Evaluate/Freeze → Reschedule）**：
   - **Perceive（感知與結構化）**：將外部天氣惡化、交通延誤或人員臨時變動轉成結構化延遲分鐘數或容量縮減參數。
   - **Evaluate & Freeze（影響評估與凍結）**：已開始任務（`start_at <= now`）、已釘選任務（`pinned`）以及距離現在過近或不受波及的區間直接凍結為固定常數。
   - **Reschedule（滑動時間窗求解）**：僅在 `horizon_days` 時間窗內對受波及之可移動任務求解。

---

## 三、關鍵實驗結論

- **「部分排程凍結（Partial Freezing）＋ 時間窗限制（Rolling Horizon）」能同時大幅縮減求解空間並提升排程穩定度**，避免一處小延誤牽動整週行程大洗牌。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **與 TimeAgent 的「5 步驟確定性管線（`time-assistant-pipeline`）」與滑動視窗凍結設計高度吻合**：
  - 對照 TimeAgent [pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py#L190-L242)：
    1. **滑動時間窗（Time-Window Scheme）**：`horizon_days = 3`；
    2. **部分排程凍結（Partial Schedule Freezing）**：`is_locked(ev, categories) or ev.id in started_ids` 直接轉為 `FixedSizeIntervalVar` 凍結不動；
    3. **外部干擾感知閉環**：`context_sync` 同步天氣／路況／生理疲勞 $\rightarrow$ 轉為結構化緩衝 `buffers` 與 `recovery_break_minutes` $\rightarrow$ 觸發 CP-SAT 閉環重排。
  - 引用本文可作為 TimeAgent「外部突發干擾感知 ＋ 局部凍結滑動視窗重排」的直接文獻依據。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

# 透過大型語言模型增強決策支援之干擾感知閉環動態重排框架（Disturbance-Aware Closed-Loop Rescheduling for Airport Ground Operations via LLM-Enhanced Decision Support）

**作者：** JiaXin Guo、HongWei Guo\*、BingQian Li、YanLiu Huang、Can Zhu、YuanHang Zou  
**機構：** 北京理工大學機械與車輛學院（The School of Mechanical Engineering, Beijing Institute of Technology），中國北京  
**聯絡信箱：** `gjx18519195842@163.com`、`*guohongwei@bit.edu.cn`、`li_bingqian1212@163.com`、`huang_yl_work@163.com`、`bitzhucan@126.com`、`3120240447@bit.edu.cn`

---

## 摘要（Abstract）

由於航空器、資源與空間限制之間存在高度耦合，加上頻繁發生的突發干擾，機場地面作業排程極具挑戰性。傳統方法要麼假設確定性環境，要麼依賴全局重排，導致高昂的計算成本與較差的排程穩定性。為解決上述問題，本文提出一套結合干擾感知、影響評估與自適應排程的干擾感知閉環重排框架。我們開發了一種選擇性重排機制，依據影響等級對干擾進行分類；同時設計了部分排程凍結策略，保留未受影響的任務，並將調整範圍限制在時間窗架構之內。此外，本文引入大型語言模型（LLM）作為語意介面，將非結構化的干擾資訊轉換為排程器可用的結構化輸入，並結合階層式啟發式排程方法與模擬技術，以高效產出可行解。實驗結果顯示，所提出的框架能有效化解衝突，並在提升計算效率的同時產生穩定的重排計畫，為動態環境下的機場地面作業提供了一套實用且具可擴展性的解決方案。

**關鍵字（Keywords）：** 機場地面作業（Airport ground operations）；動態排程（dynamic scheduling）；干擾感知重排（disturbance-aware rescheduling）；大型語言模型（large language model）；決策支援系統（decision support system）

---

## I. 緒論（INTRODUCTION）

機場地面作業排程對現代航空系統的效率與安全至關重要 [1]。隨著航空交通需求持續攀升及機場基礎設施日趨複雜，諸如滑行、機位分配與地面勤務作業等地面處理流程已呈現高度相互依賴與資源受限的特性 [2]。因此，高效排程對於縮短過站週轉時間與維持系統效能不可或缺。

然而，機場作業本質上具有高度動態性，且經常受到設備故障、機位不可用及突發延誤等事件干擾。這些干擾會在任務與資源之間傳播擴散，對原始排程產生連鎖效應 [3]。因此，在不確定性下進行自適應排程仍是一項重大挑戰。

現有方法大致可分為靜態方法與動態方法兩類。靜態方法假設確定性條件而缺乏適應能力 [4]；動態方法雖透過重排提升彈性，但仍面臨關鍵限制 [5]。特別是大多數方法無論干擾範圍大小，皆依賴全局重排，導致計算成本高昂且排程穩定性下降 [6]。此外，這些方法往往缺乏解讀複雜或非結構化干擾資訊的能力。

為解決上述問題，本文針對機場地面作業提出一套干擾感知閉環重排框架。該框架將干擾感知、影響評估與排程最佳化整合為單一流程。我們設計了選擇性重排機制以分類干擾影響並避免不必要的全局更新，同時採用部分排程凍結策略保留未受影響任務並限制調整範圍。此外，引入大型語言模型（LLM）作為語意介面，將非結構化干擾描述轉換為供最佳化使用的結構化輸入 [7]。這些元件共同實現了高效、穩定且具可擴展性的即時排程 [8]。

本文的主要貢獻包括：（1）一套干擾感知閉環框架；（2）一套影響驅動的選擇性重排機制；（3）一種部分排程凍結策略；以及（4）一個基於 LLM 的語意介面。

---

## II. 問題定義（PROBLEM DEFINITION）

本研究探討有限規劃時域內之機場地面勤務作業排程問題。系統由航空器、勤務任務及共享資源（例如機位、跑道與移動勤務車輛）組成。每架航空器皆須依序執行進場、地面勤務、可能之轉位及離場等作業，並受限於前置順序、資源容量與空間衝突約束。目標為產生一個可行排程，以最小化整體完工時間。

### A. 數學公式化（Mathematical Formulation）

令 $I$ 表示航空器集合，$J$ 表示任務集合。子集合 $L \subseteq J$ 代表必須持續支援相依作業的長工期任務。每個任務 $j \in J$ 皆具有處理時間 $p_{i,j}$、所需資源類型 $\text{ResType}(j)$ 及前置相依集合 $\text{Dep}(j)$。針對每架航空器 $i \in I$ 與任務 $j \in J$，決策變數包括任務開始時間 $t^{\text{start}}_{i,j}$ 與完工時間 $t^{\text{end}}_{i,j}$。

此排程問題的數學規劃如下：

**目標函數（Objective）：**

$$
\min C_{\max} = \min \left( \max_{i \in I} t^{\text{end}}_{i,\text{last}} \right) \tag{1}
$$

**約束條件（Constraints）：**

$$
t^{\text{start}}_{i,j_2} \ge t^{\text{end}}_{i,j_1}, \quad \forall i \in I, \; j_2 \in \text{Dep}(j_1) \tag{2}
$$

$$
\sum_{i,j : \text{ResType}(j) = r} \mathbf{1}\left( t \in [t^{\text{start}}_{i,j}, t^{\text{end}}_{i,j}) \right) \le C_r, \quad \forall r, \; \forall t \tag{3}
$$

$$
[t^{\text{start}}_{e,i}, t^{\text{end}}_{e,i}] \cap [t^{\text{start}}_{e,k}, t^{\text{end}}_{e,k}] = \emptyset, \quad \forall e, \; i \neq k \tag{4}
$$

$$
t^{\text{start}}_{i,L} \le t^{\text{start}}_{i,A}, \quad t^{\text{end}}_{i,L} \ge t^{\text{end}}_{i,A}, \quad \forall A \in \text{Dep}(L) \tag{5}
$$

### B. 模型說明（Model Description）

目標函數 (1) 旨在最小化所有航空器作業的總完工時間（makespan）。約束 (2) 強制執行每架航空器內部的任務前置順序關係。約束 (3) 確保資源使用量不超過其容量上限 $C_r$。約束 (4) 透過防止衝突資源的重疊使用來建構空間與作業衝突模型，其中 $e$ 代表受此類衝突限制的資源（例如移動車輛或共享作業空間）。約束 (5) 刻畫必須持續覆蓋其相依作業的長工期任務；此處 $l$（即公式中的 $L$）代表集合 $L$ 中的特定長工期任務，而 $A$ 為相依於 $l$ 的任務。

相較於經典零工式排程（job-shop scheduling），本模型納入了空間衝突與長工期任務相依性，使任務與資源之間呈現更強的耦合關係。

### C. 擴展作業約束（Extended Operational Constraints）

為更貼近真實機場運作情境，本模型以抽象化方式納入了數項實務約束：

- **干涉約束（Interference constraints）：** 機位、跑道與關鍵作業區域之間的安全隔離間隔。
- **轉位約束（Transfer constraints）：** 當航空器進行機位轉移後，部分勤務任務可能需要重新初始化。
- **批次約束（Batch constraints）：** 航空器的進場與離場遵循以批次為單位的協同運作模式。
- **條件式任務（Conditional tasks）：** 特定作業（例如加油）可能依據航空器狀態而略過或調整。
- **完整性約束（Completeness constraints）：** 每架航空器必須完成所有必要勤務任務（條件式任務於未啟用時視為已完成）。

這些約束提升了系統異質性，同時仍能與統一的排程數學公式相容。

### D. 問題特性（Problem Characteristics）

由此建構的問題是一個包含前置順序、資源競爭、空間衝突與長工期相依性的強耦合排程問題。與標準零工式排程相比，批次協同與條件式任務執行等額外特性進一步提高了複雜度。

此外，真實世界的干擾可能使部分既有排程失效，從而必須進行自適應重排。這正是下一節提出干擾感知框架的動機。

---

## III. 干擾感知重排框架（DISTURBANCE-AWARE RESCHEDULING FRAMEWORK）

為因應動態且不確定的環境，本文提出一套干擾感知閉環重排框架。該框架整合了干擾感知、影響評估與自適應排程。其採用選擇性重排機制，僅於必要時觸發更新並將變更限制於受影響的元件，藉此提升效率與穩定性。

圖 1 說明了此框架的整體架構。

![圖 1](./images/DisturbanceAware_Rescheduling_AIITA2026/fig_1.png)

**圖 1：** 干擾感知重排框架之閉環架構（Closed-loop architecture of the disturbance-aware rescheduling framework）。

### A. 基於 LLM 的干擾解析（LLM-based Disturbance Parsing）

在實務機場作業中，干擾事件通常以自然語言描述。為實現自動化處理，本文引入大型語言模型（LLM）作為語意介面。在本研究中，該 LLM 採用在領域專屬作業資料上微調的 Qwen-32B 模型。

當給定一段干擾描述時，LLM 會萃取出結構化資訊，包含干擾類型、受影響實體以及時間窗。例如，諸如「08:35, stands 10–15 are unavailable for 30 minutes」（08:35，10 至 15 號機位不可用 30 分鐘）的輸入，可被轉換為指定受影響機位與對應時間區間的結構化資料。此結構化表示法將作為後續分析的輸入。

### B. 排程感知影響評估（Schedule-Aware Impact Assessment）

依據萃取出的干擾資訊，框架會評估其對當前排程的影響。干擾事件被分類為以下三種類別：

- **無影響（Non-impact）：** 與已排定作業無時間重疊，無需採取任何行動。
- **局部影響（Local-impact）：** 影響部分任務或資源子集，需要進行局部重排。
- **全局影響（Global-impact）：** 使某架航空器的整體作業計畫失效，必須進行強制重排。

此分類機制實現了選擇性重排，避免了不必要的全局更新。

### C. 受影響區域定義（Affected Region Definition）

受影響區域定義了部分排程凍結策略的重排範圍。令 $t_e$ 為干擾生效時間，時間窗 $W = [t_e, t_e + \Delta t]$ 控制直接的時間影響範圍。若任務 $j$ 的執行區間與 $W$ 重疊，即滿足

$$
[t^{\text{start}}_j, t^{\text{end}}_j] \cap W \neq \emptyset
$$

則任務 $j$ 在時間上受影響。

干擾亦可能透過任務相依關係向外傳播。在設定傳播深度上限 $k$ 的情況下，若某個任務可從任何時間上受影響的任務在 $k$ 步相依關係內抵達，則該任務在結構上受影響。受影響任務集合定義為：

$$
A = \{ j \mid \text{overlap}(j, W) \lor \text{dep}(j, k) \} \tag{6}
$$

集合 $A$ 以外的任務維持凍結不動；集合 $A$ 內的任務則進行重排。已執行完畢或發生於干擾前的任務預設予以固定。為避免在長距離傳播情境下凍結過於嚴格，必要時可有選擇地釋放 $A$ 以外的任務以解決不可行性或提升最佳性，從而在維持穩定性的同時增強彈性。

### D. 重排組態生成（Configuration Generation for Rescheduling）

針對被分類為局部影響或全局影響的干擾，LLM 會為排程模組生成結構化組態資料，包含干擾時間窗、受影響的資源與航空器，以及將任務劃分為未受影響子集與受影響子集的分類結果。

基於此資訊，系統套用部分排程凍結策略：保留已完成與未受影響的任務，僅在干擾時間窗內重排受衝擊的任務。

整個框架形成了一個連結干擾理解、影響評估與重排決策的閉環流程。

---

## IV. 排程模型與求解方法（SCHEDULING MODEL AND SOLUTION METHOD）

第 2 節所定義的排程問題屬於高度受限的組合最佳化問題，同時包含前置順序、資源限制與時空衝突。由於其複雜度與即時性需求，精確演算法在實務上不可行。因此，本文採用結合模擬的階層式啟發式方法，以高效生成可行解。

### A. 階層式排程框架（Hierarchical Scheduling Framework）

所提出的求解方法採用階層式結構，將整體排程問題分解為易於管理的子問題。

在上層，航空器依據其進場模式編組為多個批次。此層級決定了作業的時間結構，並確保符合批次層級約束。

在下層，每個批次內的航空器透過啟發式規則排序以建構初始勤務順序。基於此順序，透過模擬驅動流程動態分配資源並強制執行所有作業約束，從而生成可行排程。

整體架構如圖 2 所示。此設計提升了可擴展性，並能有效處理大規模實例。

![圖 2](./images/DisturbanceAware_Rescheduling_AIITA2026/fig_2.png)

**圖 2：** 機場地面作業之階層式排程架構（Hierarchical scheduling architecture for airport ground operations）。圖中包含輸入模組（航空器、資源、約束條件）、階層式排程方法（第一層：批次層級排程；第二層：序列建構 `SRT/ERT/MTC`；第三層：事件驅動模擬與資源配置及約束檢查）以及輸出模組（排程結果）。

### B. 與動態重排之整合（Integration with Dynamic Rescheduling）

所設計的求解器可無縫整合至第 3 節介紹的動態重排框架中。當干擾發生時，系統會針對受影響的時間範圍重建排程問題，並套用相同的階層式求解流程以產生更新後的排程。

憑藉其模組化結構，求解器能高效處理僅涉及部分航空器與資源的局部重排任務。此特性對於支援部分排程凍結策略及確保對動態干擾做出快速回應至關重要。

---

## V. 實驗（EXPERIMENTS）

我們在虛擬機場環境中進行模擬實驗，以評估所提出框架在動態干擾下的表現。航空器分多批次進場並經歷完整的勤務流程（機位分配、地面作業、離場）。實驗目標在於驗證系統的可行性、強健性與適應能力。

### A. 排程模型之強健性（Robustness of the Scheduling Model）

我們在兩種具代表性的干擾情境下（不啟動重排）評估基準模型的強健性：（i）多機位故障（多座機位於某時間區間內不可用）；（ii）航空器故障（增加額外維修任務）。表 I 顯示模型在所有測試干擾下皆能維持可行性。相較於無干擾基準（482.36 分鐘），多機位故障僅適度增加總完工時間（496.09 分鐘），而航空器故障僅造成微幅變動（483.92 分鐘）。由此可見，基準模型具備內在強健性，能在無需全局重排的情況下吸收中度干擾，進而支持採用選擇性重排的合理性。

**表 I：** 無重排情況下不同干擾情境之總完工時間（TOTAL COMPLETION TIME UNDER DIFFERENT DISTURBANCE SCENARIOS WITHOUT RESCHEDULING）

| 干擾情境（Disturbance Scenario） | 總完工時間（min） |
| :--- | ---: |
| 無干擾（No disturbance） | 482.36 |
| 多機位故障（Multi stand fault） | 496.09 |
| 航空器故障（Aircraft fault） | 483.92 |

### B. 干擾感知重排效能（Performance of Disturbance-Aware Rescheduling）

在具代表性的多機位故障情境中，框架完成干擾解析與影響評估後觸發選擇性重排。如表 II 所示，更新後的排程在保留未受影響作業的同時滿足所有約束。相較於全局重排，所提出的方法減少了不必要的修改並維持高度穩定性。

### C. 計算時間與可擴展性（Computation time and scalability）

我們透過調整批次數量與每批航空器數目，在四個情境下評估可擴展性：S1（5×12）、S2（5×24）、S3（10×12）、S4（10×24）。如表 II 所示，平均回應時間（包含解析、影響評估與最佳化）從 S1 的 0.842 秒增加至 S4 的 4.898 秒。比較 S2（1.759 秒）與 S3（2.094 秒）可知，由於相依鏈較長，增加批次數量所帶來的額外開銷略高於擴大單批規模。儘管時間隨規模成長，即使在最大規模情境（240 架航空器）下回應時間仍處於可接受範圍，證實階層式分解與選擇性重排能有效擴展應用於機場地面作業。

**表 II：** 不同批次與機隊規模下之平均回應時間（AVERAGE RESPONSE TIME UNDER DIFFERENT BATCH AND FLEET SCALES）

| 情境（Scenario） | 批次數量（Number of Batches） | 每批航空器數（Aircraft per Batch） | 總航空器數（Total Aircraft） | 平均回應時間（s） |
| :--- | ---: | ---: | ---: | ---: |
| S1 | 5 | 12 | 60 | 0.842 |
| S2 | 5 | 24 | 120 | 1.759 |
| S3 | 10 | 12 | 120 | 2.094 |
| S4 | 10 | 24 | 240 | 4.898 |

### D. 討論（Discussion）

實驗證實本框架能有效處理多樣化干擾。相較於全局重排，其在平衡穩定性與效率的同時減少了不必要的修改。部分排程凍結策略的成效取決於受影響區域的定義：若區域過於狹窄，可能會遺漏長距離傳播影響。我們的影響評估機制透過辨識全局影響干擾並放寬凍結約束來緩解此問題。目前的限制在於受影響區域的辨識採用預先定義的門檻值；未來工作可探索自適應的重排範圍調整機制。

---

## VI. 結論（CONCLUSION）

本文針對機場地面作業提出一套干擾感知閉環重排框架，將基於 LLM 的干擾解析與影響驅動的選擇性重排加以整合。透過正式定義受影響區域與部分排程凍結策略，系統能在動態干擾下實現高效且穩定的調整。實驗結果表明，所提出的方法能維持可行性、限制不必要的排程變動，並隨問題規模增大而有效擴展。

然而，本研究仍存在若干限制。框架的有效性取決於 LLM 解析的準確度，以及受影響區域定義中關鍵參數的經驗設定。特別是時間窗大小與相依傳播深度，會直接影響排程穩定性與最佳化彈性之間的權衡。

未來工作將聚焦於系統性的參數敏感度分析，以及開發自適應調參機制，以提升系統在不同干擾模式與作業規模下的強健性。

---

## 參考文獻（REFERENCES）

- [1] Chang Liu, YanRu Chen, YuanYuan Zhang, et al. Reliable and robust scheduling of airport operation resources by simulation optimization feedback and conflict resolution[J]. *Neurocomputing*, 2024, Vol. 573: 127212.
- [2] Jiaming Su, Minghua Hu, Jianan Yin, et al. Integrated Optimization of Aircraft Surface Operation and De-icing Resources at Multi De-icing Zones Airport[J]. *IEEE Access*, 2023, Vol. 11: 1.
- [3] Wang, Yanjun, Li, et al. Timescales of delay propagation in airport networks[J]. *Transportation Research Part E: Logistics and Transportation Review*, 2022, Vol. 161: 102687.
- [4] Yuanyuan, D., Valasek, et al. Aircraft Landing Scheduling Optimization for Single Runway Noncontrolled Airports: Static Case[J]. *Journal of Guidance, Control and Dynamics*, 2007, Vol. 30(1): 252-255.
- [5] Guoning Xu, Yupeng Lin, Zhiying Wu, et al. Research on the scheduling method of ground resource under uncertain arrival time[J]. *Operations Research Perspectives*, 2023, Vol. 11: 100291.
- [6] Andy J. Figueroa, Raul Poler, Beatriz Andres. Adaptive Production Rescheduling System for Managing Unforeseen Disruptions[J]. *Mathematics*, 2024, Vol. 12(22): 3478.
- [7] Wenbin Gu, Yushang Cao, Yuxin Li, et al. Large language model-empowered dynamic scheduling for intelligent hybrid flow shop using multi-agent deep reinforcement learning[J]. *Advanced Engineering Informatics*, 2026, Vol. 71: 104294.
- [8] Elisa Guardo-Martinez, Stephan Onggo, Martin Kunc, et al. Robust airline scheduling with turnaround under uncertainty: towards collaborative airline scheduling[J]. *Transportation Research Part E: Logistics and Transportation Review*, 2026, Vol. 205: 104440.


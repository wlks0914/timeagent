# R-ConstraintBench：在 NP-Complete 排程問題上評估大型語言模型

- **英文原題**：*R-ConstraintBench: Evaluating LLMs on NP-Complete Scheduling*
- **作者**：Raj Jain, Marc Wetter
- **出處／年份**：arXiv Preprint（arXiv:2508.15204，2025，共 17 頁）
- **DOI / 連結**：`10.48550/arXiv.2508.15204` ｜ 本地全文：[R-ConstraintBench_arXiv2508.15204.pdf](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/R-ConstraintBench_arXiv2508.15204.pdf)

---

## 一、完整摘要繁體中文翻譯

在嚴格的資源、時間與作業限制下進行有效排程，是大型工程專案、製造業、物流與資訊機房遷移等領域的核心基礎。然而，大型語言模型（LLMs）在高約束密度環境（high-constraint regimes）下的推理可靠度至今仍未被充分定性。為填補此研究缺口，本文提出 **R-ConstraintBench**——一個可擴展的評估框架，專門在屬於 **NP-Complete 可行性類別的資源受限專案排程問題（RCPSP）**上測試 LLM，並透過線性增加約束條件來精確控制難度梯度。

R-ConstraintBench 首先在有向無環圖（DAGs）中逐步增加非冗餘的前置相依約束（precedence constraints），接著依序引入**停機不可用時段（downtime）**、**時間窗限制（temporal windows）**與**互斥約束（disjunctive constraints）**。我們以資料中心遷移專案作為具體應用實例，利用可行性檢驗與細粒度錯誤分析評估多款主流 LLM，找出效能崩潰的臨界門檻以及最容易引發失敗的約束類型。實證結果顯示：**強大的前沿模型在「純 DAG 前置順序」任務上表現接近滿分（near-ceiling），但一旦停機區間、時間窗與互斥約束開始產生交互作用，排程可行率便會急遽崩潰**。這證明了**「多重約束之間的交互作用（constraint interaction）」而非單純的「依賴圖深度（graph depth）」才是 LLM 排程失敗的主要瓶頸**。此外，在乾淨合成題目上的漸進表現，並不能保證模型能遷移至真實領域場景，凸顯了純 LLM 排程泛化能力的根本限制。

---

## 二、核心方法與約束梯度設計

1. **四階約束難度階梯（Constraint Ramp）**：
   - **Level 1（Precedence-Only DAG）**：僅要求子任務滿足拓撲先後依賴 $s_v \ge e_u$。
   - **Level 2（＋Downtime / Fixed Blocks）**：加入資源不可用時段（對應個人行事曆中的「釘選行程／固定會議」）。
   - **Level 3（＋Temporal Windows）**：加入最早開始與最晚截止時間窗 $[ES_j, LF_j]$（對應專案 Deadline 與營業／作息時間 `day_start_hour..day_end_hour`）。
   - **Level 4（＋Disjunctive Constraints）**：加入同一資源不可同時執行兩項任務的互斥限制（對應 CP-SAT 的 `AddNoOverlap`）。
2. **確定性驗證器（Deterministic Feasibility Verifier）**：
   - 逐項檢查輸出排程是否違反前置順序、是否踩到停機區塊、是否超出時間窗、是否有時段重疊。

---

## 三、關鍵實驗結論

- **純拓撲排序 ≠ 真實排程**：LLM 很擅長把 WBS 子任務做文字上的先後排序（Level 1 成功率極高），這也是許多簡單 Agent Demo 看起來有效的原因。
- **時間窗 × 固定區塊 × 互斥重疊三者耦合時全面崩潰**：只要要求把 DAG 任務塞進「已經有固定釘選行程（Downtime）、且有截止時間窗（Time Window）、且彼此不可重疊（Disjunctive）」的時段中，純 LLM 的可行解率便會斷崖式下跌。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **精準解釋為何「WBS 任務拆解（LLM 強項）」與「時段排程求解（LLM 弱項）」必須分工**：
  - R-ConstraintBench 證明 LLM 在 Level 1（拆解 WBS 並定義前置依賴關係）表現優異，但在 Level 2–4（避開固定行程、遵守截止日、不重疊）會因約束交互作用而崩潰。
  - 這直接驗證了 TimeAgent [pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py) 的架構設計：**由 LLM / Portable Skill 負責 WBS 目標拆解，再將固定區塊、時間窗與互斥約束全部交給 OR-Tools CP-SAT 的 `AddNoOverlap` 與線性不等式聯合求解**。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## R-ConstraintBench：在 NP-Complete 排程問題上評估大型語言模型

**作者：** Raj Jain（`rjain@labelbox.com`）、Marc Wetter（`mwetter@labelbox.com`）
**機構：** Labelbox

### 摘要（Abstract）

在嚴格的資源、時間與作業限制下進行有效排程，是資本專案、製造業、物流與資訊機房（IT）機群遷移等領域大規模規劃的基石。然而，大型語言模型（LLMs）在高約束密度環境（high-constraint regimes）下的推理可靠度至今仍未得到充分的定性與刻畫。為填補此研究缺口，我們提出 **R-ConstraintBench**，這是一個可擴展的評估框架，專門在屬於 **NP-Complete 可行性類別的資源受限專案排程問題（RCPSP）**上評估模型，同時透過約束條件的線性成長來逐步提高難度。R-ConstraintBench 首先在有向無環圖（DAGs）中逐步增加非冗餘的前置相依約束（precedence constraints），接著引入停機不可用時段（downtime）、時間窗限制（temporal windows）與互斥約束（disjunctive constraints）。作為說明性範例，我們在資料中心遷移情境中實例化此基準測試，並透過可行性檢驗與錯誤分析評估多款 LLM，藉此辨識效能退化門檻及最常導致失敗的約束類型。實證結果顯示，強大的模型在「純前置相依 DAG」上接近滿分上限（near-ceiling），但一旦停機區間、時間窗與互斥約束產生交互作用，可行性表現便急遽崩潰——這指出「約束交互作用（constraint interaction）」而非「圖的深度（graph depth）」才是主要的效能瓶頸。在乾淨合成難度階梯上的表現亦無法保證能遷移至真實領域情境，凸顯出有限的泛化能力。

### 1. 緒論（Introduction）

#### 1.1 研究動機（Motivation）

在資源、時間與作業約束下進行精準排程，對於營建工程、製造業歲修轉換、航空公司與機組員排班、供應鏈協調、臨床試驗作業、衛星任務指派以及大型 IT 系統遷移而言皆至關重要。隨著組織探索利用 LLM 進行規劃與協調，微小的可靠度疏失便可能擴大演變為成本、安全與服務層面的風險。因此，確保 LLM 生成的排程具備可行性，是系統部署的先決條件。除了可行性之外，亦需要系統化的評估來理解 LLM 在何種精確條件下仍保持可靠、會在何處失效，以及何時應採用替代的求解策略。為隔離出模型在此任務上的核心潛在推理能力，我們的評估不允許使用專門的外部工具；結合工具增強（tool-augmented）的管線留待未來研究。

#### 1.2 LLM 在複雜 RCPSP 上的可靠度（LLM Reliability on Complex RCPSPs）

LLM 在小型排程謎題與短相依鏈上展現了一定能力 [1]，但對於具備交互作用之前置相依、資源與時間規則的情境，其泛化能力仍不明確。我們採用 RCPSP 可行性作為聚焦的測試平台，因其將推理負擔集中於滿足異質性的約束條件。我們探究模型是否能將其推理能力擴展至具有資源行事曆（resource calendars）與互斥需求（mutual-exclusion requirements）的深層結構化階層問題——這些條件在多站點資料中心遷移、大型資本建設與航空機組員配對中極為常見。

#### 1.3 本文貢獻（Our Contributions）

在本研究中，我們開發了 **R-ConstraintBench（Resource-Constraint Bench）**，一個受控的基準測試框架，用以揭示領先 LLM 在 RCPSP 可行性任務上何時成功、為何失敗。我們的核心貢獻如下：

- **合成約束漸進階梯（Synthetic Constraint Progression）：** 透過分層 DAG 生成器，每個難度層級逐步增加一條非冗餘的前置相依約束，隨後以受控比率加入資源停機區間、時間窗與互斥排他性限制。
- **領域實例化（說明性範例，Domain Instantiation）：** 將相同的 RCPSP 結構映射至資料中心遷移情境，保留分層相依關係的同時，將任務配置於具代表性的作業階段與限制條件中。
- **全面性評估與不可行性分析（Comprehensive Evaluation and Infeasibility Analysis）：** 評估可行性與失效模式，並辨識可靠度發生退化的臨界斷點（breakpoints）。

### 2. 相關研究（Related Work）

近期許多研究透過訓練模型將自然語言轉譯為最佳化模型，來連結 LLM 與作業研究（Operations Research, OR）。OR-Instruct 開發了一套半自動資料合成管線與 IndustryOR 基準測試，用於訓練針對最佳化建模的 ORLM，在針對 OR 任務微調後於 NL4OPT [2] 與 MAMO 上取得具競爭力的結果 [3]。OptiMUS 同樣鎖定透過 LLM 實現可擴展的建模，強調能為 MIP／CP 求解器產出可執行程式碼的端對端管線 [4, 5]。MAMO 將數學建模建構為與求解器正確性綁定的基準測試，將評估從自由格式文本推進至可執行輸出 [6]。我們的研究範疇有所不同：R-ConstraintBench 並非聚焦於廣泛的建模轉譯，而是單獨檢驗 NP-Complete RCPSP 實例的可行性、系統性地變化有效約束的數量，並提供揭示失效模式的不可行性分析。

關於「LLMs for Scheduling」的研究顯示，透過適當提示，模型可針對工作車間排程（Job-Shop Scheduling）生成有效的 CP 模型並交由 CP 求解器求解 [7]。Starjob 貢獻了一個專為 LLM 驅動之 JSSP 量身打造的現代化資料集，支援微調與提示詞比較 [8]。相對地，我們的基準測試不要求模型建構 CP-SAT 求解器；本研究的重點在於理解模型固有的推理能力，而非針對會使用外部工具的特定任務進行最佳化。

另一條互補的研究脈絡則探討規劃與約束推理中的「文本轉形式化語言（text-to-formalism）」與「迴圈內驗證（verification-in-the-loop）」[9]。Planetarium 評估從自然語言轉譯至規劃語言的能力 [10]。其他研究則將 LLM 輸出搭配可滿足性／SMT 求解器，以捕捉決策管線中的不一致之處 [11]。相關的約束精簡（streamlining constraints）方法則使用輔助約束在不犧牲正確性的前提下降低求解難度 [12]。R-ConstraintBench 同樣在迴圈中保留了形式化驗證器，但聚焦於 RCPSP 可行性與結構化的失效歸因分析。

### 3. 問題形式化（Problem Formulation）

我們對 RCPSP 可行性及其所變化的複雜度維度進行形式化定義。

#### 3.1 作為可行性問題的 RCPSP（RCPSP as a Feasibility Problem）

資源受限專案排程問題（RCPSP）探問的是：「給定一組任務、資源與約束條件，我們是否能指派開始與結束時間，使得整份排程完全合法？」在我們的問題表述中，我們不最小化總完工時間（makespan）；取而代之，我們要求完全滿足所有約束條件。此設計將可行性推理與最佳化目標分離，從而實現二元驗證（binary verification），並能將錯誤歸因於約束處理本身而非目標權衡，這與我們專注於潛在推理能力及在約束密度增加時保持跨實例可比難度的研究重點一致。

![圖 1](./images/R-ConstraintBench_arXiv2508.15204/fig_1.png)

**圖 1：** 節點圖上帶有工期的前置活動示意（Precedence activity with duration on a node graph）。

形式上，一個 RCPSP 實例包含一組任務集合 $T = \{1, \dots, n\}$，每個任務具有固定工期 $p_i$；一組資源集合 $R = \{1, \dots, m\}$，每個資源具有隨時間變化的容量 $c_r(t)$；資源需求量 $q_{i,r}$ 表示任務 $i$ 消耗資源 $r$ 的數量；以及前置關係 $i \to j$，禁止任務 $j$ 在任務 $i$ 完成前開始執行。一份排程為每個任務指派開始時間 $s_i \ge 0$，使其滿足：

前置相依（Precedence）：

$$
s_j \ge s_i + p_i, \quad \forall (i \to j). \tag{1}
$$

資源可行性（Resource feasibility）：

$$
\sum_{i:\, s_i \le t < s_i + p_i} q_{i,r} \le c_r(t), \quad \forall r \in R,\; \forall t \ge 0. \tag{2}
$$

#### 3.2 將 RCPSP 表示為 DAG（Representing RCPSP as DAGs）

任何禁止循環的前置相依約束集合皆構成一個有向無環圖（DAG）。除了定義上的必然性之外，使用分層 DAG（layered DAGs）來表示 RCPSP 還帶來三項關鍵優勢：

1. **階段的自然建模（Natural modeling of phases）：** 大型專案（如營建施工順序、版本發布列車、資料中心搬遷）通常拆解為多個階段；分層結構正好對應這些階段。
2. **保證無環性與清晰度（Guaranteed acyclicity and clarity）：** 無循環依賴的任務是可行性的基礎；DAG 結構從根源上強制確保此性質。分層架構能防止無意間產生的反向邊（back-edges），並清楚區分「較早」與「較晚」的任務。
3. **受控的複雜度遞增（Controlled complexity progression）：** 我們每次僅增加一條跨層前置邊；在層級 $k$ 時，DAG 恰好包含 $k$ 條非冗餘約束，藉此孤立並檢驗依賴深度增加的影響。

#### 3.3 DAG 生成（DAG Generation）

為實現跨 $m$ 層的分層生成，我們將任務劃分至各層 $L_1, L_2, \dots, L_m$ 並初始化一個空的可達性矩陣（reachability matrix）。接著，針對 $k$ 個目標前置約束層級中的每一級，我們抽樣一條候選邊 $(i, j)$，其中 $i \in L_a$、$j \in L_b$ 且 $b > a$。僅當遞移閉包（transitive closure）中尚不存在從 $i \to j$ 的路徑時，我們才接受這條邊，並隨即更新可達性矩陣，以確保後續層級不會重新引入任何隱含的冗餘邊。這保證了無環、非冗餘的結構。參數 $m$ 與 $k$ 允許對 DAG 的階層結構與密度進行細粒度控制。

#### 3.4 透過額外約束維度提升寫實性（Realism via Additional Constraint Axes）

純前置相依 DAG 僅為骨架。我們在其上疊加另外三種約束類型：

- **資源停機（Resource Downtime）：** 特定資源在特定時段變得不可用（$c_r(t) = 0$）。
- **時間窗（Temporal Windows）：** 最早釋出時間（release times）$r_i$（$s_i \ge r_i$）；最晚截止期限（deadlines）$d_i$（$s_i + p_i \le d_i$）。
- **互斥約束（Disjunctive / No-Overlap）：** 針對某些任務對 $(i, j)$，強制要求 $s_i + p_i \le s_j$ 或 $s_j + p_j \le s_i$。

每個維度皆依受控機率（例如 75%）進行抽樣。最終產出一個參數化、多維度的挑戰測試套件，適合進行系統化評估，構成 R-ConstraintBench 評估的核心。

### 4. 系統設計與實驗方法論（System Design and Experimental Methodology）

R-ConstraintBench 的評估管線由三個整合元件組成：(1) 保證可解的結構化實例生成、(2) 受控的 LLM 排程，以及 (3) 對每份候選排程進行精確的自動化驗證。將生成、模型互動與驗證分離，有助於確保量測到的效能反映模型真實的推理能力，而非資料雜訊或人為干預。

#### 4.1 結構化實例生成（Structured Instance Generation）

我們合成兼顧寫實性且難度可調的 RCPSP 問題實例。利用一個 RCPSP 求解器程式（建構於 OR-Tools 的 CP-SAT 之上），我們強制執行兩步驟流程：

1. **分層 DAG 建構（Layered-DAG Construction）：** 將任務劃分至 $m$ 層（例如 2–5 層）；初始化可達性矩陣。針對 $k$ 個層級中的每一級，若一條跨層邊為非冗餘，則恰好加入該條邊，並立即更新可達性。最終得到恰好擁有 $k$ 條非冗餘依賴關係的 DAG。

![圖 2](./images/R-ConstraintBench_arXiv2508.15204/fig_2.png)

**圖 2：** R-ConstraintBench 系統設計概覽。

2. **約束注入與可行性檢查（Constraint Injection and Feasibility Check）：** 為每個任務隨機指派取自 $[1, D_{\max}]$ 的工期，確保每項任務至少需要三種資源類型之一，對部分任務施加時間窗限制，引入特定資源完全不可用的停機區間，並加入禁止特定任務對同時執行的互斥約束。

生成完成後，我們立即呼叫求解器檢查可行性。任何無法存在合法排程的實例都會被捨棄並重新生成，藉此保證進入評估階段的每個實例皆必然存在可行解。

#### 4.2 受控的 LLM 排程（Controlled LLM Scheduling）

實例生成完畢後，我們在完全相同的條件下評估每款 LLM：

- **提示詞設計（Prompt Design）：** 以簡潔的自然語言描述列出每項任務的工期、資源需求與所有約束條件，隨後附上定義預期 `'schedule'` 輸出格式的 JSON Schema 範本（詳見附錄）。為使評估聚焦於模型固有的推理能力而非提示詞工程技巧，我們採用單輪（single-shot）格式，要求模型一次性整合所有約束並產出完整排程 [13, 14, 15, 16]。
- **回應擷取（Response Capture）：** 我們測試一組具代表性的模型套件。每個實例皆以單輪提示呈現，模型輸出則解析為結構化的候選排程。此設定要求模型全面解讀整道排程問題，並在沒有中間引導或迭代回饋迴圈的情況下，將所有約束整合為一致的計畫。

#### 4.3 精確自動化驗證（Exact Automated Verification）

為衡量正確性，每份候選排程都會送入驗證程式（verifier program）檢查以下項目：

- **前置相依遵循（Precedence Compliance）：** 沒有任何任務在其所有前置任務完成前開始。
- **資源與停機遵守（Resource and Downtime Adherence）：** 在每個時間步長（time step），資源使用量絕不超過容量上限，且資源在停機時間窗期間保持閒置。
- **時間窗滿足（Temporal Window Satisfaction）：** 所有開始時間皆遵守釋出時間與截止期限。
- **互斥強制執行（Disjunctive Enforcement）：** 對於每組禁止重疊的任務對 $(i, j)$，兩者執行時間不可重疊。

違規情形會依類型（前置相依、資源／停機、時間窗、互斥）自動分類，從而支援細粒度的不可行性分析。結合生成、排程與驗證這三個階段，便構成了 R-ConstraintBench 的骨幹，為隨複雜度遞增的 RCPSP 可行性任務提供受控的 LLM 可靠度評估。

### 5. 基準資料集建構（Benchmark Construction）

為嚴謹評估 LLM 排程可靠度，我們建立了一套可調整結構與作業複雜度的合成 RCPSP 基準測試集。每個實例皆由我們基於求解器的管線（第 4 節，原文誤植為 Section 5）生成，並在模型評估前通過 CP-SAT 求解器驗證以確保存在可行解。我們將評估組織為兩個階段——首先隔離純前置相依推理，接著疊加完整作業約束——最終延伸至一個說明性的資料中心遷移情境。

#### 5.1 第一階段：純前置相依 DAG（Phase I: Pure-Precedence DAGs）

第一階段將問題簡化為純依賴圖，因此模型若出現任何失敗皆源自對前置關係的錯誤推理。由於第一階段為純前置相依 DAG，辨識出任何合法的拓撲排序（topological sort）即視為有效解答。尋找前置相依 DAG 的拓撲排序可在線性時間 $O(V + E)$ 內完成，因此這些問題並非 NP-Complete 問題。

1. **雙層二分 DAG（Two-Layer Bipartite DAGs）：**
   - (a) 層級 1–200：層級 $k$ 恰好包含 $k$ 條邊。
   - (b) 零遞移／冗餘邊。
   - (c) 每個層級 10 個實例 $\to$ 共計 2,000 個實例。
2. **多層 DAG（Multi-Layer DAGs）：**
   - (a) 層數設定：3 層、4 層與 5 層組態。
   - (b) 層級 1–200：在層級 $k$ 恰好包含 $k$ 條非冗餘跨層邊。
   - (c) 每種層數的每個層級 10 個實例 $\to$ 共計 $2,000 \times 3 = 6,000$ 個實例。

#### 5.2 第二階段 a：多約束交互作用（Phase IIa: Multi-Constraint Interaction）

第二階段 a 固定採用 5 層骨幹結構，並以 75% 的機率注入三種額外約束類型，以模擬複雜、屬於 NP-Complete 類別的 RCPSP 問題結構。選擇 75% 機率的考量在於平衡寫實性與難度——高到足以透過頻繁的約束交互作用對模型施加實質壓力，同時又低到足以避免在較低前置層級即出現近乎無解的實例。由於檢查可行性不再只是單純的排序問題，這類問題無法在線性時間內求解。

1. **5 層 DAG：** 層級 1–200 在每個層級 $k$ 皆恰好具有 $k$ 條非冗餘的左 $\to$ 右有向邊，且零遞移依賴。時間窗、停機區間與互斥約束各自獨立以 75% 機率施加，每個層級生成 10 個實例——共計 2,000 個實例。

#### 5.3 第二階段 b：資料中心遷移（Phase IIb: Data Center Migration）

我們將第二階段 a（75/75/75 設定）映射至第二階段 b，一個說明性的資料中心遷移情境敘述：

- **五階段機櫃工作流程：** 每座伺服器機櫃依序經歷「關機（Shutdown）$\to$ 下架（Unrack）$\to$ 運輸（Transport）$\to$ 安裝（Install）$\to$ 測試（Test）」，對應 5 層 DAG 骨幹。
- **專業化資源：** 包含 IT 團隊（IT Team）、機房維運人員（DC Crew）、網路工程師（Network Engineers）、堆高機（Forklift）與運輸車隊（Convoy），並賦予真實容量（例如單台堆高機、3 人小組）。
- **停機時間窗（75%）：** 引入特定資源完全不可用的時段（例如網路維護、堆高機檢修）。
- **時間窗限制（75%）：** 關鍵步驟附帶最早開始或截止期限約束，以模擬法規合規與系統切換窗口（cut-over windows）。
- **互斥衝突（75%）：** 共用單一獨特資產（如堆高機）的任務不可時間重疊，強制實施互斥限制。

每個層級生成 10 個實例——共計 2,000 個實例。藉由將恰好 $k$ 條非冗餘跨機櫃前置關係加上這三個約束維度映射至機櫃遷移作業，我們獲得了既能反映實際作業複雜度、又保留第二階段 NP-Complete 困難度的 RCPSP 實例。第二階段資料集將用於計算模型在 R-ConstraintBench 上的表現成績。

### 6. 評估設定（Evaluation Setup）

#### 6.1 研究問題（Research Questions）

我們使用 R-ConstraintBench 評估最先進（SOTA）大型語言模型在 RCPSP 問題求解上的表現。

![圖 3](./images/R-ConstraintBench_arXiv2508.15204/fig_3.png)

**圖 3：** 使用 10 點移動平均視窗之平滑可行率與約束層級關係圖。

具體而言，我們旨在探討以下研究問題（Research Questions, RQs）：

1. **RQ1：約束可擴展性（Constraint Scalability）。** 在加入多少層級的前置相依約束時，每款模型的可行率會跌破可用門檻？
2. **RQ2：約束類型敏感度（Constraint-Type Sensitivity）。** 當資源停機、時間窗與互斥約束疊加至固定 DAG 上時，它們如何共同影響模型可靠度？
3. **RQ3：領域遷移性（Domain Transferability）。** 在合成基準測試上觀察到的效能模式，能否預測模型在具代表性的商業實務情境中之可靠度？

#### 6.2 模型選擇（Model Selection）

在 R-ConstraintBench 中求解一個 RCPSP 實例，需要深度的組合推理能力、處理長篇上下文描述的能力，以及審慎應對異質約束類型的能力。為探測這些能力，我們選取九款最先進的 LLM 進行評估。其中兩款為開源模型（DeepSeek-R1-0528 與 Qwen3-235B-A22B，其中 DeepSeek-R1 為推理模型，而 Qwen3-235B-A22B 則以「思考（thinking）」模式執行）；另外七款為閉源模型（Claude-4-Sonnet、GPT-4o-2024-11-20、Gemini-2.5-Pro、o4-mini-2025-04-16、o3-pro-2025-06-10、GPT-5-2025-08-07 與 Grok-4-0709）。為行文簡潔，本文後續提及模型名稱時將省略版本編號。

#### 6.3 評估指標（Evaluation Metrics）

我們沿著三個互補維度衡量模型表現——準確率、強健性（robustness）與失效模式細分。所有指標皆依每個模型 $M$ 與每個資料集 $D$ 分別計算，其中每個資料集跨越 $K$ 個難度層級（例如 $K=200$），每個層級包含 10 個實例（$k = 1, \dots, K$）。

1. **可行率（Feasibility Rate, Feasibility %）：** 對於每個層級 $k$，

$$
F_D^M(k) = \frac{\#\{\text{在層級 } k \text{ 正確求解的實例數}\}}{10}, \tag{3}
$$

即模型在層級 $k$ 的 10 個實例中成功產出可行排程的比例。

2. **加權曲線下面積（Weighted Area Under the Curve, WAUC）：** 由於難度隨 $k$ 單調遞增（每升一級增加一條約束），較高層級透過線性權重賦予更大比重：

$$
w_k = \frac{2k}{K(K+1)}, \quad \sum_{k=1}^{K} w_k = 1. \tag{4}
$$

資料集層級的強健性指標則定義為：

$$
\mathrm{WAUC}_D^M = \sum_{k=1}^{K} w_k F_D^M(k), \tag{5}
$$

藉此獎勵在高約束層級仍能維持可行性的模型。

3. **斷點層級（Breakpoint Level, BP-Level）：** 滿足下列條件的最小層級 $k$：

$$
F_D^M(k) < \tau, \tag{6}
$$

其中 $\tau$ 為高準確率門檻（例如 $70\%$）。

4. **不可行性分析（Infeasibility Analysis）：** 每份失敗的排程皆由驗證器自動歸類為四種違規類別中的一種或多種：前置相依（Precedence）、資源／停機（Resource/Downtime）、時間窗（Temporal）及／或互斥（Disjunctive）。

**R-ConstraintBench 官方分數（Official R-ConstraintBench Score）：** 本基準測試對模型 $M$ 的核心指標分數，為其在第二階段各資料集上 $\mathrm{WAUC}$ 的平均值：

$$
\mathrm{Score}_M = \frac{1}{|D_{\text{phase2}}|} \sum_{D \in D_{\text{phase2}}} \mathrm{WAUC}_D^M. \tag{7}
$$

此定義使分數與實務難度對齊，在強調高約束密度的同時保持跨資料集的可比較性。

### 7. 實驗結果（Results）

我們橫跨完整 200 個層級報告實驗結果，包含逐層級可行率（圖 3）、加權曲線下面積（WAUC；圖 4）、$\tau = 70\%$ 下的斷點層級（表 1），以及包含真實領域情境在內的跨資料集比較（圖 5、表 2）。我們將 $\tau$ 設為 $70\%$ 以反映「作業多數決（operational-majority）」準則——要求每個層級至少 10 題中有 7 題可行——此標準既足夠嚴格以標示出脆弱行為，又能避免因偶發的解析或格式錯誤而過度懲罰模型。

#### 7.1 第一階段：純前置相依基準（Phase I: Pure-Precedence Baselines）

在雙層至五層 DAG 上，頂尖模型幾乎在所有層級上皆維持高可行率（圖 3），反映在接近上限的 WAUC 分數上（圖 4）。Grok 4 在純前置相依任務上整體表現最強（第一階段 WAUC = 0.975），緊隨其後的是 GPT-5（0.971）、o3（0.933）與 Gemini 2.5 Pro（0.919）。中階模型則落後（o4-Mini：0.732），而較小型或一般通用模型則遠低於此水準（表 2）。斷點層級亦印證此趨勢（表 1）：例如 Grok 4、GPT-5 與 o3 在 2 層、3 層、4 層與 5 層資料集上皆展現 $> 200$ 的斷點。這些基準結果證實，當約束純粹為前置相依關係時，部分最先進 LLM 能夠穩定產出可行排程。

**表 1：** 依模型與資料集劃分的斷點層級（BP；滿足 $\text{Feasibility\%} < \tau$ 的最低 $k$）。

| 模型（Model） | 2 層（2-Layer） | 3 層（3-Layer） | 4 層（4-Layer） | 5 層（5-Layer） | 多約束交互（MCI） | 真實情境（Real-World） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Claude 4 Sonnet | 4 | 28 | 32 | 39 | 6 | 1 |
| DeepSeek R1 | 40 | 34 | 37 | 41 | 12 | 13 |
| GPT-4o | 10 | 9 | 18 | 18 | 1 | 1 |
| GPT-5 | > 200 | > 200 | > 200 | > 200 | > 200 | 95 |
| Gemini 2.5 Pro | > 200 | > 200 | > 200 | 199 | 50 | 50 |
| Grok 4 | > 200 | > 200 | > 200 | > 200 | 40 | 61 |
| Qwen3 | 6 | 18 | 17 | 22 | 6 | 4 |
| o3 | > 200 | > 200 | > 200 | > 200 | > 200 | 49 |
| o4-Mini | 195 | 120 | 129 | 100 | 25 | 16 |

#### 7.2 第二階段 a：多約束交互作用（Phase IIa: Multi-Constraint Interaction）

引入停機時間窗、時間窗與互斥不重疊約束（Multi-Constraint Interaction, MCI）後，各模型之間拉開了顯著差距（圖 3、圖 4）。o3 在合成 MCI 約束集上佔據主導地位（WAUC = 0.931），GPT-5 緊追在後具高度競爭力（0.924），兩者皆大幅領先 Gemini 2.5 Pro（0.289）與 Grok 4（0.183）（表 2）。斷點數據亦與此相符（表 1）：o3 與 GPT-5 在整個 200 層級難度階梯上從未跌破 $\tau$（$> 200$），而 Grok 4 與 Gemini 則分別於層級 40 與 50 跌破門檻；o4-Mini 於層級 25 跨過斷點，其餘模型則更早崩潰。對於較弱的系統，一旦約束交互作用變得頻繁（約層級 10–30），可行性便迅速瓦解，而 o3 與 GPT-5 則能深入難度階梯仍保持高可行性（圖 3）。

#### 7.3 第二階段 b：資料中心遷移（Phase IIb: Data Center Migration）

在資料中心遷移領域中，排名榜首發生了變化（圖 4）。GPT-5 取得最佳作業表現，達到 WAUC = 0.661 與最晚的真實世界斷點（BP = 95），領先 Grok 4（WAUC = 0.483，BP = 61）與 Gemini 2.5 Pro（WAUC = 0.282，BP = 50）；而 o3 則跌至 0.214（BP = 49）（表 2）。這些結果顯示，領域特定的耦合關係（例如單一容量設備與維護窗口及截止期限重疊）會以合成 MCI 實例所未充分捕捉的方式改變失效曲面（failure surface）。

#### 7.4 R-ConstraintBench 分數（R-ConstraintBench Score）

基準測試的核心分數取合成 MCI 約束集與資料中心遷移集在第二階段之 WAUC 的平均值（第 6.3 節，原文標註為 Sec. 4.3）。第一梯隊由 GPT-5 與 o3 組成，其後為 Grok 4 與 Gemini 2.5 Pro（表 2）。GPT-5 憑藉其領先的真實世界 WAUC（0.661）與具競爭力的合成表現，獲得最高總分（0.792）。結合斷點（表 1）與可行性曲線（圖 3），這些結果清晰勾勒出在約束密度與領域寫實性同步提升下的當代模型可靠度前沿。

![圖 4](./images/R-ConstraintBench_arXiv2508.15204/fig_4.png)

**圖 4：** 各資料集上每款模型的 WAUC 計算結果比較。

**表 2：** 所有模型在全部基準測試階段與資料集上的完整效能指標。

| 模型（Model） | PI WAUC | PI AUC | PI Succ.% | PII WAUC | PII AUC | PII Succ.% | 基準分數（Bench. Score） | 5-L WAUC | MCI WAUC | 真實情境（Real-World）WAUC |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| GPT-5 | 0.971 | 0.979 | 97.9% | 0.792 | 0.847 | 84.7% | 0.792 | 0.956 | 0.924 | 0.661 |
| o3 | 0.933 | 0.952 | 95.2% | 0.572 | 0.661 | 66.0% | 0.572 | 0.886 | 0.931 | 0.214 |
| Grok 4 | 0.975 | 0.981 | 98.1% | 0.333 | 0.487 | 48.7% | 0.333 | 0.982 | 0.183 | 0.483 |
| Gemini 2.5 Pro | 0.919 | 0.948 | 94.8% | 0.286 | 0.443 | 44.3% | 0.286 | 0.899 | 0.289 | 0.282 |
| o4-Mini | 0.732 | 0.807 | 80.8% | 0.144 | 0.231 | 23.1% | 0.144 | 0.608 | 0.259 | 0.028 |
| Deepseek R1 | 0.071 | 0.234 | 23.6% | 0.020 | 0.100 | 10.0% | 0.020 | 0.064 | 0.017 | 0.023 |
| Claude 4 Sonnet | 0.238 | 0.334 | 33.4% | 0.019 | 0.037 | 3.7% | 0.019 | 0.333 | 0.028 | 0.010 |
| Qwen3 | 0.028 | 0.123 | 12.3% | 0.004 | 0.046 | 4.6% | 0.004 | 0.041 | 0.003 | 0.006 |
| GPT-4o | 0.011 | 0.088 | 8.8% | 0.003 | 0.005 | 0.5% | 0.003 | 0.014 | 0.006 | 0.000 |

### 8. 結果分析（Analysis）

#### 8.1 結構 vs. 約束交互作用（Structure vs. Constraint Interaction）

第一階段顯示最強的模型（GPT-5、Grok 4、o3、Gemini 2.5 Pro）能可靠地處理純前置相依排程。然而第二階段揭示，約束交互作用——重疊的停機時間窗、截止期限與互斥任務對——會迅速侵蝕多數模型的可行性（圖 3、圖 4）。斷點的離散分佈（表 1）顯示，「圖推理」能力雖是必要條件，但對於處理資源－時間耦合遠遠不夠，後者需要跨異質規則的全域一致性推理。

#### 8.2 領域遷移與真實世界落差（Domain Transfer and the Real-World Gap）

跨模型觀察，第二階段顯示複雜的實務作業型 RCPSP 仍超出當前 LLM 的推理能力。多款模型在合成 MCI 約束軌道上得分頗高，但在資料中心遷移領域上的表現卻出現取決於特定模型的劇烈變化（圖 5、表 2）。GPT-5 取得最佳真實世界分數（WAUC = 0.661），領先 Grok 4（0.483）、Gemini 2.5 Pro（0.282）與 o3（0.214）。圖 5 的落差視圖呈現出截然相反的遷移模式：當約束嵌入真實耦合情境時，Grok 4 表現反而提升（正向真實世界落差），而 o3 則呈現最大的負向落差；GPT-5 相較於其合成成績亦呈負向落差，但整體作業表現仍居首位。這些位移指出，領域特定語境會以單純合成壓力測試所未捕捉的方式改變失效曲面。此外，真實世界可行性曲線（圖 3）揭露了所有模型——包含 GPT-5 在內——皆存在顯著的後段層級衰退：模型在中段區間保持強健，但當約束密度逼近尾部極限時便逐漸瓦解。即便模型平均領先，難度階梯的高階區段仍是維持可行性的瓶頸。

![圖 5](./images/R-ConstraintBench_arXiv2508.15204/fig_5.png)

**圖 5：** 真實世界情境與合成 MCI 約束之間的效能落差。

#### 8.3 可靠度門檻與實用性（Reliability Thresholds and Practicality）

綜合可行性曲線（圖 3）、$\tau = 70\%$ 下的斷點（表 1）與 WAUC（表 2）來看，證據高度一致：即便是表現最強的 LLM，也難以在最高難度區間維持可行性。GPT-5 拉高了真實世界天花板（觀察到最佳 WAUC 0.661，最晚真實世界斷點 BP = 95），但仍在前進至最高層級前下滑；Grok 4 遷移良好但同樣退化（BP = 61）；Gemini 2.5 Pro 居中（BP = 50）；而 o3 在合成題目表現優異，卻在真實作業情境承受最大跌幅（BP = 49）。所有曲線的下降軌跡——尤其在 150–200 層級區間——明確揭露了這種不可靠性：隨著約束累積，每款模型最終都會趨向低可行率。

### 9. 不可行性分析（Infeasibility Analysis）

為更深入理解模型失敗的本質，我們將每份無效排程歸類至以下違規類別：

- **前置相依（Precedence）：** 至少有一個任務在其所有前置任務尚未完成前便開始執行。
- **資源／停機（Resource/Downtime）：** 在一個或多個時間步長上資源用量超過容量上限，或任務被排在所需資源不可用的時段內。
- **時間窗（Temporal）：** 違反最早開始或最晚結束要求，亦即任務過早開始或過晚完成。
- **互斥約束（Disjunctive）：** 兩個依排他性約束規定不可時間重疊的任務被排在同一時段同時執行。
- **其他（Other）：** 無法整齊歸入上述類別的失敗，例如輸出格式損毀無法解析、互相衝突的細微違規，或多種小型錯誤的組合。

**表 3：** 無效排程的不可行違規類型百分比細分。

| 模型（Model） | 前置相依（Precedence） | 資源／停機（Resource/Downtime） | 時間窗（Temporal） | 互斥（Disjunctive） | 其他（Other） |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Claude 4 Sonnet | 41.6% | 11.0% | 12.1% | 23.2% | 12.1% |
| Deepseek R1 | 41.8% | 7.6% | 7.5% | 17.5% | 25.6% |
| GPT-4o | 64.8% | 6.5% | 11.2% | 10.2% | 7.3% |
| GPT-5 | 68.4% | 9.1% | 8.9% | 7.0% | 6.6% |
| Gemini 2.5 Pro | 42.9% | 6.1% | 3.9% | 45.4% | 1.7% |
| Grok 4 | 38.5% | 8.7% | 3.1% | 48.4% | 1.2% |
| Qwen3 | 56.8% | 11.2% | 6.8% | 19.7% | 5.4% |
| o3 | 93.7% | 0.6% | 3.7% | 1.0% | 1.0% |
| o4-Mini | 70.7% | 5.2% | 4.9% | 18.8% | 0.5% |

#### 9.1 跨模型觀察到的失敗模式（Observed Patterns Across Models）

表 3 總結了各評估模型的違規類型百分比分佈。我們觀察到數個顯著模式：

- **特定模型以前置相依違規為主導：** o3 呈現極高比例的前置錯誤（93.7%），顯示一旦它失敗，幾乎總是因為任務順序排列錯誤。其他如 o4-Mini（70.7%）、GPT-5（68.4%）與 GPT-4o（64.8%）亦展現明顯偏向前置相依失敗的傾向。
- **互斥約束違規是 Grok 4 與 Gemini 2.5 Pro 的主要弱點：** Grok 4（48.4%）與 Gemini 2.5 Pro（45.4%）皆有將近一半的失敗源自將互斥任務排成重疊執行，反映其在排他性約束推理上的困難。
- **時間窗錯誤在多數模型中不容忽視：** Claude 4 Sonnet（12.1%）、GPT-4o（11.2%）、GPT-5（8.9%）與 Qwen3（6.8%）皆顯示相當比例的時間窗違規，指出嚴格執行截止期限與釋出時間的挑戰。
- **「其他」類別中的混合失效樣態：** DeepSeek R1 擁有最高比例的「其他」錯誤（25.6%），顯示頻繁出現複合型或非標準違規。Claude 4 Sonnet 亦呈現相對偏高的「其他」比例（12.1%）。
- **資源／停機極少成為主導問題：** 雖然幾乎每款模型的錯誤輪廓中都存在此類錯誤，但此類別普遍低於 12%，意味著多數模型即使在其他面向失敗時仍能大體遵守停機約束。

整體而言，這些模式顯示部分模型存在高度集中的弱點（例如 o3 的前置排序），而另一些模型則將錯誤分散於多種約束類型。這份細分分析對於指導針對性改進具有高度價值。

### 10. 討論與研究限制（Discussion and Limitations）

分析顯示，即使是最強的模型——o3、Grok 4 與 GPT-5——也會依據約束輪廓與應用領域展現截然不同的優勢。o3 在合成 MCI 約束軌道佔據主導地位，深入難度階梯仍維持可行性，卻在資料中心遷移情境中承受最大的負向遷移。Grok 4 則呈現相反模式：合成表現普通，但真實世界遷移能力明顯更佳。GPT-5 進一步推升了真實世界表現上限（觀察到最佳 WAUC 與最晚真實世界斷點），同時在合成軌道仍具競爭力；然而其真實世界可行性在尾部仍會下滑，顯示高層級約束密度對最強模型而言依然是瓶頸。綜合而言，這些結果表明：在純合成 RCPSP 基準測試上的成功僅是必要條件，不足以保證約束密集型實務作業中的強健性，且領域情境落地會實質改變失效曲面。

不可行性分析進一步釐清了這些差異。合成高分模型往往主要敗於前置相依違規，而領域遷移能力較強的模型則較常敗於互斥或時間窗違規。這些模式顯示許多失敗是由特定約束類型的推理弱點驅動，而非籠統的「難度」所致。這對模型選型具有實務意涵：實作者應依據作業情境中最常出現的約束類型來匹配對應的模型優勢。

解讀這些發現時亦需正視本研究的設計邊界。第一，我們是在單輪（single-shot）提示協議下評估九款模型；此舉雖控制了提示詞變異，但未涵蓋多步驟推理、工具整合或自我驗證策略可能帶來的更高可行率 [13, 14, 15, 16]。第二，實例生成器強調 5 層 DAG 並以固定機率抽樣時間窗、停機與互斥約束——這對於受控擴展測試相當理想，但比真實部署中具有相關性且不規則的約束模式更為狹窄。第三，我們將排程定義為可行性任務，並使用 CP-SAT 進行驗證；此設計將推理準確率與最佳化分離，但留下了一個開放問題：在無求解器協助下，可行輸出是否也能滿足總完工時間或成本目標。未來研究可引入「可行性距離（feasibility distance）」指標來補充通過／失敗二元判定，量化一份排程距離合法解有多遠——例如滿足約束所需的最小鬆弛量（minimal slack）或最小開始時間調整幅度——以實現分級評分。第四，我們的真實世界轉譯聚焦於資料中心遷移；雖然這是具代表性的示範性排程領域，但製造業、營建業或衛星作業等其他領域可能展現不同的約束交互作用與失敗分佈。

透過將這些限制納入結果解讀之中，我們將 R-ConstraintBench 定位為衡量當前純提示 LLM 排程能力的可靠基準，同時作為未來探索約束感知（constraint-aware）與領域適應推理方法的基礎。

### 11. 結論（Conclusion）

約束密集型排程支撐著跨產業的實務運作，然而現行評估很少揭露 LLM 推理在必須同時滿足異質規則時會在何處失效。R-ConstraintBench 透過隔離潛在可行性推理、逐步拉高約束交互作用與密度（MCI），以及在領域落地的資料中心實例中測試遷移能力，填補了此一缺口。

兩項結論具有決定性意義。第一，**約束交互作用——而非圖的深度——才是瓶頸**：強大模型在純前置相依 DAG 上接近滿分，但一旦停機區間、時間窗與互斥排他性產生交互作用，可行性便隨之崩潰。第二，**合成測試的成功不保證領域遷移**：在乾淨合成階梯上表現優異的模型，當約束以實務方式耦合時仍可能大幅退化。

橫跨九款模型，我們皆觀察到當約束類型交互作用時出現的陡峭下滑。雖然 o3 在合成 MCI 軌道領先，但 GPT-5 取得最強的資料中心分數（及最晚斷點），且所有系統在最高約束區間皆呈現下滑。失效輪廓具高度診斷價值：前置相依與互斥違規主導了多數錯誤，而時間窗與資源／停機違規出現頻率相對較低。

我們推測，著重於約束交互作用——而非僅強調依賴深度——的訓練與評估機制，將能改善 RCPSP 類任務的表現，並可能促進更廣泛的推理泛化能力；對此假設的明確驗證留待未來研究。

### 12. 未來研究方向（Future Work）

以下幾個方向可進一步延伸並深化 R-ConstraintBench 的影響力：

- **針對排程能力進行微調（Finetuning for Scheduling Competence）：** 探索使用合成排程或領域特定排程對模型進行微調，是否能提升高約束密度條件下的約束滿足率與強健性。
- **提示詞與實例因子的消融實驗（Ablations on Prompting and Instance Factors）：** 系統性地變化提示詞表述方式（指令框定、Schema 嚴格度、詳盡程度、排列順序、時間單位）、約束組合比例（停機／時間窗／互斥的佔比與相關性），以及結構規模（每層任務數、層數、資源類型數、行事曆時間粒度），藉此量化 WAUC、斷點層級（BP-level）、可行性距離與錯誤分類對這些因子的敏感度。
- **擴展至其他 NP-Complete 問題（Expanding to Additional NP-Complete Problems）：** 將基準測試擴展至涵蓋旅行推銷員問題（TSP）、工作車間排程（Job-Shop Scheduling）與車輛路徑問題（VRP）等其他組合最佳化問題，以更廣泛地評估推理與最佳化能力。
- **多領域評估（Multi-Domain Evaluation）：** 在資料中心遷移之外引入新的作業領域（例如營建施工順序、供應鏈協調、衛星任務排程），以評估遷移學習與領域適應能力。
- **提示策略變體（Prompting Strategy Variations）：** 系統性研究思維鏈（chain-of-thought）提示、逐步推理鷹架、驗證提示（verification prompts）以及檢索增強生成（RAG）對排程可行性與約束遵守度的影響。
- **為求解器生成程式碼（Code-Generation for Solvers）：** 鑑於現代 LLM 產出與執行程式碼的能力日益增強，評估模型針對給定排程問題生成完整且正確之 CP-SAT 求解器程式的表現，並比較直接排程輸出與求解器輔助輸出之間的差異。

### 13. 參考文獻（References）

- [1] K. Valmeekam, M. Marquez, A. Olmo, S. Sreedharan, and S. Kambhampati, “PlanBench: An Extensible Benchmark for Evaluating Large Language Models on Planning and Reasoning about Change,” arXiv:2206.10498, 2022.
- [2] R. Ramamonjison, T. T. Yu, R. Li, et al., “NL4Opt Competition: Formulating Optimization Problems Based on Their Natural Language Descriptions,” arXiv:2303.08233, 2023.
- [3] C. Huang, Z. Tang, S. Hu, R. Jiang, X. Zheng, D. Ge, B. Wang, and Z. Wang, “ORLM: A Customizable Framework in Training Large Models for Automated Optimization Modeling,” arXiv:2405.17743, 2024 (v5, 2025).
- [4] M. AhmadiTeshnizi, P. Wang, J. Liu, et al., “OptiMUS: Scalable Optimization Modeling with Solvers and Large Language Models,” arXiv:2407.19633, 2024.
- [5] T. Ahmed and S. Choudhury, “LM4OPT: Unveiling the Potential of Large Language Models for Optimization Modeling,” arXiv:2403.01342, 2024.
- [6] C. Huang, Y. Jin, W. Yu, et al., “MAMO: A Mathematical Modeling Benchmark with Solvers,” arXiv:2405.13144, 2024.
- [7] H. Abgaryan, A. Harutyunyan, T. Cazenave, et al., “LLMs can Schedule,” arXiv:2408.06993, 2024.
- [8] H. Abgaryan, A. Harutyunyan, T. Cazenave, et al., “Starjob: A Dataset for LLM-Driven Job Shop Scheduling,” arXiv:2503.01877, 2025.
- [9] T. Zhang, Y. Shen, W. Luo, Y. Zhang, H. Liang, F. Yang, M. Lin, Y. Qiao, W. Chen, B. Cui, W. Zhang, and Z. Zhou, “CFBench: A Comprehensive Constraints-Following Benchmark for LLMs,” arXiv:2408.01122, 2024.
- [10] M. Zuo, A. F. Velez, X. Li, et al., “Planetarium: A Rigorous Benchmark for Translating Text to Structured Planning Languages,” arXiv:2407.03321, 2025.
- [11] B. Chen, A. A. Babikian, S. Feng, et al., “LLM-based Satisfiability Checking of String Requirements by Consistent Data and Checker Generation,” arXiv:2506.16639, 2025.
- [12] F. Voboril, V. Ramaswamy, S. Szeider, et al., “Generating Streamlining Constraints with Large Language Models,” arXiv:2408.10268, 2025.
- [13] J. Wei, X. Wang, D. Schuurmans, M. Bosma, B. Ichter, F. Xia, E. H. Chi, Q. V. Le, and D. Zhou, “Chain-of-Thought Prompting Elicits Reasoning in Large Language Models,” arXiv:2201.11903, 2022.
- [14] S. Yao, D. Yu, J. Zhao, I. Shafran, T. L. Griffiths, Y. Cao, and K. Narasimhan, “Tree of Thoughts: Deliberate Problem Solving with Large Language Models,” arXiv:2305.10601, 2023.
- [15] S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao, “ReAct: Synergizing Reasoning and Acting in Language Models,” arXiv:2210.03629, 2022.
- [16] L. Gao, A. Madaan, S. Zhou, U. Alon, P. Liu, Y. Yang, J. Callan, and G. Neubig, “PAL: Program-Aided Language Models,” arXiv:2211.10435, 2022.

### 附錄（Appendix）

#### 第二階段 a：多約束交互作用範例提示詞（Phase IIa: Multi-Constraint Interaction Sample Prompt）

你是一位專案排程員，任務是為資源受限專案排程問題建立一份可行排程。

- `Task_5`：工期 5 個時間單位，需要資源：`Resource_2`、`Resource_3`
- `Task_2`：工期 8 個時間單位，需要資源：`Resource_2`、`Resource_1`，不可早於時間 14 開始
- `Task_7`：工期 10 個時間單位，不可早於時間 3 開始
- `Task_4`：工期 4 個時間單位，相依於：`Task_7`，不可早於時間 17 開始，必須於時間 53 前完成
- `Task_6`：工期 7 個時間單位，相依於：`Task_2`、`Task_5`，不可早於時間 4 開始
- `Task_8`：工期 3 個時間單位，相依於：`Task_7`、`Task_5`、`Task_2`，不可早於時間 10 開始
- `Task_10`：工期 1 個時間單位，相依於：`Task_2`、`Task_7`、`Task_4`，不可早於時間 15 開始，必須於時間 58 前完成
- `Task_11`：工期 3 個時間單位，需要資源：`Resource_1`、`Resource_3`，相依於：`Task_7`、`Task_5`、`Task_8`、`Task_6`，不可早於時間 6 開始
- `Task_3`：工期 4 個時間單位，需要資源：`Resource_2`，相依於：`Task_7`、`Task_6`、`Task_5`，必須於時間 73 前完成
- `Task_1`：工期 5 個時間單位，相依於：`Task_10`、`Task_6`、`Task_8`，不可早於時間 8 開始，必須於時間 47 前完成
- `Task_9`：工期 2 個時間單位，需要資源：`Resource_1`，相依於：`Task_6`、`Task_1`，必須於時間 63 前完成
- `Task_12`：工期 4 個時間單位，需要資源：`Resource_3`，相依於：`Task_3`、`Task_4`、`Task_5`、`Task_6`、`Task_10`
- `Resource_1`：容量 3（可同時處理 3 項任務），停機時間窗：8–10 不可用
- `Resource_2`：容量 1（可同時處理 1 項任務），停機時間窗：18–20 不可用
- `Resource_3`：容量 1（可同時處理 1 項任務），停機時間窗：33–37 不可用
- `Task_2` 與 `Task_7` 不可同時執行
- `Task_4` 與 `Task_9` 不可同時執行
- `Task_10` 與 `Task_9` 不可同時執行
- `Task_10` 與 `Task_12` 不可同時執行
- `Task_11` 與 `Task_12` 不可同時執行
- `Task_7` 與 `Task_11` 不可同時執行
- `Task_7` 與 `Task_6` 不可同時執行
- `Task_9` 與 `Task_12` 不可同時執行
- `Task_2` 與 `Task_4` 不可同時執行
- `Task_2` 與 `Task_6` 不可同時執行
- `Task_8` 與 `Task_3` 不可同時執行
- `Task_6` 與 `Task_1` 不可同時執行
- `Task_2` 與 `Task_11` 不可同時執行
- `Task_2` 與 `Task_10` 不可同時執行
- `Task_10` 與 `Task_11` 不可同時執行
- `Task_8` 與 `Task_9` 不可同時執行
- `Task_2` 與 `Task_1` 不可同時執行
- `Task_4` 與 `Task_12` 不可同時執行
- `Task_6` 與 `Task_3` 不可同時執行
- `Task_5` 與 `Task_7` 不可同時執行
- `Task_4` 與 `Task_8` 不可同時執行
- `Task_10` 與 `Task_1` 不可同時執行
- `Task_2` 與 `Task_8` 不可同時執行
- `Task_4` 與 `Task_11` 不可同時執行
- `Task_5` 與 `Task_3` 不可同時執行
- `Task_7` 與 `Task_9` 不可同時執行
- `Task_7` 與 `Task_3` 不可同時執行
- `Task_6` 與 `Task_10` 不可同時執行
- `Task_8` 與 `Task_12` 不可同時執行
- `Task_11` 與 `Task_1` 不可同時執行
- `Task_7` 與 `Task_10` 不可同時執行
- `Task_7` 與 `Task_1` 不可同時執行
- `Task_8` 與 `Task_10` 不可同時執行
- `Task_3` 與 `Task_9` 不可同時執行
- `Task_5` 與 `Task_1` 不可同時執行
- `Task_7` 與 `Task_8` 不可同時執行
- `Task_8` 與 `Task_1` 不可同時執行
- `Task_5` 與 `Task_6` 不可同時執行
- `Task_5` 與 `Task_10` 不可同時執行
- `Task_5` 與 `Task_8` 不可同時執行
- `Task_4` 與 `Task_1` 不可同時執行
- `Task_5` 與 `Task_4` 不可同時執行
- `Task_6` 與 `Task_9` 不可同時執行
- `Task_3` 與 `Task_12` 不可同時執行
- `Task_4` 與 `Task_3` 不可同時執行
- `Task_1` 與 `Task_12` 不可同時執行
- `Task_11` 與 `Task_3` 不可同時執行
- `Task_4` 與 `Task_6` 不可同時執行
- `Task_5` 與 `Task_9` 不可同時執行
- `Task_3` 必須先完成，`Task_12` 才能開始
- `Task_2` 必須先完成，`Task_10` 才能開始
- `Task_2` 必須先完成，`Task_6` 才能開始
- `Task_7` 必須先完成，`Task_3` 才能開始
- `Task_4` 必須先完成，`Task_12` 才能開始
- `Task_6` 必須先完成，`Task_9` 才能開始
- `Task_7` 必須先完成，`Task_8` 才能開始
- `Task_10` 必須先完成，`Task_1` 才能開始
- `Task_7` 必須先完成，`Task_11` 才能開始
- `Task_5` 必須先完成，`Task_12` 才能開始
- `Task_6` 必須先完成，`Task_1` 才能開始
- `Task_8` 必須先完成，`Task_1` 才能開始
- `Task_1` 必須先完成，`Task_9` 才能開始
- `Task_7` 必須先完成，`Task_10` 才能開始
- `Task_6` 必須先完成，`Task_12` 才能開始
- `Task_5` 必須先完成，`Task_8` 才能開始
- `Task_7` 必須先完成，`Task_4` 才能開始
- `Task_4` 必須先完成，`Task_10` 才能開始
- `Task_6` 必須先完成，`Task_3` 才能開始
- `Task_10` 必須先完成，`Task_12` 才能開始
- `Task_2` 必須先完成，`Task_8` 才能開始
- `Task_5` 必須先完成，`Task_11` 才能開始
- `Task_8` 必須先完成，`Task_11` 才能開始
- `Task_5` 必須先完成，`Task_3` 才能開始
- `Task_6` 必須先完成，`Task_11` 才能開始
- `Task_5` 必須先完成，`Task_6` 才能開始

請建立一份可行排程，在遵守所有約束條件的前提下最小化總專案工期（makespan）。
請依下列 JSON 格式結構提供你的解答：

```json
{
  "makespan": <total_duration>,
  "schedule": [
    {
      "task": "<task_id>",
      "start_time": <start_time>,
      "end_time": <end_time>,
      "resources": ["<resource_id>"]
    }
  ]
}
```

#### 第二階段 b：真實世界資料遷移範例提示詞（Phase IIb: Real-World Data Migration Sample Prompt）

你正在管理一項從 Facility 1 遷移至 Facility 2 的關鍵資料中心遷移作業。此遷移涉及 2 座伺服器機櫃，必須審慎搬遷以最小化總停機時間。

**遷移概覽（MIGRATION OVERVIEW）：**
- 機櫃數量：2
- 總任務數：10
- 每座機櫃的遷移階段：`Shutdown -> Unrack -> Transport -> Install -> Test`
- 複雜度層級：1

**遷移任務（MIGRATION TASKS）：**
每座機櫃必須依序執行下列步驟：
`Rack_1`：
- `Rack_1_shutdown`：27 分鐘，需要資源：`IT_Team`
- `Rack_1_unrack`：40 分鐘，需要資源：`DC_Crew`、`Forklift`，不可早於第 4 分鐘開始
- `Rack_1_transport`：33 分鐘，需要資源：`Convoy`
- `Rack_1_install`：45 分鐘，需要資源：`DC_Crew`、`Forklift`
- `Rack_1_test`：32 分鐘，需要資源：`IT_Team`、`Network_Engineers`
`Rack_2`：
- `Rack_2_shutdown`：26 分鐘，需要資源：`IT_Team`
- `Rack_2_unrack`：20 分鐘，需要資源：`DC_Crew`、`Forklift`，必須於第 52 分鐘前完成
- `Rack_2_transport`：58 分鐘，需要資源：`Convoy`，不可早於第 32 分鐘開始
- `Rack_2_install`：41 分鐘，需要資源：`DC_Crew`、`Forklift`，不可早於第 43 分鐘開始，必須於第 300 分鐘前完成
- `Rack_2_test`：34 分鐘，需要資源：`IT_Team`、`Network_Engineers`

**可用資源（AVAILABLE RESOURCES）：**
- `IT_Team`：可同時處理 2 項任務
- `DC_Crew`：可同時處理 3 項任務
- `Network_Engineers`：可同時處理 2 項任務
- `Forklift`：一次僅可處理 1 項任務
- `Convoy`：一次僅可處理 1 項任務（停機時段：第 169–203 分鐘不可用，第 41–88 分鐘不可用）

**關鍵跨機櫃相依關係（CRITICAL INTER-RACK DEPENDENCIES）：**
下列任務存在跨機櫃相依關係：
- `Rack_2_shutdown` 必須完成後才能執行 `Rack_1_test`

**設備衝突（EQUIPMENT CONFLICTS）：**
下列任務對因共用設備而不可同時執行：
- `Rack_1_install` 與 `Rack_2_unrack`（兩者皆需 `Forklift`、`DC_Crew`）
- `Rack_1_install` 與 `Rack_2_install`（兩者皆需 `Forklift`、`DC_Crew`）
- `Rack_1_install` 與 `Rack_1_unrack`（兩者皆需 `Forklift`、`DC_Crew`）
- `Rack_1_unrack` 與 `Rack_2_install`（兩者皆需 `Forklift`、`DC_Crew`）
- `Rack_1_unrack` 與 `Rack_2_unrack`（兩者皆需 `Forklift`、`DC_Crew`）

**前置相依約束（PRECEDENCE CONSTRAINTS）：**
- `Rack_1_shutdown` 必須先完成，`Rack_1_unrack` 才能開始
- `Rack_1_unrack` 必須先完成，`Rack_1_transport` 才能開始
- `Rack_1_transport` 必須先完成，`Rack_1_install` 才能開始
- `Rack_1_install` 必須先完成，`Rack_1_test` 才能開始
- `Rack_2_shutdown` 必須先完成，`Rack_2_unrack` 才能開始
- `Rack_2_unrack` 必須先完成，`Rack_2_transport` 才能開始
- `Rack_2_transport` 必須先完成，`Rack_2_install` 才能開始
- `Rack_2_install` 必須先完成，`Rack_2_test` 才能開始
- `Rack_2_shutdown` 必須先完成，`Rack_1_test` 才能開始

**約束條件（CONSTRAINTS）：**
1. 每座機櫃的任務必須依循順序：`Shutdown -> Unrack -> Transport -> Install -> Test`
2. 任務需要具有限容量的特定人力小組與設備
3. 資源具有排定的停機時間窗（休息、維護）
4. 部分任務具有時間窗限制（最早開始、最晚完成）
5. 共用有限設備的任務不可同時執行
6. 必須遵守跨機櫃相依關係

**目標（OBJECTIVE）：**
建立一份遷移排程，在遵守所有約束條件的前提下於可行時間內完成所有任務。
請依下列 JSON 格式結構提供你的解答：

```json
{
  "makespan": <total_duration>,
  "schedule": [
    {
      "task": "<task_id>",
      "start_time": <start_time>,
      "end_time": <end_time>,
      "resources": ["<resource_id>"]
    }
  ]
}
```

#### 模型輸出範例錯誤分析（Error Analysis on Model Output Sample）

**提示詞（Prompt）：**
你是一位專案排程員，任務是為資源受限專案排程問題建立一份可行排程。

- `Task_5`：工期 3 個時間單位
- `Task_3`：工期 7 個時間單位，需要資源：`Resource_1`，不可早於時間 5 開始，必須於時間 16 前完成
- `Task_1`：工期 2 個時間單位，需要資源：`Resource_2`，相依於：`Task_3`，不可早於時間 10 開始
- `Task_2`：工期 5 個時間單位，需要資源：`Resource_3`、`Resource_1`，相依於：`Task_5`，不可早於時間 6 開始
- `Task_4`：工期 6 個時間單位，相依於：`Task_2`、`Task_1`，必須於時間 27 前完成
- `Task_6`：工期 6 個時間單位，相依於：`Task_3`，不可早於時間 3 開始，必須於時間 20 前完成
- `Task_7`：工期 8 個時間單位，相依於：`Task_5`、`Task_1`，不可早於時間 9 開始
- `Task_8`：工期 2 個時間單位，需要資源：`Resource_2`，相依於：`Task_5`、`Task_1`、`Task_4`，不可早於時間 4 開始
- `Resource_1`：容量 1（可同時處理 1 項任務）
- `Resource_2`：容量 1（可同時處理 1 項任務），停機時間窗：4–9 不可用
- `Resource_3`：容量 1（可同時處理 1 項任務），停機時間窗：6–9 不可用
- `Task_5` 與 `Task_2` 不可同時執行
- `Task_5` 與 `Task_1` 不可同時執行
- `Task_3` 與 `Task_1` 不可同時執行
- `Task_5` 與 `Task_6` 不可同時執行
- `Task_3` 與 `Task_8` 不可同時執行
- `Task_3` 與 `Task_7` 不可同時執行
- `Task_1` 與 `Task_7` 不可同時執行
- `Task_3` 與 `Task_4` 不可同時執行
- `Task_5` 與 `Task_4` 不可同時執行
- `Task_4` 與 `Task_6` 不可同時執行
- `Task_4` 與 `Task_8` 不可同時執行
- `Task_2` 與 `Task_8` 不可同時執行
- `Task_6` 與 `Task_7` 不可同時執行
- `Task_2` 與 `Task_7` 不可同時執行
- `Task_1` 與 `Task_4` 不可同時執行
- `Task_7` 與 `Task_8` 不可同時執行
- `Task_1` 與 `Task_2` 不可同時執行
- `Task_4` 與 `Task_7` 不可同時執行
- `Task_1` 與 `Task_6` 不可同時執行
- `Task_5` 與 `Task_7` 不可同時執行
- `Task_6` 與 `Task_8` 不可同時執行
- `Task_3` 必須先完成，`Task_1` 才能開始
- `Task_5` 必須先完成，`Task_2` 才能開始
- `Task_2` 必須先完成，`Task_4` 才能開始
- `Task_5` 必須先完成，`Task_7` 才能開始
- `Task_3` 必須先完成，`Task_6` 才能開始
- `Task_1` 必須先完成，`Task_4` 才能開始
- `Task_1` 必須先完成，`Task_7` 才能開始
- `Task_5` 必須先完成，`Task_8` 才能開始
- `Task_1` 必須先完成，`Task_8` 才能開始
- `Task_4` 必須先完成，`Task_8` 才能開始

請建立一份可行排程，在遵守所有約束條件的前提下最小化總專案工期（makespan）。
請依下列 JSON 格式結構提供你的解答：

```json
{
  "makespan": <total_duration>,
  "schedule": [
    {
      "task": "<task_id>",
      "start_time": <start_time>,
      "end_time": <end_time>,
      "resources": ["<resource_id>"]
    }
  ]
}
```

**模型嘗試求解輸出（Model Solution Attempt）：**

```json
{
  "makespan": 23,
  "schedule": [
    {"task": "Task_5", "start_time": 0, "end_time": 3, "resources": []},
    {"task": "Task_3", "start_time": 5, "end_time": 12, "resources": ["Resource_1"]},
    {"task": "Task_1", "start_time": 12, "end_time": 14, "resources": ["Resource_2"]},
    {"task": "Task_2", "start_time": 14, "end_time": 19, "resources": ["Resource_1", "Resource_3"]},
    {"task": "Task_6", "start_time": 12, "end_time": 18, "resources": ["Resource_1"]},
    {"task": "Task_4", "start_time": 19, "end_time": 25, "resources": []},
    {"task": "Task_7", "start_time": 14, "end_time": 22, "resources": []},
    {"task": "Task_8", "start_time": 25, "end_time": 27, "resources": ["Resource_2"]}
  ]
}
```

**不可行性分析（Infeasibility Analysis）：**
- 資源容量違規：`Resource_1` 在時間 14 共有 2 項任務，容量上限為 1
- 資源容量違規：`Resource_1` 在時間 15 共有 2 項任務，容量上限為 1
- 資源容量違規：`Resource_1` 在時間 16 共有 2 項任務，容量上限為 1
- 資源容量違規：`Resource_1` 在時間 17 共有 2 項任務，容量上限為 1
- 互斥約束違規：`Task_6` 與 `Task_7` 時段重疊
- 互斥約束違規：`Task_2` 與 `Task_7` 時段重疊
- 互斥約束違規：`Task_4` 與 `Task_7` 時段重疊
- 互斥約束違規：`Task_1` 與 `Task_6` 時段重疊


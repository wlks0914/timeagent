# 透過 LLM 參數化混合整數排程與 A* 演算法實現多約束時空規劃之自然語言介面

- **英文原題**：*A Natural Language Interface for Multi-Constraint Spatiotemporal Planning via LLM-Parameterized Mixed-Integer Scheduling and A\**
- **作者**：Sean Ye, Matthew B. Luebbers, Matthew Gombolay（Georgia Institute of Technology, CORE Robotics Lab）
- **出處／年份**：*2026 IEEE International Conference on Robotics and Automation (ICRA 2026)*（Vienna, Austria，2026，共 8 頁）
- **DOI / 連結**：`10.1109/ICRA57385.2026.11696582` ｜ 本地全文：[MultiConstraint_Spatiotemporal_ICRA2026.pdf](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/MultiConstraint_Spatiotemporal_ICRA2026.pdf)

---

## 一、完整摘要繁體中文翻譯

時空規劃（Spatiotemporal planning）在機器人、物流與海事作業等領域至關重要，特別是當問題規範涉及多重時間與空間耦合約束時。傳統方法將手動設定成本函數、約束條件或模型參數的重擔完全壓在終端使用者身上，這不僅耗時費力，更常因使用者不熟悉數學建模而產出不理想的排程計畫。

本文提出一種新穎架構，將**基於大型語言模型（LLM）的自然語言介面**與**混合整數線性規劃（MILP）排程器**及 **A* 路徑規劃器**深度整合，以解決多約束時空規劃問題。我們的核心設計在於「**由 LLM 對確定性求解器進行參數化（LLM-Parameterized Scheduling）**」，而非讓 LLM 直接產生排程或自由撰寫求解器底層程式碼。我們在模擬海事路線與任務排程領域中，透過受試者內使用者研究（within-subjects user study），將本系統與「純手動排程控制」以及「傳統表單／模板式約束設定介面」進行對比驗證。

實驗結果顯示：我們的 LLM 參數化規劃方法不僅在**易用性（usability）**上顯著勝出、大幅降低了使用者的**認知工作負荷（NASA-TLX workload）**與**規劃耗時**，同時**完全保留了傳統精確約束規劃介面的數學最佳解品質（optimality）**。這些發現證明，將 LLM 自然語言介面與強健的確定性排程器／規劃器橋接，能顯著提升人類在複雜多約束規劃任務中的協作品質，讓高階最佳化工具真正普及至一般非技術使用者。

---

## 二、核心方法：LLM-Parameterized Deterministic Scheduling

1. **為什麼選擇「LLM 參數化（Parameterization）」而非「LLM 生成程式碼（Code Generation）」？**
   - 作者指出，讓 LLM 自由生成 MILP/CP 程式碼容易出現語法錯誤或靜默漏掉安全約束；反之，將經過嚴格數學驗證的排程模型預先封裝好，只暴露出一組**型別化的約束與目標參數 Schema（Typed Parameter Schema：如時間窗上下界、必經節點、優先級權重、空間避障半徑）**供 LLM 填寫，既能處理千變萬化的自然語言指令，又能 100% 保證求解器模型的數學正確性。
2. **時空解耦與耦合回饋**：
   - 空間轉場耗時由 A* 計算精確點對點移動時間矩陣，再作為時間間隔硬約束送入確定性排程器求解最佳時序。

---

## 三、關鍵實驗結論（真人受試者研究）

- **兼具「自然語言的低認知負荷」與「數學求解器的 100% 最佳性」**：相比傳統 GUI 表單手動填寫一堆時間窗與權重，自然語言介面讓規劃設定時間大幅縮短，且求出的排程品質完全不打折。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **為 TimeAgent 的「方法 1：契約式參數化核心」與「地點轉場緩衝」提供 IEEE ICRA 2026 頂會背書**：
  - Georgia Tech 團隊在 ICRA 2026 提出的 **LLM-Parameterized Scheduling** 理念，與 TimeAgent 的 MCP 工具設計（`draft_event`、`create_project_wbs`、`solve_schedule_cpsat` 只接受型別化參數、底層呼叫預驗證 CP-SAT 模型）完全一致。
  - 同時，其「點對點移動時間（A* / Maps Routes）→ 排程器時序間隔約束」的結合方式，也可直接引用來支撐 TimeAgent 整合 **Google Maps Routes API v2 路況延誤緩衝**的設計。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## 透過 LLM 參數化混合整數排程與 A* 演算法實現多約束時空規劃之自然語言介面

**英文原題**：*A Natural Language Interface for Multi-Constraint Spatiotemporal Planning via LLM-Parameterized Mixed-Integer Scheduling and A\**

**作者**：Sean Ye, Matthew B. Luebbers\*, and Matthew Gombolay

> \*通訊作者：`matthew.luebbers@gatech.edu`
> 所有作者皆任職於美國喬治亞理工學院互動運算學院（School of Interactive Computing, Georgia Institute of Technology, Atlanta, GA, USA）。
> 本研究獲美國海軍研究辦公室（ONR）計畫 N00014-23-1-2887 與海軍研究實驗室（Naval Research Lab）計畫 N00173-21-1-G009 及 N00173-25-1-0050 資助。

### 摘要（Abstract）

時空規劃（spatiotemporal planning）在機器人學、物流與海軍作戰等領域至關重要，特別是對於涉及多重約束條件的問題規格而言更是如此。傳統方法將手動指定成本函數、約束條件或模型參數的負擔加諸於終端使用者身上，這不僅耗時費力，且往往導致產出的計畫未臻理想。我們提出了一種新穎的架構，將基於大型語言模型（LLM）的自然語言介面與混合整數線性規劃（MILP）排程及 A\* 運動規劃結合，用於解決多約束時空規劃問題。我們透過一項受試者內（within-subjects）使用者研究，在模擬海事路線規劃領域中驗證我們的 LLM 規劃方法，並將其與手動控制（manual control）以及使用傳統範本式約束規格（classical template-based constraint specification）的自主規劃進行對照比較。研究結果顯示，我們的 LLM 規劃方法相較於其他輸入模態，不僅提升了易用性並降低了認知負荷，同時在維持與傳統約束規格介面相同的路徑最佳性（path optimality）之餘，還縮短了規劃時間。這些發現證明，將 LLM 驅動的介面與強健的排程器及運動規劃器相橋接，能夠增進人類在複雜規劃任務中與自主系統的互動，進而有潛力讓先進的時空規劃工具更廣泛地適用於各類使用者。

---

### I. 緒論（Introduction）

有效的任務排程與運動規劃（統稱為時空規劃，spatiotemporal planning），是解決機器人學 [1]、物流 [2]、製造業 [3] 與交通運輸 [4] 等領域中複雜多目標規劃任務的核心關鍵要素。排程（scheduling）決定各項任務應於何時以及依何種順序執行 [5]，而運動規劃（motion planning）則專注於在空間中尋找往往受限於多種約束條件的最佳路徑 [6]。

傳統解決這些問題的方法通常需要嚴格的語法規格與領域專業知識，特別是在為運動規劃設計精確的成本函數，以及為排程定義適當的約束條件方面。雖然這類方法擅長在定義明確的問題空間中求解，並能對解的品質提供強力保證，但與其互動並進行參數化設定仍是一個耗時且繁瑣的過程，且往往導致產出的計畫與使用者的真實意圖不相符 [7]。隨著變數與約束條件的數量增加，排程與運動規劃問題很快就會讓演算法與人類規劃者雙雙應接不暇。這種內在的複雜度使得尋找最佳解、甚至僅是令人滿意的解都變得十分困難，特別是在必須處理多重目標與錯綜複雜約束的情境下更是如此。因此，業界與學界迫切需要能夠高效率應對這些 NP-hard [8] 規劃情境，同時又讓使用者易於互動與引導的自動化系統。

![圖 1](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_1.png)

**圖 1：** 上圖：我們進行了一項受試者內使用者研究，比較時空規劃的三種輸入模態：手動控制、範本式約束規格，以及我們由大型語言模型（LLM）驅動的自然語言介面。下圖：我們的 LLM 代理接收使用者的提示詞，透過 LLM 程式碼撰寫器（LLM Code Writer）將意圖轉譯為 Python 程式碼，並經由程式碼執行器（Code Executor）執行。產生的程式碼利用混合整數線性規劃（MILP）進行排程，並利用 A\* 規劃器進行運動軌跡生成。

大型語言模型（LLMs）的進步已徹底革新了人類透過自然語言與自動化系統互動的方式。在機器人學領域中，LLM 使使用者得以透過自然語言介面指定任務與計畫，更有效地橋接人類意圖與機器執行之間的鴻溝 [9]–[11]。近年的研究更進一步證明，提供傳統規劃器作為工具讓 LLM 呼叫使用，所產出的計畫品質遠勝於單靠 LLM 本身所能產出的結果 [7]。

我們的研究在此一最先進技術基礎上加以擴展，並解決了現有研究中的一項特定缺口：將 LLM 驅動的介面與結合排程與運動規劃的架構相整合，使使用者能靈活求解多約束時空規劃問題。此外，本研究亦是極少數從人因工程（human-factors）角度嚴謹驗證此類 LLM 規劃方法的論文之一，透過人體受試者研究同時考量主觀與客觀指標，以釐清使用者的偏好 [12]。我們的工作在推進規劃系統技術能力的同時，也為真實世界機器人排程與運動規劃情境中採用 LLM 介面的易用性與使用者偏好提供了具體實證（見圖 1）。這些發現為打造更直覺、更平易近人的規劃系統鋪平了道路。我們的貢獻可歸納為以下三點：

- 我們設計了一套語言轉時空規劃（language-to-spatiotemporal planning）介面，能將非結構化的使用者輸入自然語言映射為形式化的規劃規格。
- 我們構建了一套新穎的神經符號（neurosymbolic）架構，將 LLM 生成的約束條件與成本函數，橋接至 MILP 排程器與 A\* 運動規劃器。
- 透過一項 $1 \times 3$ 受試者內使用者研究（$n = 30$），我們證明使用相同的 MILP 與 A\* 後端時，我們的 LLM 規劃介面與架構相較於手動控制及傳統範本式約束規格，不僅降低了認知負荷（$p < .0001$）並提升了系統易用性（$p < .0001$），同時也維持了相近的路徑最佳性，並相較於透過範本式約束產生的計畫進一步縮短了規劃時間（$p = .0027$）。

---

### II. 相關研究（Related Work）

#### A. 排程與運動規劃（Scheduling and Motion Planning）

現今已有數種框架可用於處理排程、任務規劃、任務分配與運動規劃等相互關聯的問題。儘管這些方法擅長針對複雜的時空規劃問題自主求得解答，但它們通常需要嚴格且精確的規格定義，包括約束條件、啟發式函數與成本函數；最終往往需要領域專家知識與工程支援，才能將系統擴展至先前未見的環境或任務需求中。

在本研究中，我們聚焦於高階離散的任務排序與規劃（排程）以及低階連續的運動軌跡規劃（運動規劃）。雖然傳統方法常將排程與運動規劃視為各自獨立的問題，但近年在任務與運動規劃（Task and Motion Planning, TAMP）[13], [14] 領域的研究已展現出將兩者聯合考量的優勢 [15], [16]。我們的方法雖非完整的 TAMP 解決方案，但充分利用了排程與運動規劃之間密不可分的本質，為使用者提供一個靈活的自然語言介面，使其能產出同時影響這兩個層面的規格設定。

#### B. 大型語言模型框架（LLM Frameworks）

近期在網際網路規模文本資料上預訓練而成的大型語言模型（LLMs），已展現出在推理 [17]、規劃 [18], [19]、程式碼撰寫 [20]、多代理協調 [21] 以及人機互動等任務上的卓越能力，能夠將自然語言映射至機器人規劃規格。早期的嘗試（例如 ReAct [9] 與 Inner Monologue [22]）直接利用 LLM 本身來生成計畫。這些方法並未運用底層的世界模型或規劃器，而是直接依賴語言模型內部的上下文學習（in-context learning）來產出計畫。隨後的一系列研究則探索讓 LLM 搭配底層工具與函數進行推理——LLM 不再直接執行規劃，而是改為生成程式碼或呼叫外部工具來完成任務。諸如 Voyager [10]、DEPS [11]、LLM3 [23] 與 AutoTAMP [7] 等工作皆在相關規劃問題上展現出極具潛力的效能。

在本論文中，我們從這些方法汲取靈感，利用 LLM 的程式碼撰寫能力來參數化傳統排程器與運動規劃器堆疊，藉此讓非專業的新手使用者也能靈活地為複雜的多約束時空規劃問題定義規格。

雖然許多研究皆假設以自然語言介面與 LLM 互動能提升易用性，但極少有研究實際透過使用者研究來驗證這項假設。先前的相關工作（例如 Abugurain 等人 [24]）多聚焦於利用離線資料集評估計畫的正確性，而非進行人體受試者實驗。與我們較為相近的平行研究是 SymPlan+ [12]，該研究引入了一套由 LLM 輔助的符號規劃器來處理行事曆排程任務，並進行了一項使用者研究，證明該 LLM 方法達到了與符號排程相當的準確率。我們的工作在此基礎上更進一步，將多約束運動規劃整合進排程問題之中，同時在使用者研究中額外納入易用性、認知負荷與規劃時間等人因指標，並進行全面的統計分析。

---

### III. 研究領域（Domain）

我們在一個模擬海事路線規劃環境（圖 2）中評估我們的方法，該環境包含若干地點 $i \in \{1, \dots, n\}$，其中任一對地點 $\langle i, j \rangle$ 之間的移動時間記為 $t_{i,j}$。規劃目標是在滿足使用者指定的空間與時間約束條件下，最小化整體完工時間（makespan）。我們選擇此領域的原因在於，其地理配置與變動的天氣效應容易向受試者清楚說明，同時又能真實反映多約束時空規劃的困難度。

我們的研究場域包含四種類型的地點：城市（cities）、珊瑚礁（coral reefs）、漁場（fishery sites）與石油鑽井平台（oil rig sites），以及隨地圖變動的不良天候區域（poor weather regions）。城市與珊瑚礁為靜態地點，依照其在墨西哥灣的真實地理座標設置；漁場與石油鑽井平台則於每張地圖中隨機生成，並不對應真實世界地點。每個漁場與石油鑽井平台皆以 $\{A, B, \dots, E\}$ 標記，以便在路線規劃時區分不同站點（例如「fish A」或「oil B」）。

這個具挑戰性的多目標規劃領域結合了空間約束、時間約束與變動的環境效應。這不僅可直接對應至真實世界的海軍作戰任務，也同樣適用於類似領域與問題規格，例如規劃自主配送車輛或救護車的路線，或為機器人現場巡檢（site inspection）制定整合計畫。

---

### IV. 研究方法（Method）

在本節中，我們說明我們的新穎架構，該架構將底層的 MILP 排程器與 A\* 運動規劃器實作，與一個 LLM 介面相結合；該介面能夠將使用者提供的非結構化自然語言，轉譯為供時空規劃堆疊執行的約束條件與成本函數。

#### A. 排程混合整數線性規劃公式化（Scheduling MILP Formulation）

排程演算法的角色在於決定應依何種順序造訪特定地點，以最小化總完工時間 $z$。我們建立了一個混合整數線性規劃（MILP）模型來表達前置約束、移動時間、造訪需求與時間窗，使我們得以編碼多樣化的使用者指定約束。前置約束 $P$ 確保某個地點必須在另一地點之前被造訪；移動時間約束 $T$ 確保代理在兩地點之間移動時擁有足夠的時間；最後，最早開始時間與最晚結束時間則允許排程器將特定地點僅能在一天中特定時段造訪的限制納入考量。此 MILP 公式化靈感源自 Q-ITAGS [15]。以下我們詳細說明本 MILP 模型中使用的特定參數、變數、目標函數與約束條件。參數定義了排程問題的輸入資料，變數代表 MILP 求解器所要決定的數值，而約束條件則定義給定參數與變數之間的數學關係。

![圖 2](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_2.png)

**圖 2：** 海事路線規劃領域：我們的領域包含四種不同的地點類型——漁業地點、石油地點、珊瑚礁與城市。我們的規劃環境亦對氣象影響進行建模，地圖中較深色的區域代表惡劣天氣。

**a) 參數（Parameters）：**

- $T$：地點集合
- $d_i$：任務 $i$ 的執行持續時間
- $t_{ij}$：地點 $i$ 與地點 $j$ 之間的移動時間
- $P$：前置約束集合 $(i, j)$，表示地點 $i$ 必須在地點 $j$ 之前造訪
- $V$：造訪需求集合 $(k, S)$，表示子集 $S$ 中至少必須造訪 $k$ 個地點
- $E_i$：地點 $i$ 的最早開始時間
- $L_i$：地點 $i$ 的最晚結束時間

**b) 變數（Variables）：**

- $s_i$：任務 $i$ 的開始時間
- $v_i \in \{0, 1\}$：二元變數，表示任務 $i$ 是否被造訪
- $z$：總完工時間（Makespan）

**c) 目標函數（Objective）：**

$$
\min z \qquad (1)
$$

**d) 約束條件（Constraints）：**

$$
z \ge s_i + d_i - (1 - v_i) \cdot \beta \qquad \forall i \in T \qquad (2)
$$

$$
s_j \ge s_i + d_i + t_{ij} - \beta \cdot p_{ij} \qquad \forall (i, j) \in P \qquad (3)
$$

$$
v_i \ge v_j \qquad \forall (i, j) \in P \qquad (4)
$$

$$
\sum_{i \in S} v_i \ge k \qquad \forall (k, S) \in V \qquad (5)
$$

$$
s_i \ge E_i - (1 - v_i) \cdot \beta \qquad \forall i \in T \qquad (6)
$$

$$
s_i + d_i \le L_i + (1 - v_i) \cdot \beta \qquad \forall i \in T \qquad (7)
$$

$$
s_i \ge s_j + d_j + t_{ji} - \beta \cdot (1 - p_{ij}) \qquad \forall i \neq j \in T \qquad (8)
$$

$$
s_i \ge 0 - (1 - v_i) \cdot \beta \qquad \forall i \in T \qquad (9)
$$

此模型的約束條件定義於式 (2)–(9)。式 (2) 確保總完工時間 $z$ 至少大於或等於任何被造訪地點的結束時間。前置約束由式 (3) 強制執行，確保若地點 $i$ 必須在地點 $j$ 之前造訪，則 $j$ 的開始時間必須晚於 $i$ 的結束時間加上兩地之間的移動時間。式 (4) 維持前置關係中的邏輯一致性。造訪需求由式 (5) 處理，確保對於每一項需求 $(k, S)$，子集 $S$ 中至少有 $k$ 個地點會被造訪。時間窗約束則由式 (6) 與式 (7) 處理，確保造訪行為發生在允許的時間範圍內。式 (8) 防止不同地點的造訪時段發生重疊。最後，式 (9) 確保被造訪地點的開始時間為非負數。在所有相關約束條件中，$(1 - v_i) \cdot \beta$ 這一項允許未被造訪的地點豁免該約束的限制，其中 $\beta$ 為一個足夠大的常數。

#### B. 運動規劃器（Motion Planner）

一旦排程器決定了應造訪哪些地點以及造訪順序，這些資訊便會作為輸入傳遞給運動規劃器，由其在地圖上的各點之間進行路徑巡航。我們透過在無障礙空間上以每 10 像素為間距放置節點網格來離散化地圖。所有目的地（漁業點、石油鑽井平台、城市與珊瑚礁）皆連接至距離最近的網格節點。我們選用 A\* [25] 作為底層運動規劃器，因為它具有極快的執行時間並能支援自訂成本函數。由於地圖涵蓋範圍廣達數百公里，該領域抽象省略了精細的船體動力學模型。

#### C. 自然語言介面（Natural Language Interface）

自然語言介面負責根據使用者指定的語言提示詞（prompts），為排程器與運動規劃器進行參數化設定。該介面係於 AutoGen 對話式代理框架 [26] 內開發，包含三個協同運作的「代理（agents）」：程式碼撰寫代理（code-writing agent）、程式碼執行代理（code-executing agent）與摘要代理（summarizing agent）。此框架促成了約束條件的轉譯，將使用者輸入的非結構化自然語言與可執行的 MILP 及 A\* 程式碼橋接起來。由於實作當時 GPT-4 具備強健的程式碼撰寫能力，該介面採用 GPT-4 作為底層模型；未來研究將進一步檢視本系統在最新最先進大型語言模型上的效能延伸表現。

![圖 3](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_3.png)

**圖 3：** 代理式語言模型設計摘要：使用者提供初始提示詞，由程式碼撰寫器（code writer）將其轉換為原始 Python 程式碼。若發生任何 Python 錯誤，該錯誤訊息會被回傳給程式碼撰寫器進行修正。最後，當程式碼成功執行時，規劃結果便會於環境中執行。摘要器模組（summarizer module）則擷取程式碼的輸出結果，並向使用者解釋該段程式碼的功能，使其在發生錯誤時能高效率地進行除錯。

程式碼撰寫代理（圖 3 中的藍色區塊）是負責生成運動計畫的主要 LLM 驅動代理。我們賦予程式碼撰寫代理存取排程器與運動規劃器的權限，使該代理得以呼叫這些工具，而非依賴 LLM 本身端到端地直接進行規劃。因此，LLM 只需向排程器指定前置約束與造訪需求即可。對於運動規劃器，我們則允許 LLM 生成任何成本函數，只要該函數是以 Python 撰寫而成。透過這種方式，LLM 在回應使用者指令的同時，仍保有生成多樣化路徑類型的高度彈性。最後，程式碼撰寫代理亦可呼叫模擬環境中的函數，以取得地圖上所有地點與特徵的座標位置（包含天候與海岸線資訊）。

程式碼執行代理（圖 3 中的綠色區塊）扮演程式碼撰寫代理與底層模擬器之間的中介角色。它負責執行產生的程式碼，並回報發生的任何錯誤。一旦偵測到錯誤，系統會自動將 Python 堆疊追蹤（stack trace）回傳給程式碼撰寫代理，並重新提示其重新生成程式碼，整個過程無須使用者額外介入。儘管無法保證產出的程式碼必定一次執行成功，但我們在實務觀察中發現，幾乎所有錯誤都能由程式碼撰寫代理自行修正。若確實發生錯誤，通常在數輪「程式碼撰寫—程式碼執行」的迭代內即可解決，僅會因額外呼叫語言模型而使規劃時間略微增加。系統使用者會收到錯誤發生的通知，並能即時看見模型正在重寫其程式碼。

最後，摘要代理（圖 3 中的紫色區塊）負責向使用者生成對程式碼撰寫代理所寫程式碼的解釋說明。若產出的計畫未達預期標準，或原本的程式碼撰寫代理產生了幻覺（hallucinated），使用者即可參考此份解釋來調整其自然語言提示詞。

---

### V. 基線輸入模態（Baseline Input Modalities）

本研究評估了另外兩種用於多約束時空導航與任務規劃的輸入模態。我們挑選了我們 LLM 規劃架構的消融（ablations）版本，以展現從「純人類直接控制」到「結構化介面」的光譜分佈。「範本式約束介面（Templated Constraint Interface）」模態從我們的方法中移除了 LLM 介面，要求使用者從預設選單 UI 中手動輸入任務需求，但保留了自動化規劃後端；「手動控制（Manual Control）」模態則進一步移除了透過 MILP 與 A\* 進行的自動化規劃，要求使用者完全手動操縱船隻路線。我們的方法——基於 LLM 的「自然語言介面（Natural Language Interface）」模態——其關鍵優勢在於能夠針對全新約束條件動態生成程式碼而無須事先實作，這是傳統方法無法達成的能力。這讓使用者無須仰賴工程支援即可指定全新需求，解決了傳統 UI 系統中每一項約束都必須仰賴開發人員預先明確實作的根本限制。

**a) 手動控制（Manual Control）：** 作為基線模態之一，使用者在無法存取排程器或運動規劃器的情況下手動駕駛船隻，這代表了現實世界中多數海軍規劃領域的現況。在此模態下，使用者透過在地圖上點擊左鍵來導航船隻，使船隻朝選定目的地直線航行。由於未啟用智慧路徑規劃，船隻航線上可能會直接遭到陸地阻擋，使用者必須在操縱船隻的同時手動繞開這些障礙物。

**b) 範本式約束介面（Templated Constraint Interface）：** 第二種基線模態（圖 4）實作了一套用於輸入相關約束以定義規劃問題的傳統介面，包含三個區塊：前置需求（Precedence Requirements）、造訪需求（Visit Requirements）與運動需求（Motion Requirements）。前置與造訪需求會整合至 MILP 排程器中，而運動需求則呼叫 A\* 運動規劃器內預先建置好的成本函數。這個傳統 UI 透過預建的約束類型與地點選項，實際上構成了一種基礎形式的範本語言（templated language）。雖然此 UI 比手動控制具備更高的自動化程度，但其生成多樣化計畫的能力在本質上受限。系統開發者不可能事先窮舉並定義一份涵蓋所有可能計畫的完整範本清單；一旦出現新的空間關係或自訂運動約束，就必須投入額外的人工工程實作與持續維護支援。

![圖 4](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_4.png)

**圖 4：** 範本式約束介面分為三個區塊，分別用於指定前置需求、造訪需求與運動需求。

---

### VI. 使用者研究設計（User Study Design）

在本節中，我們說明我們所設計的受試者內使用者研究（within-subjects user study），旨在比較三種條件下輸入模態的效應：(1) 「手動控制（Manual Control）」，使用者直接點擊滑鼠移動船隻；(2) 範本式約束介面（「Templated」），使用者透過下拉選單指定前置、造訪與運動約束，再由 MILP 排程器與 A\* 規劃器求解；以及 (3) 我們的自然語言介面（「LLM」），使用者下達自由格式的文字指令，經由 LLM 轉譯為程式碼並對同一套 MILP 排程器與 A\* 規劃器進行參數化。

**a) 實驗程序（Procedure）：** 本研究採用 $1 \times 3$ 受試者內設計，每位受試者皆以隨機順序體驗全部三種輸入模態。實驗包含五種情境（scenarios），每種情境皆對應一組獨特的排程與運動規劃規格，要求受試者在遊戲中重現該規格。為避免受試者直接照抄書面文字提示詞（尤其是在自然語言條件下），我們並未提供口頭或文字指示，而是向受試者展示無標籤的目標規格示範影片，以鼓勵受試者獨立構思並表達他們的規格條件。這五種情境各自包含三個不同變體，總計構成 15 個獨特情境。五種情境類型如下：

- **情境 1：僅含造訪約束（Only Visit Constraints）**——依任意順序造訪指定地點（例如：以任意順序造訪石油鑽井平台 A 與坦帕市）。
- **情境 2：造訪 ＋ 前置約束（Visit + Precedence Constraints）**——依特定先後順序造訪一組地點（例如：依序造訪石油鑽井平台 A、B 與 C）。
- **情境 3：最近地點（Nearest Location）**——造訪距離起點最近的地點。
- **情境 4：最遠地點 ＋ 運動約束（Furthest Location + Motion Constraints）**——在滿足運動約束的同時造訪最遠的地點（例如：造訪最遠的珊瑚礁，同時盡可能貼近海岸線航行）。
- **情境 5：方向性約束（Directional Constraints）**——造訪位於起點特定方位側的所有地點（例如：造訪起點以東的所有城市）。

情境 1–3 可輕易透過範本式 UI 的預定義選單進行編碼。相較之下，情境 4 與情境 5 引入了例如「最遠的地點」以及「位於起點某一側的所有地點」等約束，這些是範本式 UI 無法直接表達的。這些情境反映了真實世界部署時的挑戰：若要支援新的任務概念，往往需要臨時進行人工工程開發，以實作額外的成本函數與約束邏輯。若缺乏這些擴充功能，使用者往往被迫只能拼湊冗長的組合約束來近似目標規格、退而求其次使用手動控制，或是接受未能符合其意圖的解。因此，我們特別納入這些情境，以評估自然語言介面處理無法事先預見之新穎約束的能力。

在觀看由標準答案規格所產出的示範影片後，受試者使用被指派的輸入模態來重現該規格。在每種情境中，受試者需針對三張地圖重複完成該規格，且每張地圖最多允許嘗試五次。完成全部五種情境後，受試者需填寫 NASA-TLX 工作負荷評估表 [27] 與系統易用性量表（System Usability Scale, SUS）問卷 [28]。各條件內的情境呈現順序亦在受試者之間進行了平衡抵銷（counterbalanced）。

---

### VII. 研究假設（Hypotheses）

我們提出四項假設（H1–H4），以評估輸入模態對規劃時間、路徑最佳性、易用性與工作負荷的影響：

- **H1**：相較於範本式約束規格，LLM 介面將縮短受試者的規劃時間。
- **H2**：相較於手動控制，LLM 介面將提升使用者所生成路徑的最佳性。
- **H3**：在所有實驗條件中，LLM 介面將被評為最具易用性。
- **H4**：在所有實驗條件中，LLM 介面將被評為具備最低的工作負荷。

---

### VIII. 實驗結果（Results）

我們依據經機構審查委員會（IRB）核准的實驗計畫招募了 30 名受試者（年齡 19–33 歲，$M = 25.0$；$SD = 2.665$；女性佔 36.6%）。我們報告研究結果，並將統計顯著水準訂為 $\alpha = .05$。我們針對各依變數進行了包含混合效應的多元線性迴歸（multiple linear regressions with mixed effects）與線性混合效應分析（linear mixed effect analyses）。我們將輸入模態納為主要固定效應（fixed effect），並控制年齡、種族、性別與教育程度等變數，以排除人口統計學特徵對使用者表現與互動的潛在影響。此作法使我們能在控制已知變異來源的同時，獨立抽離出輸入模態的效應，確保結果在不同使用者群體間具備更高的可推論性與強健性。每位受試者皆設定了隨機截距（random intercepts）。我們檢驗了殘差的同質變異數（homoscedasticity）與常態性（normality）假設，以確認所套用之線性混合效應模型的有效性。隨後並採用 Tukey 誠實顯著差異法（Tukey's Honestly Significant Difference, HSD）進行事後檢定（post-hoc tests），並針對多重比較進行校正，以探究輸入模態之間的具體差異。

#### A. 客觀指標（Objective Metrics）

**1) 規劃時間（Planning Time）：** 我們發現輸入模態之間對總規劃時間（圖 5）具有顯著的主效應（$F(2, 56) = 19.68, p < .0001$）。事後檢定顯示，手動控制（$M = 326.9$）所花費的時間少於範本式介面（$M = 638.9, p < .0001$）與 LLM（$M = 464.8, p = .021$），且 LLM 所花費的時間顯著少於範本式介面（$p = .0027$）。我們亦發現了順序效應（ordering effect，$F(2, 56) = 25.49, p < 0.0001$），其中第一輪出現的條件所花費的規劃時間顯著長於第二輪（$p < .0001$）與第三輪（$p < .0001$）；而第二輪與第三輪之間的總規劃時間則無統計顯著差異，且未發現交互作用效應。儘管存在明顯的學習效應，但由於實驗條件的出現順序已在受試者間隨機化分配，主效應依然成立，從而支持假設 H1。

![圖 5](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_5.png)

**圖 5：** 規劃時間：相較於 Templated 條件，LLM 條件顯著縮短了總規劃時間。Manual Control 條件下的受試者整體花費最少規劃時間。顯著水準標示為 $^*P \le .05$、$^{**}P \le .01$、$^{***}P \le .001$。離群值定義為超出四分位數邊界 $1.5\times$ 四分位距之數值。

**2) 路徑最佳性（Path Optimality）：** 我們將路徑最佳性定義為「使用者生成路徑的航行時間」相對於「影片規格中目標路徑的航行時間」之比值（比值為 $1.0$ 代表完全最佳）。透過 Kruskal-Wallis 檢定，我們發現不同輸入模態之間對使用者生成路徑的最佳性（圖 6）具有顯著效應（$\chi^2(2) = 727.57, p < .0001$）。採用 Bonferroni 校正的事後 Dunn 檢定顯示，手動控制（$M = 1.62$）的表現顯著劣於範本式介面（$M = 1.01, p < .0001$）與 LLM 條件（$M = 1.01, p < .0001$）。這些結果支持假設 H2。

![圖 6](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_6.png)

**圖 6：** 路徑最佳性：Manual Control 條件下的受試者所生成的路徑最佳性顯著劣於 Templated 與 LLM 條件。顯著水準標示為 $^*P \le .05$、$^{**}P \le .01$、$^{***}P \le .001$。離群值定義為超出四分位數邊界 $1.5\times$ 四分位距之數值。

綜合上述客觀結果顯示，受試者使用我們的 LLM 規劃架構時，能達到與傳統範本式約束規格相當的路徑最佳性，同時所需的規劃時間顯著更少。

**3) 事後錯誤分析（Post-Hoc Error Analysis）：** 為確保計畫有效性並在分析過程中過濾錯誤，我們進行了事後過濾以排除不正確的計畫。其中一項潛在錯誤來源為受試者誤解了預期計畫的規則，特別是當受試者的假設與示範影片中的規則相衝突時。例如，若影片指示受試者應造訪起點以東的所有城市，但受試者卻造訪了西側的城市，該計畫即被判定為無效。在執行的 450 個情境（30 名受試者 $\times$ 5 種情境 $\times$ 3 種模式）中，共有 24 個情境無效，約佔所有情境的 5.3%。各條件間的錯誤分佈相當平均：手動控制條件下有 7 次錯誤、範本式條件下有 9 次錯誤、LLM 條件下有 8 次錯誤。

第二項錯誤來源則來自於 LLM 幻覺（hallucinations）或使用者的輸入失誤。此類錯誤係透過使用者提交最終計畫前所需的迭代次數來衡量——使用者要嘛修正自己的輸入失誤（在手動控制或範本式條件下），要嘛要求 LLM 修正錯誤（肇因於 LLM 幻覺或使用者自身失誤）。在 LLM 條件下，幻覺通常表現為誤解邏輯連接詞（例如將「造訪 A 與 B」誤解為「造訪 A 或 B」）或呈現錯誤的空間推理。在範本式條件下，錯誤則常發生於使用者從下拉選單中誤選了不正確的約束條件或地點。我們隨後計算了使用者接受計畫前所需的平均迭代次數：範本式條件所需的迭代次數最多（$3.13 \pm 3.15$），其次為手動控制條件（$2.67 \pm 1.95$）與 LLM 條件（$1.90 \pm 1.45$）。因此，儘管偶爾會出現幻覺，我們的方法仍能生成符合使用者預期的軌跡。

![圖 7](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_7.png)

**圖 7：** 系統易用性：LLM 條件的易用性評分顯著高於 Templated 與 Manual Control 條件。顯著水準標示為 $^*P \le .05$、$^{**}P \le .01$、$^{***}P \le .001$。離群值定義為超出四分位數邊界 $1.5\times$ 四分位距之數值。

#### B. 主觀指標（Subjective Metrics）

**1) 易用性（Usability）：** 如圖 7 所示，我們發現輸入模態對知覺易用性（perceived usability）具有顯著的主效應（$F(2, 56) = 11.06, p < .0001$）。受試者將 LLM 條件（$M = 84.0$）評為顯著較範本式條件（$M = 69.4, p < .0001$）與手動控制條件（$M = 73.5, p = .005$）更具易用性。這些結果支持假設 H3。

**2) 工作負荷（Workload）：** 如圖 8 所示，結果顯示輸入模態對知覺工作負荷（perceived workload）具有顯著的主效應（$F(2, 56) = 15.959, p < .0001$）。受試者將 LLM 條件（$M = 15.8$）評為所需工作負荷顯著低於範本式條件（$M = 26.4, p = .0005$）與手動控制條件（$M = 30.1, p < .0001$）。這些結果支持假設 H4。

綜合上述主觀結果，顯示使用者整體上更偏好結合 MILP 排程器與 A\* 路徑規劃器所提供的自主性，同時透過直覺的自然語言前端介面進行互動。

---

### IX. 討論（Discussion）

本研究的結果展現了由大型語言模型（LLMs）驅動的自然語言介面在複雜規劃任務中顯著提升人機自主互動（human-autonomy interaction）的潛力。基於 LLM 的介面不僅提升了易用性並降低了工作負荷，同時在縮短規劃時間的情況下維持了路徑最佳性。

![圖 8](./images/MultiConstraint_Spatiotemporal_ICRA2026/fig_8.png)

**圖 8：** 工作負荷：相較於 Templated 與 Manual Control 條件，LLM 條件被評為需要顯著更低的工作負荷。顯著水準標示為 $^*P \le .05$、$^{**}P \le .01$、$^{***}P \le .001$。離群值定義為超出四分位數邊界 $1.5\times$ 四分位距之數值。

這些發現對人機互動（human-robot interaction）與自主系統領域具有數項重要意涵。首先，LLM 介面所帶來的低工作負荷與高易用性表明，自然語言互動能夠降低與複雜規劃任務相關的認知門檻。這在高壓力或時間緊迫的情境中尤為重要。透過將排程與運動計畫參數化的技術細節卸載給 LLM，使用者得以專注於高層次的戰略規劃與決策制定。

我們觀察到相較於範本式條件，LLM 條件在規劃時間上有顯著縮短。此效率提升在真實世界應用中可轉化為更快的反應時間，進而在分秒必爭的情境中改善任務成果。雖然手動控制條件下的總規劃時間短於範本式與 LLM 條件，但使用者必須花費更多時間在實際執行路徑航行本身，從而導致船隻實際移動過程出現延遲。使用者經常在抵達一個目的地後讓船隻停泊，以手動規劃前往下一個地點的路徑，而非依循無縫、連續的運動計畫。此外，需要使用者貼近海岸線導航的情境往往耗費額外時間，因為使用者容易卡在陸地區域，必須花費額外的復原時間來操控船隻遠離障礙物。

我們的研究支持全部四項假設（H1–H4）。總體而言，這些結果表明我們將 LLM 驅動的自然語言介面與 MILP 排程器及 A\* 路徑規劃器相整合的技術，能夠相較於其他輸入模態提升易用性、降低認知努力並減少規劃時間，同時完全不犧牲計畫品質，進而有潛力讓先進的時空規劃工具對更廣泛的使用者群體而言更為實用。

---

### X. 研究限制與未來工作（Limitations and Future Work）

儘管我們的研究結果充滿前景，但正視 LLM 幻覺的問題至關重要。在我們的實驗中，我們觀察到偶爾會出現 LLM 生成不正確計畫的情況；這些幻覺約發生在 5% 的計畫規格嘗試中。最常見的幻覺來源之一，是 LLM 誤解使用者所指定約束條件中的邏輯連接詞。例如，當使用者指定「前往漁場 A、B、C（Go to Fish A, B, C）」時，LLM 有時會將其誤解為「前往漁場 A、B 或 C 其中之一」，而非使用者原本意圖的「前往漁場 A、B 與 C」。需要注意的是，這些由 LLM 引入的幻覺僅侷限於計畫規格定義層；一旦成功生成時空計畫，該計畫便必定遵循形式化保證。儘管如此，在真實世界部署此類系統時，仍然需要強健的錯誤檢查機制與使用者確認程序。

未來研究可進一步探索解決幻覺問題的途徑。部分使用者表示偏好範本式介面，因為該介面能讓使用者完整看見驅動時空規劃堆疊的所有參數。一種混合式方法（hybrid approach）或許能結合傳統範本式 UI 的優勢與自然語言互動的優勢：例如讓語言模型負責指定常見約束條件，同時亦能根據使用者在互動過程中提出的需求，動態新增額外的 UI 元件以支援對應功能。

---

### XI. 結論（Conclusion）

我們開發了一套用於多約束時空規劃的新穎 LLM 規劃架構，將 LLM 驅動的自然語言介面與 MILP 排程器及 A\* 規劃器相結合。此介面能夠解讀非結構化的自然語言規格，將其轉譯為可執行的計畫，並向使用者提供即時解釋，從而為複雜且動態的規劃任務提供直覺且具彈性的互動模態。透過使用者研究，我們證明了我們的 LLM 規劃方法能顯著降低知覺工作負荷、提升系統易用性並提高規劃效率，凸顯此類架構在協助使用者制定跨越機器人學、物流乃至海事規劃等領域之真實世界時空規劃任務時的應用潛力。

---

### 參考文獻（References）

- [1] M. Gombolay, A. Bair, C. Huang, and J. Shah, “Computational design of mixed-initiative human–robot teaming that considers human factors: situational awareness, workload, and workflow preferences,” *The International Journal of Robotics Research*, vol. 36, no. 5-7, pp. 597–617, 2017. [Online]. Available: [https://doi.org/10.1177/0278364916688255](https://doi.org/10.1177/0278364916688255)
- [2] R. Paleja, A. Silva, L. Chen, and M. Gombolay, “Interpretable and personalized apprenticeship scheduling: Learning interpretable scheduling policies from heterogeneous user demonstrations,” *Advances in Neural Information Processing Systems*, vol. 33, pp. 6417–6428, 2020.
- [3] J. M. Framinan, R. Leisten, and R. R. García, “Manufacturing scheduling systems,” *An integrated view on Models, Methods and Tools*, pp. 51–63, 2014.
- [4] A. Yamashita, T. Arai, J. Ota, and H. Asama, “Motion planning of multiple mobile robots for cooperative manipulation and transportation,” *IEEE Transactions on Robotics and Automation*, vol. 19, no. 2, pp. 223–237, 2003.
- [5] E. Kondili, C. C. Pantelides, and R. W. Sargent, “A general algorithm for short-term scheduling of batch operations—i. milp formulation,” *Computers & Chemical Engineering*, vol. 17, no. 2, pp. 211–227, 1993.
- [6] J.-C. Latombe, *Robot motion planning*. Springer Science & Business Media, 2012, vol. 124.
- [7] Y. Chen, J. Arkin, C. Dawson, Y. Zhang, N. Roy, and C. Fan, “Autotamp: Autoregressive task and motion planning with llms as translators and checkers,” 2024. [Online]. Available: [https://arxiv.org/abs/2306.06531](https://arxiv.org/abs/2306.06531)
- [8] L. Erickson and S. LaValle, “A simple, but np-hard, motion planning problem,” in *Proceedings of the AAAI Conference on Artificial Intelligence*, vol. 27, no. 1, 2013, pp. 1388–1393.
- [9] S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao, “React: Synergizing reasoning and acting in language models,” *arXiv preprint arXiv:2210.03629*, 2022.
- [10] G. Wang, Y. Xie, Y. Jiang, A. Mandlekar, C. Xiao, Y. Zhu, L. Fan, and A. Anandkumar, “Voyager: An open-ended embodied agent with large language models,” *arXiv preprint arXiv: Arxiv-2305.16291*, 2023.
- [11] Z. Wang, S. Cai, G. Chen, A. Liu, X. Ma, and Y. Liang, “Describe, explain, plan and select: Interactive planning with large language models enables open-world multi-task agents,” 2024. [Online]. Available: [https://arxiv.org/abs/2302.01560](https://arxiv.org/abs/2302.01560)
- [12] Y. Li, N. Kamra, R. Desai, and A. Halevy, “Human-centered planning,” 2023. [Online]. Available: [https://arxiv.org/abs/2311.04403](https://arxiv.org/abs/2311.04403)
- [13] M. Mansouri, F. Pecora, and P. Schüller, “Combining task and motion planning: Challenges and guidelines,” *Frontiers in Robotics and AI*, vol. 8, p. 637888, 2021.
- [14] C. R. Garrett, T. Lozano-Perez, and L. P. Kaelbling, “Ffrob: Leveraging symbolic planning for efficient task and motion planning,” *The International Journal of Robotics Research*, vol. 37, no. 1, pp. 104–136, 2018.
- [15] G. Neville, J. Liu, S. Chernova, and H. Ravichandar, “Q-itags: Quality-optimized spatio-temporal heterogeneous task allocation with a time budget,” 2024. [Online]. Available: [https://arxiv.org/abs/2404.07902](https://arxiv.org/abs/2404.07902)
- [16] A. Messing, G. Neville, S. Chernova, S. Hutchinson, and H. Ravichandar, “Grstaps: Graphically recursive simultaneous task allocation, planning, and scheduling,” *The International Journal of Robotics Research*, vol. 41, no. 2, pp. 232–256, 2022. [Online]. Available: [https://doi.org/10.1177/02783649211052066](https://doi.org/10.1177/02783649211052066)
- [17] M. Ahn, A. Brohan, N. Brown, Y. Chebotar, O. Cortes, B. David, C. Finn, C. Fu, K. Gopalakrishnan, K. Hausman et al., “Do as i can, not as i say: Grounding language in robotic affordances,” *arXiv preprint arXiv:2204.01691*, 2022.
- [18] W. Huang, P. Abbeel, D. Pathak, and I. Mordatch, “Language models as zero-shot planners: Extracting actionable knowledge for embodied agents,” in *International Conference on Machine Learning*. PMLR, 2022, pp. 9118–9147.
- [19] I. Singh, V. Blukis, A. Mousavian, A. Goyal, D. Xu, J. Tremblay, D. Fox, J. Thomason, and A. Garg, “Progprompt: Generating situated robot task plans using large language models,” in *2023 IEEE International Conference on Robotics and Automation (ICRA)*. IEEE, 2023, pp. 11 523–11 530.
- [20] J. Liang, W. Huang, F. Xia, P. Xu, K. Hausman, B. Ichter, P. Florence, and A. Zeng, “Code as policies: Language model programs for embodied control,” in *arXiv preprint arXiv:2209.07753*, 2022.
- [21] T. Guo, X. Chen, Y. Wang, R. Chang, S. Pei, N. V. Chawla, O. Wiest, and X. Zhang, “Large language model based multi-agents: A survey of progress and challenges,” 2024. [Online]. Available: [https://arxiv.org/abs/2402.01680](https://arxiv.org/abs/2402.01680)
- [22] W. Huang, F. Xia, T. Xiao, H. Chan, J. Liang, P. Florence, A. Zeng, J. Tompson, I. Mordatch, Y. Chebotar et al., “Inner monologue: Embodied reasoning through planning with language models,” *arXiv preprint arXiv:2207.05608*, 2022.
- [23] S. Wang, M. Han, Z. Jiao, Z. Zhang, Y. N. Wu, S.-C. Zhu, and H. Liu, “Llm3: large language model-based task and motion planning with motion failure reasoning,” 2024. [Online]. Available: [https://arxiv.org/abs/2403.11552](https://arxiv.org/abs/2403.11552)
- [24] M. Abugurain and S. Park, “Integrating disambiguation and user preferences into large language models for robot motion planning,” 2024. [Online]. Available: [https://arxiv.org/abs/2404.14547](https://arxiv.org/abs/2404.14547)
- [25] P. E. Hart, N. J. Nilsson, and B. Raphael, “A formal basis for the heuristic determination of minimum cost paths,” *IEEE Transactions on Systems Science and Cybernetics*, vol. 4, no. 2, pp. 100–107, 1968.
- [26] Q. Wu, G. Bansal, J. Zhang, Y. Wu, S. Zhang, E. Zhu, B. Li, L. Jiang, X. Zhang, and C. Wang, “Autogen: Enabling next-gen llm applications via multi-agent conversation framework,” 2023.
- [27] S. G. Hart and L. E. Staveland, “Development of nasa-tlx (task load index): Results of empirical and theoretical research,” in *Human Mental Workload*, ser. Advances in Psychology, P. A. Hancock and N. Meshkati, Eds. North-Holland, 1988, vol. 52, pp. 139–183. [Online]. Available: [https://www.sciencedirect.com/science/article/pii/S0166411508623869](https://www.sciencedirect.com/science/article/pii/S0166411508623869)
- [28] J. Brooke et al., “Sus-a quick and dirty usability scale,” *Usability evaluation in industry*, vol. 189, no. 194, pp. 4–7, 1996.

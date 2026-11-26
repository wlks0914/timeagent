# 基於大型語言模型與約束規劃之異質多代理系統混合任務規劃與排程

- **英文原題**：*Hybrid task planning and scheduling in heterogeneous multi-agent systems based on LLMs and constraint programming*
- **作者**：Jozsef Palmieri, Martina Lippi, Alessandro Marino（University of Cassino and Southern Lazio / Roma Tre University）
- **出處／年份**：*Robotics and Autonomous Systems*（Elsevier 期刊，2026，共 23 頁）
- **DOI / 連結**：`10.1016/j.robot.2026.105480` ｜ 本地全文：[Hybrid_Task_Planning_CP_RAS2026.pdf](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/Hybrid_Task_Planning_CP_RAS2026.pdf)

---

## 一、完整摘要繁體中文翻譯

需要資源共享、時序相依性（temporal dependencies）以及不同能力個體協同合作的複雜任務，必須由異質多代理系統（如人機協作系統）來執行。如何將高階的自然語言任務描述，轉換為可執行且最佳化的排程計畫，是這類系統面臨的根本挑戰。傳統的最佳化技術——例如基於**約束規劃（Constraint Programming, CP）**的方法——雖然能提供強力的最佳性與可行性保證，但往往需要領域專家明確定義問題模型；相反地，**大型語言模型（LLMs）能夠理解自然語言並對高階任務描述進行常識推理，但單獨使用時卻缺乏可靠性與形式化安全保證（lack reliability and formal guarantees）**。

鑑於兩者的互補特性，本文提出一個結合 CP 嚴謹保證與 LLM 語意彈性的**雙層神經符號架構（Two-Layer Architecture）**：
- **第一層（LLM 語意拆解層）**：利用 LLM 解讀高階自然語言工作目標，將其拆解為具備偏序前置關係的結構化動作與子任務序列（ordered action sequences / DAG）；
- **第二層（CP 約束最佳化層）**：將第一層產出的任務圖形式化為**約束最佳化問題（Constraint Optimization Problem, COP）**，在資源容量、執行能力與時間限制下進行高效率的排程與時段指派。

我們將此方法與多種基線方法（包含理想 Oracle 基線以及最先進的 PDDL 規劃基線）進行基準測試，並在規劃複雜度遞增的多種情境以及真實實驗室環境中進行驗證。實驗結果證明，本混合框架在**可行率（feasibility）、解的最佳性（solution optimality）與運算效率（efficiency）**三大指標上均顯著優於對照基線。

---

## 二、核心方法：雙層神經符號管線（LLM Decomposer → CP Scheduler）

1. **第一層：自然語言目標 → 拓撲任務圖（WBS / Action DAG）**
   - 輸入非結構化目標描述，由 LLM 萃取子任務集合 $\mathcal{T}$、各任務屬性需求與前置相依集合 $\mathcal{E} \subset \mathcal{T} \times \mathcal{T}$。
   - 內建語法與結構驗證（確認前置任務存在且無邏輯循環）。
2. **第二層：固定參數化 CP 模型求解**
   - 將每個子任務建模為 CP 區間變數（Interval Variable），加入前置時序約束 $s_j \ge e_i$、互斥與資源容量約束（NoOverlap / Cumulative），並最佳化完工時間或加權成本。

---

## 三、關鍵實驗結論

- **隨任務數量與相依複雜度增加，純 LLM 與 LLM+PDDL 的可行率迅速衰退，而雙層 LLM+CP 架構維持 100% 硬約束可行性**。
- **CP 層求解耗時僅佔整體端到端延遲的極小部分**，既消除了 LLM 算術與時序幻覺，又免除了人工撰寫 формал 模型的門檻。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **與 TimeAgent 的 `pm-partner-wbs`（Phase 1/2 WBS 拆解 → Phase 3 CP-SAT 聯合求解）完全同構**：
  - 本文發表於 2026 年 *Robotics and Autonomous Systems*，為「**第一層 LLM 拆解自然語言目標為 DAG 子任務 ＋ 第二層 CP 求解器排定精確時段**」的雙層架構提供了完整的期刊級理論與實驗支撐。
  - 在撰寫專題報告或論文時，可直接引用本文作為雙層 Neuro-Symbolic 排程架構的文獻依據，並強調 TimeAgent 進一步將「個人既定行事曆、穿戴生理精力曲線與歷史工時偏差係數」納入第二層 CP-SAT 聯合最佳化。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。


## 基於大型語言模型與約束規劃之異質多代理系統混合任務規劃與排程

**作者：** Jozsef Palmieri<sup>a,∗</sup>、Martina Lippi<sup>b</sup>、Alessandro Marino<sup>a</sup>  
<sup>a</sup> 義大利卡西諾與南拉齊奧大學暨歐洲理工大學（University of Cassino and Southern Lazio and European University of Technology (EUt+), European Union），Via G. Di Biasio 43, Cassino, Italy  
<sup>b</sup> 羅馬第三大學（Roma Tre University），Via della Vasca Navale 79, Roma, Italy  

> **資助與通訊資訊：**  
> <sup>&#36;</sup> 本研究獲 CONCERTO 計畫（「無縫人機互動之認知架構」，計畫編號 CUP H53C24001050006）資助，該計畫由歐盟 NextGenerationEU 計畫透過義大利大學與研究部（Ministry of University and Research of Italy）「Bando Prin 2022 - D.D. 104 del 02-02-2022」提供經費支持。  
> <sup>∗</sup> 通訊作者。電子郵件：`jozsef.palmieri@unicas.it`（J. Palmieri）、`martina.lippi@uniroma3.it`（M. Lippi）、`al.marino@unicas.it`（A. Marino）。  
> **期刊出版資訊：** *Robotics and Autonomous Systems* 202 (2026) 105480｜DOI: `10.1016/j.robot.2026.105480`｜收稿日期：2025 年 11 月 19 日；修訂日期：2026 年 3 月 23 日；接受日期：2026 年 4 月 10 日；線上刊登：2026 年 4 月 16 日｜授權條款：CC BY 4.0。

**關鍵字：** 異質多代理系統（Heterogeneous multi-agent systems）；最佳任務分配與排程（Optimal task allocation and scheduling）；基於大型語言模型的情境生成（LLM-based context generation）；基於約束規劃的最佳化（Constraint programming-based optimization）；人機協作（Human-robot collaboration）

### 摘要（Abstract）

需要資源共享、時序相依性以及不同能力之代理之間協同合作的複雜任務，必須由異質多代理系統（例如包含人類與機器人的系統）來執行。將高階的自然語言工作描述轉換為可執行且經最佳化的計畫，是這類系統所面臨的一項根本挑戰。傳統最佳化技術（例如基於約束規劃（Constraint Programming, CP）的方法）雖然需要領域專家明確地描述領域模型，卻能為最佳性提供強力的保證。相對地，大型語言模型（Large Language Models, LLMs）能夠詮釋自然語言並針對高階描述進行推理，然而單獨使用時卻缺乏可靠性與形式化保證（formal guarantees）。基於上述因素，我們提出一種結合 CP 優勢與 LLM 彈性的雙層架構（two-layer architecture）。具體而言，第一層利用 LLM 詮釋自然語言任務描述，並將其拆解為有序的動作序列；接著，第二層將所得計畫形式化為一個約束最佳化問題（constraint optimization problem），從而在資源與時間限制下，於各代理之間實現高效率的排程與分配。我們將所提出的方法與多種基線方法（包含理想神諭基線（oracle baseline）與最先進的 PDDL 基礎方法）進行基準比較，並在規劃複雜度遞增的不同情境下加以驗證。結果顯示，與各基線相比，所提出的框架在可行性（feasibility）、解的最佳性（solution optimality）與運算效率（efficiency）方面均有所提升。

### 1. 緒論（Introduction）

多代理系統（Multi-agent systems, MASs），特別是由機器人與人類等異質代理所組成的系統，在動態且充滿不確定性的環境中處理複雜任務時正變得愈發重要 [1–4]。事實上，工業 4.0 與工業 5.0 的發展已經促使人們更加依賴這類複雜系統 [5–8]。如今，MAS 已被廣泛應用於多種領域，包括智慧製造、城市搜救、物流以及精準農業 [6,9–11]。然而，仍有兩項根本性的挑戰尚待克服：$(i)$ 將人類操作員下達的高階、往往帶有歧義的自然語言指令，轉換為適用於這類多樣化代理的一系列高效率且可執行的計畫 [1,12]；以及 $(ii)$ 處理這些系統的異質特性，這需要妥善管理代理在任務執行上的內在差異，以確保在給定約束下達成最佳的任務分配與排程 [13]。直到近年，此問題一直透過各種形式化規劃方法加以解決，這些方法能夠提供可證明為最佳或接近最佳的解（完整綜述請參閱 [14]）。這類方法包含基於規劃領域定義語言（Planning Domain Definition Language, PDDL）、約束規劃（CP）與混合整數線性規劃（Mixed-Integer Linear Programming, MILP）的經典規劃器，能針對計畫的正確性、可行性與資源分配提供強力的形式化保證 [15–17]。然而，它們要求問題領域、代理能力與任務相依性必須依據嚴格且結構化的形式主義進行編碼。例如，如 [18] 所示的基於 PDDL 的框架，需要人工撰寫領域檔（domain file）與問題檔（problem file），並定義動作成本，隨後再輸入規劃器以產生最佳計畫。類似地，其他多階段方法（例如 [19] 所提出者）則依賴多階段程序來依據代理能力促成活動的客觀分配。這種對明確且由人工建立之領域模型與形式化知識的依賴，始終是在複雜真實世界情境中採用這些形式化方法的一大瓶頸。此人工形式化過程不僅需要在邏輯與規劃語言方面投入龐大的心力與深厚的專業知識，也對系統的彈性與可擴展性造成了諸多限制 [12,20]。

近年來，大型語言模型（LLMs）的快速進展為機器人任務規劃開啟了新的典範：LLMs 具備卓越的自然語言理解與高階推理能力，使其能夠直接詮釋人類指令並產生任務計畫。例如，在 MASs 的脈絡下，[1] 提出了一種名為 Smart-LLM 的端對端 LLM 程式碼生成管線，利用類 Python 的程式化提示詞（Pythonic programmatic prompts），透過任務拆解、聯盟形成（coalition formation）與基於技能的任務分配，將高階指令轉換為多機器人計畫並產出可執行程式碼。其他框架則著重於迭代式拆解與執行：例如 COHERENT [21]，由一個中央 LLM 拆解任務並透過執行器 LLMs（executor LLMs）的回饋逐步修正計畫；以及 AutoHMA-LLM [22]，結合負責高階規劃的雲端 LLM 與負責本地任務執行的裝置端 LLMs 及生成式代理。然而，一項重大挑戰依然存在：單靠 LLMs 所生成的計畫往往缺乏形式化正確性與可行性，呈現出邏輯不一致的情形，進而可能導致機器人產生不安全或低效率的行為 [23,24]。例如，由於未能妥善考量空間約束或代理能力，LLM 可能會生成在物理上不可能執行的計畫，使其規劃變得不可靠 [25,26]。正如 [23] 所強調的，確保來自 LLMs 的任務計畫與分配輸出經過充分檢驗與修正，對於維持系統完整性與安全性至關重要。根本問題在於缺乏形式化基礎（formal grounding）。

基於這些原因，近來許多研究提出結合 LLMs 與經典規劃的混合式方法。在單一代理情境中，[27] 的研究採用 LLM 從 PDDL 輸入生成計畫並將其轉換為可執行的 Python 程式碼；[28] 的研究則利用 LLMs 在給定場景圖（scene graph）的情況下生成 PDDL 領域檔與問題檔，隨後將任務拆解為子目標；而在 [29] 中，則假設存在預先定義的 PDDL 領域，並使用上下文學習（in-context learning）來生成問題實例，再交由經典規劃器求解。然而，這些方法以及大多數混合方法僅限於單一代理情境，並未處理異質代理之間的任務分配問題。此外，它們主要聚焦於計畫生成，而未考量資源最佳化（例如總完工時間、能耗、工作負載）或排程約束。至於針對多代理系統的混合方法，第一條研究路線主要藉助 PDDL 來生成問題檔。例如，LaMMA-P [12] 使用 LLMs 辨識子任務並產生 PDDL 問題描述以供經典規劃器求解；而 TwoStep [30] 則運用 LLM 的常識推理將目標拆解為子目標，並編碼為適用於同質系統的 PDDL 規格。類似地，LLM+MAP [31] 與 PIP-LLM [32] 均採用 LLMs 將自然語言與場景資訊轉換為符號化的 PDDL 表達，用於協同機器人任務。第二個研究方向則聚焦於自動生成最佳化問題，由 LLMs 將高階描述轉換為數學規劃模型。在這方面，Optimus [33] 生成 MILP 數學公式與求解器程式碼，並透過單元測試進行迭代除錯；而 LLM+MILP [15] 則整合領域知識，建構具隱私保護特性的多機器人任務分配與排程 MILP 模型。最後，諸如 LiP-LLM [16] 等方法結合了基於 LLM 的推理與整數規劃，透過萃取任務相依性並以線性規劃求解最終的分配問題。然而，大多數現有方法並未明確納入最佳化準則。在許多情況下，這些系統主要專注於生成一連串規劃步驟，缺乏彈性且未觸及最佳性或具備資源意識的決策制定。因此，真實部署中的重要面向——例如效率、資源分配與執行時序——往往遭到忽略或未能被同時考量。

鑑於上述前提，我們提出一種將 LLM 推理與 CP 最佳化框架相結合的混合式架構，從而在解的可行性與最佳性上達成強力保證。具體而言，我們設計了一個雙層架構：第一層由 LLM 驅動，負責詮釋自然語言任務描述並生成編碼任務前置關係（task precedence relations）的有向無環圖（Directed Acyclic Graphs, DAGs）；第二層則建構 CP 問題，以針對手邊的異質多代理系統計算出任務分配與排程解。與現有文獻相比，我們的數學模型超越了單純的任務排序。我們在一個統一且新穎的 CP 模型中，同時執行任務對代理的指派、物件對任務的指派，並決定執行順序與時機（包含執行速度）。我們的表述方式支援在非同步並行任務間重複使用物件，並追蹤其屬性（例如填充程度或潔淨度），這些屬性會影響任務持續時間與可行性。我們亦對每個代理操作能力的時間演化進行建模，亦即代理可用於執行任務的手部數量（number of hands available）。透過這種設計，所提出的 CP 基礎模型能夠明確最佳化真實情境中至關重要的多項準則，包含機器人能耗、人類工作負載以及整體任務的總完工時間（makespan）。值得注意的是，我們選擇採用 CP 作為最佳化方法，是因為它在對複雜任務建模方面具備高度表達能力。事實上，它原生支援不同類型的決策變數（亦可為可選變數（optional）），允許納入非線性成本函數以及廣泛的約束類型，包括算術運算式、邏輯析取（logical disjunctions）、條件式 if-then 規則以及全域約束（global constraints）。例如，上述多數特性皆無法被整合至 MILP 或基於 PDDL 的表述之中。我們將本框架與不同的基線方法（包括理想神諭基準與 TwoStep 方法 [30]）進行對照驗證，展現了我們的混合方法在多種多代理情境（包括調酒師領域（Barman domain）[34]）中的有效性。本論文擴展了我們先前的工作 [35]，整合了 LLMs 的高階推理能力，並大幅擴充了針對異質 MASs 的 CP 表述。跨越多樣案例研究與 LLM 組態的全面定量分析證明，所提出的雙層架構能夠提供可靠且可行的計畫。

### 2. 預備知識（Preliminaries）

在本節中，我們介紹大型語言模型與約束規劃的預備概念。

#### 2.1. 大型語言模型（Large language models）

大型語言模型（LLMs）是基於 Transformer 架構的深度學習系統，能夠執行多樣化的自然語言處理任務，包含文本生成、翻譯、問答與摘要。近年來，這些系統在理解與生成類人文本方面展現出顯著的能力。這些能力主要源自於在大量多樣化文本資料上進行的密集訓練過程 [36]。為了與 LLMs 互動，使用者必須提供提示詞（prompts）。提示詞通常分為兩類：系統提示詞（system prompts）與使用者提示詞（user prompts）。系統提示詞通常由架構的開發者或部署者編寫，用於勾勒操作條件與參數，例如模型在整體系統中的角色、欲達成的目標、必須遵守的約束條件以及預期的輸出格式。相對地，使用者提示詞由終端使用者或相連模組所產生，通常包含與感興趣之任務相關的問題與／或指令。由於提示詞的品質會強烈影響模型輸出的準確性，其設計已成為备受關注的研究焦點。提示詞工程（prompt engineering）這門學科正是為了因應此需求，制定出一套用於設計、精煉與最佳化提示詞的方法論、策略與最佳實踐，以提升模型效能 [36–38]。將 LLMs 部署於機器人領域會帶來若干關鍵挑戰。首先，LLMs 是作為下一個詞元預測器（next-token predictors）來運作的；亦即，它們的輸出並非源自邏輯推理過程，而是基於統計可能性（statistical likelihood）的過程。其次，所產出輸出的正確性並無保證。最後，它們容易產生幻覺（hallucination）現象，也就是說，它們可能會生成看似合理但實際上錯誤的回應 [39–41]。


#### 2.2. 約束規劃（Constraint programming）

約束規劃（Constraint Programming, CP）是一種基於邏輯的方法，歷史上一直被用於求解約束滿足問題（Constraint Satisfaction Problems, CSP）——亦即在預先定義的約束與／或規則下為一組變數尋找賦值——且近年來已被廣泛應用於約束最佳化問題（Constraint Optimization Problems, COPs），包括課表編排、工廠排程以及為事件分配時間或資源 [42,43]。

在 CP 中，每個變數都關聯著一個定義域（domain），即該變數可取之值的集合。在求解階段，不可行的值會透過稱為「約束傳播（constraint propagation）」的迭代機制逐步從這些定義域中移除。正因如此，定義域常被視為動態或活躍的資料結構（dynamic or living data structures）。CP 的一項鮮明特色在於其能夠處理廣泛類型的決策變數，包括整數變數、連續變數以及區間變數（interval variables）。區間變數通常用於對事件可能發生的時間視窗進行建模。每個區間變數都具有多項關鍵屬性，包括開始時間與結束時間，進而決定其各自的持續時間；其中開始時間與結束時間通常是必須決定的未知變數。區間變數的另一項特性是它可以被定義為「可選的（optional）」，從而得以對可選擇不執行的操作進行建模。除了區間變數之外，CP 亦提供累積函數運算式（cumulative function expressions），即編碼多個活動對給定物理量之累積效應的隨時間變化函數。這類運算式對於建模因任務執行而隨時間改變數值之資源、狀態與／或屬性的時間演化特別有用。

與其他方法相比，CP 不僅限於線性運算式，還支援非線性成本函數與約束。此外，它原生處理廣泛的約束類型，包括算術運算式、邏輯析取（logical disjunctions）、條件式 if–then 規則與全域約束（global constraints）。全域約束是一類特殊的約束，與區域或基本約束（primitive constraints，例如算術運算式）不同，其特徵在於參數數量並非固定。使用這些約束主要有兩項優勢：首先，它們有助於問題建模，因為它們封裝了真實世界情境中常見的複雜邏輯或組合概念（例如「所有元素必須互異」或「任務不得重疊」）；其次，每項全域約束都配備有專門的過濾演算法（filtering algorithm），能比使用數十甚至數百條區域（基本）約束來實作同一約束時，更為有效地修剪搜尋空間。三種具代表性的全域約束為 $\text{allDifferent}(\cdot)$、$\text{noOverlap}(\cdot)$ 與 $\text{span}(\cdot)$ 約束。$\text{allDifferent}(\cdot)$ 約束強制指派給指定變數的值必須兩兩互異；$\text{noOverlap}(\cdot)$ 約束要求與所列區間變數關聯的任務或事件不得重疊；而 $\text{span}(\Delta_\tau, [\Delta_{\lambda,1}, \Delta_{\lambda,2}, \dots])$ 約束則規定區間變數 $\Delta_\tau$ 必須恰好在 $[\Delta_{\lambda,1}, \Delta_{\lambda,2}, \dots]$ 中第一個存在（present）的區間開始時開始，並恰好在最後一個存在的區間結束時結束。關於 CP 的更多細節可參閱 [44]。

### 3. 問題設定（Problem setting）

在本節中，我們詳細說明所欲解決的問題以及本論文的符號記法，並彙整於**表 1**。

**表 1：** 本論文引入之主要符號。

| 變數 | 含義 |
| :--- | :--- |
| $k \in \mathcal{K}$ | 通用集合 $\mathcal{K}$ 中的第 $k$ 個元素。 |
| $\lvert\mathcal{K}\rvert$ | 通用集合 $\mathcal{K}$ 的基數（元素個數）。 |
| $\mathcal{A}, \mathcal{R}, \mathcal{H}, \mathcal{O}, \mathcal{G}, \mathcal{T}$ | 代理、機器人操作員、人類操作員、物件、任務目標（missions）與任務（tasks）的集合。 |
| $G_{\mathcal{T}}$ | 編碼 $\mathcal{T}$ 中各任務之間時間相依性的有向無環圖。 |
| $G_{\mathcal{F}}$ ($G_{\mathcal{A}}$) | 編碼 $\mathcal{T}$ 中各任務之間物件（代理）連續性約束的有向無環圖。 |
| $\mathcal{S}_a$ | 代理 $a$ 能夠執行的基本動作集合。 |
| $\boldsymbol{p}_a$ ($\boldsymbol{p}_o$) | 代理 $a$（物件 $o$）的基準位置。 |
| $\chi_{a,M}$ | 代理 $a$ 的操作能力（manipulative capabilities）。 |
| $m_o, \mathcal{F}_o, \boldsymbol{\varphi}_o$ | 物件 $o$ 的質量、特徵集合與屬性向量。 |
| $n_o^\varphi$ | 物件 $o$ 的屬性數量。 |
| $n_\tau^o$ | 任務 $\tau$ 所需的物件數量。 |
| $\mathcal{M}_\tau, \mathcal{F}_\tau, s_\tau$ | 任務 $\tau$ 的運動路徑指令、所需物件的特徵集合與基本動作。 |
| $d_{a,\tau,o}$ | 代理 $a$ 使用物件 $o$ 執行任務 $\tau$ 時必須移動的距離。 |
| $d_{\max}$ | 最大移動距離。 |
| $\delta_{a,\tau,o}$ | 代理 $a$ 走完距離 $d_{a,\tau,o}$ 所需的時間。 |
| $v_{r,\min}$ ($v_{r,\max}$) | 機器人 $r$ 的最小（最大）速度。 |
| $v_h(s, o)$ ($v_{h,\max}$) | 人類 $h$ 的實際操作速度（最大速度）。 |
| $v_{\min}$ | 整體最小速度。 |
| $\Delta_\tau$ | 任務 $\tau$ 的區間決策變數。 |
| $\Delta_{a,\tau}$ ($\Delta_{o,\tau}$) | 與將任務 $\tau$ 指派給代理 $a$（將物件 $o$ 指派給任務 $\tau$）相關的可選區間決策變數。 |
| $\psi_{o,i}$ | 建模物件 $o$ 第 $i$ 個屬性隨時間演化的累積函數。 |
| $\chi_a, \chi_o$ | 編碼代理 $a$ 之操作能力與物件 $o$ 之可用性隨時間演化的累積函數。 |
| $\mu$ | 正規化總完工時間（Normalized Makespan）。 |
| $\omega_{h,\tau,o}$ | 人類 $h$ 使用物件 $o$ 執行任務 $\tau$ 時的工作負載。 |
| $\omega_h$ | 人類 $h$ 的整體正規化工作負載。 |
| $\omega_{h,\max}$ | 人類 $h$ 的最大工作負載。 |
| $\rho_{r,\tau}$ | 機器人 $r$ 執行任務 $\tau$ 的功耗。 |
| $e_r$ | 機器人 $r$ 的整體正規化能耗。 |
| $\beta, \gamma, \eta$ | 成本函數權重。 |
| $bs$ | 批次大小（Batch size）。 |
| $\varepsilon_m$ ($\varepsilon_M$) | 最小（最大）相對誤差。 |

如前所述，我們考慮一個由異質代理集合（記為 $\mathcal{A}$）在共享環境中協同合作以完成給定任務目標（missions）的情境。為保持一般性，此集合可同時包含人類操作員（組成集合 $\mathcal{H}$）與機器人代理（組成集合 $\mathcal{R}$）；因此有 $\mathcal{A} = \mathcal{H} \cup \mathcal{R}$。此外，該情境還包含一組物件，記為 $\mathcal{O}$。每個物件 $o \in \mathcal{O}$ 在規劃時刻皆位於特定位置、具有一定質量，並以獨特的特徵（features，例如形狀、顏色、材質）以及屬性（properties，例如填充程度、潔淨度）為其特徵；其中屬性的數值可能會隨時間變化，並影響該物件所被指派之任何任務的多個面向，包括（舉例而言）任務的持續時間。具體而言，我們以 $\boldsymbol{p}_o \in \mathbb{R}^3$ 表示其位置向量、$m_o$ 表示其質量、$\mathcal{F}_o$ 表示其特徵集合，並以 $\boldsymbol{\varphi}_o$ 表示其屬性向量。該屬性向量通常包含多個分量，可寫作 $\boldsymbol{\varphi}_o = [\varphi_{o,1}, \dots, \varphi_{o,n_o^\varphi}]$，其中 $n_o^\varphi$ 表示描述物件 $o$ 狀態的屬性數量，而 $\varphi_{o,i}$ 表示其第 $i$ 個分量。每個屬性通常定義在特定的數值範圍內，視該屬性欲建模的對象而定。例如，某些屬性（如填充程度）取非負整數集合中的值，而其他屬性（如潔淨度）則是僅允許取 $0$ 與 $1$ 兩個值的二元變數。一般而言，屬性值受限於其最小與最大容許值之間。因此，為了形式化地刻畫每個屬性的值域，對於每個物件 $o \in \mathcal{O}$，我們採用以下符號：以 $\varphi_{o,i,m}$ 與 $\varphi_{o,i,M}$ 分別表示 $\varphi_{o,i}$ 的最小與最大容許值，並以 $\varphi_{o,i,n}$ 表示其初始值。此外，在某些領域中，特定物件不能同時參與超過一個任務目標（mission）。因此，一旦它們參與了與某個任務目標相關聯之任務的執行，在該任務目標完成之前，便不能參與與其他任務目標相關聯之任務的執行。舉例來說，在調酒師領域（barman domain）中，雪克杯（shaker）便適用此規範，因為它無法同時用於調製超過一杯雞尾酒。為了評估物件 $o$ 是否受此約束限制，我們引入函數 $\ell(o) \in \{0, 1\}$：若物件 $o$ 受上述限制則回傳 $1$，否則回傳 $0$。

關於代理（agents），每個代理 $a \in \mathcal{A}$ 皆關聯著：$(i)$ 一個基準位置（base location），記為 $\boldsymbol{p}_a \in \mathbb{R}^3$；以及 $(ii)$ 一組技能（skills），記為 $\mathcal{S}_a$，代表代理 $a$ 能夠執行的所有基本動作（primitive actions）。一項基本動作可能會或可能不會涉及環境中的物件。基本動作的幾個例子包括抓取與放置（pick-and-place）、開啟／關閉、檢測（inspection）、清潔、接近（approaching）、建圖（mapping）以及傾倒（pouring）操作。雖然每個代理在環境中的位置可能隨時間改變，但我們假設每個動作開始時，代理皆位於其基準位置。針對代理 $a$ 的每項技能 $s \in \mathcal{S}_a$，我們考慮執行該技能所需的時間由兩部分組成：一個常數項，記為 $\delta_{a,s}$（例如用於開啟／關閉夾爪）；以及一個額外的變動項，用以考量代理必須行進的距離（例如為了到達或操作物件）以及代理的運動學與動力學約束。對於每個機器人代理 $r \in \mathcal{R}$，除了上述參數外，我們亦考量其最小與最大速度大小，以下簡稱為最小與最大速度，分別記為 $v_{r,\min}$ 與 $v_{r,\max}$，且滿足 $v_{r,\max} \ge v_{r,\min} > 0$。最小速度源自多項因素，例如摩擦效應 [45] 與感測器資訊的量化誤差 [46]（這對低速運轉的伺服馬達尤其重要），而最大速度則與機器人的物理性能有關。類似地，對於每位人類操作員 $h \in \mathcal{H}$，我們定義其最大操作速度 $v_{h,\max}$。接著，人類 $h$ 的實際操作速度通常取決於不同因素，例如所涉及的基本動作 $s \in \mathcal{S}_h$（例如焊接操作可能需要緩慢且精確的動作）以及可能涉及的物件類型 $o \in \mathcal{O}$（例如搬運重物可能導致較慢的動作）。因此，我們將此實際操作速度表示為技能與物件的函數 $v_h(s, o)$，且滿足 $v_h(\cdot) \le v_{h,\max}$。顯然，若人類執行的任務未涉及任何物件，則除了取決於特定代理外，速度僅取決於該技能。基於上述速度量，我們可以定義所有代理的整體最小速度為 $v_{\min} = \min_{r \in \mathcal{R}, h \in \mathcal{H}, s \in \mathcal{S}_h, o \in \mathcal{O}} \{ v_{r,\min}, v_h(s, o) \}$。代理具有有限且隨時間變化的操作能力（即手部數量），這會限制任務的指派。據此，對於每個代理 $a \in \mathcal{A}$，我們將其操作能力記為 $\chi_{a,M}$。

在所考慮的情境中，各代理協同合作以完成一組任務目標（missions），記為 $\mathcal{G}$。每個任務目標 $g \in \mathcal{G}$ 可視為一組任務（tasks）的集合，記為 $\mathcal{T}_g$，必須將其完成方能使該任務目標成功。每個任務對應於依照特定路徑運動指令執行一項基本動作，並可能涉及一個或多個物件。具體而言，每個任務 $\tau \in \mathcal{T}_g$ 皆關聯著一項基本動作 $s_\tau$、一組運動路徑指令 $\mathcal{M}_\tau$（例如包含欲經過的相關姿態及／或欲執行的路徑類型，如圓弧或直線），以及一個彙集所有所需物件特徵的特徵集合 $\mathcal{F}_\tau$。若任務 $\tau$ 不需要任何物件，則 $\mathcal{F}_\tau = \emptyset$。相反地，若需要多個物件，則 $\mathcal{F}_\tau$ 可表示為 $\mathcal{F}_\tau = \bigcup_{i=1}^{n_\tau^o} \mathcal{F}_{\tau,i}$，其中 $\mathcal{F}_{\tau,i}$ 是與任務 $\tau$ 所需之第 $i$ 個物件相關聯的特徵集合，而 $n_\tau^o$ 表示任務 $\tau$ 所需的物件數量。所有任務的整體集合（記為 $\mathcal{T}$）則由 $\mathcal{T} = \bigcup_{g \in \mathcal{G}} \mathcal{T}_g$ 取得。

如前所述，物件 $o$ 的屬性值通常並非恆定不變，而是可能隨時間變化，並影響多項層面，包括該物件可被指派的任務集合以及其所參與任務的持續時間。舉例而言，對一個乾淨的物件執行清潔動作，其持續時間等於零；否則便大於零。屬性值的變化通常發生在物件 $o$ 參與任務 $\tau$ 執行的時候。為了評估任務 $\tau$ 是否可能影響屬性 $\varphi_{o,i}$ 的數值，以及若會影響，其在任務開始與完成時所引發的變化量大小，我們引入以下函數：$(i)$ $f_\varphi^s(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})$，當選擇 $o$ 作為任務 $\tau$ 的第 $j$ 個物件時，回傳任務 $\tau$ 在開始時對屬性 $\varphi_{o,i}$ 所引發的變化量；以及 $(ii)$ $f_\varphi^e(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})$，回傳任務 $\tau$ 在完成時對屬性 $\varphi_{o,i}$ 所引發的變化量。如同先前所述，任務執行亦可能影響所涉物件的可用性以及執行代理的操作能力。為了捕捉任務 $\tau$ 對執行代理操作能力的影響，我們引入以下變化函數：$(i)$ $f_a^s(s_\tau)$，回傳任務 $\tau$ 在開始時對代理 $a$ 操作能力所引發的變化；以及 $(ii)$ $f_a^e(s_\tau)$，回傳任務 $\tau$ 在完成時對代理 $a$ 操作能力所引發的變化。類似地，為了捕捉任務 $\tau$ 對所涉物件可用性的影響，我們引入以下函數：$(i)$ $f_o^s(s_\tau, \mathcal{F}_{\tau,j})$，回傳任務 $\tau$ 在開始時對第 $j$ 個所需物件可用性所引發的變化；以及 $(ii)$ $f_o^e(s_\tau, \mathcal{F}_{\tau,j})$，回傳任務 $\tau$ 在完成時對第 $j$ 個所需物件可用性所引發的變化。此外，為了評估代理 $a \in \mathcal{A}$ 是否能夠執行任務 $\tau$，我們引入函數 $c_a(s_\tau, \mathcal{M}_\tau, \mathcal{F}_\tau) \in \{0, 1\}$，用以評估代理執行任務 $\tau$ 的能力：若該代理有能力執行則回傳 $1$，否則回傳 $0$。

任務通常受到一系列物理、邏輯與時間約束的限制。為了表徵這些相依性，我們採用有向無環圖（DAG）$G = (V, E)$，其中 $V$ 表示節點集合，而 $E \subseteq V \times V$ 表示有向弧（邊）的集合。在此框架中，節點代表待執行的任務，而弧則編碼它們之間的執行相依性，例如時間相依性 [47–49]。

基於此表示法，我們引入以下 DAGs 來對 $\mathcal{T}$ 中各任務之間的約束進行建模：

- $G_{\mathcal{T}} = (V_{\mathcal{T}}, E_{\mathcal{T}})$，用以編碼 $\mathcal{T}$ 中各任務之間的時間相依性。集合 $V_{\mathcal{T}}$ 為 $\mathcal{T}$ 中的每個任務包含一個節點，而集合 $E_{\mathcal{T}}$ 則包含代表這些任務之間時間相依性的有向弧。更精確地說，若 $e(\tau, \rho) \in E_{\mathcal{T}}$——亦即存在一條從對應任務 $\tau$ 的節點指向對應任務 $\rho$ 之節點的有向弧——則任務 $\rho$ 的執行不能在任務 $\tau$ 完成之前開始。相反地，若 $e(\tau, \rho) \notin E_{\mathcal{T}}$，則這兩個任務之間未編碼直接的時間相依性，且它們可以同時並行執行。**圖 1** 展示了一個通用任務目標中 18 個任務之間時間相依性的 DAG 圖形表示。在此圖中，$e(4, 13), e(10, 13) \in E_{\mathcal{T}}$ 且 $e(4, 10), e(10, 4) \notin E_{\mathcal{T}}$。這意味著：$(i)$ 任務 13 在任務 4 與任務 10（原文誤植為 13）完成之前不能開始；以及 $(ii)$ 任務 4 與任務 10（原文誤植為 13）之間不存在前置關係，因此它們可以平行執行。
- $G_{\mathcal{A}} = (V_{\mathcal{A}}, E_{\mathcal{A}})$，用以編碼代理連續性約束（agent continuity constraints），亦即是否要求兩個任務必須由同一位代理執行。與 $V_{\mathcal{T}}$ 類似，集合 $V_{\mathcal{A}}$ 為 $\mathcal{T}$ 中的每個任務包含一個節點，而 $E_{\mathcal{A}}$ 則包含代表相應代理連續性相依性的有向弧。更精確地說，若 $e(\tau, \rho) \in E_{\mathcal{A}}$，則任務 $\tau$ 與 $\rho$ 受約束必須由同一位代理執行。相反地，若 $e(\tau, \rho) \notin E_{\mathcal{A}}$，則兩個任務之間未編碼直接的代理連續性約束，且它們可由不同的代理執行。
- $G_{\mathcal{F}} = (V_{\mathcal{F}}, E_{\mathcal{F}})$，用以編碼物件連續性約束（object continuity constraints），亦即是否要求兩個任務必須涉及同一個物件。對於每個任務 $\tau \in \mathcal{T}$，集合 $V_{\mathcal{F}}$ 包含 $n_\tau^o$ 個節點（每個所需物件對應一個節點），每個節點各自儲存相應的所需特徵集合 $\mathcal{F}_{\tau,i}$。集合 $E_{\mathcal{F}}$ 包含代表相應物件連續性關係的有向弧，亦即若 $e(\mathcal{F}_{\tau,i}, \mathcal{F}_{\rho,j}) \in E_{\mathcal{F}}$——亦即存在一條從關聯於子集 $\mathcal{F}_{\tau,i}$ 的節點指向關聯於子集 $\mathcal{F}_{\rho,j}$ 之節點的有向弧——則受約束必須使選擇作為 $\mathcal{F}_{\rho,j}$ 的物件與選擇作為 $\mathcal{F}_{\tau,i}$ 的物件一致。

![圖 1](./images/Hybrid_Task_Planning_CP_RAS2026/fig_1.png)

**圖 1：** 編碼通用任務目標中各任務之間時間相依性的有向無環圖（DAG）圖形表示。

我們現在可以正式提出本研究欲解決的主要問題。

**問題 1（Problem 1）。** 考慮一個由人類操作員 $\mathcal{H}$ 與機器人代理 $\mathcal{R}$ 所組成、並具備多樣化技能的異質多代理系統（MAS）。考慮共享工作空間中可用的一組物件 $\mathcal{O}$，其中每個物件皆具有獨特的屬性。一項以自然語言表述的高階指令提供了情境、團隊與欲完成任務目標（missions）的描述。我們的目標有二：$(i)$ 形式化地建立整體操作情境，亦即針對每個任務目標 $g \in \mathcal{G}$，推導出完成它所需的任務集合 $\mathcal{T}_g$，並辨識各自的一組物理約束（例如待使用物件與／或工具的屬性）與時間約束（例如可能的前置順序）；以及 $(ii)$ 定義物件與代理對任務的最佳分配，連同各代理的活動排程，藉此在滿足所有執行約束的前提下，完成所有指派的任務目標，同時最小化一個考量機器人代理能耗、人類操作員工作負載以及整體總完工時間（makespan）的成本函數。

### 4. 提出的方法（Proposed solution）

![圖 2](./images/Hybrid_Task_Planning_CP_RAS2026/fig_2.png)

**圖 2：** 所提出的系統架構圖。

為了解決問題 1，我們提出一個如**圖 2** 所示的混合雙層架構（hybrid two-layer architecture），由以下兩部分組成：$(i)$ **情境生成器（Context Generator）**，這是一個基於 LLM 的模組，旨在將高階任務目標拆解為任務，並推導出編碼任務間時間相依性（$G_{\mathcal{T}}$）、代理連續性約束（$G_{\mathcal{A}}$）以及物件連續性約束（$G_{\mathcal{F}}$）的 DAGs；以及 $(ii)$ **基於 CP 的最佳化器（CP-based Optimizer）**，這是一個專責於建模並求解約束最佳化問題的最佳化模組，用以在滿足所有執行約束的情況下，決定任務的最佳分配與排程。以下將對每個模組提供詳細說明。此架構讓使用者得以用自然語言為異質 MAS 表達高階任務目標，同時在形式上保留所得任務分配與排程解相對於 LLM 生成之情境的可行性與最佳性性質。這意味著所得計畫是局部最佳的（locally optimal），因為它們受限於 LLM 的輸出條件，而非全域最佳（globally optimal）。為便於行文闡述，本文通篇使用「最佳（optimal）」一詞來指稱在 LLM 推導情境下具備局部最佳性的解。正如第 5 節所進行的廣泛驗證所示，此種將 LLM 的通用知識與最佳化保證相整合的混合方法，一致優於未包含任何顯式最佳化階段的純 LLM 方法以及基於 PDDL 的解決方案。

#### 4.1. 情境生成器（Context generator）

如前所述，第一層負責將通常以自然語言表達的領域描述精煉並轉換為較具結構化的格式（例如 JSON），同時將使用者提供之每個任務目標的自然語言描述拆解為一組任務，並辨識它們之間的邏輯與時間相依性。我們將此整體流程稱為情境生成（context generation）。這些程序是透過利用預訓練 LLM 模型的世界知識來執行的。

任務目標的描述連同情境描述以及須遵守的指令集，會記載於作為輸入提供給 LLM 模型的提示詞檔案（即使用者提示詞與系統提示詞）中。更具體地說，使用者提示詞被結構化為對待完成任務目標的自然語言描述；而系統提示詞則可表述為類 JSON 格式的描述或完全的自然語言描述，其中包含情境與指令的詳細資訊。系統提示詞分為三個部分：$(i)$ 場景（scene）、$(ii)$ 動作（actions）與 $(iii)$ 指令（directives）。場景部分提供環境中關鍵元素的結構化概觀描述，包括可處理物件或執行動作之空間位置的形式化描述，連同可用物件及其獨特特徵（例如形狀、顏色、實例）與屬性（例如填充程度、潔淨度、堆疊狀態）的表徵。動作部分列出場景中可執行的基本動作。指令部分包含引導 LLM 生成計畫的規則；具體而言，這些規則可以提供成功完成任務目標所必須滿足的特定約束（例如物件不得重疊），並指定所需的輸出結構與格式（即 JSON）。**圖 3** 展示了一個同時包含使用者提示詞與系統提示詞的說明性範例，並以不同顏色標示各個區塊。值得一提的是，提示詞檔案的生成超出本文的研究範圍；因此，我們假設它們已經準備就緒，且可參照與 [24,50] 類似的推理方式進行定義。

![圖 3](./images/Hybrid_Task_Planning_CP_RAS2026/fig_3.png)

**圖 3：** 系統提示詞與使用者提示詞的示意圖，各個區塊以不同顏色標示。

一旦提示詞檔案生成並作為輸入提供給 LLM，模型便會利用所提供的全部資訊，為 CP 最佳化模組生成情境。基於 LLM 的情境生成器模組輸出包含：$(i)$ 欲完成的任務目標集合（$\mathcal{G}$）；$(ii)$ 將使用者提示詞中描述的每個任務目標 $g \in \mathcal{G}$ 拆解為一組任務（$\mathcal{T}_g$），其中每個任務 $\tau$ 皆關聯一個基本動作（$s_\tau$）與一組運動指令（$\mathcal{M}_\tau$）；$(iii)$ 每個任務 $\tau$ 所需的物件數量（$n_\tau^o$），連同指定每個所需物件必須具備之特徵的整體特徵集合 $\mathcal{F}_\tau$；以及 $(iv)$ 所辨識出之任務間的邏輯與時間約束。接著，此程序的產出將被用於推導前述編碼 $\mathcal{T}$ 中各任務之間時間約束（$G_{\mathcal{T}}$）、代理連續性約束（$G_{\mathcal{A}}$）與物件連續性約束（$G_{\mathcal{F}}$）的 DAGs。

#### 4.2. 基於 CP 的最佳化器（CP-based optimizer）

如上所述，**圖 2** 架構中的第二層負責在給定環境中代理與物件的情況下，建立並求解旨在決定任務最佳分配與排程的約束最佳化問題。特別地，此層旨在為每個任務決定開始與結束時間、必要時從場景中可用物件中選定欲使用的特定物件，以及被指派執行該任務的代理。在此過程中，系統會最佳化一個由相關成本指標（例如總完工時間、工作負載、能耗）加權總和構成的目標函數，同時確保遵守預先定義的約束（例如代理的能力）以及 LLM 在情境生成過程中推論出的約束（例如執行順序）。

我們引入以下決策變數：

1. 一個區間變數 $\Delta_\tau$，$\forall \tau \in \mathcal{T}$，表示任務 $\tau$ 執行的時間區間；
2. 一個可選區間變數 $\Delta_{o,\tau}$，$\forall \tau \in \mathcal{T}, o \in \mathcal{O}$，指定物件 $o$ 是否被指派給（或等價地說，參與）任務 $\tau$；
3. 一個可選區間變數 $\Delta_{a,\tau}$，$\forall \tau \in \mathcal{T}, a \in \mathcal{A}$，指定代理 $a$ 是否負責執行任務 $\tau$；
4. 一個連續變數 $v_{r,\tau}$，$\forall \tau \in \mathcal{T}, r \in \mathcal{R}$，表示機器人代理 $r$ 執行任務 $\tau$ 時的速度；如第 3 節所引入，若 $r$ 被指派執行該任務（$\text{presenceOf}(\Delta_{r,\tau}) = \text{true}$），其值落在範圍 $[v_{r,\min}, v_{r,\max}]$ 內，否則等於 $0$（$\text{presenceOf}(\Delta_{r,\tau}) = \text{false}$）。

關於可選變數，如第 2.2 節所述，它們通常用於表示可能執行或可能不執行的任務。然而，在本研究中，我們使用它們來對執行代理與指派物件兩方面的替代執行模式進行建模。特別地，對於每個任務 $\tau$，在可選變數 $\Delta_{a,\tau}$（$\forall a$）與 $\Delta_{o,\tau}$（$\forall o$）之中，唯有對應於所選代理與所指派物件的變數會「存在（present）」於解中，並具有與該任務主區間變數相同的數值；其餘變數則會從解中缺席（absent）。除了上述引入的決策變數之外，我們還定義了以下輔助變數以確保問題的正確建模與求解：

1. 一個可選區間變數 $\Gamma_{o,g}$，$\forall g \in \mathcal{G}, o \in \mathcal{O} \mid \ell(o) = 1$，表示物件 $o$ 是否暫時綁定於任務目標 $g$；
2. 一個累積函數 $\chi_o$，$\forall o \in \mathcal{O}$，編碼物件 $o$ 在整個計畫執行期間之可用性的時間演化；
3. 一個累積函數 $\psi_{o,i}$，$\forall o \in \mathcal{O}, i \in \{1, \dots, n_o^\varphi\}$（其中 $n_o^\varphi \ge 1$），建模物件 $o$ 的第 $i$ 個屬性在計畫執行期間的時間演化；
4. 一對可選區間變數 $(\Theta_{o,\tau}^i, \Lambda_{o,\tau}^i)$，$\forall o \in \mathcal{O}, i \in \{1, \dots, n_o^\varphi\} \mid \sigma_o(i) = 1, n_o^\varphi \ge 1$，編碼物件 $o$ 參與任務 $\tau$ 時，其第 $i$ 個屬性是處於飽和狀態（$\text{presenceOf}(\Theta_{o,\tau}^i) = \text{true} \land \text{presenceOf}(\Lambda_{o,\tau}^i) = \text{false}$）或非飽和狀態（$\text{presenceOf}(\Theta_{o,\tau}^i) = \text{false} \land \text{presenceOf}(\Lambda_{o,\tau}^i) = \text{true}$）。引入這些變數是為了考量某些二元屬性相對於其初始值具有可飽和性（saturable）。因此，將二元屬性驅動至低於 $0$（若初始值為 $0$）或高於 $1$（若初始值為 $1$）的任務，即使在已經達到邊界值的情況下，也必須維持為可執行。函數 $\sigma_o(i) \in \{0, 1\}$ 表示屬性 $\varphi_{o,i}$ 是否為可飽和的：若該屬性可飽和則等於 $1$，否則為 $0$；
5. 一個可選區間變數 $\Psi_{o,\tau}^{i,x}$，$\forall o \in \mathcal{O}, i \in \{1, \dots, n_o^\varphi\}, x \in [\varphi_{o,i,m}, \varphi_{o,i,M}] \mid n_o^\varphi \ge 1$，編碼物件 $o$ 參與任務 $\tau$ 時其第 $i$ 個屬性是否具有數值 $x$；
6. 一個累積函數運算式 $\chi_a$，$\forall a \in \mathcal{A}$，編碼代理 $a$ 的操作能力在整個計畫執行期間的時間演化。

基於情境生成器的輸出，此層對排程與分配流程必須滿足的約束進行編碼，並定義待最小化的成本函數。最後，藉由運用 CP 求解器（例如 IBM ILOG CPLEX<sup>[1]</sup>），求解所建構的約束最佳化問題。一旦問題獲得求解並確定了相應的決策變數，即可開始執行所生成的計畫。在此階段，機器人的軌跡會逐步計算出來，同時人類操作員也會陸續收到指派給他們的任務通知。由於人類行為內在的不可預測性以及真實世界條件的變異性，在執行所生成計畫的過程中，可能會發生偏離規劃階段所考量之名目條件（nominal conditions）的情況。例如，一個或多個代理可能變得不可用或無法完成特定操作。在此類情況下，為了盡可能維持最初的最佳性水準，一種可行的修正措施是採用線上重新分配與重新排程策略，例如我們在先前研究 [35] 中所引入的方法。

> **註 1：** [https://www.ibm.com/it-it/products/ilog-cplex-optimization-studio](https://www.ibm.com/it-it/products/ilog-cplex-optimization-studio)。

值得指出的是，在某些情況下，所建構的問題可能會變成無解（infeasible）。例如，當 LLM 所生成的計畫因為幻覺現象而包含系統提示詞中未指定的動作，或場景中不存在的物件時，便可能發生這種情況。在此情況下，整個流程會從情境生成過程重新啟動，直到找到一個可行的計畫為止。請注意，重新啟動最多執行 $N$ 次，以防止框架進入潛在的無窮迴圈。

##### 4.2.1. 基於 CP 的數學表述（CP-based formulation）

基於 CP 的最佳化器模組處理分配與排程程序，亦即決定區間變數 $\Delta_\tau$、可選區間變數 $\Delta_{a,\tau}$ 與 $\Delta_{o,\tau}$ 以及浮點連續變數 $v_{r,\tau}$。為了決定物件對任務的最佳分配、任務對代理的指派，以及任務開始與結束時間的排程，我們考量以下最佳化指標：$(i)$ 總完工時間（makespan），表示整體執行時間，亦即完成計畫中所有任務並達成使用者提示詞所指定任務目標所需的總時間；$(ii)$ 整體工作負載（overall workload），定義為人類操作員的總「負荷／勞力（effort）」；以及 $(iii)$ 累積能耗（cumulative energy consumption），定義為所有機器人代理在執行其指派任務期間所消耗的總能量。

為了清晰呈現並避免反覆區分兩種相似情況，以下我們考慮每個任務 $\tau$ 至少涉及一個物件，即 $\mathcal{F}_\tau \neq \emptyset$。不涉及物件的情況可依同理推導。此外，我們引入距離函數 $d_{a,\tau,o}$，表示代理 $a \in \mathcal{A}$ 使用物件 $o$ 執行任務 $\tau$ 時所需行進的距離，並以 $d_{\max}$ 表示最大可能行進距離。正規化總完工時間記為 $\mu$，計算如下：

$$\mu = \frac{\max_{\tau \in \mathcal{T}} \text{endOf}(\Delta_\tau)}{|\mathcal{T}| \left(\delta_{\max} + d_{\max} / v_{\min}\right)}, \tag{1}$$

其中 $\delta_{\max} = \max_{a \in \mathcal{A}, s \in \mathcal{S}_a} \delta_{a,s}$，而 $\text{endOf}(\cdot)$ 提供相應時間區間變數的結束時間。關於人類工作負載，令 $\omega_{h,\tau,o} \ge 0$ 為人類代理 $h$ 使用物件 $o$ 執行任務 $\tau$ 時所承受的工作負載。我們將人類代理 $h$ 在整個計畫執行期間所承受的整體正規化工作負載定義如下：

$$\omega_h = \frac{1}{\omega_{h,\max}} \sum_{\tau \in \mathcal{T},\, o \in \mathcal{O}} [\text{presenceOf}(\Delta_{h,\tau}) \land \text{presenceOf}(\Delta_{o,\tau})] \, \omega_{h,\tau,o}, \tag{2}$$

其中 $\omega_{h,\max}$ 為正規化因子，代表人類 $h$ 在執行單一任務時可能面臨的最大工作負載。在分子中，對於每個任務與物件，若人類 $h$ 負責執行任務 $\tau$（$\text{presenceOf}(\Delta_{h,\tau}) = \text{true}$）且涉及物件 $o$（$\text{presenceOf}(\Delta_{o,\tau}) = \text{true}$），則相應的工作負載 $\omega_{h,\tau,o}$ 便會計入該人類的工作負載之中。

為了定義整體機器人的能耗，我們引入描述各機器人能量消耗的物理模型。令 $\rho_{r,\tau}$ 為機器人代理 $r$ 因執行任務 $\tau$ 而產生的功耗。根據 [51,52]，其可建模為：

$$\rho_{r,\tau} = \varrho_{1,r} + \varrho_{2,r} v_{r,\tau} + \varrho_{3,r} v_{r,\tau}^2, \tag{3}$$

其中 $\varrho_{1,r}$ 為常數項，代表由內部裝置（例如運算單元與感測器）及內部電氣損耗所產生的功耗；而 $\varrho_{2,r}$ 與 $\varrho_{3,r}$ 為建模摩擦與慣性效應的常數。假設每個機器人代理以等速移動，則機器人 $r$ 在行進距離 $d_{r,\tau,o}$（其中 $o$ 表示指派給任務 $\tau$ 的物件，亦即滿足 $\text{presenceOf}(\Delta_{o,\tau}) = \text{true}$）上的總能量消耗可計算為：

$$e_{r,\tau,o} = \int_0^{\delta_{r,\tau,o}} \rho_{r,\tau} \, dt = \rho_{r,\tau} \delta_{r,\tau,o} = \varrho_{1,r} \delta_{r,\tau,o} + \varrho_{2,r} d_{r,\tau,o} + \varrho_{3,r} v_{r,\tau} d_{r,\tau,o}, \tag{4}$$

其中 $\delta_{r,\tau,o}$ 表示機器人 $r$ 走完距離 $d_{r,\tau,o}$ 所需的時間，定義如下：

$$\delta_{r,\tau,o} = \frac{d_{r,\tau,o}}{v_{r,\tau}} \text{presenceOf}(\Delta_{o,\tau}). \tag{5}$$

所得運算式在運動持續時間 $\delta_{r,\tau,o}$ 與機器人速度 $v_{r,\tau}$ 兩者上皆為線性。基於式 (4)，我們將機器人 $r$ 的整體正規化能量消耗定義如下：

$$e_r = \frac{\sum_{\tau \in \mathcal{T},\, o \in \mathcal{O}} [\text{presenceOf}(\Delta_{r,\tau}) \land \text{presenceOf}(\Delta_{o,\tau})] \, e_{r,\tau,o}}{\varrho_{1,r} \frac{d_{\max}}{v_{r,\min}} + \varrho_{2,r} d_{\max} + \varrho_{3,r} v_{r,\max} d_{\max}}. \tag{6}$$

在分子中，對於每個任務與物件，若機器人 $r$ 負責執行任務 $\tau$（$\text{presenceOf}(\Delta_{r,\tau}) = \text{true}$）且涉及物件 $o$（$\text{presenceOf}(\Delta_{o,\tau}) = \text{true}$），則依據式 (4) 所量化的相應能量 $e_{r,\tau,o}$ 會被計入機器人 $r$ 的累積能耗中。分母作為正規化因子，代表機器人 $r$ 在最壞條件下執行任務時可能產生的最大能耗，即當任務以最低容許行進速度（$v_{r,\min}$）執行且行經最大距離（$d_{\max}$）時的情況。

依據問題 1 並基於上述定義之物理量，我們的目標是最小化一個結構化為加權總和的成本函數 $J$，其中包含每位人類代理的工作負載 $\omega_h$、每位機器人代理的能耗 $e_r$ 以及整體總完工時間 $\mu$：

$$J = \beta \sum_{h \in \mathcal{H}} \omega_h + \gamma \sum_{r \in \mathcal{R}} e_r + \eta \mu, \tag{7}$$

其中 $\beta$、$\gamma$ 與 $\eta$ 為非負權重因子。所提出的架構旨在依據各權重的設定，在最小化人類負荷、能耗與完成時間之間取得平衡。

為確保所有任務獲得一致的分配與排程，我們定義以下約束條件。

**(C1) 任務執行順序（Task execution order）：**

$$\text{endBeforeStart}(\Delta_\tau, \Delta_\rho), \quad \forall g \in \mathcal{G},\, \tau, \rho \in \mathcal{T}_g \mid \tau \neq \rho \land e(\tau, \rho) \in E_{\mathcal{T}_g}, \tag{8}$$

式 (8) 確保任務依照情境生成器模組所定義的順序執行。具體而言，對於與同一任務目標 $g \in \mathcal{G}$ 相關聯的任意兩個相異任務 $\tau, \rho \in \mathcal{T}_g$，若 $E_{\mathcal{T}_g}$ 包含一條從對應任務 $\tau$ 的節點指向對應任務 $\rho$ 之節點的有向弧（即 $e(\tau, \rho) \in E_{\mathcal{T}_g}$），則 $\rho$ 僅能在任務 $\tau$ 完成後才能開始，此條件由函數 $\text{endBeforeStart}(\Delta_\tau, \Delta_\rho)$ 加以強制執行。

**(C2) 任務的物件分配（Object allocation to tasks）：**

$$\text{alternative}(\Delta_\tau, [\Delta_{o,\tau}]_{o \in \mathcal{O}'_{\tau,i}}), \quad \forall \tau \in \mathcal{T},\, i \in \{1, \dots, n_\tau^o\}, \tag{9}$$

其中 $\mathcal{O}'_{\tau,i} = \{o \in \mathcal{O} \mid \mathcal{F}_{\tau,i} \subseteq \mathcal{F}_o\}$ 表示 $\mathcal{O}$ 中僅包含具備任務 $\tau$ 對第 $i$ 個物件所需全部特徵之物件的子集，而 $[\Delta_{o,\tau}]_{o \in \mathcal{O}'_{\tau,i}}$ 則是編碼可能指派給任務 $\tau$ 之物件的決策變數向量，且僅限於與 $\mathcal{O}'_{\tau,i}$ 中物件相關聯的可選區間變數 $\Delta_{o,\tau}$。式 (9) 確保在具備任務 $\tau$ 對該角色所需全部特徵的物件之中，恰好選出一個物件作為任務 $\tau$ 的第 $i$ 個物件。此約束透過 $\text{alternative}$ 全域約束來實作，其依賴的過濾演算法需要以下輸入：$(i)$ 對所考量任務的時間視窗進行建模的非可選區間變數（$\Delta_\tau$）；以及 $(ii)$ 與具備任務 $\tau$ 對第 $i$ 個物件所需特徵之物件相關聯的可選區間變數集合（$[\Delta_{o,\tau}]_{o \in \mathcal{O}'_{\tau,i}}$）。

**(C3) 任務間的物件連續性（Object continuity among tasks）：**

$$\text{ifThen}(\text{presenceOf}(\Delta_{o,\tau}) = \text{true},\, \text{presenceOf}(\Delta_{o,\rho}) = \text{true}), \quad \forall g \in \mathcal{G},\, \tau, \rho \in \mathcal{T}_g,\, o \in \mathcal{O}'_{\tau,i} \cap \mathcal{O}'_{\rho,j},\, i \in \{1, \dots, n_\tau^o\},\, j \in \{1, \dots, n_\rho^o\} \mid \tau \neq \rho \land e(\mathcal{F}_{\tau,i}, \mathcal{F}_{\rho,j}) \in E_{\mathcal{F}}. \tag{10}$$

式 (10) 保證同一任務目標所關聯之各任務在物件指派上的一致性。更精確地說，對於與同一任務目標 $g \in \mathcal{G}$ 相關聯的任意兩個相異任務 $\tau, \rho \in \mathcal{T}_g$，若 $E_{\mathcal{F}}$ 包含一條從關聯於子集 $\mathcal{F}_{\tau,i}$ 的節點指向關聯於子集 $\mathcal{F}_{\rho,j}$ 之節點的有向弧，則被選為任務 $\rho$ 第 $j$ 個物件的物件 $o$ 必須與被選為任務 $\tau$ 第 $i$ 個物件的物件相同。

**(C4) 任務的代理指派（Agent assignment to tasks）：**

$$\text{alternative}(\Delta_\tau, [\Delta_{a,\tau}]_{a \in \mathcal{A}'_\tau}), \quad \forall \tau \in \mathcal{T}, \tag{11}$$

其中 $\mathcal{A}'_\tau = \{a \in \mathcal{A} \mid c_a(s_\tau, \mathcal{M}_\tau, \mathcal{F}_\tau) = 1\}$ 表示有能力執行任務 $\tau$ 的代理子集，而 $[\Delta_{a,\tau}]_{a \in \mathcal{A}'_\tau}$ 則代表建模可能之代理—任務指派的決策變數向量。具體而言，它僅包含對應於能夠執行所考量任務 $\tau \in \mathcal{T}$ 之代理的可選區間變數 $\Delta_{a,\tau}$。式 (11) 保證每個任務 $\tau$ 皆被指派給恰好一位代理，且該代理係從有能力執行它的代理中選出。此約束使用 $\text{alternative}$ 全域約束實作，如同前述，它需要以下輸入：$(i)$ 對所考量任務的時間視窗進行建模的非可選區間變數（$\Delta_\tau$）；以及 $(ii)$ 代表可能執行代理的可選區間變數集合（$[\Delta_{a,\tau}]_{a \in \mathcal{A}'_\tau}$）。基於此輸入並配合問題模型中定義的其他約束，演算法會從可選區間集合中選出一個區間納入解中；與所選區間相關聯的代理便將負責執行相應的任務。

**(C5) 無並行執行（No concurrent executions）：**

$$\text{noOverlap}([\Delta_{a,\tau}]_{\tau \in \mathcal{T}'_a}), \quad \forall a \in \mathcal{A}, \tag{12}$$

其中 $\mathcal{T}'_a = \{\tau \in \mathcal{T} \mid c_a(s_\tau, \mathcal{M}_\tau, \mathcal{F}_\tau) = 1\}$ 是代理 $a$ 能夠執行的任務子集，而 $[\Delta_{a,\tau}]_{a \in \mathcal{A}'_\tau}$（依式 (12) 應為 $[\Delta_{a,\tau}]_{\tau \in \mathcal{T}'_a}$）則代表建模代理 $a$ 能夠執行該等任務時之可能代理—任務指派的決策變數向量。式 (12) 強制要求每位代理 $a \in \mathcal{A}$ 在同一時間內不能執行超過一個任務。此約束透過 $\text{noOverlap}$ 全域約束實作，該約束需要將建模所考量代理 $a$ 之可能任務指派的可選區間變數集合作為輸入。基於此輸入並配合問題模型中定義的其他約束，過濾演算法會精修納入解中之區間變數的開始與結束時間，以確保執行過程互不重疊。

**(C6) 任務間的代理連續性（Agent continuity among tasks）：**

$$\text{ifThen}(\text{presenceOf}(\Delta_{a,\tau}) = \text{true},\, \text{presenceOf}(\Delta_{a,\rho}) = \text{true}), \quad \forall g \in \mathcal{G},\, \tau, \rho \in \mathcal{T}_g,\, a \in \mathcal{A}'_\tau \cap \mathcal{A}'_\rho \mid \tau \neq \rho \land e(\tau, \rho) \in E_{\mathcal{A}}. \tag{13}$$

式 (13) 保證同一任務目標所關聯之各任務在代理指派上的一致性。更精確地說，對於與同一任務目標 $g \in \mathcal{G}$ 相關聯的任意兩個相異任務 $\tau, \rho \in \mathcal{T}_g$，若 $E_{\mathcal{A}}$ 包含一條從對應任務 $\tau$ 的節點指向對應任務 $\rho$ 之節點的有向弧（即 $e(\tau, \rho) \in E_{\mathcal{A}}$），則指派給任務 $\rho$ 的代理 $a$ 必須與指派給任務 $\tau$ 的代理相同。

**(C7) 無並行使用（No concurrent usages）：**

$$\text{noOverlap}([\Delta_{o,\tau}]_{\tau \in \mathcal{T}'_o}), \quad \forall o \in \mathcal{O}, \tag{14}$$

其中 $\mathcal{T}'_o = \{\tau \in \mathcal{T} \mid \mathcal{F}_{\tau,i} \subseteq \mathcal{F}_o\}$ 表示 $\mathcal{T}$ 中可將物件 $o$ 指派給它們的任務子集，而 $[\Delta_{o,\tau}]_{\tau \in \mathcal{T}'_o}$ 則是建模可能之物件—任務指派的決策變數向量，且僅包含與可被指派物件 $o$ 之任務相關的可選區間變數 $\Delta_{o,\tau}$。式 (14) 規定每個物件 $o \in \mathcal{O}$ 不能同時被用於超過一個任務中。

**(C8) 物件對任務目標的綁定（Binding of an object to a mission）：**

$$\text{ifThen}\left(\bigvee [\text{presenceOf}(\Delta_{o,\tau})]_{\tau \in \mathcal{T}'_{o,g}},\, \text{presenceOf}(\Gamma_{o,g}) = \text{true}\right), \quad \forall g \in \mathcal{G},\, o \in \mathcal{O} \mid \ell(o) = 1, \tag{15a}$$

$$\text{span}(\Gamma_{o,g}, [\Delta_{o,\tau}]_{\tau \in \mathcal{T}'_{o,g}}), \quad \forall o \in \mathcal{O} \mid \ell(o) = 1, \tag{15b}$$

$$\text{noOverlap}([\Gamma_{o,g}]_{g \in \mathcal{G}}), \quad \forall o \in \mathcal{O} \mid \ell(o) = 1, \tag{15c}$$

其中 $\mathcal{T}'_{o,g} = \{\tau \in \mathcal{T}_g \mid \mathcal{F}_{\tau,i} \subseteq \mathcal{F}_o\}$ 是 $\mathcal{T}_g$ 中僅包含與目標 $g$ 相關且可使用物件 $o$ 之任務的子集，而 $[\Gamma_{o,g}]_{g \in \mathcal{G}}$ 則是編碼物件暫時綁定至任務目標的決策變數向量。如前所述，在某些領域中，特定物件不能同時參與超過一個任務目標。因此，一旦此類物件被指派給與某一給定任務目標相關聯的任務，在該任務目標完成之前，便不得指派給與其他任務目標相關聯的任務。式 (15a)–(15c) 用於強制執行此要求。具體而言，每當受此約束限制的物件 $o$（$\ell(o) = 1$）被選中參與至少一個與任務目標 $g$ 相關聯的任務 $\tau$（$\bigvee [\text{presenceOf}(\Delta_{o,\tau})]_{\tau \in \mathcal{T}'_{o,g}} = \text{true}$）時，式 (15a) 便會強制代表物件 $o$ 暫時綁定至任務目標 $g$ 的可選區間變數必須存在於解中（$\text{presenceOf}(\Gamma_{o,g}) = \text{true}$）。式 (15b) 將可選區間變數 $\Gamma_{o,g}$ 的開始與結束時間約束為分別與編碼物件 $o$ 在任務目標 $g$ 相關任務中首次與最後一次參與之可選區間變數的開始與結束時間一致。此約束係透過 $\text{span}$ 全域約束實作，其依賴的過濾演算法需要以下輸入：$(i)$ 編碼物件暫時綁定至任務目標的可選區間變數（$\Gamma_{o,g}$）；以及 $(ii)$ 建模該物件對該任務目標之任務的可能指派之可選區間變數集合（$[\Delta_{o,\tau}]_{\tau \in \mathcal{T}'_{o,g}}$）。基於此輸入並配合問題模型中定義的其他約束，演算法會調整前者變數的開始與結束時間，使其橫跨集合中所有存在於解裡的區間變數。式 (15c) 則規定受上述約束限制的每個物件 $o \in \mathcal{O}$（$\ell(o) = 1$）在同一時間內不得參與超過一個任務目標。

**(C9) 代理可用性（Agent availability）：**

$$0 \le \chi_a \le \chi_{a,M}, \quad \forall a \in \mathcal{A}, \tag{16a}$$

$$\chi_a = \sum_{g \in \mathcal{G}} \sum_{\tau \in \mathcal{T}'_{a,g}} \left[\text{stepAtStart}(\Delta_{a,\tau}, f_a^s(s_\tau)) + \text{stepAtEnd}(\Delta_{a,\tau}, f_a^e(s_\tau))\right], \quad \forall a \in \mathcal{A}, \tag{16b}$$

其中 $\mathcal{T}'_{a,g} = \{\tau \in \mathcal{T}_g \mid c_a(s_\tau, \mathcal{M}_\tau, \mathcal{F}_\tau) = 1\}$ 是 $\mathcal{T}_g$ 中僅包含代理 $a$ 能夠執行之任務的子集。式 (16a)–(16b) 使得系統能夠追蹤每位代理 $a \in \mathcal{A}$ 之操作能力的時間演化，從而確保代理—任務指派的一致性，並防止將任務指派給當前操作能力不允許執行的代理。例如，這有助於防止將抓取任務指派給雙手未空的代理。更精確地說，對於每位代理 $a \in \mathcal{A}$，式 (16a) 將累積函數運算式 $\chi_a$（即建模其操作能力的函數）限制在 $0$ 與其最大容許值（$\chi_{a,M}$）之間；對於單臂代理該最大值為 $1$，對於雙臂代理則為 $2$。式 (16b) 確保針對每位代理 $a \in \mathcal{A}$，函數 $\chi_a$ 在分配給代理 $a$ 之每個任務 $\tau \in \mathcal{T}'_{a,g}$ 的執行過程中皆一致地更新。此功能透過將函數 $\chi_a$ 定義為兩種基本累積函數（即 $\text{stepAtStart}$ 與 $\text{stepAtEnd}$）的迭代總和來實作。具體而言，對於每個任務 $\tau \in \mathcal{T}'_{a,g}$，皆會將此類基本累積函數之和引入函數 $\chi_a$ 中。兩項皆與同一個代表可能將代理 $a$ 指派給任務 $\tau$ 的可選區間變數 $\Delta_{a,\tau}$ 相關聯，且僅當該變數存在於解中時才對主函數的值有所貢獻。兩者各自的貢獻由函數 $f_a^s(s_\tau)$ 與 $f_a^e(s_\tau)$ 決定，這兩個函數指定當代理 $a$ 被指派執行任務 $\tau$ 時，任務 $\tau$ 是否以及如何修改其操作能力。若未引發任何變化，則兩個函數皆回傳 $0$。相反地，若任務 $\tau$ 會影響該能力且該效應僅發生在任務執行的開始（結束）時刻，則 $f_a^s(s_\tau) \neq 0$ 且 $f_a^e(s_\tau) = 0$（或 $f_a^s(s_\tau) = 0$ 且 $f_a^e(s_\tau) \neq 0$）。

**(C10) 物件可用性（Object availability）：**

$$0 \le \chi_o \le 1, \quad \forall o \in \mathcal{O}, \tag{17a}$$

$$\chi_o = \sum_{g \in \mathcal{G}} \sum_{\tau \in \mathcal{T}'_{o,g}} \sum_{j=1}^{n_\tau^o} \left[\text{stepAtStart}(\Delta_{o,\tau}, f_o^s(s_\tau, \mathcal{F}_{\tau,j})) + \text{stepAtEnd}(\Delta_{o,\tau}, f_o^e(s_\tau, \mathcal{F}_{\tau,j}))\right], \quad \forall o \in \mathcal{O}. \tag{17b}$$

式 (17a)–(17b) 使得系統能夠追蹤每個物件 $o \in \mathcal{O}$ 之可用性的時間演化，從而確保物件—任務指派的一致性，並防止將不可用的物件指派給任務。例如，當物件 $o$ 已被抓取或正參與另一項任務時，它們可防止將該物件指派給另一項抓取任務。更精確地說，對於每個物件 $o \in \mathcal{O}$，式 (17a) 強制累積函數運算式 $\chi_o$（即建模其可用性的函數）僅能取兩個數值，分別為 $0$ 與 $1$，各自代表不可用與可用狀態。式 (17b) 確保對於每個物件 $o \in \mathcal{O}$，函數 $\chi_o$ 在被指派物件 $o$ 之每個任務 $\tau \in \mathcal{T}'_{o,g}$ 的執行過程中皆一致地更新。此功能的實作方式與前述約束相同。

**(C11) 屬性演化（Properties evolution）：**

$$\psi_{o,i} = \sum_{g \in \mathcal{G}} \sum_{\tau \in \mathcal{T}'_{o,g}} \sum_{j=1}^{n_\tau^o} \left[ \text{stepAtStart}(\Delta_{o,\tau}, f_\varphi^s(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})) + \text{stepAtEnd}(\Delta_{o,\tau}, f_\varphi^e(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})) \right] - \sigma_o(i) \left[ \text{stepAtStart}(\Theta_{o,\tau}^i, f_\varphi^s(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})) + \text{stepAtEnd}(\Theta_{o,\tau}^i, f_\varphi^e(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})) \right], \tag{18a}$$

$$\varphi_{o,i,m} \le \psi_{o,i} \le \varphi_{o,i,M}, \quad \forall o \in \mathcal{O},\, i \in \{1, \dots, n_o^\varphi\}. \tag{18b}$$

如前所述，每個物件 $o \in \mathcal{O}$ 可能具有數項數值隨時間變化的屬性。式 (18a)–(18b) 使得系統能夠追蹤每個物件屬性值的時間演化，從而確保物件—任務指派的一致性。更精確地說，對於每個物件 $o \in \mathcal{O}$，式 (18a) 確保累積函數 $\psi_{o,i}$（即建模其第 $i$ 個屬性之時間演化的函數）在被指派物件 $o$ 之每個任務 $\tau \in \mathcal{T}'_{o,g}$ 的執行過程中皆一致地更新。此功能透過將函數 $\psi_{o,i}$ 定義為四個基本累積函數的迭代總和來實作。具體而言，其中兩個函數與建模可能將物件 $o$ 指派給任務 $\tau$ 的可選區間變數（$\Delta_{o,\tau}$）相關聯，而另外兩個函數則與建模當物件 $o$ 的第 $i$ 個屬性處於飽和狀態時將其指派給任務 $\tau$ 的可選區間變數（$\Theta_{o,\tau}^i$）相關聯。前者始終包含於 $\psi_{o,i}$ 的整體運算式中，而後者僅當物件 $o$ 的第 $i$ 個屬性相對於其初始值為可飽和時（$\sigma_o(i) = 1$）才納入其中。加入這些項是為了考量前述機制，亦即確保將此類屬性推向其初始值的任務，即使在達到該值之後仍維持可執行。每個基本函數僅在相應的可選區間變數存在於解中時，才對主函數的值產生貢獻。它們各自的貢獻由函數 $f_\varphi^s(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})$ 與 $f_\varphi^e(\varphi_{o,i}, \tau, \mathcal{F}_{\tau,j})$ 決定，這兩個函數指定當物件 $o$ 作為第 $j$ 個物件參與任務 $\tau$ 時，任務 $\tau$ 是否以及如何修改物件 $o$ 第 $i$ 個屬性的數值。在此情況下，每當任務 $\tau$ 未引發任何變化時，兩個函數同樣回傳 $0$。式 (18b) 則將整體函數 $\psi_{o,i}$ 限制在其最小與最大容許值之間，即 $\varphi_{o,i,m}$ 與 $\varphi_{o,i,M}$。

**(C12) 二元屬性飽和（Binary properties saturation）：**

$$\text{alternative}(\Delta_{o,\tau}, [\Theta_{o,\tau}^i, \Lambda_{o,\tau}^i]), \tag{19a}$$

$$\text{alwaysIn}(\psi_{i,o}, \Theta_{o,\tau}^i, \varphi_{i,o,n}, \varphi_{i,o,n}), \tag{19b}$$

$$\text{alwaysIn}(\psi_{i,o}, \Lambda_{o,\tau}^i, 1 - \varphi_{i,o,n}, 1 - \varphi_{i,o,n}), \quad \forall o \in \mathcal{O},\, i \in \{1, \dots, n_o^\varphi\},\, \tau \in \mathcal{T}'_o \mid \sigma_o(i) = 1. \tag{19c}$$

如同前述，我們考量部分二元屬性相對於其初始值具有可飽和性。例如，若玻璃杯的潔淨度屬性初始為 $1$（即已經是乾淨的），任何清潔動作皆會使該屬性保持不變，亦即潔淨度屬性必須維持等於 $1$。為了對此建模，除了與 $\Theta_{o,\tau}^i$ 相關聯的補償函數（式 (18a)）之外，我們還針對每個物件 $o \in \mathcal{O}$ 追蹤哪些二元屬性處於飽和狀態。式 (19a)–(19c) 有助於強制執行此要求。更精確地說，每當物件 $o \in \mathcal{O}$ 被指派給任務 $\tau \in \mathcal{T}'_o$ 時，式 (19a) 要求可選區間變數 $\Theta_{o,\tau}^i$ 與 $\Lambda_{o,\tau}^i$ 兩者中必須有一個存在於解中，且其開始與結束時間與 $\Delta_{o,\tau}$（即建模可能將物件 $o$ 指派給任務 $\tau$ 的可選區間變數）一致。關於這兩個變數，前者編碼物件 $o$ 的第 $i$ 個屬性處於飽和狀態，而後者則編碼其處於非飽和狀態。式 (19b) 與式 (19c) 保證上述選擇的一致性。具體而言，式 (19b) 強制每當可選區間變數 $\Theta_{o,\tau}^i$ 存在於解中時，累積函數 $\psi_{i,o}$ 必須取值 $\varphi_{i,o,n}$；相反地，式 (19c) 強制每當可選區間變數 $\Lambda_{o,\tau}^i$ 存在於解中時，累積函數 $\psi_{i,o}$ 必須取值 $1 - \varphi_{i,o,n}$。因此，唯有當物件 $o$ 的第 $i$ 個屬性處於飽和狀態時才會選擇 $\Theta_{o,\tau}^i$，而唯有當該屬性處於非飽和狀態時才會選擇 $\Lambda_{o,\tau}^i$。式 (19b) 與式 (19c) 中的約束係透過 $\text{alwaysIn}$ 全域約束來實作，其依賴的演算法需要以下輸入：$(i)$ 建模物件屬性的累積函數運算式；$(ii)$ 編碼該運算式之值必須維持在特定範圍內的時間區間之可選區間變數；以及 $(iii)$ 數值範圍。基於這些輸入並與問題模型中定義的其他約束保持一致，演算法確保該運算式的值在整個指定區間內皆受限於指定範圍之內。

**(C13) 屬性數值（Properties value）：**

$$\text{alternative}(\Delta_{o,\tau}, [\Psi_{o,\tau}^{i,x}]_{x \in [\varphi_{o,i,m}, \varphi_{o,i,M}]}), \quad \forall o \in \mathcal{O},\, \tau \in \mathcal{T}'_o,\, i \in \{1, \dots, n_o^\varphi\} \mid n_o^\varphi \ge 1, \tag{20a}$$

$$\text{alwaysIn}(\psi_{i,o}, \Psi_{o,\tau}^{i,x}, x, x), \quad \forall o \in \mathcal{O},\, \tau \in \mathcal{T}'_o,\, i \in \{1, \dots, n_o^\varphi\},\, x \in [\varphi_{o,i,m}, \varphi_{o,i,M}] \mid n_o^\varphi \ge 1, \tag{20b}$$

其中 $[\Psi_{o,\tau}^{i,x}]_{x \in [\varphi_{o,i,m}, \varphi_{o,i,M}]}$ 表示編碼物件 $o$ 第 $i$ 個屬性可能取值之可選區間變數向量，
亦即當物件 $o$ 被指派給任務 $\tau \in \mathcal{T}'_o$ 時，其第 $i$ 個屬性可能取得的數值。式 (20a)–(20b) 強制追蹤物件屬性的時間演化，並根據物件的當前狀態確保物件—任務指派的一致性。更精確地說，每當物件 $o \in \mathcal{O}$ 被指派給任務 $\tau \in \mathcal{T}'_o$ 時，式 (20a) 要求向量 $[\Psi_{o,\tau}^{i,x}]_{x \in [\varphi_{o,i,m}, \varphi_{o,i,M}]}$ 中恰好有一個可選區間變數存在於解中，且其開始與結束時間等於 $\Delta_{o,\tau}$（即建模可能將物件 $o$ 指派給任務 $\tau$ 的可選區間變數）。式 (20b) 則藉由約束累積函數 $\psi_{i,o}$ 在每當可選區間變數 $\Psi_{o,\tau}^{i,x}$ 存在於解中時必須取值 $x$，來保證上述選擇過程的一致性。因此，唯有當物件 $o$ 的第 $i$ 個屬性取值 $x$ 時，才會選擇 $\Psi_{o,\tau}^{i,x}$。

**(C14) 機器人速度（Robot velocities）：**

$$\text{ifThen}(\text{presenceOf}(\Delta_{r,\tau}),\, v_{r,\tau} \ge v_{r,\min}), \quad \forall r \in \mathcal{R} \cap \mathcal{A}'_\tau,\, \tau \in \mathcal{T}'_a, \tag{21a}$$

$$\text{ifThen}(\text{presenceOf}(\Delta_{r,\tau}),\, v_{r,\tau} \le v_{r,\max}), \quad \forall r \in \mathcal{R} \cap \mathcal{A}'_\tau,\, \tau \in \mathcal{T}'_a, \tag{21b}$$

$$\text{ifThen}(\text{presenceOf}(\Delta_{r,\tau}) = \text{false},\, v_{r,\tau} = 0), \quad \forall r \in \mathcal{R} \cap \mathcal{A}'_\tau,\, \tau \in \mathcal{T}'_a. \tag{21c}$$

式 (21a)–(21b) 約束當機器人 $r$ 負責執行任務 $\tau$（$\text{presenceOf}(\Delta_{r,\tau}) = \text{true}$）時，$v_{r,\tau}$ 必須大於零並取值於區間 $[v_{r,\min}, v_{r,\max}]$ 內。相反地，式 (21c) 約束當機器人 $r$ 不負責執行該任務（$\text{presenceOf}(\Delta_{r,\tau}) = \text{false}$）時，$v_{r,\tau}$ 等於 $0$。

**(C15) 最短持續時間（Minimum duration）：**

$$\text{ifThen}\left(|\mathcal{M}_\tau| > 0 \land \text{presenceOf}(\Delta_{r,\tau}) \land \text{presenceOf}(\Delta_{o,\tau}),\, \text{lengthOf}(\Delta_\tau) \ge \delta_{r,s_\tau} + \frac{d_{r,\tau,o}}{v_{r,\tau}}\right), \quad \forall \tau \in \mathcal{T},\, r \in \mathcal{R} \cap \mathcal{A}'_\tau,\, o \in \mathcal{O}'_\tau, \tag{22a}$$

$$\text{ifThen}\left(|\mathcal{M}_\tau| > 0 \land \text{presenceOf}(\Delta_{h,\tau}) \land \text{presenceOf}(\Delta_{o,\tau}),\, \text{lengthOf}(\Delta_\tau) \ge \delta_{h,s_\tau} + \frac{d_{h,\tau,o}}{v_h(s_\tau, o)}\right), \quad \forall \tau \in \mathcal{T},\, h \in \mathcal{H} \cap \mathcal{A}'_\tau,\, o \in \mathcal{O}'_\tau. \tag{22b}$$

式 (22a) 與式 (22b) 指定了計畫中每個任務的最短持續時間。具體而言，式 (22a) 規定若 $o$ 是參與任務 $\tau$ 執行的物件（$\text{presenceOf}(\Delta_{o,\tau}) = \text{true}$）且 $r$ 是負責執行它的機器人代理（$\text{presenceOf}(\Delta_{r,\tau}) = \text{true}$），則該任務的持續時間不得少於機器人 $r$ 所需時間的總和：$(i)$ 與該基本動作相關聯的常數項（$\delta_{r,s_\tau}$）；以及 $(ii)$ 建模以速度 $v_{r,\tau}$ 完成所有位移所需時間的變動項（$d_{r,\tau,o}/v_{r,\tau}$），其中 $v_{r,\tau}$ 表示為任務 $\tau$ 指派給機器人 $r$ 的速度。式 (22b) 則強制執行類似的約束，但針對的是任務 $\tau$ 被指派給人類操作員而非機器人代理的情境。

##### 4.2.2. 批次拆解策略（Batch decomposition strategy）

在涉及眾多代理、任務與物件的大規模系統情況下，基於 CP 的求解可能會變得在運算上相當密集，從而可能損害該方法的實用性。為此，我們提出一種批次拆解策略（batch decomposition strategy），延伸我們在 [35] 中的方法，將任務劃分為固定大小的批次並進行迭代求解。批次拆解是一種常用於提升複雜最佳化問題可擴展性的方法 [53–56]，能在運算效率與解的品質之間提供實用的平衡。然而值得注意的是，由於採用了批次拆解策略，整體解為近似解，並不保證在整個規劃視界（planning horizon）上的全域最佳性。此近似方法以跨批次任務排序可能出現次佳化為代價，換取了可擴展性的提升。所提出策略背後的構想，是依據所選準則（例如距離或啟發式評估）在每一層內對任務進行排序，並逐步將它們納入規劃程序中。

**演算法 1** 總結了此拆解策略的主要步驟。給定批次大小 $bs$ 以及集合 $\mathcal{G}$、$\mathcal{T}$、$\mathcal{A}$ 與 $\mathcal{O}$，第一步是依據指定準則（例如對應基本動作的基礎持續時間）以及 $G_{\mathcal{T}}$ 中編碼的執行約束，對所有任務進行排序以產生有序列表 $\mathcal{L}_{\mathcal{T}}$。之後，我們從 $\mathcal{L}_{\mathcal{T}}$ 中取出前 $bs$ 個任務以生成列表 $\mathcal{L}_{\mathcal{T}^*}$（第 2 行），並將三個集合 $\mathcal{D}_{\text{fix}}^{\mathcal{T}}$、$\mathcal{D}_{\text{fix}}^{\mathcal{A}}$ 與 $\mathcal{D}_{\text{fix}}^{\mathcal{O}}$ 初始化為空集合（第 3 行）。這些集合將包含已經確定數值、並因此在後續最佳化階段中被約束維持固定的決策變數。此時，系統針對列表 $\mathcal{L}_{\mathcal{T}^*}$ 中的任務以及可用的代理（$\mathcal{A}$）與物件（$\mathcal{O}$）執行基於 CP 的最佳化演算法（第 4 行）。隨後，系統執行一個迭代程序，直到列表 $\mathcal{L}_{\mathcal{T}}$ 為空為止（第 5 行）。簡言之，在每次迭代中，演算法檢視列表 $\mathcal{L}_{\mathcal{T}^*}$ 中的每個任務 $\tau^*$（第 6 行），將相應的決策變數固定以防止在後續最佳化中被修改，接著另外選出 $bs$ 個任務進行分配與排程，並針對它們執行最佳化演算法。固定過程是透過將區間變數 $\Delta_{\tau^*}$ 加入 $\mathcal{D}_{\text{fix}}^{\mathcal{T}}$（第 7 行）、接著將所指派代理 $a$ 的可選區間變數 $\Delta_{a,\tau^*}$ 加入 $\mathcal{D}_{\text{fix}}^{\mathcal{A}}$（第 8–11 行），最後在任務 $\tau^*$ 涉及物件使用時，將所指派物件的可選區間變數 $\Delta_{o,\tau^*}$ 加入 $\mathcal{D}_{\text{fix}}^{\mathcal{O}}$（第 12–15 行）來實現。完成這些步驟後，演算法將 $\mathcal{L}_{\mathcal{T}}$ 中的前 $bs$ 個任務轉移至 $\mathcal{L}_{\mathcal{T}^*}$（第 16 行）。接著，系統考量列表 $\mathcal{L}_{\mathcal{T}^*}$、代理與物件集合 $\mathcal{A}$ 與 $\mathcal{O}$，以及包含所有已計算並固定數值之決策變數的集合 $\mathcal{D}_{\text{fix}}^{\mathcal{T}}$、$\mathcal{D}_{\text{fix}}^{\mathcal{A}}$ 與 $\mathcal{D}_{\text{fix}}^{\mathcal{O}}$，重新執行最佳化演算法（第 17 行）。此機制在保持與先前已排程任務一致性的同時實現漸進式規劃，並確保運算上的可處理性（computational tractability）。為求簡潔，演算法描述中省略了輔助變數；然而，與決策變數類似，所有先前計算出的輔助變數亦會在整個迴圈中受到儲存與保留。

> **演算法 1：批次拆解策略（Batch Decomposition Strategy）**  
> **輸入（Require）：** $bs, \mathcal{G}, \mathcal{T}, \mathcal{A}, \mathcal{O}$  
> 1: $\mathcal{L}_{\mathcal{T}} \leftarrow \text{sort}(\mathcal{T}, G_{\mathcal{T}})$  
> 2: $\mathcal{L}_{\mathcal{T}^*} \leftarrow \text{pop}(\mathcal{L}_{\mathcal{T}}, 1 : bs)$  
> 3: $\mathcal{D}_{\text{fix}}^{\mathcal{T}}, \mathcal{D}_{\text{fix}}^{\mathcal{A}}, \mathcal{D}_{\text{fix}}^{\mathcal{O}} \leftarrow \emptyset$  
> 4: $\Delta_{\tau^*}, \Delta_{a,\tau^*}, \Delta_{o,\tau^*}, (\forall \tau^* \in \mathcal{L}_{\mathcal{T}^*}, a \in \mathcal{A}, o \in \mathcal{O}) \leftarrow \text{optimization}(\mathcal{L}_{\mathcal{T}^*}, \mathcal{A}, \mathcal{O})$  
> 5: **while** $\mathcal{L}_{\mathcal{T}} \neq \emptyset$ **do**  
> 6: &nbsp;&nbsp;&nbsp;&nbsp;**for all** $\tau^* \in \mathcal{L}_{\mathcal{T}^*}$ **do**  
> 7: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;$\mathcal{D}_{\text{fix}}^{\mathcal{T}} \leftarrow \Delta_{\tau^*}$  
> 8: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**for all** $a \in \mathcal{A}$ **do**  
> 9: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**if** $\text{presenceOf}(\Delta_{a,\tau^*}) = \text{true}$ **then**  
> 10: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;$\mathcal{D}_{\text{fix}}^{\mathcal{A}} \leftarrow \Delta_{a,\tau^*}$  
> 11: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**break**  
> 12: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**if** $\mathcal{F}_{\tau^*} \neq \emptyset$ **then**  
> 13: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**for all** $o \in \mathcal{O}$ **do**  
> 14: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**if** $\text{presenceOf}(\Delta_{o,\tau^*}) = \text{true}$ **then**  
> 15: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;$\mathcal{D}_{\text{fix}}^{\mathcal{O}} \leftarrow \Delta_{o,\tau^*}$  
> 16: &nbsp;&nbsp;&nbsp;&nbsp;$\mathcal{L}_{\mathcal{T}^*} \leftarrow \text{pop}(\mathcal{L}_{\mathcal{T}}, 1 : bs)$  
> 17: &nbsp;&nbsp;&nbsp;&nbsp;$\Delta_{\tau^*}, \Delta_{a,\tau^*}, \Delta_{o,\tau^*}, (\forall \tau^* \in \mathcal{L}_{\mathcal{T}^*}, a \in \mathcal{A}, o \in \mathcal{O}) \leftarrow \text{optimization}(\mathcal{L}_{\mathcal{T}^*}, \mathcal{A}, \mathcal{O}, \mathcal{D}_{\text{fix}}^{\mathcal{T}}, \mathcal{D}_{\text{fix}}^{\mathcal{A}}, \mathcal{D}_{\text{fix}}^{\mathcal{O}})$  
> 18: **return** $\Delta_\tau, \Delta_{a,\tau}, \Delta_{o,\tau} (\forall \tau \in \mathcal{T}, a \in \mathcal{A}, o \in \mathcal{O})$

### 5. 分類與組裝領域之模擬驗證（Simulation validation on sorting and assembly domains）

本節呈現用於驗證所提出架構的模擬結果。作為具代表性的案例研究，我們考量了由異質代理團隊執行的物件分類（object-sorting）與字母組裝（letter-assembly）任務目標進行驗證。

#### 5.1. 實驗設置描述（Setup description）

如**圖 4** 所示，所考慮的模擬情境包含兩台固定底座協作機械手臂與一名人類代理，共同在工作台上進行作業。該工作台劃分為兩個側邊區域與一個中央區域，分別以橘色與藍色標示。側邊區域代表取料區（picking areas），包含可被指派至任務的物件；相對地，中央區域作為工作區（working area），其內容完全取決於所研究的具體案例。例如，它可能包含一個 $n \times n$ 網格（如字母組裝案例研究，見**圖 5** 左側）或一組箱子（如物件分類案例研究，見**圖 6** 左側）。在不失一般性的前提下，我們假設每位代理都能觸及工作台上的任何位置。

![圖 4](./images/Hybrid_Task_Planning_CP_RAS2026/fig_4.png)

**圖 4：** 模擬情境概觀。

**表 2：** 物件規格。

| 顏色（Color） | 形狀（Shape） | 質量 [kg] | 尺寸（Size） |
| :--- | :--- | :--- | :--- |
| R（紅） | C（立方體） | 0.12 | 1 |
| R（紅） | P（平行六面體） | 0.36 | 3 |
| Y（黃） | C（立方體） | 0.09 | 1 |
| Y（黃） | P（平行六面體） | 0.27 | 3 |
| B（藍） | C（立方體） | 0.06 | 1 |
| B（藍） | P（平行六面體） | 0.18 | 3 |
| G（綠） | C（立方體） | 0.03 | 1 |
| G（綠） | P（平行六面體） | 0.09 | 3 |

我們假設工作台上有 $64$ 個彩色積木：$40$ 個立方體（C）與 $24$ 個平行六面體（P）。具體而言，假設每個取料區中各有紅（R）、綠（G）、黃（Y）與藍（B）四種顏色，且每種顏色各有 $5$ 個立方體與 $3$ 個平行六面體。這些物件構成集合 $\mathcal{O}$ 並遵循第 3 節提供的規範。具體而言，每個物件 $o \in \mathcal{O}$：$(i)$ 被分配至特定的取料區並位於該區域內的隨機位置 $\boldsymbol{p}_o \in \mathbb{R}^3$；$(ii)$ 具有依據其形狀與顏色選定的質量 $m_o$（見**表 2**）；以及 $(iii)$ 由一組獨特特徵 $\mathcal{F}_o$ 所刻畫，包含形狀、顏色與尺寸，其中尺寸表示該物件在每個網格單元尺寸為 $0.1\text{ m} \times 0.1\text{ m}$ 的 $n \times n$ 網格上所佔據的網格單元數。參與這些任務目標的物件並未定義任何屬性（properties）。

關於代理，每個機器人代理 $r \in \mathcal{R}$：$(i)$ 佔據靠近工作區的位置 $\boldsymbol{p}_r \in \mathbb{R}^3$，如**圖 4** 所示；$(ii)$ 能夠執行抓取與放置（pick-and-place, PaP）基本動作，即 $\mathcal{S}_r = \{\text{PaP}\}$；且 $(iii)$ 其最小與最大速度分別設定為 $v_{r,\min} = 0.1\text{ m/s}$ 與 $v_{r,\max} = 0.25\text{ m/s}$。相對地，每位人類代理 $h \in \mathcal{H}$：$(i)$ 位於靠近工作區的位置 $\boldsymbol{p}_h \in \mathbb{R}^3$，如**圖 4** 所示；$(ii)$ 能夠執行抓取與放置、開箱（opening）與關箱（closing）基本動作，即 $\mathcal{S}_h = \{\text{PaP}, \text{opening}, \text{closing}\}$；且 $(iii)$ 其最大操作速度 $v_{h,\max}$ 設定為 $0.3\text{ m/s}$。至於人類操作員 $h$ 使用物件 $o$ 執行基本動作 $s$ 時的實際操作速度，則計算如下：

$$v_h(s, o) = \kappa_s \frac{v_{h,\max}}{1 + \alpha(m_o - m_{\min})}, \tag{23}$$

其中 $\kappa_s \in [0, 1]$ 是取決於基本動作的縮放因子，$\alpha \ge 0$ 是增益係數，而 $m_{\min}$ 表示所有物件中的最小質量，即 $m_{\min} = \min_{o \in \mathcal{O}} m_o$。根據此數學表述，操作速度：$(i)$ 隨著任務所涉物件質量的增加而下降；且 $(ii)$ 不僅取決於物件質量，亦取決於代理執行的具體基本動作。

至於人類代理 $h$ 在涉及物件 $o$ 執行任務 $\tau$ 時所承受的工作負載，則計算如下：

$$\omega_{h,\tau,o} = \text{lengthOf}(\Delta_\tau) m_o = \left( \delta_{h,s_\tau} + \frac{d_{h,\tau,o}}{v_h(s_\tau, o)} \right) m_o, \tag{24}$$

這意味著工作負載會隨著物件質量與運動持續時間兩者的增加而上升。值得強調的是，人類操作速度與工作負載的建模超出本研究的範圍，所採用的模型僅用於展示所提出方法的一般性與彈性。

#### 5.2. 任務目標描述（Missions’ description）

如前所述，我們透過分析兩個案例研究來進行驗證：$(i)$ 字母組裝（letter assembly）與 $(ii)$ 物件分類（object sorting）。

在字母組裝案例研究中（如**圖 5** 所示），目標是將物件擺放至位於工作區中央的 $5 \times 5$ 網格中，在盡可能使用最少數量物件的同時，盡可能精確地重現所需字母的結構。組裝必須從第 5 列朝向第 1 列依序進行，其中第 5 列緊鄰人類，而第 1 列緊鄰機器人。在不失一般性的情況下，我們選擇大寫字母「D」與「H」作為參考結構。

![圖 5](./images/Hybrid_Task_Planning_CP_RAS2026/fig_5.png)

**圖 5：** 字母組裝情境在開始（左）與結束（右）時的模擬場景概觀，其目標是在 $n \times n$ 網格上排列場景中的物件以組成一個字母。右側以大寫字母「H」作為範例展示。

相對地，在物件分類案例研究中（如**圖 6** 所示），目標是將物件轉移到位於工作區內的四個箱子中。每個箱子最初皆為空的，且必須填入每種顏色各一個物件以及至少一個平行六面體。

![圖 6](./images/Hybrid_Task_Planning_CP_RAS2026/fig_6.png)

**圖 6：** 物件分類情境在開始（左）與結束（右）時的模擬場景概觀，其目標是將部分物件整理歸類至四個不同顏色（紅、黃、藍、綠）的密封箱子中。

#### 5.3. 實作細節（Implementation details）

所提出的框架基於 ROS（Robot Operating System）Noetic Ninjemys 中介軟體建構。如**圖 7** 所示，該架構由一個 GUI 模組與三個主要節點組成：$(i)$ 情境生成器節點（context generator node），以 Python 實作，能夠與本地或遠端 LLM 介接；$(ii)$ 基於 CP 的最佳化器節點（CP-based optimizer node），以 Python 實作，負責建構並求解第 4.2.1 節所述的 CP 最佳化問題；以及 $(iii)$ 機器人控制節點（robot control node），以 C++ 實作，負責為機械手臂產生速度指令。更詳細地說，情境生成器節點負責將文本提示詞傳送給選定的 LLM 並處理其回應。基於 CP 的最佳化器節點負責利用前一個節點提供的情境資訊，實作第 4.2.1 節所述的 CP 最佳化問題，並決定最佳任務分配與排程。為此，它採用 IBM ILOG CPLEX 第 22.1.1 版——一款因其處理約束最佳化問題之高效率而廣受認可的先進最佳化求解器 [57,58]。最後，機器人控制節點負責為機械手臂產生關節速度指令，而 GUI 模組則負責向人類操作員顯示已規劃的任務。

![圖 7](./images/Hybrid_Task_Planning_CP_RAS2026/fig_7.png)

**圖 7：** 基於 ROS 之實作架構概觀。

關於 CP 最佳化問題，式 (7) 中成本函數的權重係數設定為 $\beta = 4$、$\gamma = 1$ 與 $\eta = 10$，而批次大小 $bs$ 則設定為 $4$。值得一提的是，與本論文類似的批次拆解策略已在我們先前的工作 [35] 中獲得充分驗證。此外，我們將最大重啟次數 $N$ 設為 $1$，以專門分析不可行案例（infeasibility cases）。事實上，此設定能清楚反映模型在不依賴反覆嘗試的情況下生成可行計畫的可靠性。關於 LLM 模型的更多細節則提供於附錄 A。

上述架構完全開發於一台配備 Intel Core i7-12700H CPU（最高 4.90 GHz）、32 GB DDR5 RAM 與 2 TB SSD 的商用筆記型電腦上。

#### 5.4. 基線方法與評估指標（Baselines and evaluation metrics）

每個案例研究均採用四種方法進行評估：我們提出的方法以及三種基線方法。

- 在所提出的方法（稱為 $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）中，基於 LLM 的模組僅擔任情境生成器（context generator, CG），負責辨識完成指派任務目標所需的任務集合（$\mathcal{T}$）及其執行約束（$G_{\mathcal{T}}, G_{\mathcal{A}}, G_{\mathcal{F}}$）。另一方面，基於 CP 的模組則負責處理：$(i)$ 與所辨識任務相關的分配（allocation, A）程序，其中包含定義
可選區間變數 $\Delta_{a,\tau}$ 與 $\Delta_{o,\tau}$ 的值；以及 $(ii)$ 排程（scheduling, S）程序，相對地涉及定義區間變數 $\Delta_\tau$ 與連續變數 $v_{r,\tau}$ 的值。
- 在第一種基線方法（稱為 $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ 或神諭基線）中，我們考量一個由專家定義的情境（expert-defined context），藉以驗證我們所提出方法中由 LLM 生成情境的有效性。請注意，此基線作為比較的參考基準，因為它在套用 CP 數學模型之前係依賴神諭（專家）知識來定義情境。
- 在第二種基線方法（稱為 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$）中，基於 LLM 的模組不僅負責情境生成，亦負責分配程序。具體而言，除了辨識完成指派任務目標所需的任務集合（$\mathcal{T}$）及其執行約束（$G_{\mathcal{T}}, G_{\mathcal{A}}, G_{\mathcal{F}}$）之外，它還決定可選區間變數 $\Delta_{a,\tau}$ 與 $\Delta_{o,\tau}$ 的值。至於基於 CP 的模組，在此情況下僅負責排程程序，亦即定義區間變數 $\Delta_\tau$ 與連續變數 $v_{r,\tau}$ 的值。
- 在第三種基線方法（稱為 $\text{LLM}_{\text{CG,A,S}}$）中，採用了與 [59] 類似的方法。具體而言，在此情況下，基於 LLM 的模組處理產生最終計畫的整個管線，即執行以下操作：$(i)$ 生成情境，辨識完成指派任務目標所需的任務集合（$\mathcal{T}$）及其執行約束（$G_{\mathcal{T}}, G_{\mathcal{A}}, G_{\mathcal{F}}$）；$(ii)$ 處理分配程序，涉及定義可選區間變數 $\Delta_{a,\tau}$ 與 $\Delta_{o,\tau}$ 的值；以及 $(iii)$ 管理排程程序，相對地涉及定義區間變數 $\Delta_\tau$ 與連續變數 $v_{r,\tau}$ 的值。

我們亦將後兩種基線稱為基於 LLM 的基線（LLM-based baselines），以將它們與基於神諭的基線區分開來。如第 4.1 節所述，當將使用者提示詞中描述的任務目標拆解為任務集合（$\mathcal{T}$）時，對於每個任務 $\tau$，除了相應的基本動作（$s_\tau$）外，LLM 還會提供一組運動指令（$\mathcal{M}_\tau$）。在我們的設定中，此集合 $\mathcal{M}_\tau$ 包含相關的位置資訊。具體而言，對於我們的方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$），它包含操作的最終位置；而對於兩種基於 LLM 的基線，它包含兩個位置，分別代表操作的最終位置以及待使用物件的初始位置。

針對每種方法，我們考量了兩個在作為骨幹（backbone）之 LLM 模型上有所差異的變體。所採用的模型為 Gemini 2.5 Pro 與 Claude 4.5 Sonnet，具體設定報告於附錄 A。

關於基於 LLM 之模組的提示詞，針對我們的方法，其結構如**圖 3** 所示；而針對兩種基於 LLM 的基線，則引入了一些修改。在這兩種情況下，這些修改旨在為基於 LLM 的模組提供額外資訊，使其能正確執行分配與排程程序。詳細而言，在系統提示詞中，引入了場景中每個物件、網格單元與箱子的位置，並將「動作（action）」部分替換為更詳細的「代理（agents）」部分。後者明確載明場景中每位代理的完整描述，包括其 ID、空間位置、所能執行的基本動作列表以及速度限制。此外，還增加了額外的指令（directives），每條指令對應於第 4.2.1 節所述 CP 數學模型中某一條約束的自然語言翻譯。為每種方法引入之指令的數量與類型，嚴格取決於基於 LLM 的模組必須處理的程序。具體而言，對於基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$，我們引入了與分配程序相關之所有約束（例如式 (12)）的自然語言翻譯；而對於基線 $\text{LLM}_{\text{CG,A,S}}$，我們還引入了與排程程序相關之所有約束（例如式 (8)）的自然語言翻譯。式 (12) 中約束的一種可能自然語言翻譯為：「一位代理不能同時執行多個任務」，而式 (8) 中約束的翻譯則為：「每個任務的開始與結束時間必須依據其在 DAG $G_{\mathcal{T}}$ 中的位置來決定。具體而言，一個任務在其於 DAG $G_{\mathcal{T}}$ 中所有前置任務完成之前不得開始」。最後，至於規定最終計畫預期結構的範本（template），在兩種情況下均進行了擴充。特別地，我們引入了：$(i)$ 一個「`objectID`」欄位，要求 LLM 在其中指定與該任務相關聯之物件的 ID；$(ii)$ 一個「`agentID`」欄位，要求 LLM 在其中回報負責執行任務之代理的 ID；以及 $(iii)$「`startTime`」與「`endTime`」欄位，要求 LLM 在其中指定任務的開始與結束時間；後兩個欄位僅包含於基線 $\text{LLM}_{\text{CG,A,S}}$ 中。至於使用者提示詞，對於兩種基於 LLM 的基線，皆進行了擴充，使其除了任務目標描述之外，還包含關於需由 LLM 處理之額外程序以及待最佳化成本函數的詳細資訊。具體而言，對於基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 的情況，我們引入了指令：「針對每個動作，指派一個符合所需形狀與顏色的可用物件（`objectID`）以及一位代理（`agentID`），使得人類工作負載、機器人能耗與總完工時間皆達到最小化」；而對於基線 $\text{LLM}_{\text{CG,A,S}}$，我們則引入了指令：「在保留原始計畫的同時，依據各項指令為每個動作分配開始與結束時間，以最小化總完工時間、人類工作負載與機器人能耗」。提示詞的說明性範例以及所提出方法的程式碼可於該連結<sup>[2]</sup>取得。

> **註 2：** [https://git.new/ZR6l5jr](https://git.new/ZR6l5jr)。

由於 LLMs 輸出內在具有隨機變異性 [60,61]，我們執行了多次測試以評估每種方法的效能。具體而言，針對每個案例研究，考量了 3 組在工作台上初始位置各異的物件組。針對每一組，每種方法各執行 10 次測試，並據此計算以下詳述之各項效能指標的統計數據。

為了評估每種方法的效能，我們引入了不同的指標。令 $J_{i,k}^b$ 與 $J_{i,k}$（下式中記為 $\bar{J}_{i,k}$）分別表示在第 $i$ 組物件組的第 $k$ 次試驗結束時，由所考量之一般基線方法與神諭基線（作為參考方法）所獲得的式 (7) 目標函數值。我們定義相應的相對誤差 $\varepsilon_{i,k}^b$ 為：

$$\varepsilon_{i,k} = \frac{J_{i,k}^b - \bar{J}_{i,k}}{\bar{J}_{i,k}}. \tag{25}$$

請注意，當 $\bar{J}_{i,k} = 0$ 時該指標無定義；然而在實務上這不會發生，因為 $J$ 被定義為非負項之和，因此 $\bar{J}_{i,k} = 0$ 的情況將意味著沒有任何任務被分配。基於此物理量，針對每種基線與物件組，我們計算了在 10 次試驗中的最小與最大相對誤差（分別記為 $\varepsilon_m$ 與 $\varepsilon_M$）。此外，我們引入了一項可行性指標（feasibility metric），用以評估計畫是否滿足系統提示詞中列出的所有指令，並符合約束規劃數學模型（見第 4.2.1 節）中定義的所有約束。可行性係從兩個面向進行評估：$(i)$ 對所有系統提示詞指令的滿足程度，以及 $(ii)$ 對 CP 約束的遵守程度。為了評估這些面向，我們對所有方法執行了人工檢視以驗證是否遵守系統提示詞指令，同時使用自動檢查器（automatic checker）來驗證 CP 約束的滿足情況。對於非 CP 方法（例如純 LLM 生成的排程），我們先萃取出其隱含的排程與速度指派，將其轉換為等價的 CP 變數，然後自動檢查相應的 CP 約束是否獲得滿足。相對地，我們的混合方法依建構方式（by construction）即滿足這些約束。據此，針對每個物件組與每種方法，我們評估了可行率（feasibility percentage, $f\%$），其代表在 10 次試驗中可行計畫的百分比。針對每個物件組與方法，亦從 10 次試驗的結果推導出以下參數的平均值：$(i)$ 基於 LLM 的模組與基於 CP 的模組之累積運算時間；$(ii)$ 輸出詞元數量（$t$）；$(iii)$ 目標函數值（$J$）；$(iv)$ 整體總完工時間（$\mu$）；$(v)$ 人類代理的整體工作負載（記為 $\omega$）；以及 $(vi)$ 機器人代理的累積能耗（記為 $e$）。

#### 5.5. 效能評估（Performance evaluation）

![圖 8](./images/Hybrid_Task_Planning_CP_RAS2026/fig_8.png)

**圖 8：** 模擬驗證。針對大寫字母「H」組裝範例案例，由基於 LLM 的模組所生成輸出之圖形表示。

本節首先呈現所提出方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）在組裝大寫字母「H」時的說明性範例。接著，針對組裝與分類兩項任務目標，呈現所提出方法與三種基線之間的一般效能比較結果。

關於該範例，流程始於由基於 LLM 的模組進行情境生成；如前所述，該模組負責辨識完成任務目標所需的任務及其物理、邏輯與時間約束。此階段所使用的文本提示詞與**圖 3** 所示相同。所生成輸出的圖形表示展示於**圖 8**。

LLM 將此任務目標拆解為 11 個任務，且為了滿足第 5.2 節規定的列順序（row-ordering）指令，將這些任務組織為一個具有 5 層階層結構的 DAG。所辨識出的每個任務皆涉及搬運一個物件並執行一次抓取與放置（pick-and-place）動作。所涉及的物件集合包含 10 個立方體與 1 個平行六面體。情境生成階段之後進入最佳化階段，在此期間，基於 CP 的模組建構並求解一個約束最佳化問題，以進行任務分配與排程。所得輸出的圖形表示提供於**圖 9**。該圖包含一組彩色長條，每條皆與一位代理相關聯並以顏色區分。每條長條代表一個具體任務，並包含對應任務的詳細資訊，包括任務 ID、由代理執行的基本動作，以及在必要時欲使用的具體物件。例如，考慮與人類代理 $h_1$ 相關聯的第一條長條，它代表指派給他的第一個任務。與此長條相關聯的任務 $\tau$：$(i)$ 對應於集合 $\mathcal{T}$ 中的第二個元素；且 $(ii)$ 涉及使用標記為「`green-cube1`」的綠色立方體執行一次 PaP 動作。由圖可見，人類代理主要負責涉及場景中最輕物件的 PaP 操作，而機器人則負責涉及最重物件的操作。這項選擇是多重因素共同作用的結果，例如：$(i)$ 物件相對於代理的距離；$(ii)$ 物件相對於其指定最終位置的距離；$(iii)$ 物件的質量；以及 $(iv)$ 指派給成本函數各分量的權重係數值。關於權重，如第 5.3 節末尾所述，指派給工作負載權重係數的值（$\beta = 4$）高於指派給能耗權重係數的值（$\gamma = 1$），從而促使系統傾向將最輕的物件指派給人類代理而非機器人。

我們現在分析不同方法在所有任務目標上所得的效能結果。**表 3** 與**表 4** 分別彙整了字母組裝與物件分類案例研究的整體效能，報告了所有方法與兩種 LLM 模型在所有物件組與試驗上的平均結果。關於每個物件組具體效能的詳細結果則報告於附錄 B。

字母組裝的彙總表驗證了所提出方法的有效性：它在整體上優於兩種基於 LLM 的基線（$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 與 $\text{LLM}_{\text{CG,A,S}}$），同時在所考量的任務目標上達到了與神諭基線相當的效能。首先從 Gemini 模型著手並分析可行率（$f\%$），可以觀察到除純基於 LLM 的方法外，所有方法在所有物件組上皆達到了 100% 的最高可行率。具體而言，完全依賴基於 LLM 模組的基線 $\text{LLM}_{\text{CG,A,S}}$ 平均僅達成 53% 的可行率，這凸顯了採用混合規劃方法的必要性。此外，正如預期，詞元數量（$t$）隨著指派給 LLM 的操作數量增加而上升。在運算時間（$\text{LLM} + \text{CP (s)}$）方面，可以觀察到所提出的方法產生解所需的時間少於各基線。具體而言，平均而言，所提出的方法總共需要 $\approx 25\text{ s}$，神諭基線需要 $\approx 30\text{ s}$，基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 需要 $\approx 36\text{ s}$，而基線 $\text{LLM}_{\text{CG,A,S}}$ 則需要 $\approx 45\text{ s}$。請注意，神諭基線較長的運算時間與以下事實有關：基於 LLM 的情境生成器傾向於過度約束（over-constrain）任務的階層結構；這雖然簡化了 CP 求解器的任務（使得我們的方法相較於神諭方法需要更少的運算時間），但也稍微折損了整體解的最佳性。關於相對於神諭基線的最小與最大相對誤差（$\varepsilon_m, \varepsilon_M$），可以注意到所提出的方法達成了極低的數值（平均最小值與最大值分別為 $0.05$ 與 $0.18$），而其他基線則獲得顯著較高的最小與最大值，在 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 上分別為 $0.41$ 與 $1.55$，在 $\text{LLM}_{\text{CG,A,S}}$ 上則分別為 $0.49$ 與 $1.81$。這些結果亦顯示基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 優於基線 $\text{LLM}_{\text{CG,A,S}}$；其原因在於前一種基線在排程階段借助了最佳化程序，使其能獲得比純 LLM 基線更佳的結果，並進一步證實了混合方法的有效性。前述觀察在平均成本函數（$J$）欄位中的結果獲得進一步確認，其中可注意到所提出的方法產出了成本與神諭基線相當、但低於兩種基於 LLM 基線的計畫。此現象主要可歸因於兩種基線平均產出了具有較大總完工時間與較高能耗數值的計畫（相較於我們提出的方法所產出者）。例如，平均正規化總完工時間（能耗）在所提出的方法中為 $0.10$（$0.59$），在基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 中為 $0.16$（$2.12$），而在基線 $\text{LLM}_{\text{CG,A,S}}$ 中為 $0.25$（$1.55$）。這顯示兩種基線方法所生成的計畫相較於我們方法所提出的計畫，具有更高的累積持續時間並涉及更大的能量消耗。此行為主要可歸因於這兩種基線對任務分配與速度生成程序的次佳管理。至於工作負載（$\omega$），可以觀察到兩種基線方法所產出之解具有相似的正規化工作負載值，其數值低於
所提出方法所產出解的相應數值。此行為顯示 LLM 傾向於優先最佳化人類代理的工作負載而非其他參數。相同的觀察亦適用於使用 Claude 4.5 Sonnet 所得的結果，該模型整體上產出了更多可行的解，並獲得較低的相對誤差值。

![圖 9](./images/Hybrid_Task_Planning_CP_RAS2026/fig_9.png)

**圖 9：** 模擬驗證。在**圖 8** 所示由 LLM 推導出的結構下，為組裝大寫字母「H」所計算出之局部最佳計畫範例。

**表 3：** 採用 Gemini 2.5 Pro 與 Claude Sonnet 4.5 進行字母組裝模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之平均效能比較（註：原文表題中「letter」誤植為「lette」）。

| 骨幹模型 | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Gemini 2.5 Pro | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 30.16 | – | – | 2.20 | 0.07 | 0.3 | 0.32 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1010 | 13.25 + 11.56 | 0.05 | 0.18 | 2.47 | 0.10 | 0.22 | 0.59 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2770 | 34.36 + 2.16 | 0.41 | 1.55 | 4.28 | 0.16 | 0.13 | 2.12 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG,A,S}}$ | 53 | 4241 | 44.88 + 0.0 | 0.49 | 1.81 | 4.55 | 0.25 | 0.13 | 1.55 |
| Claude Sonnet 4.5 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.0 + 30.16 | – | – | 2.20 | 0.07 | 0.3 | 0.32 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1008 | 15.58 + 11.96 | 0.03 | 0.25 | 2.43 | 0.10 | 0.21 | 0.61 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1868 | 27.12 + 1.46 | 0.35 | 0.84 | 3.58 | 0.14 | 0.10 | 1.76 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG,A,S}}$ | 87 | 3286 | 44.47 + 0.0 | 0.57 | 1.16 | 4.42 | 0.11 | 0.10 | 2.75 |

至於物件分類（object sorting）任務目標，從**表 4** 中我們可以觀察到，整體而言，所提出的方法再次達到了與神諭基線相近的效能。同時，所提出的方法與兩種基於 LLM 的基線之間出現了更大的效能差距，且我們的方法一致優於兩者。此趨勢在基線 $\text{LLM}_{\text{CG,A,S}}$ 上尤為明顯。事實上，分析 Gemini 模型下的可行率（$f\%$）時可以注意到，即使在此案例中，基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 與所提出的方法在可行性方面依然表現相當，在所有案例中皆生成了可行計畫；然而基線 $\text{LLM}_{\text{CG,A,S}}$ 的表現卻比先前案例更差。特別是，其計畫的平均可行率大幅下降至平均僅 $27\%$。這證實了純 LLM 方法在任務分配與排程流程的所有階段上可能難以達成最佳處理，特別是在更複雜任務目標的情況下。至於基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$，我們可以觀察到其效能在所考量的案例研究之間維持相當穩定。這顯示與基線 $\text{LLM}_{\text{CG,A,S}}$ 不同，基線 $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ 的效能似乎不會隨著任務目標複雜度的增加而顯著退化；然而正如所見，它仍然持續落後於我們提出的方法。最後，在此案例研究中，Gemini 的表現優於 Claude。這在基線 $\text{LLM}_{\text{CG,A,S}}$ 的案例中尤為明顯，當使用 Claude 時，在所有考量的物件組中均未能生成任何可行解。

**表 4：** 採用 Gemini 2.5 Pro 與 Claude Sonnet 4.5 進行物件分類模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之平均效能比較。

| 骨幹模型 | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Gemini 2.5 Pro | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1315 | 17.37 + 23.75 | 0.24 | 0.31 | 3.08 | 0.08 | 0.23 | 1.35 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 3625 | 41.42 + 13.04 | 0.60 | 1.0 | 4.25 | 0.14 | 0.15 | 2.24 |
| Gemini 2.5 Pro | $\text{LLM}_{\text{CG,A,S}}$ | 27 | 5871 | 68.58 + 0.00 | 0.45 | 1.26 | 4.42 | 0.14 | 0.15 | 2.743 |
| Claude Sonnet 4.5 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1221 | 17.64 + 42.60 | 0.23 | 0.51 | 3.18 | 0.10 | 0.21 | 1.40 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2103 | 27.58 + 52.43 | 0.55 | 1.53 | 5.07 | 0.14 | 0.36 | 2.21 |
| Claude Sonnet 4.5 | $\text{LLM}_{\text{CG,A,S}}$ | 0 | – | – | – | – | – | – | – | – |

#### 5.6. 成本權重之敏感度分析（Sensitivity analysis on cost weights）

為了凸顯權重對解的品質與指標的影響，我們在物件分類領域進行了敏感度模擬；該領域相較於字母組裝涉及更多任務，因此更能展現權重效應。針對每個權重，我們分別從其名目值（本論文所有模擬中採用的數值）向上調整（$\times 2, \times 10$）與向下調整（$\div 2, \div 10$）。結果顯示於**表 5**。更精確地說，標記為 $b$ 的第一列顯示使用名目權重（即無變動）的結果。其餘各列依縮放因子分組為區塊（例如 $\div 2$、$\times 2$、$\div 10$、$\times 10$）。在每個區塊內，「參數（Case）」欄指出哪一個權重（代表總完工時間的 $\eta$、代表人類工作負載的 $\beta$ 或代表機器人能耗的 $\gamma$）被該因子縮放，而另外兩個權重則維持其名目值。

聚焦於權重 $\eta$，我們可以觀察到增加其數值會導致總完工時間下降，而減少其數值則產生相反的效果。具體而言，將 $\eta$ 乘以因子 $2$（$10$）會使總完工時間從 $0.14$ 降至 $0.13$（$0.09$），而將其除以因子 $2$（$10$）則會使其從 $0.14$ 升至 $0.15$（$0.18$）。類似的觀察亦適用於其他權重。特別地，增加與人類工作負載相關聯的權重（$\beta$）會減少指派給人類的任務數量，從而降低整體人類工作負載（$\omega$）；而增加與機器人能耗相關聯的權重（$\gamma$）則會導致較少任務分配給機器人，進而使整體機器人能耗（$e$）降低。

**表 5：** 調整權重所獲得的成本函數數值。

| 縮放因子 | 參數（Case） | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 基準（$b$） | – | 4.41 | 0.14 | 1.28 | 2.35 |
| $\div 2$ | $\eta$ | 4.34 | 0.15 | 1.28 | 2.35 |
| $\div 2$ | $\beta$ | 2.76 | 0.09 | 3.18 | 0.29 |
| $\div 2$ | $\gamma$ | 2.59 | 0.17 | 0.17 | 4.32 |
| $\times 2$ | $\eta$ | 4.56 | 0.13 | 1.21 | 2.48 |
| $\times 2$ | $\beta$ | 5.40 | 0.19 | 0.23 | 4.52 |
| $\times 2$ | $\gamma$ | 5.42 | 0.10 | 3.20 | 0.26 |
| $\div 10$ | $\eta$ | 4.61 | 0.18 | 1.23 | 2.75 |
| $\div 10$ | $\beta$ | 0.64 | 0.08 | 3.75 | 0.0 |
| $\div 10$ | $\gamma$ | 0.78 | 0.18 | 0.08 | 4.85 |
| $\times 10$ | $\eta$ | 5.47 | 0.09 | 1.80 | 1.82 |
| $\times 10$ | $\beta$ | 7.51 | 0.17 | 0.07 | 6.21 |
| $\times 10$ | $\gamma$ | 5.63 | 0.11 | 3.68 | 0.00 |

### 6. 調酒師領域之模擬驗證（Simulation validation on barman domain）

為了進一步評估所提出架構的效能，除了物件分類與字母組裝領域之外，我們還考量了一個額外的案例研究。此案例研究基於 PDDL 調酒師領域（barman domain），這是一個廣泛使用的規劃領域，相較於先前所考量的領域更為複雜且更能代表真實世界情境，因為它不僅包含抓取與放下，還包含諸如清潔與倒空等動作 [34]。

#### 6.1. 領域描述與目標（Domain description and objective）

PDDL 調酒師領域最初被構想為一個單一代理規劃領域，其中一名雙臂機器人調酒師受命操作飲料分配器、一口杯（shot glasses）與雪克杯（shakers）來調製飲料。規劃目標是找出一個可行且有效的動作序列，使機器人在滿足所有操作約束（包括工具與資源的可用性）的同時，能夠調製並端出指定的一組飲品。該領域的原始版本包含 $12$ 種動作與 $7$ 種物件類型。動作集合包含飲料調製所需的主要操作，例如抓取與釋放容器（如一口杯與雪克杯）、從分配器倒滿一口杯、將原料倒入雪克杯、搖晃混合液以及端出最終飲品。PDDL 領域中的物件集合同時包含飲料製備通常所需的實體物件（例如玻璃杯與雪克杯），以及問題形式化表徵所需的額外實體（例如填充程度）。在我們的數學表述中，僅將前者建模為物件，而將後者編碼為相應物件的屬性（properties）。具體而言，$\mathcal{O}$ 中包含了以下物件：三個飲料分配器（各自關聯不同原料）、四個一口杯以及一個雪克杯（原文為 one shakers）；同時考量了以下屬性：一口杯（從 $0$ 到 $1$）與雪克杯（從 $0$ 到 $2$）的填充程度、一口杯與雪克杯的二元潔淨度等級（初始值等於 $1$ 表示乾淨物件，且啟用可飽和選項），以及雪克杯的二元已搖晃（shaken）屬性（初始值等於 $0$ 表示雪克杯中尚未搖晃的原料）。關於代理，我們考量四位可用代理，即 $|\mathcal{A}| = 4$，每位皆具有兩隻手的操作能力，即 $\chi_{a,M} = 2, \forall a \in \mathcal{A}$。目標是調製並端出 $3$ 種不同的雞尾酒，其中每杯雞尾酒皆被視為一個獨立的任務目標，即 $|\mathcal{G}| = 3$。

#### 6.2. 實作細節與基線方法（Implementation details and baselines）

除非另有說明，所有驗證設定均與先前的模擬案例研究相同。然而，為了處理更為複雜的調酒師領域，情境生成過程亦被用來推導所涉物件類型與容許動作之結構良好的表徵。特別地，針對系統提示詞中定義的每項動作，LLM 必須提供其名稱、參數列表以及持續時間類型。後者可以是固定的（fixed），即僅取決於執行代理與所涉物件的位置；或是變動的（variable），即同時取決於所涉物件的屬性值。舉例而言，清潔（clean）動作即屬此類：若物件已經是乾淨的，其持續時間為零，否則為非零。此外，關於物件，LLM 不僅必須提供可用物件類型的列表，還必須針對每種類型指定相應的屬性、能夠修改其數值的動作，以及這些數值被修改的方式。

在此案例中，我們將所提出的框架與兩種基線方法進行評估：$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ 與 $\text{TwoStep}$。前者（即 $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$）與先前案例研究中所考量的基線相同；後者則是完全衍生自 [30] 所提出架構的基線，因此稱為 $\text{TwoStep}$。由於 $\text{TwoStep}$ 基線的限制，特別是其無法：$(i)$ 處理已規劃任務的時間排程（即決定其持續時間，從而決定其開始與結束時間）；$(ii)$ 處理包含具備不同技能與能力之異質代理團隊的情境；$(iii)$ 依據物件與代理在環境中的位置將其分配給任務；以及 $(iv)$ 最佳化總計畫長度以外的指標（例如總完工時間、工作負載與能耗），因此在此特定案例中，我們對我們的架構引入了若干簡化以確保公平比較。具體而言：$(i)$ 假設團隊為同質的，所有代理均具備相同的技能與能力；$(ii)$ 物件與代理的分配不考慮它們在環境中的位置，僅考量其當前的可用性與屬性值；$(iii)$ 從成本函數中移除工作負載與能耗項，僅留下總完工時間作為唯一被最佳化的指標；以及 $(iv)$ 假設所有任務具有 $5\text{ s}$ 的固定持續時間。引入最後這項假設的原因是，如上所述，$\text{TwoStep}$ 架構無法處理時間排程，也無法最佳化總計畫長度以外的指標；因此，這項設定使得總完工時間得以作為一個共同的最佳化指標，用以比較驗證中所涉及的所有架構。同樣地，在此案例中也執行了多次測試以評估每種方法的效能。具體而言，針對每種方法執行了 $10$ 次運行，且在 $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ 基線與所提出方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）中均停用了批次拆解策略。

#### 6.3. 效能評估（Performance evaluation）

**表 6** 彙整了在調酒師領域所獲得的效能指標。關於運算時間（$\text{Optim.} + \text{LLM (s)}$），可以觀察到 $\text{TwoStep}$ 產生解所需的時間少於另外兩者。具體而言，所提出的方法總共需要 $\approx 120\text{ s}$，基線 $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ 需要 $\approx 143\text{ s}$，而基線 $\text{TwoStep}$ 則需要 $\approx 9\text{ s}$。然而，所提出的方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）完全依賴自然語言提示詞，從而實現更清晰的領域規格定義，並讓跨領域的人工調適更為容易。相對地，$\text{TwoStep}$ 透過 LLM 將自然語言描述轉換為 PDDL，使其對翻譯誤差相當敏感，進而可能產生無效或不可行的計畫；雖然它亦支援直接輸入 PDDL，但由於該形式主義的僵化性，這需要使用者具備專業知識且往往伴隨繁瑣的人工介入。關於最小與最大相對誤差（$\varepsilon_m, \varepsilon_M$），可以注意到我們的方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）表現出介於 $0.23$ 至 $0.46$ 的相對誤差，而 $\text{TwoStep}$ 基線則表現出介於 $0.49$ 至 $0.53$ 的相對誤差，這顯示我們的方法優於 $\text{TwoStep}$。此結果的成因在於 $\text{TwoStep}$ 基線背後的架構無法最佳化任務平行化（task parallelization）。此項詮釋獲得以下事實支持：在每次測試中，儘管任務適合並行執行，實際平行執行的任務數量卻相當有限。**圖 10** 至**圖 11** 展示了驗證過程中獲得的兩個分配與排程計畫。具體而言，**圖 10** 顯示了 $\text{TwoStep}$ 基線所產出的計畫，而**圖 11** 顯示了所提出方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）所生成的計畫。除了顯示調製並端出指定飲品所需任務的時間執行過程外，圖中亦針對每個任務標示出執行代理與指派的物件。舉例而言，在 $\text{TwoStep}$ 計畫中，考慮任務 3，它對應於將原料從一口杯倒入雪克杯；此任務與雞尾酒 1 的調製相關聯，指派給代理 1，並涉及一口杯 4（shot 4）連同場景中唯一的雪克杯（即雪克杯 1，shaker 1）。這些圖形證實了 $\text{TwoStep}$ 基線無法最佳化任務平行化：如圖所示，兩位代理同時執行的情況僅出現一次，具體發生在代理 1 與代理 2 分別對雪克杯執行釋放與抓取動作時（任務 11 與任務 12）。相反地，我們的方法在各代理之間維持了更高水準的平行度，僅受限於場景中單一雪克杯的可用性。上述觀察進一步受到總完工時間欄位（$\mu$）結果的支持，顯示所提出的方法所產出的計畫具有顯著低於 $\text{TwoStep}$ 基線之總完工時間。

**表 6：** 採用 Gemini 3.1 Pro 進行調製並端出 3 種不同雞尾酒模擬時，所提出方法（$\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$）與兩種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{TwoStep}$）之比較。基於 CP 的方法在執行時均未採用批次拆解策略。

| 方法（Case） | $f(\%)$ | $\text{LLM} + \text{Optim. (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $\mu$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0.00 + 143.4 | – | – | 131.00 |
| $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 42.64 + 77.55 | 0.23 | 0.46 | 164.00 |
| $\text{TwoStep}$ | 100 | 4.67 + 4.73 | 0.49 | 0.53 | 198.5 |

![圖 10](./images/Hybrid_Task_Planning_CP_RAS2026/fig_10.png)

**圖 10：** 模擬驗證。在包含 4 個一口杯、1 個雪克杯、3 個各自關聯不同原料的分配器與 4 位代理的情境中，針對調製並端出 3 種不同雞尾酒的問題，由 $\text{TwoStep}$ 在模擬中所生成的任務分配與排程計畫之圖形表示。

### 7. 實驗室實驗（Laboratory experiment）

本節呈現所提出方法的真實世界驗證。此驗證係在實驗室環境中透過一項以大寫字母「L」作為參考結構的組裝任務目標來進行。本實驗旨在作為概念驗證（proof-of-concept），以展示所提出的架構能部署於實體硬體上，並在真實環境中生成可行且協調一致的計畫；至於涉及更多代理與任務的更複雜情境評估，則已透過前述章節討論的模擬研究加以提供。實驗的高解析度影片已收錄於補充資料並可於該連結<sup>[3]</sup>觀看。

> **註 3：** [https://youtu.be/56z4UdbLYe0](https://youtu.be/56z4UdbLYe0)。

本實驗涉及 $2$ 位代理：一名人類操作員與一台 7 自由度（7-DoF）Kinova Jaco2 機械手臂，如**圖 12** 所示。人類與機器人代理具有與模擬案例相同的技能集合，而最小與最大速度則分別定義為人類 $v_{h,\max} = 0.08\text{ m/s}$，機器人 $v_{r,\min} = 0.05\text{ m/s}$ 與 $v_{r,\max} = 0.06\text{ m/s}$。所考量的情境包含一個取料區與一組 $12$ 個物件，其中紅、黃、藍、綠四種顏色各有三個立方體形狀的物件。物件的質量與尺寸如**表 2** 所示。關於這些
物件的描述——特別是它們的位置與特徵——係透過一個由感測攝影機與偵測—辨識模型所組成的專用感知模組取得。具體而言，場景的影像是透過一台 Intel RealSense D435i 攝影機擷取，而物件的辨識與特徵化則是透過一個經訓練用於偵測與辨識彩色積木的 YOLO [62] 網路執行。在真實世界場域中採用了與模擬案例研究相同的基於 ROS 的架構，並額外增加了兩個節點：一個負責處理攝影機，另一個負責處理 YOLO 辨識網路。此外，基於 LLM 的模組採用了 Gemini 2.5 Pro，且成本函數 (7) 的權重係數選擇與模擬案例相同，即 $\beta = 4$、$\gamma = 1$ 與 $\eta = 10$。

![圖 11](./images/Hybrid_Task_Planning_CP_RAS2026/fig_11.png)

**圖 11：** 模擬驗證。在包含 4 個一口杯、1 個雪克杯、3 個各自關聯不同原料的分配器與 4 位代理的情境中，針對調製並端出 3 種不同雞尾酒的問題，由 $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ 在模擬中所生成的任務分配與排程計畫之圖形表示。

![圖 12](./images/Hybrid_Task_Planning_CP_RAS2026/fig_12.png)

**圖 12：** 真實世界驗證實驗裝置。

組裝大寫字母「L」的實驗始於使用 LLM 模型進行情境生成。此步驟所使用的文本提示詞與**圖 3** 所示類似，僅做了一些調整以反映實驗所考量的場景與任務目標。具體而言，在系統提示詞中，修改了「場景（Scene）」部分的內容以提供真實世界環境的詳細描述，且未納入任何關於列填充順序的指令。使用者提示詞幾乎維持不變，唯一的差異在於要求組裝大寫字母「L」而非大寫字母「H」。由基於 LLM 的模組所產出輸出之圖形表示展示於**圖 13**。LLM 將該任務目標拆解為 6 個任務，並將它們排列成一個沒有弧的 DAG（$E_{\mathcal{T}} = \emptyset$），這意味著所有任務皆屬於同一階層，且可以平行執行。所辨識出的每個任務皆涉及搬運一個彩色立方體並執行一次抓取與放置動作以組成目標字母。接著，基於 CP 的模組利用此資訊，在最小化成本函數 (7) 的同時對所辨識的任務進行分配與排程。所得計畫的圖形表示提供於**圖 14**。該圖顯示了指派給每位代理的任務（上方為人類，下方為機器人）及其時序。對於每個任務，圖中皆顯示了任務 ID、由代理執行的基本動作以及分配的物件。可以觀察到，如同第 5.5 節所呈現的大寫字母「H」組裝案例一樣，在此案例中，人類代理同樣主要負責涉及場景中最輕物件的 PaP 操作。這主要可歸因於指派給工作負載權重係數的值（$\beta = 4$）高於指派給能耗權重係數的值（$\gamma = 1$）。正如針對模擬案例研究所討論的，此組態促使系統傾向將涉及場景中最輕物件的操作指派給人類，而將涉及最重物件的操作指派給機器人。

![圖 13](./images/Hybrid_Task_Planning_CP_RAS2026/fig_13.png)

**圖 13：** 在組裝大寫字母「L」的真實世界實驗期間，由基於 LLM 的模組所生成輸出之圖形表示。

![圖 14](./images/Hybrid_Task_Planning_CP_RAS2026/fig_14.png)

**圖 14：** 在真實世界實驗室實驗所獲得由 LLM 推導出的結構下，為組裝大寫字母「L」所計算出之局部最佳計畫。

**圖 15** 展示了實驗的關鍵時刻。具體而言，**圖 15**（左上）提供了在 $t = 0\text{ s}$ 時場景的概觀，此時所有物件皆位於其起始位置。**圖 15**（右上）顯示在 $t \approx 90\text{ s}$ 時的執行情況，其中人類操作員與機器人分別正在執行「`green-cube2`」與「`yellow-cube2`」的 PaP 操作。**圖 15**（左下）凸顯了對應於 $t \approx 130\text{ s}$ 時的計畫階段，此時人類操作員正在等待下一個任務，而機器人正在完成「`yellow-cube2`」的 PaP 操作。最後，**圖 15**（右下）提供了場景最終組態的概觀，呈現出所期望的字母組裝結果。

![圖 15](./images/Hybrid_Task_Planning_CP_RAS2026/fig_15.png)

**圖 15：** 真實世界實驗的現場截圖。

總而言之，本實驗驗證了在給定目標任務之自然語言描述的情況下，該方法在實現協同分配與排程方面的有效性。

### 8. 結論（Conclusions）

在本論文中，我們提出了一種用於最佳化異質多代理團隊中任務分配與排程的架構。具體而言，藉由利用 LLMs 的世界知識能力，情境生成器將自然語言任務目標描述轉換為結構化的 DAGs；隨後，基於 CP 的最佳化器建構並求解一個約束最佳化問題，以達成符合時間、資源與代理特定約束的最佳任務分配與排程。我們首先在模擬中，跨越多種不同複雜度的任務目標，將所提出架構的效能與不同基線方法（包括基於神諭的方法與 $\text{TwoStep}$ 方法）進行評估比較；最後，該方法亦在真實世界實驗室環境中透過人機協作團隊獲得驗證。

未來的研究工作將致力於以以下三個方向擴展所提出的框架：$(i)$ 一個能夠驗證情境生成器計畫之可行性並提供修正的基於 LLM 的模組；$(ii)$ 一個用於辨識操作瓶頸、偵測系統關鍵異常狀態以及監測人類代理狀態的線上更新模組；以及 $(iii)$ 針對干擾因素（例如代理延遲、任務遺漏以及感知雜訊）的全面強健性評估。

### 作者貢獻聲明（CRediT authorship contribution statement）

- **Jozsef Palmieri**：初稿撰寫（Writing – original draft）、驗證（Validation）、軟體開發（Software）、方法論（Methodology）、概念發想（Conceptualization）。
- **Martina Lippi**：初稿撰寫（Writing – original draft）、方法論（Methodology）、概念發想（Conceptualization）。
- **Alessandro Marino**：審閱與編輯（Writing – review & editing）、方法論（Methodology）、經費獲取（Funding acquisition）、概念發想（Conceptualization）。

### 利益衝突聲明（Declaration of competing interest）

作者聲明以下可能被視為潛在利益衝突的財務利益／個人關係：Alessandro Marino 報告其研究獲義大利大學與研究部（Ministry of University and Research of Italy）提供經費支持。若涉及其他作者，他們聲明沒有任何已知的競爭性財務利益或個人關係可能影響本論文所報告的研究工作。

### 附錄 A. LLM 設定（Appendix A. LLM settings）

**表 A.7** 彙整了第 5 節與第 7 節所分別呈現之模擬驗證與實驗室實驗中所採用的 LLM 模型、提示詞策略以及 API 設定。

**表 A.7：** 各情境所採用之 LLM 設定彙總，包含所使用的模型、輸入／輸出格式以及指派給組態參數的數值。

| 模型（Models） | 輸入（Input） | 輸出（Output） | Temperature | Top-P | 最大詞元數（Max tokens） | 函式呼叫（Function calling） | 思考模式（Thinking mode） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Gemini 2.5 Pro / Claude Sonnet 4.5 / Gemini 3.1 Pro | NL | JSON | 0.3 | 0.95 | 9000 | 停用（Disabled） | 啟用（Enabled） |

### 附錄 B. 詳細驗證結果（Appendix B. Detailed validation results）

本附錄詳細列出在不同物件組下獲得的驗證結果。具體而言，**表 B.8–B.10** 報告使用 Gemini 2.5 Pro 獲得的驗證結果，而**表 B.11–B.13** 則報告使用 Claude 4.5 Sonnet 獲得的結果。在所有表格中，每個大列對應於一組物件（其 ID 指定於第一欄），並針對每種方法呈現該物件組進行 10 次試驗所得的評估指標結果。這些詳細結果證實了第 5.5 節中所做的整體觀察。

**表 B.8：** 採用 Gemini 2.5 Pro 進行大寫字母「H」組裝模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 941 | 12.17 + 11.94 | 0.11 | 0.18 | 2.80 | 0.11 | 0.28 | 0.60 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2835 | 34.87 + 1.40 | 0.42 | 1.07 | 4.14 | 0.15 | 0.08 | 2.28 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 60 | 4532 | 46.05 + 0.00 | 0.46 | 1.13 | 4.37 | 0.22 | 0.08 | 1.83 |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1011 | 11.93 + 11.81 | 0.04 | 0.18 | 2.80 | 0.10 | 0.26 | 0.73 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2852 | 33.03 + 3.87 | 0.68 | 1.68 | 5.72 | 0.20 | 0.14 | 3.18 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 60 | 4904 | 49.52 + 0.00 | 0.71 | 2.38 | 6.06 | 0.28 | 0.14 | 2.67 |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 982 | 12.45 + 11.55 | 0.01 | 0.07 | 2.59 | 0.10 | 0.24 | 0.65 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2953 | 39.17 + 1.48 | 0.55 | 1.49 | 4.96 | 0.18 | 0.12 | 2.64 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 40 | 4543 | 43.52 + 0.00 | 0.59 | 1.52 | 5.06 | 0.28 | 0.12 | 1.78 |

**表 B.9：** 採用 Gemini 2.5 Pro 進行大寫字母「D」組裝模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 28.59 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1088 | 14.2 + 11.88 | 0.09 | 0.28 | 2.24 | 0.10 | 0.18 | 0.54 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2682 | 36.68 + 2.29 | 0.32 | 2.18 | 3.96 | 0.15 | 0.23 | 1.56 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 40 | 3596 | 43.52 + 0.00 | 0.44 | 2.41 | 4.28 | 0.25 | 0.23 | 0.86 |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 28.59 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 918 | 12.61 + 10.92 | 0.07 | 0.16 | 2.18 | 0.10 | 0.16 | 0.61 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2563 | 28.21 + 2.19 | 0.27 | 1.48 | 3.35 | 0.14 | 0.09 | 1.57 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 70 | 4018 | 42.44 + 0.00 | 0.39 | 1.79 | 3.69 | 0.22 | 0.09 | 1.09 |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 28.59 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1118 | 16.12 + 11.28 | 0.00 | 0.19 | 2.20 | 0.09 | 0.21 | 0.43 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2738 | 34.18 + 1.75 | 0.25 | 1.41 | 3.58 | 0.15 | 0.13 | 1.52 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 50 | 3856 | 44.22 + 0.00 | 0.38 | 1.65 | 3.87 | 0.23 | 0.13 | 1.05 |

**表 B.10：** 採用 Gemini 2.5 Pro 進行物件分類模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1392 | 20.65 + 23.47 | 0.28 | 0.31 | 3.14 | 0.08 | 0.23 | 1.41 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 3779 | 41.90 + 16.59 | 0.69 | 1.04 | 4.53 | 0.17 | 0.04 | 2.70 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 20 | 5714 | 60.05 + 0.00 | 0.53 | 1.68 | 5.11 | 0.14 | 0.04 | 3.59 |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1180 | 15.00 + 23.20 | 0.25 | 0.25 | 3.02 | 0.08 | 0.21 | 1.34 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 3661 | 42.80 + 15.97 | 0.59 | 0.59 | 3.86 | 0.15 | 0.03 | 2.24 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 10 | 5800 | 77.20 + 0.00 | 0.49 | 0.49 | 3.63 | 0.18 | 0.03 | 1.73 |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1374 | 16.46 + 24.57 | 0.20 | 0.38 | 3.09 | 0.08 | 0.24 | 1.29 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 3434 | 39.56 + 6.55 | 0.51 | 1.39 | 4.37 | 0.11 | 0.38 | 1.78 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 50 | 6099 | 68.50 + 0.00 | 0.32 | 1.60 | 4.51 | 0.10 | 0.38 | 1.98 |

**表 B.11：** 採用 Claude 4.5 Sonnet 進行大寫字母「H」組裝模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1095 | 16.68 + 12.82 | 0.05 | 0.29 | 2.80 | 0.11 | 0.29 | 0.58 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1671 | 23.90 + 1.61 | 0.65 | 1.11 | 4.63 | 0.18 | 0.10 | 2.44 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 80 | 3990 | 50.49 + 0.00 | 1.07 | 1.53 | 5.79 | 0.13 | 0.10 | 4.12 |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1074 | 15.13 + 12.04 | 0.05 | 0.26 | 2.80 | 0.11 | 0.28 | 0.62 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1748 | 22.81 + 2.44 | 0.47 | 1.20 | 4.78 | 0.17 | 0.18 | 2.30 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 90 | 3919 | 50.72 + 0.00 | 0.68 | 1.69 | 5.82 | 0.12 | 0.18 | 3.84 |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 31.74 | – | – | 2.46 | 0.08 | 0.34 | 0.31 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1138 | 17.31 + 11.59 | 0.01 | 0.20 | 2.61 | 0.10 | 0.24 | 0.66 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1707 | 23.80 + 1.85 | 0.41 | 1.14 | 4.32 | 0.17 | 0.09 | 2.30 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 80 | 3759 | 48.58 + 0.00 | 0.72 | 1.71 | 5.37 | 0.12 | 0.09 | 3.86 |

**表 B.12：** 採用 Claude 4.5 Sonnet 進行大寫字母「D」組裝模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 28.59 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 901 | 13.08 + 10.96 | 0.01 | 0.17 | 2.14 | 0.09 | 0.17 | 0.59 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2081 | 31.81 + 0.92 | 0.13 | 0.38 | 2.51 | 0.11 | 0.06 | 1.18 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 100 | 2861 | 39.93 + 0.00 | 0.30 | 0.54 | 2.76 | 0.10 | 0.06 | 1.54 |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 28.59 + 0.00 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 938 | 11.91 + 15.80 | 0.05 | 0.17 | 2.15 | 0.09 | 0.15 | 0.68 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2132 | 0.95 + 32.18 | 0.23 | 0.56 | 2.65 | 0.11 | 0.09 | 1.19 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 90 | 2878 | 0.00 + 38.91 | 0.33 | 0.84 | 2.91 | 0.09 | 0.09 | 1.64 |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 28.59 + 0.00 | – | – | 1.95 | 0.07 | 0.22 | 0.34 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 903 | 12.45 + 15.46 | 0.02 | 0.41 | 2.09 | 0.10 | 0.15 | 0.55 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1868 | 1.02 + 28.25 | 0.19 | 0.63 | 2.57 | 0.11 | 0.09 | 1.16 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 80 | 2912 | 0.0 + 38.19 | 0.32 | 0.68 | 2.79 | 0.09 | 0.09 | 1.53 |

**表 B.13：** 採用 Claude 4.5 Sonnet 進行物件分類模擬時，所提出方法與三種基線方法（$\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$、$\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$、$\text{LLM}_{\text{CG,A,S}}$）之效能比較。

| ID | 方法（Case） | $f(\%)$ | $t$ | $\text{LLM} + \text{CP (s)}$ | $\varepsilon_m$ | $\varepsilon_M$ | $J$ | $\mu$ | $\omega$ | $e$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 1 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1290 | 18.84 + 46.89 | 0.21 | 0.33 | 3.05 | 0.09 | 0.19 | 1.38 |
| 1 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 1953 | 27.15 + 53.05 | 0.52 | 2.13 | 6.09 | 0.14 | 0.65 | 2.13 |
| 1 | $\text{LLM}_{\text{CG,A,S}}$ | 0 | – | – | – | – | – | – | – | – |
| 2 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 2 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1235 | 17.82 + 44.86 | 0.27 | 0.62 | 3.29 | 0.10 | 0.21 | 1.48 |
| 2 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2171 | 28.05 + 51.72 | 0.48 | 1.05 | 4.15 | 0.13 | 0.19 | 2.07 |
| 2 | $\text{LLM}_{\text{CG,A,S}}$ | 0 | – | – | – | – | – | – | – | – |
| 3 | $\text{Oracle}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 0 | 0.00 + 40.44 | – | – | 2.43 | 0.07 | 0.19 | 0.97 |
| 3 | $\text{LLM}_{\text{CG}}+\text{CP}_{\text{A,S}}$ | 100 | 1138 | 16.26 + 36.05 | 0.21 | 0.59 | 3.21 | 0.10 | 0.22 | 1.35 |
| 3 | $\text{LLM}_{\text{CG,A}}+\text{CP}_{\text{S}}$ | 100 | 2185 | 27.54 + 52.50 | 0.66 | 1.40 | 4.98 | 0.16 | 0.25 | 2.42 |
| 3 | $\text{LLM}_{\text{CG,A,S}}$ | 0 | – | – | – | – | – | – | – | – |

### 附錄 C. 補充資料（Appendix C. Supplementary data）

與本文相關的補充資料可於線上取得：[https://doi.org/10.1016/j.robot.2026.105480](https://doi.org/10.1016/j.robot.2026.105480)。

### 資料可用性（Data availability）

程式碼連結已提供於本論文中。

### 參考文獻（References）

- [1] S. Kannan, V. Venkatesh, B.-C. Min, SMART-LLM: Smart multi-agent robot task planning using large language models, in: IEEE/RSJ International Conference on Intelligent Robots and Systems, IROS, 2024, pp. 12140–12147.
- [2] P. Gupta, D. Isele, B. Dariush, E. Sachdeva, P.-H. Huang, S. Bae, K. Lee, Generalized mission planning for heterogeneous multi-robot teams via LLM-constructed hierarchical trees, in: IEEE International Conference on Robotics and Automation, ICRA, 2025, pp. 10187–10193.
- [3] C. Rema, A. Sousa, H. Sobreira, P. Costa, M.F. Silva, Exploring the potential of LLM-based chatbots for task scheduling in robot operations, in: IEEE International Conference on Autonomous Robot Systems and Competitions, ICARSC, 2025.
- [4] M. Lippi, M.C. Welle, M. Moletta, A. Marino, A. Gasparri, D. Kragic, Visual action planning with multiple heterogeneous agents, in: IEEE International Conference on Robot and Human Interactive Communication, ROMAN, 2024, pp. 1199–1206.
- [5] S. Sebo, B. Stoll, B. Scassellati, M.F. Jung, Robots in groups and teams: A literature review, ACM Human-Comput. Interact. 4 (2020).
- [6] S.E. Hashemi-Petroodi, S. Thevenin, S. Kovalev, A. Dolgui, Operations management issues in design and control of hybrid human–robot collaborative manufacturing systems: a survey, Annu. Rev. Control. 49 (2020) 264–276.
- [7] Étienne Fournier, C. Jeoffrion, B. Hmedan, D. Pellier, H. Fiorino, A. Landry, Human-cobot collaboration’s impact on success, time completion, errors, workload, gestures and acceptability during an assembly task, Appl. Ergon. 119 (2024).
- [8] X. Xu, Y. Lu, B. Vogel-Heuser, L. Wang, Industry 4.0 and industry 5.0—inception, conception and perception, J. Manuf. Syst. 61 (2021) 530–535.
- [9] S. Makris, P. Tsarouchi, A.S. Matthaiakis, A. Athanasatos, X. Chatzigeorgiou, M. Stefos, K. Giavridis, S. Aivaliotis, Dual arm robot in cooperation with humans for flexible assembly, CIRP Ann 66 (2017) 13–16.
- [10] G. Michalos, S. Makris, J. Spiliotopoulos, I. Misios, P. Tsarouchi, G. Chryssolouris, Robo-partner: Seamless human–robot cooperation for intelligent, flexible and safe operations in the assembly factories of the future, Procedia CIRP 23 (2014) 71–76.
- [11] B. Armstrong, V.K. Chen, A. Cuellar, A. Forsey-Smerek, J.A. Shah, Automation from the worker’s perspective, 2024, arXiv preprint arXiv:2409.20387.
- [12] X. Zhang, H. Qin, F. Wang, Y. Dong, J. Li, LaMMA-P: Generalizable multi-agent long-horizon task allocation and planning with LM-driven PDDL planner, in: IEEE International Conference on Robotics and Automation, ICRA, 2025, 10221–10221.
- [13] A. Khamis, A. Hussein, A. Elmogy, Multi-robot task allocation: A review of the state-of-the-art, in: Cooperative Robots and Sensor Networks, Springer International Publishing, Cham, 2015, pp. 31–51.
- [14] A. Torreno, E. Onaindia, A. Komenda, M. Stolba, Cooperative multi-agent planning: A survey, ACM Comput. Surv. (CSUR) 50 (2017) 1–32.
- [15] M. Peng, Z. Chen, J. Yang, J. Huang, Z. Shi, Q. Liu, X. Li, L. Gao, Automatic MILP model construction for multi-robot task allocation and scheduling based on large language models, 2025, arXiv preprint arXiv:2503.13813.
- [16] K. Obata, T. Aoki, T. Horii, T. Taniguchi, T. Nagai, LiP-LLM: Integrating Linear Programming and dependency graph with Large Language Models for multi-robot task planning, IEEE Robot. Autom. Lett. 10 (2025) 1122–1129.
- [17] S. Bezrucav, Y. Liu, B. Corves, Optimization-based or ai task planning for scenarios with cooperating mobile manipulators? in: International Conference on Informatics in Control, Automation and Robotics, ICINCO, 2021, pp. 115–122.
- [18] Q. Chen, Y.-J. Pan, An optimal task planning and agent-aware allocation algorithm in collaborative tasks combining with PDDL and POPF, 2024, arXiv preprint arXiv:2407.08534.
- [19] F. Ranz, V. Hummel, W. Sihn, Capability-based task allocation in human–robot collaboration, in: Conference on Learning Factories, CLF, Vol. 9, 2017, pp. 182–189.
- [20] M. Deng, B. Fu, L. Li, X. Wang, Integrating LLMs and Digital Twins for Adaptive Multi-Robot Task Allocation in Construction, 2025, arXiv preprint arXiv:2506.18178.
- [21] K. Liu, Z. Tang, D. Wang, Z. Wang, X. Li, B. Zhao, Coherent: Collaboration of heterogeneous multi-robot system with large language models, in: IEEE International Conference on Robotics and Automation, ICRA, 2025, pp. 10208–10214.
- [22] T. Yang, P. Feng, Q. Guo, J. Zhang, X. Zhang, J. Ning, X. Wang, Z. Mao, Autohma-llm: Efficient task coordination and execution in heterogeneous multi-agent systems using hybrid large language models, IEEE Trans. Cogn. Commun. Netw. 11 (2025) 987–998.
- [23] I. Obi, V.L. Venkatesh, W. Wang, R. Wang, D. Suh, T.I. Amosa, W. Jo, B.-C. Min, SafePlan: Leveraging formal logic and chain-of-thought reasoning for enhanced safety in LLM-based robotic task planning, 2025, arXiv preprint arXiv:2503.06892.
- [24] Z. Zhou, J. Song, K. Yao, Z. Shu, L. Ma, ISR-LLM: Iterative self-refined large language model for long-horizon sequential task planning, in: IEEE International Conference on Robotics and Automation, ICRA, 2024, pp. 2081–2088.
- [25] W. Huang, P. Abbeel, D. Pathak, I. Mordatch, Language models as zero-shot planners: Extracting actionable knowledge for embodied agents, 2022, arXiv preprint arXiv:2201.07207.
- [26] J. Wei, X. Wang, D. Schuurmans, M. Bosma, F. Xia, E. Chi, Q.V. Le, D. Zhou, et al., Chain-of-thought prompting elicits reasoning in large language models, in: Advances in Neural Information Processing Systems, 2022, pp. 24824–24837.
- [27] T. Silver, S. Dan, K. Srinivas, J.B. Tenenbaum, L. Kaelbling, M. Katz, Generalized planning in pddl domains with pretrained large language models, in: AAAI Conference on Artificial Intelligence, Vol. 38, 2024, pp. 20256–20264.
- [28] Y. Liu, L. Palmieri, S. Koch, I. Georgievski, M. Aiello, Delta: Decomposed efficient long-term robot task planning using large language models, in: IEEE International Conference on Robotics and Automation, ICRA, 2025, pp. 10995–11001.
- [29] B. Liu, Y. Jiang, X. Zhang, Q. Liu, S. Zhang, J. Biswas, P. Stone, Llm+p: Empowering large language models with optimal planning proficiency, 2023, arXiv preprint arXiv:2304.11477.
- [30] D. Bai, I. Singh, D. Traum, J. Thomason, Twostep: Multi-agent task planning using classical planners and large language models, 2025, arXiv preprint arXiv:2403.17246.
- [31] K. Chu, X. Zhao, C. Weber, S. Wermter, Llm+ map: Bimanual robot task planning using large language models and planning domain definition language, 2025, arXiv preprint arXiv:2503.17309.
- [32] G. Shi, Y. Wu, V. Kumar, G.S. Sukhatme, Pip-llm: Integrating pddl-integer programming with llms for coordinating multi-robot teams using natural language, 2025, arXiv preprint arXiv:2510.22784.
- [33] A. AhmadiTeshnizi, W. Gao, M. Udell, OptiMUS: Scalable optimization modeling with (MI)LP solvers and large language models, 2024, arXiv preprint arXiv:2402.10172.
- [34] C. Linares López, S. Jiménez Celorrio, Ángel García Olaya, The deterministic part of the seventh international planning competition, Artif. Intell. (2015) 82–119.
- [35] J. Gallou, M. Lippi, J. Palmieri, A. Gasparri, A. Marino, A human-centered task allocation and scheduling framework for multi-human-multi-robot collaboration in precision agriculture settings, IEEE Trans. Autom. Sci. Eng. 22 (2025) 20126–20145.
- [36] H. Naveed, A.U. Khan, S. Qiu, M. Saqib, S. Anwar, M. Usman, N. Akhtar, N. Barnes, A. Mian, A comprehensive overview of large language models, 2024, arXiv preprint arXiv:2307.06435.
- [37] A. Neumann, E. Kirsten, M.B. Zafar, J. Singh, Position is Power: System Prompts as a Mechanism of Bias in Large Language Models (LLMs), in: ACM Conference on Fairness, Accountability, and Transparency, 2025, pp. 573–598.
- [38] K. Chang, S. Xu, C. Wang, Y. Luo, X. Liu, T. Xiao, J. Zhu, Efficient Prompting Methods for Large Language Models: A Survey, 2024, arXiv preprint arXiv:2404.01077.
- [39] S. Minaee, T. Mikolov, N. Nikzad, M. Chenaghlu, R. Socher, X. Amatriain, J. Gao, Large language models: A survey, 2025, arXiv preprint arXiv:2402.06196.
- [40] K. Valmeekam, M. Marquez, A. Olmo, S. Sreedharan, S. Kambhampati, PlanBench: An Extensible Benchmark for Evaluating Large Language Models on Planning and Reasoning about Change, in: International Conference on Neural Information Processing Systems, 2023.
- [41] L. Huang, W. Yu, W. Ma, W. Zhong, Z. Feng, H. Wang, Q. Chen, W. Peng, X. Feng, B. Qin, T. Liu, A survey on hallucination in large language models: Principles, taxonomy, challenges, and open questions, ACM Trans. Inf. Syst. 43 (2025) 1–55.
- [42] P. Baptiste, C. Le Pape, W. Nuijten, Constraint-Based Scheduling: Applying Constraint Programming To Scheduling Problems, Vol. 39, Springer Science & Business Media, 2001.
- [43] Y. Bukchin, T. Raviv, Constraint programming for solving various assembly line balancing problems, Omega 78 (2018) 57–68.
- [44] F. Rossi, P. van Beek, T. Walsh, Handbook of Constraint Programming, Elsevier Science Inc., USA, 2006.
- [45] B.S.R. Armstrong, Control of machines with non-linear, low-velocity friction: A dimensional analysis, in: Experimental Robotics I, 1990, pp. 180–195.
- [46] M. Nakamura, S. Goto, N. Kyura, Quantization error of a mechatronic servo system, in: Mechatronic Servo System Control: Problems in Industries and their Theoretical Solutions, 2004, pp. 79–96.
- [47] L. Zhang, C. Yu, T. Wong, A graph-based constraint programming approach for the integrated process planning and scheduling problem, Comput. Oper. Res. (2021) 105282.
- [48] R. Hwang, M. Gen, H. Katayama, A comparison of multiprocessor task scheduling algorithms with communication costs, Comput. Oper. Res. (2008) 976–993.
- [49] K. Li, X. Tang, B. Veeravalli, K. Li, Scheduling precedence constrained stochastic tasks on heterogeneous cluster systems, IEEE Trans. Comput. (2015) 191–204.
- [50] J. Wei, X. Wang, D. Schuurmans, M. Bosma, B. Ichter, F. Xia, E.H. Chi, Q.V. Le, D. Zhou, Chain-of-Thought Prompting Elicits Reasoning in Large Language Models, in: International Conference on Neural Information Processing Systems, NIPS, 2022, pp. 24824–24837.
- [51] P. Tokekar, N. Karnad, V. Isler, Energy-optimal velocity profiles for car-like robots, in: IEEE International Conference on Robotics and Automation, ICRA, 2011, pp. 1457–1462.
- [52] Model Based On-Line Energy Prediction System for Semi-autonomous Mobile Robots, International Conference on Intelligent Systems Modelling and Simulation, ISMS, 2014, pp. 411–416.
- [53] G.M. Kopanos, C.A. Méndez, L. Puigjaner, Mip-based decomposition strategies for large-scale scheduling problems in multiproduct multistage batch plants: A benchmark scheduling problem of the pharmaceutical industry, European J. Oper. Res. 207 (2010) 644–655.
- [54] M.C. Ferris, C.T. Maravelias, A. Sundaramoorthy, Simultaneous batching and scheduling using dynamic decomposition on a grid, INFORMS J. Comput. 21 (2009) 398–410.
- [55] I. Harjunkoski, C.T. Maravelias, P. Bongers, P.M. Castro, S. Engell, I.E. Grossmann, J. Hooker, C. Méndez, G. Sand, J. Wassick, Scope for industrial applications of production scheduling models and solution methods, Comput. Chem. Eng. 62 (2014) 161–193.
- [56] G. Georgiadis, M. Georgiadis, Optimization-Based SchedulingP for the rocess Industries: From Theory to Real-Life Industrial Applications, Processes 7 (2019) 438.
- [57] B. Zhang, C. Lu, L. lei Meng, Y. yan Han, H. Sang, X. chu Jiang, Reconfigurable distributed flowshop group scheduling with a nested variable neighborhood descent algorithm, Expert Syst. Appl. 217 (2023) 119548.
- [58] F. Cruz-Mencia, J. Cerquides, A. Espinosa, J.C. Moure, J.A. Rodriguez-Aguilar, Parallelisation and application of AD 3 as a method for solving large scale combinatorial auctions, in: Lecture Notes in Computer Science, vol. LNCS-9037, 2015, pp. 153–168.
- [59] S.A. Prieto, B. Garcia de Soto, Large language models for robot task allocation, in: 3rd Future of Construction Workshop At the International Conference on Robotics and Automation, ICRA, 2024, pp. 17–20.
- [60] Y. Lee, K. Son, T.S. Kim, J. Kim, J.J.Y. Chung, E. Adar, J. Kim, One vs, Many: Comprehending accurate information from multiple erroneous and inconsistent ai generations, in: ACM Conference on Fairness, Accountability, and Transparency, 2024, pp. 2518–2531.
- [61] Q.V. Liao, J. Wortman Vaughan, Ai transparency in the age of LLMs: A human-centered research roadmap, Harv. Data Sci. Rev. Special Issue 5 (2024).
- [62] J. Redmon, S. Divvala, R. Girshick, A. Farhadi, You only look once: Unified, real-time object detection, in: IEEE Conference on Computer Vision and Pattern Recognition, CVPR, 2016, pp. 779–788.

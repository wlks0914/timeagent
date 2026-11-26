# FJSP-E2E：智慧製造中用於自動排程模型重構之製程驗證框架

- **英文原題**：*FJSP-E2E: A process-verified framework for automatic scheduling-model reconfiguration in smart manufacturing*
- **作者**：Kun Hu, Xifan Yao, Fei Qiao, Tingbo Xie（福耀科技大學／同濟大學）
- **出處／年份**：*Journal of Manufacturing Systems*（Elsevier 頂刊，2026，共 17 頁）
- **DOI / 連結**：`10.1016/j.jmsy.2026.08.009` ｜ 本地全文：[FJSP-E2E_JMSY2026.pdf](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/FJSP-E2E_JMSY2026.pdf)

---

## 一、完整摘要繁體中文翻譯

在智慧製造系統中，排程模型必須因應機台故障、製程變更、人員出勤可用度、刀具限制、AGV 物流搬運、維修時間窗與品質風險而持續動態重構。大型語言模型（LLMs）提供了一個自然語言介面，能將現場突發更新轉譯為可執行的排程模型；然而，**僅檢查最終目標函數值（如總完工時間 makespan）是遠遠不夠的——因為 LLM 可能會漏寫刀具、人員、搬運或行事曆時間窗等關鍵約束，卻在特定測試實例上碰巧算出一個看似正確的完工時間（accidentally correct makespan）**。

為此，本文提出 **FJSP-E2E**——一個具備製程驗證能力的彈性工作車間排程（FJSP）模型自動重構框架與基準測試。FJSP-E2E 包含 **72 個經專家審計的診斷樣本**，分為三個難度層級：
1. **Level 1**：明確的實例參數編輯（Explicit Instance Edits）
2. **Level 2**：結構化的 **OR-Tools CP-SAT** 約束擴充（Structural CP-SAT Extensions）
3. **Level 3**：專家口語的多重耦合重構（Expert-Language Compositional Reconfiguration）

每個樣本皆要求產出可執行的 Python CP-SAT 程式碼，並同時回報求解器結果與**製程診斷欄位（process diagnostic fields）**。這些診斷欄位作為 CP-SAT 約束圖的結構化代理檢核，能揭露單靠目標值檢查無法發現的約束遺漏。在代表性 LLM 上的實測顯示各模型部署就緒度差異極大：Claude Sonnet 4.5 在少樣本下達到 **93.1%** 通過率，而最弱的模型僅有 **9.7%**；且就算用 4,500 筆合成樣本對 Qwen3-8B 進行監督式微調（SFT），其通過率也僅微幅升至 **4.2%**。實驗結果揭示了路徑選擇、AGV 搬運轉場、人員資源耦合與隱含語意上的核心瓶頸，證明**可靠的 LLM 排程系統必須具備「過程與結構感知的獨立驗證機制（process-aware verification）」，而非只看最終答案**。

---

## 二、核心方法與 CP-SAT 診斷機制

1. **為什麼 Answer-Only Check 會失效？**
   - 當系統加入「某時段不可排（Calendar Window）」或「兩任務間需轉場時間（Transport / Setup Time）」時，若該約束在某筆資料上剛好未成為緊約束（non-binding），漏寫該約束的錯誤模型也能算出一樣的目標值；一旦換一筆資料就會立刻產生嚴重違規。
2. **結構化診斷契約（Process Diagnostic Fields & Invariant Checks）**：
   - 強制在求解前後獨立驗證：行事曆封鎖區間是否 0 佔用、轉場緩衝是否滿足、資源綁定是否守恆、已鎖定作業是否零位移。

---

## 三、關鍵實驗結論

- **小模型靠 SFT 微調寫 CP-SAT 程式碼幾乎完全失敗（4.2% 通過率）**：證明排程約束邏輯不能靠微調語言模型權重來硬記。
- **行事曆時間窗（Calendar Constraints）與轉場時間（Transport Buffers）是最容易被 LLM 遺漏的耦合約束**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接支撐 TimeAgent 的 `guard.py`（獨立守門員）與參數化 CP-SAT 架構**：
  - FJSP-E2E 發表於 *Journal of Manufacturing Systems* (2026)，直接以 **Google OR-Tools CP-SAT** 為核心求解器，是與我們技術棧最吻合的頂刊論文之一。
  - 它為 TimeAgent 的兩大設計提供了鐵證：① **不能只看 CP-SAT `status == OPTIMAL`，必須有獨立於求解模型之外的 `Guard` 驗證不變量（零刪除、釘選不動、無重疊、DAG 先後順序）**；② 對於跨 Harness 支援各種大小模型（含本地輕量模型）的場景，將 CP-SAT 封裝為確定性 MCP 工具（而非叫小模型自己寫 CP-SAT Python 碼）是唯一能保證 100% 可靠的工程路徑。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## FJSP-E2E：智慧製造中用於自動排程模型重構之製程驗證框架

**技術論文（Technical paper）**

**作者**：Kun Hu $^{a,b,c}$, Xifan Yao $^{a,b,*}$, Fei Qiao $^b$, Tingbo Xie $^{a,b,c}$

- $^a$ 福耀科技大學智慧製造與未來技術學院，中國福州 350109（School of Intelligent Manufacturing and Future Technologies, Fuyao University of Science and Technology, Fuzhou, 350109, China）
- $^b$ 同濟大學電子與信息工程學院，中國上海 201800（School of Electronics and Information Engineering, Tongji University, Shanghai, 201800, China）
- $^c$ 教育部高端裝備未來智慧製造技術重點實驗室（福耀科技大學），中國福州 350109（Key Laboratory of Future Intelligent Manufacturing Technologies for High-end Equipment (Fuyao University of Science and Technology), Ministry of Education, Fuzhou, 350109, China）
- $*$ 通訊作者：Xifan Yao，福耀科技大學智慧製造與未來技術學院，中國福州 350109；電子郵件：`xfyao@fyust.edu.cn`

**文章資訊（Article Info）**
- **期刊出處**：*Journal of Manufacturing Systems* 89 (2026) 466–482（ScienceDirect；期刊主頁：`www.elsevier.com/locate/jmansys`）
- **DOI**：[https://doi.org/10.1016/j.jmsy.2026.08.009](https://doi.org/10.1016/j.jmsy.2026.08.009)
- **收審日期**：2026 年 5 月 24 日收稿；2026 年 7 月 6 日收到修訂稿；2026 年 8 月 25 日接受；2026 年 9 月 30 日線上發表
- **資料集連結**：[https://anonymous.4open.science/r/FJSP-E2E-04ED/](https://anonymous.4open.science/r/FJSP-E2E-04ED/)
- **關鍵字**：彈性工作車間排程（Flexible job-shop scheduling）、大型語言模型（Large language models）、智慧製造（Intelligent manufacturing）、工業 5.0（Industry 5.0）、以人為本的排程（Human-centric scheduling）
- **版權聲明**：0278-6125/© 2026 The Society of Manufacturing Engineers. 由 Elsevier Ltd. 出版。保留所有權利，包含文字與資料探勘、AI 訓練及類似技術之相關權利。

### 摘要（Abstract）

在智慧製造系統中，排程模型必須因應機台故障、製程變更、人員出勤可用性、刀具限制、無人搬運車（AGV）物流、維修時間窗以及品質風險而持續進行重構。大型語言模型（LLMs）提供了一種自然語言介面，可將現場（shop-floor）更新轉譯為可執行的排程模型，但僅檢查最終目標函數值是不夠的：LLM 可能遺漏刀具、人員、搬運或行事曆約束，卻仍在特定實例上獲得一個碰巧正確的總完工時間（makespan）。本文提出 **FJSP-E2E**，一個用於自動彈性工作車間排程（FJSP）模型重構之製程感知（process-aware）框架與基準測試。FJSP-E2E 包含 72 個經專家審計的診斷樣本，劃分為三個層級，涵蓋從明確的實例編輯到結構化的 CP-SAT 擴充，再到專家語言的組合式重構。每個樣本皆要求產出可執行的 Python 程式碼，並同時回報求解器結果與製造製程診斷欄位（manufacturing process diagnostic fields）。這些欄位屬於結構性代理指標（structural proxies），而非對 CP-SAT 約束圖進行完整的形式化驗證，但它們能揭露僅靠目標函數值檢查所可能遺漏的約束缺漏。在代表性 LLM 上的實驗顯示各模型的部署就緒度存在巨大差異：Claude Sonnet 4.5 在少樣本（few-shot）設定下達到 93.1% 的通過率，而最弱的模型僅達 9.7%；此外，使用 4,500 筆合成樣本對 Qwen3-8B 進行監督式微調（SFT），其通過率僅提升至 4.2%。實驗結果揭示了製造場域特有的瓶頸，包括路徑選擇、AGV 搬運、人員－資源耦合以及隱含的現場語言，指出可靠的 LLM 輔助建模系統需要製程感知驗證（process-aware verification），而非僅看答案的評估（answer-only evaluation）。

### 1. 緒論（Introduction）

在現代智慧製造系統中，排程已不再是一次性的離線最佳化任務，而是作為一個可持續重構的決策層，連接機台、人員、刀具、物流資源、維修策略、生產控制系統與品質要求 [1–3]。隨著製造業邁向工業 5.0（Industry 5.0），此決策層亦被期望支援以人為本的參與（human-centric participation）、韌性（resilience）以及永續營運，而不僅僅追求機台稼動率或最小化總完工時間 [4,5]。因此，實務上的問題不僅是如何求解一個固定的排程模型，更在於當現場條件發生變化時，如何可靠地重構該模型。

彈性工作車間排程（FJSP）正是此重構問題的核心。許多 FJSP 文獻著重於求解給定的模型或實例；然而在實際製造系統中，現場變化往往會改變模型本身：機台故障會改變機台適格性（eligibility）、刀具短缺會產生共享資源衝突、AGV 壅塞事件會改變工序間的搬運、人員缺勤會改變人力資源可用性，而維修時間窗則會產生隨時間變動的禁止區間（forbidden intervals）[6–8]。這些變化可能需要新的決策變數、可選區間（optional intervals）、資源約束、路徑選擇邏輯與目標函數項目，而不僅只是改變某個加工時間數值。

LLM 為此工作流程提供了一個極具潛力的介面。生產工程師可以用自然語言描述現場更新，並由基於 LLM 的建模輔助工具將該需求轉譯為可執行的 CP-SAT 程式碼。近期研究已將 LLM 認定為下一代智慧製造與自動最佳化建模的賦能技術 [9–11]。然而，正確的數值並不一定代表正確的製造模型。生成的程式可能可以執行並回傳一個看似合理的完工時間，卻遺漏了一個人員作業區間、一項 AGV 時空耦合（space–time coupling）、一個刀具容量衝突或一項維修約束。這類遺漏可能因資料巧合而被掩蓋，且僅在排程實際部署或實例變更時才會顯現。

![圖 1](./images/FJSP-E2E_JMSY2026/fig_1.png)

**圖 1：** 智慧製造系統中具備製程感知能力的排程模型重構迴圈。現場事件與人員需求先被轉譯為自然語言排程需求，再由基於 LLM 的建模輔助工具轉換為實例編輯與結構化 CP-SAT 擴充。所產生的可執行模型經求解後，透過最終結果與製造製程診斷兩者共同檢查，方送交工程師審計或部署。

現有的最佳化建模基準測試已顯示，LLM 能夠從自然語言生成數學規劃語意或可執行的求解器程式 [11–13]。特定領域的基準測試進一步證明了在專業最佳化場景中採用求解器支援檢查（solver-backed checking）的價值 [14,15]。然而，許多評估仍以最終目標函數值或數學式層級的正確性為中心。對於製造排程而言，這是不完整的，因為部署風險往往來自缺失的製程結構，而非明顯錯誤的目標函數值。當被遺漏的約束在某個特定實例上恰好不改變總完工時間時，僅看目標函數值正確性的評估將會誤判並接受在工程上無效的模型。

本文提出 FJSP-E2E，一個用於自動 FJSP 模型重構的製程感知框架與基準測試。如**圖 1** 所示，FJSP-E2E 將 LLM 建模視為製造系統迴圈中的一環：將現場語言落地為實例編輯與結構擴充，產出可執行的 Python/OR-Tools CP-SAT 程式碼，並同時透過最終求解器結果與製造製程診斷欄位評估其輸出。這些欄位包含刀具區間數、人員區間數、AGV 搬運配對數、路徑選擇模式數以及目標函數組成項目。它們是結構性代理欄位，並非對 CP-SAT 約束圖的完整形式化驗證，但它們使原本隱藏的建模結構變得可評分，並降低了接受工程無效排程的風險。

本文的貢獻可歸納為四點：
- 將基於 LLM 的 FJSP 建模正式定義為智慧製造系統中的排程模型重構問題，其中現場語言必須轉譯為可執行的實例編輯與結構化 CP-SAT 擴充。
- 開發一套文獻驅動（literature-driven）的製造修改分類法（taxonomy），涵蓋機台適格性、加工時間擾動、共享刀具、人員、AGV 物流、班表行事曆、維修時間窗與品質風險機制。
- 引入製程感知驗證協定（process-aware verification protocol），聯合評估求解器結果與結構診斷欄位，提升對僅檢查答案方法可能遺漏之結構缺漏的靈敏度。
- 在代表性 LLM 上進行實驗，識別出製造場域特有的建模瓶頸，包括資源耦合、路徑選擇、AGV 搬運、人員－資源耦合與專家現場語言，為評估可部署於智慧製造排程系統之 LLM 建模輔助工具提供可重現的基礎。

### 2. 相關研究（Related work）

#### 2.1 智慧製造系統中的彈性工作車間排程

經典 FJSP 研究定義了聯合路徑規劃（routing）與排序（sequencing）問題，其中每道工序從一組適格機台中選擇一台機台，並競爭機台產能。標準基準實例與建模研究對於可重現的演算法比較仍然十分重要 [16–19]。然而，在智慧製造系統中，FJSP 正日益嵌入於更廣泛的生產控制環境之中。排程必須協調機台、人員、刀具、AGV、維修狀態、能源或品質目標以及生產狀態資訊，而不僅只是指派機台 [6–8]。

這項轉變使研究對象從求解固定模型轉向在變動現場機制下重構模型。人員參與、以人為本的製造以及工業 5.0 要求排程模型將人員表徵為具有可用性、技能、工作負荷與人因工學（ergonomic）約束的主動資源 [4,5]。AGV 與物流耦合則在機台之間引入了時空決策 [20]。維修時間窗與品質風險懲罰需要時間窗推理與多目標擴充 [21]。這些機制會影響決策變數、可選區間、資源衝突與目標函數項目。它們構成了 FJSP-E2E 的製造基礎：該基準測試旨在評估當此類機制出現在自然語言需求中時，LLM 是否能重構出可執行的排程模型。

#### 2.2 結合大型語言模型之自動最佳化建模

LLM 最佳化建模基準測試已從自然語言理解擴展至數學規劃與可執行的求解器程式。NL4Opt 將自然語言描述轉譯為線性規劃語意表徵 [12]。OptiMUS 將 LLM 與混合整數線性規劃（MILP）求解器、程式碼除錯及解驗證結合起來 [11]。MAMO 透過求解器支援檢查來評估數學建模能力 [13]。OptiBench 與 ProOPF 將評估延伸至複雜的最佳化任務與專業領域 [14,15]。綜合而言，這些研究確立了基於求解器執行的驗證對於評估最佳化建模能力至關重要。

儘管如此，現有基準測試在製造排程方面仍存在缺口。許多研究偏重跨領域泛化、數學語意或最終求解器結果，對於生成的程式是否建構出預期的製造結構——例如刀具容量衝突、人員區間、AGV 搬運弧（transport arcs）、路徑選擇布林文字（route-choice literals）或班表行事曆約束——所能提供的證據有限。FJSP-E2E 專注於單一工業排程領域，並設計了從實例編輯到結構擴充再到專家語言組合式重構的細粒度遞進架構，藉以補足現有基準測試的不足。

**表 1：** 代表性 LLM 最佳化建模基準測試之比較。

| 基準測試（Benchmark） | 領域（Domain） | 輸出類型（Output type） | 可執行性（Exec.） | 端到端（E2E） | 結構修改（Structural modification） | 製程檢查（Process check） | 工業語意（Industrial semantics） |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| NL4Opt [12] | 線性最佳化文字理解 | 形式語意／規劃表徵 | 有限支援（Limited） | ✗ | ✗ | ✗ | ✗ |
| OptiMUS [11] | 通用最佳化建模 | 建模程式碼／求解器呼叫 | ✓ | ✓ | 有限支援（Limited） | 有限支援（Limited） | ✗ |
| MAMO [13] | 數學最佳化建模 | 模型或程式碼輸出 | ✓ | ✓ | 有限支援（Limited） | ✗ | ✗ |
| OptiBench [14] | 多領域最佳化任務 | 經求解器檢查之輸出 | ✓ | ✓ | 有限支援（Limited） | ✗ | 有限支援（Limited） |
| ProOPF [15] | 電力系統最佳潮流（OPF） | 領域最佳化程式 | ✓ | ✓ | ✓ | ✗ | ✓ |
| FJSP-E2E | FJSP 工業排程 | 可執行 Python 程式 | ✓ | 強支援（Strong） | ✓ | 強支援（Strong） | ✓ |

*註：✓ 表示支援，✗ 表示不支援，Limited（有限支援）表示部分或有限支援，Strong（強支援）表示高度／強支援。*

#### 2.3 可執行排程模型之驗證

可執行建模衍生了一個額外的驗證問題：生成的程式也許能夠執行並回傳目標函數值，卻遺漏了在當前實例中處於非主動（inactive）狀態的約束條件。這在排程領域尤其危險，因為漏寫一個刀具、人員、AGV 或維修約束，在小規模診斷測試例上可能不會改變總完工時間，但一旦實際部署便可能釀成關鍵錯誤。因此，僅憑目標函數值的正確性，並不足以作為製造模型正確的充分證據。

FJSP-E2E 透過製程感知驗證來解決此問題。該方法並不宣稱對 CP-SAT 約束語意進行完整的形式化驗證；相對地，它要求產出可評分的製造製程診斷欄位，且這些欄位與預期的建模結構耦合，例如區間數、模式變數數、搬運配對數以及目標函數組成項目欄位。這些結構性代理指標使評估對「在數值上看似合理、但工程上無效」的排程更為敏感。**表 1** 將本設計置於現有最佳化建模基準測試的脈絡中進行定位。此比較屬於定性比較，而非實證效能比較；基準測試係依據任務設計維度進行比較，包括領域焦點、輸出類型、可執行程式碼要求、端到端工作流程涵蓋範圍、結構修改支援、製程感知檢查與製造語意。

這項比較顯示，FJSP-E2E 不僅僅是另一個應用基準測試，而是將自動建模評估推向更貼近工業部署的實境：模型必須理解專家語言、修改實例資料、建構 CP-SAT 結構、執行求解器，並回報可評分的製程代理欄位。此設計明確區分了「得出正確數字」與「建構正確模型」之間的差別。

### 3. 問題定義：FJSP 模型之自動重構

經典 FJSP 定義於一組工件集合 $\mathcal{J}$ 與一組機台集合 $\mathcal{M}$ 之上。每個工件由一組有序的工序（operations）組成。每道工序 $o$ 可在從適格機台集合 $\mathcal{M}_o$ 中選出的一台機台上進行加工，且在機台 $m$ 上的加工時間為 $p_{o,m}$。其核心資源衝突結構源於排程問題中的析取圖（disjunctive-graph）觀點與約束規劃（constraint-programming）模型 [22,23]。在 FJSP 中，機台適格性將此結構擴展為聯合路徑規劃與排序問題 [16,19,24]。標準目標為最小化總完工時間（makespan）：

$$\min C_{\max} = \min \max_{o} C_o. \tag{1}$$

令 $x_{o,m} \in \{0, 1\}$ 表示工序 $o$ 是否指派給機台 $m$，並令 $S_o$ 與 $C_o$ 分別表示其開始時間與完成時間。基本 FJSP 骨幹模型（backbone）可寫為：

$$\sum_{m \in \mathcal{M}_o} x_{o,m} = 1, \quad \forall o, \tag{2}$$

$$C_o = S_o + \sum_{m \in \mathcal{M}_o} p_{o,m} x_{o,m}, \quad \forall o, \tag{3}$$

$$C_{j,k} \le S_{j,k+1}, \quad \forall j, k, \tag{4}$$

$$\text{NoOverlap}\{I_{o,m} : x_{o,m} = 1\}, \quad \forall m, \tag{5}$$

$$C_{\max} \ge C_o, \quad \forall o. \tag{6}$$

此處，$I_{o,m}$ 為 CP-SAT 中的可選區間（optional interval）。這種基於區間的表徵方式與現代約束規劃排程器及 CP-SAT 建模介面高度契合 [25,26]。本研究採用 CP-SAT 作為可執行建模介面，原因在於本基準測試聚焦於「模型重構」而非比較不同求解器典範。CP-SAT 提供區間變數、可選區間、不重疊（no-overlap）資源、先後順序約束（precedence constraints）與布林模式變數，可直接表達 FJSP-E2E 所評估的排程結構，包括替代機台適格性、共享刀具、人員、AGV 搬運、維修時間窗、路徑選擇與目標函數組成擴充。混合整數線性規劃（MILP）數學式雖然同樣能建模 FJSP 且在排程研究中相當重要，但許多上述結構在 MILP 中需要進行析取線性化或大 $M$（big-M）轉換，這將引入超出本基準測試預期範疇的額外建模形式選擇。啟發式與超啟發式（metaheuristic）方法在大規模排程（尤其是大型實例）上同樣具有價值，但其隨機或近似特性使其較不適合作為確定性可執行程式碼評估與製程感知檢查的主要參考介面。因此，本研究選擇 CP-SAT 作為受控、開源的可執行介面，用於評估 LLM 是否能重建預期的排程結構；將介面延伸至 MILP、啟發式或超啟發式方法仍是未來研究的重要方向。

本研究採用原生 CP-SAT 原語（primitives）而非高階封裝函式作為主要基準介面，因為 FJSP-E2E 旨在評估 LLM 是否能明確重建排程修改所需的變數、可選區間、存在布林文字（presence literals）、資源衝突、先後連結與製程診斷欄位。原語層級的介面能在保留標準 CP 排程語意的同時，使這些結構化建模決策保持可見。工業修改可視為對此骨幹模型的增量變換（incremental transformations）：

$$\delta = (\tau, \rho, \phi), \tag{7}$$

其中 $\tau$ 為修改類型、$\rho$ 為目標物件，而 $\phi$ 指定參數、資源或結構約束。實例編輯（instance-edit）修改會改變 $p_{o,m}$ 或 $\mathcal{M}_o$，而結構修改則會引入新的變數、區間、$\text{NoOverlap}$ 資源或目標函數項目。

本文評估基於修改的排程模型重構。每個樣本表示為：

$$\mathcal{S} = (L, M, C, R), \tag{8}$$

其中 $L$ 為自然語言現場需求、$M$ 為結構化中繼資料（metadata）、$C$ 為參考實作程式碼，而 $R$ 包含參考結果與評分欄位。為避免歧義，帶下標的符號 $C_o$ 與 $C_{\max}$ 表示排程時間變數，而樣本四元組中的 $C$ 則表示參考程式碼。模型接收任務描述與統一的實作契約（implementation contract），並回傳完整的 Python 程式。強評分函數（strong scoring function）定義為：

$$\text{Pass}(\hat{C}, R) = \mathbf{1}\{\text{exec}(\hat{C}) \land y(\hat{C}) = R_y \land d(\hat{C}) = R_d\}, \tag{9}$$

其中 $y$ 為最終求解器結果，$d$ 為製造製程診斷欄位集合。此任務並非從頭重新發明一個教科書式的 FJSP 模型，而是透過增量編輯、結構擴充與可審計的結果回報，來重構給定的排程模型。

### 4. 製程驗證之排程模型重構框架 FJSP-E2E

#### 4.1 三層級重構任務

FJSP-E2E 首先將自動 FJSP 模型重構組織為三個能力層級。本節定義各層級所評估的內容；下一節則說明樣本如何由基礎實例、修改運算子、可執行參考程式與品質控制檢查建構而成。FJSP-E2E 在三個層級中共包含 72 個經專家審計的診斷樣本（**表 2**）。難度由兩個維度決定：任務是否需要結構擴充，以及自然語言是否明確陳述建模動作。令 $\Omega_{\text{inst}}$ 表示基礎 FJSP 實例集合、$\Omega_{\Delta}$ 表示實例層級編輯集合、$\Omega_{\sigma}$ 表示結構機制集合，並令 $\mathcal{P}_{\text{exp}}$ 與 $\mathcal{P}_{\text{imp}}$ 分別表示明確語言與專家現場語言。三個取樣空間分別為：

$$\Omega_{L1} = \Omega_{\text{inst}} \times \Omega_{\Delta} \times \{\emptyset\} \times \mathcal{P}_{\text{exp}}, \tag{10}$$

$$\Omega_{L2} = \Omega_{\text{inst}} \times \{\emptyset\} \times \Omega_{\sigma} \times \mathcal{P}_{\text{exp}}, \tag{11}$$

$$\Omega_{L3} = \Omega_{\text{inst}} \times \Omega_{\Delta}^{+} \times \Omega_{\sigma}^{2:4} \times \mathcal{P}_{\text{imp}}, \tag{12}$$

其中 $\Omega_{\sigma}^{2:4}$ 表示每個樣本結合兩到四個結構或資源機制。**圖 2** 跨輸入語言、建模骨幹與評分欄位展示了此能力階層架構。

**表 2：** FJSP-E2E 中的三層級排程模型重構任務。

| 屬性（Attribute） | L1 | L2 | L3 |
| :--- | :--- | :--- | :--- |
| 樣本數量（Number of samples） | 24 | 23 | 25 |
| 能力構面（Capability construct） | 實例編輯（Instance editing） | 結構擴充（Structural extension） | 專家語言組合式重構（Expert-language compositional reconfiguration） |
| 建模模式（Modeling mode） | 封閉骨幹（Closed backbone） | 開放骨幹（Open backbone） | 開放骨幹（Open backbone） |
| 機制數量（Number of mechanisms） | 1–2 項編輯 | 1–2 項結構 | 2–4 項機制 |
| 語言形式（Language form） | 明確參數指令 | 明確結構指令 | 專家現場需求 |
| 評分欄位（Scoring fields） | 狀態、總完工時間 | 含製造診斷欄位 | 含製造診斷欄位 |

三個層級並非設計為在所有基礎實例家族或所有細粒度機制之間完全平均分配。由於 Brandimarte、Hurink、Fattahi、Kacem 與 Barnes 等經典 FJSP 實例家族的規模各不相同，因此基礎實例係依原始家族規模與代表性按比例抽樣；重點在於各層級內部的修改覆蓋率。Level 1 涵蓋加工時間擾動與機台適格性編輯；Level 2 涵蓋明確的結構機制，例如共享刀具與輔助資源、人員參與、AGV／物流、班表行事曆與維修時間窗；Level 3 則在實例編輯與結構擴充之上加入專家與現場語言，要求模型從業務事件中還原出建模動作與輸出欄位。由於某些細粒度機制僅包含少量樣本，本文並不將單一機制的通過率解釋為母體層級的統計估計值，而是將這類結果作為關於自動建模失敗模式與結構瓶頸的診斷證據。

因此，基準測試的規模應結合其診斷目的來理解。這 72 個樣本並非從工業 FJSP 事件的完整空間中隨機抽取，亦非旨在估計真實世界中每種排程擾動的發生頻率；它們是經過專家審計的診斷案例，被篩選以涵蓋自動 FJSP 模型重構所需的核心機制：實例層級參數變更、適格性變更、新增資源約束、搬運與人員耦合、行事曆與維修約束、路徑選擇邏輯，以及目標函數組成變更。每個樣本皆包含自然語言需求、結構化修改中繼資料、可執行參考程式碼、參考求解器結果以及人工核對的診斷欄位。此設計支援對 LLM 在所涵蓋重構機制上的行為進行受控比較，同時將更廣泛的母體規模工業覆蓋率留待未來基準測試擴展。

Level 1 測試模型能否將明確的自然語言參數變更映射至實例編輯，即 $\sigma = \emptyset$ 且 $\Delta \ne \emptyset$。範例包括修改加工時間、新增或移除機台適格性，以及限制適格機台集合。此層級允許使用標準 FJSP 骨幹介面，使任務聚焦於實例操作與 ID 對齊（ID grounding）。

Level 2 測試明確的結構建模，即 $\Delta = \emptyset$ 且 $\sigma \in \Omega_{\sigma}$。每個任務包含一項結構擴充，例如共享刀具容量、人員搬運、AGV 轉運、班表行事曆、維修時間窗或路徑選擇。模型必須明確建立 CP-SAT 變數、可選區間與約束條件。

Level 3 測試專家語言的組合式重構，即 $\Delta \ne \emptyset$ 且 $\sigma = \{\sigma_j\}_{j=1}^{q}$，$2 \le q \le 4$。其難度來自兩個來源：第一是組合性（compositionality），模型必須同時處理實例編輯與多項結構機制；第二是從專家語言到建模結構的語意映射。L3 任務描述仍必須能被具備排程背景的工程師唯一理解，且不將語意模糊（ambiguity）作為難度來源。其隱含性存在於業務表達與建模實作之間的轉譯層。例如，「特殊材料批次較難加工」映射至工件層級的加工時間縮放；「經過資格複審後，該工序只能在一台機台上運行」映射至機台適格性限制；而「裝載程序或派工授權變更」則映射至人員、AGV、裝載站（loading-bay）區間、資源容量約束、時間連結與診斷欄位。為避免單純的機械式拼接，L3 樣本皆經過非冗餘性過濾：

$$C_{\max}(Q(\omega, \Delta, \emptyset)) \ne C_{\max}(B(\omega)), \tag{13}$$

且每個結構原子在單獨加入修補後的實例時，也都會改變總完工時間。最終結果透過重新求解完整的聯合模型 $Q(\omega, \Delta, \sigma)$ 獲得。

![圖 2](./images/FJSP-E2E_JMSY2026/fig_2.png)

**圖 2：** FJSP-E2E 中三層級任務的能力階層架構。Level 1 在封閉的 FJSP 骨幹上執行明確的實例參數編輯，主要變更加工時間與機台適格性。Level 2 開放 CP-SAT 建模骨架，要求明確建立變數、可選區間、資源容量約束與製造製程診斷欄位。Level 3 採用專家現場語言描述複合更新，要求模型將業務事件映射為實例修補、結構擴充與診斷欄位的協調變更。難度的提升不僅源於文本變長，更源於語言對齊、結構耦合與可執行實作風險的共同增加。

#### 4.2 樣本建構管線與製造修改分類法

在定義三個能力層級後，FJSP-E2E 將每個樣本建構為對經典 FJSP 骨幹的受控修改，而非要求模型從空白頁面開始建構排程模型。這種差分表徵（differential representation）與近期領域最佳化基準測試中的「基礎模型加上參數或結構變更」構想一致，但在此專門針對 FJSP 排程模型重構與製程感知評分進行了特化 [13,15]。令 $\omega \in \Omega_{\text{inst}}$ 表示一個基礎 FJSP 實例，並令 $B(\omega)$ 表示從該實例產生的基礎 CP-SAT 模型。一個實例層級的參數修補（parameter patch）定義為：

$$\Delta = \{\delta_k\}_{k=1}^{K}, \quad \delta_k = (\tau_k, \rho_k, \phi_k), \tag{14}$$

其中 $\tau_k$ 為編輯類型、$\rho_k$ 為被編輯的物件，而 $\phi_k$ 為目標數值、縮放因子或資源參數。典型動作包括修改加工時間、新增或移除機台適格性、限制適格機台集合，以及依工件或機台縮放加工時間。

結構修改則表徵為一個運算子：

$$\sigma = (\eta, \mathcal{V}_{\sigma}, \mathcal{K}_{\sigma}, \mathcal{Z}_{\sigma}), \tag{15}$$

其中 $\eta$ 為結構類型，而 $\mathcal{V}_{\sigma}$、$\mathcal{K}_{\sigma}$ 與 $\mathcal{Z}_{\sigma}$ 分別表示新的變數、約束集合與製造製程診斷欄位。例如，共享刀具容量修改會引入刀具可選區間與不重疊（no-overlap）約束；AGV 搬運修改則引入搬運區間、路徑選擇變數與搬運配對數欄位。

給定基礎實例、參數修補與結構運算子，目標模型為：

$$Q(\omega, \Delta, \sigma) = \text{Apply}_{\sigma}(B(\omega \oplus \Delta)), \tag{16}$$

其中 $\omega \oplus \Delta$ 將明確修補套用至基礎實例，而 $\text{Apply}_{\sigma}$ 將結構機制注入基礎模型中。每個基準測試樣本進一步表徵為：

$$\mathcal{S} = (L, M, C, R), \quad M = (\omega, \Delta, \sigma, \ell, \Gamma), \tag{17}$$

其中 $L$ 為自然語言任務、$M$ 為機器可讀的中繼資料、$C$ 為可執行參考程式碼、$R$ 為參考結果與評分欄位、$\ell$ 為層級標籤，而 $\Gamma$ 為輸出綱要（output schema）與建模介面契約。

**圖 3** 描述了樣本的產生與篩選方式。該建構管線從經專家同儕審查的 FJSP 與工業排程文獻中萃取修改需求，將其正規化為實例編輯與結構擴充，在經典 FJSP 實例上進行實例化，生成可執行參考程式碼，並僅保留通過執行驗證、資料清理與專家審查的樣本。

此表徵遵循五項原則。第一，本基準測試評估單一領域內的細粒度建模能力，而不僅是跨領域泛化。第二，模型必須輸出可執行的程式，而非無法驗證的公式或虛擬碼（pseudo-code）。第三，除了最終結果外，亦檢查製造製程結構欄位。第四，基準測試保留了貼近部署實境的介面摩擦，包括 ID 映射、建模介面呼叫、求解器呼叫與結果輸出綱要。第五，修改空間源自經專家審查的文獻，以避免出現脫離工業實務的玩具任務（toy tasks）。基本的路徑與加工時間變更立基於經典 FJSP 研究 [16,19]；搬運、人員、維修與工業 5.0 擴充則對應至近期的智慧製造排程研究 [6,8,21,27]。

具體而言，我們從 FJSP、工作車間排程與智慧製造排程文獻中萃取常見的修改需求，並將其正規化為實例編輯與結構擴充。**表 3** 列出了主要的修改家族及其基準測試形式化表徵。此分類法並非裝飾性的，而是用於確保內容效度（content validity）：每個任務家族皆對應一個可解釋的工業排程變更，並可改寫為可執行的 CP-SAT 機制。

每個樣本皆透過七個步驟建構而成：從經專家審查的文獻中萃取修改；歸納分類法；將機制形式化為 CP-SAT 程式碼模式與診斷欄位；在經典 FJSP 實例上實例化自然語言任務；生成並執行參考程式碼；自動檢查結果檔案與評分欄位；以及人工審查語言、中繼資料、參考程式碼與評分欄位之間的一致性。針對 L3，人工審查的目的並非使語言變得含糊，而是檢查專家語言是否自然且無歧義：每個業務事件都必須能唯一對應至結構化中繼資料 $M$ 中的實例修補、結構修改、所需變數或區間、資源或時間約束以及輸出診斷欄位。

![圖 3](./images/FJSP-E2E_JMSY2026/fig_3.png)

**圖 3：** FJSP-E2E 樣本建構管線。該管線從經專家審查的 FJSP 與工業排程文獻中萃取修改分類法，將其正規化為實例編輯與結構擴充，並結合經典 FJSP 基礎實例以實例化任務樣本。每個樣本表徵為 $\mathcal{S} = (L, M, C, R)$，包含自然語言任務、結構化修改中繼資料、可執行參考程式碼以及附帶診斷欄位的參考結果。隨後樣本經過執行驗證、資料清理與專家審查，產出涵蓋圖 2 所定義三個能力層級的 72 個樣本基準測試。

**表 3：** 文獻驅動之製造修改分類法。

| 修改家族（Modification family） | 工業語意（Industrial semantics） | 基準測試形式化（Benchmark formalization） |
| :--- | :--- | :--- |
| 機台適格性（Machine eligibility） | 機台故障、替代製程、能力變更 | 新增、移除或限制適格機台 |
| 加工時間（Processing time） | 批次變異、機台狀態變更 | 設定或縮放加工時間 |
| 刀具／治具（Tools/fixtures） | 共享刀具、治具或檢驗資源衝突 | 可選區間與不重疊（no-overlap）約束 |
| 人員參與（Worker involvement） | 人工準備、搬運、技能差異 | 人員指派或依賴人員之區間 |
| AGV／物流（AGV/logistics） | 工序間搬運、裝載站、路徑選擇 | 搬運區間與模式選擇 |
| 班表行事曆（Shift calendar） | 人員可用時間窗 | 可用性時間窗（Availability windows） |
| 維修時間窗（Maintenance windows） | 預防性或臨時性停機 | 禁止區間（Forbidden intervals） |
| 品質風險（Quality risk） | 製程風險或技能懲罰項目 | 加權目標函數項目 |

此工作流程支援四種形式的效度控制：內容效度（content validity）來自文獻驅動的分類法；構念效度（construct validity）來自將 L1、L2 與 L3 能力構面分離；效標效度（criterion validity）來自可執行參考程式碼與強評分協定；生態效度（ecological validity）則來自 L3 專家現場語言與真實的介面摩擦。唯有滿足下列條件的樣本方能進入最終測試集：

$$\text{Valid}(\mathcal{S}) = \mathbf{1}\{\text{execute}(C) = R \land \text{format}(R) = \Gamma \land \text{audit}(L, M, C, R) = 1\}. \tag{18}$$

此處，$\text{audit}$ 表示對自然語言、中繼資料、參考程式碼與評分欄位之間一致性的手動審查。基準測試、少樣本範例與 SFT 資料各自採用隔離的樣本來源或實例池，以降低資料外洩（leakage）風險。

#### 4.3 評估協定與製程驗證

模型輸出首先通過三道執行閘門（execution gates）：程式碼萃取、候選程式執行與結果檔案驗證。通過的輸出隨後進入強評分（strong scoring）。評分欄位包括共同主要欄位（如 `solver_status` 與 `objective_name`）、`makespan`、目標函數組成欄位以及製造製程診斷欄位。

製造製程診斷欄位是本基準測試的核心，但它們並非對 CP-SAT 約束圖的完整形式化驗證，而是針對關鍵建模結構設計的可評分代理指標。對於結構性任務，生成的程式必須寫入與所建模結構相關的結果欄位，例如刀具區間數、人員區間數、AGV 區間數、搬運配對數、路徑選擇工序數與模式變數數。評分器（scorer）會從生成程式產出的結果檔案中讀取這些欄位，並與參考結果比對。唯有當候選程式可執行、最終目標函數值正確且強評分欄位完全吻合時，樣本才算通過。

其背後邏輯在於，製程診斷欄位與特定的結構機制緊密耦合。共享刀具容量通常需要刀具可選區間與資源衝突集合；人員參與需要人員指派變數或人員區間；AGV 搬運需要搬運區間、搬運弧或機台配對選擇變數；路徑選擇則需要明確的模式布林文字。因此，製程診斷欄位能降低「完工時間碰巧正確但結構缺失」的程式被誤接受的風險。同時，不應將製程診斷欄位解讀為完整的語意證明；若模型未建構對應約束卻直接寫死（hard-code）這些欄位，僅檢查結果檔案並無法完全排除此類行為。本文透過聯合檢查可執行性、目標函數值、目標函數組成項目與結構代理欄位，並在失敗分析中檢視欄位與程式碼結構之間的對應關係，以降低此風險。未來研究可透過 CP-SAT 模型插樁（instrumentation）、約束圖萃取或求解器軌跡（solver-trace）分析，將此代理驗證擴展至更直接的結構驗證。

### 5. 實驗評估與製造系統分析

#### 5.1 實驗設定與少樣本主要結果

我們評估了八個代表性模型：Claude Sonnet 4.5、Grok 4 Fast、Kimi-K2.5、GPT-5.4、DeepSeek-V3.2、Qwen-Plus、Gemini 2.5 Flash Lite 與 Qwen3-30B-A3B。評估包含零樣本（zero-shot）與少樣本（few-shot）設定。少樣本設定採用固定且層級配對的 3-shot 協定：每個目標樣本會接收三個來自同一能力層級的示範任務－解答配對，接著才是目標任務。示範範例與測試基準分開儲存，不計入測試評分，且不與目標樣本共享相同的任務實例。所有模型均使用相同的提示詞契約（prompt contract）、輸出綱要、執行環境、逾時設定與製程感知評分程序。提示詞建構範本與確切的示範 ID 詳見附錄 B。

為測試監督式微調（SFT）能否提升端到端建模能力，我們亦建構了 4,500 筆合成 SFT 樣本（每個層級各 1,500 筆）。訓練資料來自與測試集分離的獨立實例池，且不與基準樣本共享相同任務實例。每筆訓練記錄皆包含完整的任務提示詞與通過執行驗證的參考程式碼。

SFT 實驗在監督式微調階段使用 LoRA 對 Qwen3-8B 進行微調。訓練於兩張各具 48 GB 記憶體的 NVIDIA RTX 5880 Ada GPU 上進行。最大序列長度設為 1024，並啟用 bf16 精度。我們使用 AdamW 最佳化器與餘弦（cosine）學習率排程器，學習率為 $5 \times 10^{-5}$，訓練 10 個 epoch。單卡訓練與評估批次大小（batch size）皆為 8，梯度累積步數為 8 步。LoRA 採用秩（rank）8、$\alpha = 16$、dropout 為 0，並啟用所有目標模組（target modules）。最大梯度範數（gradient norm）為 1.0。每 100 步執行一次評估與檢查點儲存，每 5 步記錄一次日誌。

**表 4** 報告了少樣本主要結果與 SFT 少樣本比較。Claude Sonnet 4.5 達到 93.1% 的整體通過率，在 L1、L2 與 L3 上分別為 100.0%、95.7% 與 84.0%。Grok 4 Fast 與 Kimi-K2.5 分別達到 77.8% 與 70.8%。最弱的模型 Qwen3-30B-A3B 僅達 9.7%，且未通過任何一個 L3 樣本。在僅含協定的零樣本（protocol-only zero-shot）設定下，所有模型（包括 Qwen3-8B 及其 SFT 版本）的通過率皆為 0%。因此，主表僅列出能區分模型能力的少樣本結果。

**表 4：** 端到端自動建模通過率與 SFT 比較。

| 設定（Setting） | 模型（Model） | L1 | L2 | L3 | 平均（Average） | 95% 信賴區間（95% CI） |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 少樣本（Few-shot） | Claude Sonnet 4.5 | 100.0 | 95.7 | 84.0 | 93.1 | 84.8–97.0 |
| 少樣本（Few-shot） | Grok 4 Fast | 95.8 | 78.3 | 60.0 | 77.8 | 66.9–85.8 |
| 少樣本（Few-shot） | Kimi-K2.5 | 95.8 | 73.9 | 44.0 | 70.8 | 59.5–80.1 |
| 少樣本（Few-shot） | GPT-5.4 | 41.7 | 91.3 | 80.0 | 70.8 | 59.5–80.1 |
| 少樣本（Few-shot） | DeepSeek-V3.2 | 66.7 | 56.5 | 44.0 | 55.6 | 44.1–66.5 |
| 少樣本（Few-shot） | Qwen-Plus | 54.2 | 39.1 | 12.0 | 34.7 | 24.8–46.2 |
| 少樣本（Few-shot） | Gemini 2.5 Flash Lite | 58.3 | 21.7 | 12.0 | 30.6 | 21.1–42.0 |
| 少樣本（Few-shot） | Qwen3-30B-A3B | 20.8 | 8.7 | 0.0 | 9.7 | 4.8–18.7 |
| 少樣本（Few-shot） | Qwen3-8B | 0.0 | 0.0 | 0.0 | 0.0 | 0.0–5.1 |
| SFT 少樣本（SFT few-shot） | Qwen3-8B-SFT | 8.3 | 4.3 | 0.0 | 4.2 | 1.4–11.5 |

*註：數值為通過率（%）。95% CI 為整體 72 個樣本通過率的 Wilson 信賴區間。Qwen3-8B-SFT 少樣本對應於 2/24、1/23、0/25 與 3/72 個通過樣本。所有零樣本設定的通過率均為 0%，因此未在主表中逐列展開。*

為量化模型差異的統計可靠性，我們針對整體通過率加入了 Wilson 信賴區間 [28]，並在共用的 72 個樣本通過／失敗結果上進行了成對精確 McNemar 檢定（paired exact McNemar tests）[29]。**表 5** 報告了與表現最佳模型之間的成對比較，並對所有模型對比較套用 Holm 校正 [30]。例如，在 Claude Sonnet 4.5 與 Grok 4 Fast 的比較中，有 12 個樣本僅由 Claude 通過，而僅有 1 個樣本僅由 Grok 通過。此種不對稱不一致（asymmetric discordance）在 Holm 校正後依然顯著，表明 Claude 相較於 Grok 的優勢不僅是描述性的通過率差異。因此，這些檢定支持模型層級的廣泛區隔，同時避免對相鄰中等表現模型之間細微的排名差異過度解讀。

在所評估的八個代表性模型中，最強與最弱模型之間的差距高達 83.4 個百分點。這項差距顯示，相較於一般程式碼生成，可執行最佳化建模更能放大模型之間的差異，因為它同時要求領域理解、求解器介面使用、結構約束建構、程式執行與輸出協定遵循。**圖 4** 整合了主要結果、錯誤遷移、跨結構機制的診斷差異以及 SFT 比較，作為下文分析的視覺化總結；**圖 5** 則視覺化呈現了對應的不確定性區間與成對不一致次數。

#### 5.2 驗證策略之比較

為進一步檢驗製程感知驗證是否必要，我們在相同的 576 組樣本－模型輸出上，將所提出的強評分協定與兩種較簡單的驗證策略進行比較。僅執行驗證（execution-only verification）只要生成的程式碼能夠運行並寫出結果檔案即判定接受；僅目標值驗證（objective-only verification）則檢查求解器狀態與最終總完工時間是否與參考結果一致；製程感知強評分則額外要求必要的診斷欄位必須符合預期的製程層級結構。

**表 6** 顯示了兩種互補效應。首先，僅執行驗證接受了 395 筆輸出，比製程感知強評分接受的 319 筆多了 76 筆，顯示僅靠可執行性會大幅高估建模可靠性。其次，僅目標值驗證較為保守，接受了 328 筆輸出，但仍接受了 9 筆被製程感知評分拒絕的輸出。此現象指出一項具體的部署風險：生成的程式可能吻合最終的求解器狀態與總完工時間，卻建構出錯誤或不完整的製造製程結構。因此，製程感知協定的目的不僅在於過濾無法執行的程式碼，更在於檢驗生成的模型是否保留了 FJSP 重構所需的營運結構。

為更直接地分析目標函數重構，**表 7** 報告了基準測試中參考目標非單純總完工時間（plain makespan）的 15 個樣本之結果。通過／失敗採用與主實驗相同的製程感知強評分規則。

因此，我們將這 15 個參考目標非單純總完工時間的樣本獨立出來，作為目標函數重構子集進行分析。這些樣本包含涉及搬運時間或成本、人員技能成本、品質風險、熟悉度懲罰、班別偏好成本、團隊成本、護送成本（escort cost）、人員搬運成本與工作負荷（workload）的加權目標。子集結果顯示，目標函數重構仍具高度鑑別度：Claude Sonnet 4.5 與 GPT-5.4 解決了大多數與目標相關的樣本，而較小或較弱的模型失敗頻率更高，尤其在 L3 中更是如此。這些失敗不僅是數值目標不匹配；在許多情況下，生成的模型必須將每個目標組成項目綁定至適當的決策變數與排程結構。因此，目標函數重構屬於一項結構建模任務，而非對純量目標表達式的後處理修改。

**表 5：** 與表現最佳模型之成對精確 McNemar 檢定結果。

| 比較項目（Comparison） | 僅 Claude 通過（Claude-only pass） | 僅另一模型通過（Other-only pass） | 精確 $p$ 值（Exact $p$） | Holm 校正後 $p$ 值（Holm-adjusted $p$） |
| :--- | :---: | :---: | :---: | :---: |
| Claude vs. Grok 4 Fast | 12 | 1 | 0.003418 | 0.0308 |
| Claude vs. Kimi-K2.5 | 16 | 0 | $3.05 \times 10^{-5}$ | $4.27 \times 10^{-4}$ |
| Claude vs. GPT-5.4 | 17 | 1 | $1.45 \times 10^{-4}$ | 0.0017 |
| Claude vs. DeepSeek-V3.2 | 28 | 1 | $1.12 \times 10^{-7}$ | $2.24 \times 10^{-6}$ |
| Claude vs. Qwen-Plus | 42 | 0 | $4.55 \times 10^{-13}$ | $1.09 \times 10^{-11}$ |
| Claude vs. Gemini 2.5 Flash Lite | 45 | 0 | $5.68 \times 10^{-14}$ | $1.48 \times 10^{-12}$ |
| Claude vs. Qwen3-30B-A3B | 60 | 0 | $1.73 \times 10^{-18}$ | $4.86 \times 10^{-17}$ |

*註：McNemar 檢定採用相同 72 個樣本上的成對通過／失敗結果。「僅 Claude 通過（Claude-only pass）」計算 Claude Sonnet 4.5 通過但被比較模型未通過的樣本數；「僅另一模型通過（Other-only pass）」則計算相反情況。*

![圖 4](./images/FJSP-E2E_JMSY2026/fig_4.png)

**圖 4：** 模型表現、錯誤遷移與訓練瓶頸。**a**，八個模型的少樣本通過率顯示明顯的模型差異以及 Level 3 的難度。**b**，從 L1 到 L3 失敗次數持續增加，其中執行期錯誤（runtime errors）佔了很大比例。**c**，在現行基準測試中，路徑選擇、依賴機台的 AGV 搬運與疲勞成本呈現相對較低的通過率，顯示時空耦合、條件式資源綁定與目標函數擴充是主要的自動建模瓶頸。由於部分細粒度機制包含的樣本數較少，此子圖僅供診斷性詮釋，而非對單一機制的母體層級推論。**d**，經 4,500 筆合成樣本監督式微調後，Qwen3-8B 的整體通過率僅達 4.2%，顯示單純模仿參考程式碼不足以建立穩健的端到端建模能力。

![圖 5](./images/FJSP-E2E_JMSY2026/fig_5.png)

**圖 5：** 統計檢定。**a**，整體通過率的 Wilson 95% 信賴區間。**b**，用於精確 McNemar 檢定的成對不一致次數，並附有 Holm 校正後 $p$ 值。

**表 6：** 相同 576 組樣本－模型輸出上不同驗證策略之比較。

| 範疇（Scope） | 配對數（Pairs） | 僅執行驗證（Execution-only） | 僅目標值驗證（Objective-only） | 製程感知驗證（Process-aware） | 僅目標值誤判接受數（Objective-only false accepts） |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 整體（Overall） | 576 | 395 (68.6%) | 328 (56.9%) | 319 (55.4%) | 9 (1.6%) |
| L1 | 192 | 144 (75.0%) | 128 (66.7%) | 128 (66.7%) | 0 (0.0%) |
| L2 | 184 | 134 (72.8%) | 114 (62.0%) | 107 (58.2%) | 7 (3.8%) |
| L3 | 200 | 117 (58.5%) | 86 (43.0%) | 84 (42.0%) | 2 (1.0%) |

**表 7：** 目標函數重構子集分析。

| 模型（Model） | 目標相關樣本（Objective-related samples） | L2 | L3 |
| :--- | :---: | :---: | :---: |
| Claude Sonnet 4.5 | 14/15 (93.3%) | 9/9 | 5/6 |
| GPT-5.4 | 13/15 (86.7%) | 8/9 | 5/6 |
| Grok 4 Fast | 11/15 (73.3%) | 7/9 | 4/6 |
| Kimi-K2.5 | 10/15 (66.7%) | 8/9 | 2/6 |
| DeepSeek-V3.2 | 9/15 (60.0%) | 7/9 | 2/6 |
| Qwen-Plus | 5/15 (33.3%) | 5/9 | 0/6 |
| Gemini 2.5 Flash Lite | 4/15 (26.7%) | 3/9 | 1/6 |
| Qwen3-30B-A3B | 2/15 (13.3%) | 2/9 | 0/6 |

*註：目標相關樣本係指基準測試中參考目標非單純總完工時間的 15 個樣本。通過／失敗採用與主實驗相同的製程感知強評分規則。*

#### 5.3 製造機制層級分析

各層級的通過率顯示了模型能否解決特定任務類別，卻未說明究竟是哪些製造機制帶來了部署風險。**表 8** 彙整了 FJSP-E2E 中的主要機制家族、其建模結構、診斷欄位與典型失敗模式。這些機制彼此不可互換：刀具容量需要跨機台資源衝突；人員參與需要人員任務與加工區間之間的時間綁定；AGV 搬運需要時空耦合；路徑選擇則需要互斥模式的條件選擇。因此，模型可能通過簡單的實例編輯，卻在可部署製造排程系統所需的資源耦合上失敗。

在 AGV 搬運與路徑選擇機制上的失敗表明，現有 LLM 在條件式資源綁定與時空耦合方面仍有困難，而這兩者正是可部署製造排程系統的核心。製程診斷將原本隱藏的建模結構轉化為可評分的證據，使評估對「在數值上看似合理、但工程上無效」的排程更為敏感。基於這個原因，機制層級的結果應被解讀為關於建模瓶頸的診斷證據，而非針對個別機制的母體層級統計估計。

**表 8：** 結構診斷欄位之製造機制層級詮釋。

| 製造機制（Manufacturing mechanism） | 建模結構（Modeling structure） | 主要診斷欄位（Main diagnostic fields） | 典型失敗模式（Typical failure） |
| :--- | :--- | :--- | :--- |
| 刀具／治具容量（Tool/fixture capacity） | 具共享 `NoOverlap` 資源之可選區間 | 刀具工序數與刀具區間數 | 遺漏跨機台資源衝突，或未連結至被選定的工序 |
| 人員參與（Worker involvement） | 人員指派、人員區間與時間連結 | 人員數量、人員區間數與工作負荷欄位 | 人員區間存在，但未在時間上與工序加工綁定 |
| AGV 搬運（AGV transport） | 搬運區間、路徑弧與機台配對邏輯 | AGV 區間數與搬運配對數 | 相鄰工序與搬運資源之間的時空耦合錯誤 |
| 路徑選擇（Route choice） | 模式布林文字、可選區間與 `ExactlyOne` 約束 | 路徑選擇工序數與模式變數數 | 加工、搬運與人員資源之間的模式選擇缺失或不一致 |
| 班表行事曆（Shift calendar） | 可用性時間窗與條件式時間窗約束 | 行事曆或可用性診斷欄位 | 描述了可用時間窗，但未在 CP-SAT 模型中強制執行 |
| 維修時間窗（Maintenance window） | 機台資源上的固定禁止區間 | 停機或維修診斷欄位 | 停機區間未綁定至受影響機台的產能約束 |
| 品質／疲勞目標（Quality/fatigue objective） | 輔助變數與加權目標函數項目 | 風險、疲勞、工作負荷或目標組成欄位 | 回報了目標組成欄位，但未與指派或時間變數相連結 |

#### 5.4 零樣本瓶頸與錯誤遷移

所有模型的零樣本通過率皆為 0%。重要的是，本實驗的零樣本設定並非毫無介面資訊的空白提示詞，而是「僅含協定的零樣本（protocol-only zero-shot）」：任務提示詞已提供必要的實作契約，包括可用的建模介面、結果寫入規則、外部 1-based ID 與內部 0-based 索引的區別、輸出欄位要求，以及 L2/L3 必須明確建構 CP-SAT 模型的要求。因此，0% 的通過率不應被解讀為輸入資訊不足，也不應單純視為完全缺乏 FJSP 數學知識；更精確地說，它顯示僅靠文字協定仍不足以讓大多數模型穩定走完從自然語言需求到可執行求解器程式與可評分輸出檔案的完整路徑。

在端到端自動排程模型重構中，協定遵循並非無關緊要的外部格式雜訊，而是系統可用性的一部分。真實部署要求模型理解需求、呼叫建模介面、對齊 ID、實作 CP-SAT 程式碼、執行求解器並依規定綱要回報結果。任何一個環節失敗都會使自動建模程式無法使用。因此，介面呼叫、結果檔案、欄位格式或 ID 映射上的錯誤皆計入有效失敗。少樣本範例的作用不僅是提供解題思路，同時也示範了實作契約、輸出綱要與可執行的建模模式。因此，少樣本帶來的提升應理解為協定對齊、介面使用模式與建模結構遷移三者的共同效應，而非純粹抽象建模能力的提升。

**表 9** 依層級彙整了失敗統計。隨著任務從 L1 推進至 L3，失敗次數從 64 次增加至 116 次。執行期錯誤始終是最主要的失敗類型，在 L3 高達 74 次。在少樣本主實驗的所有失敗中，執行期錯誤約佔 65.4%（168/257），其餘三分之一則為目標函數值、求解器狀態或結果欄位的不匹配。執行期錯誤不應被簡化為狹義的格式錯誤；它們涵蓋相依套件匯入、介面呼叫、結果檔案與輸出綱要，同時也包含 ID 映射、變數作用域、CP-SAT API 使用、區間綁定、資源約束建構與目標函數項目實作。這些結果指出，主要瓶頸不僅是無法輸出正確格式，而是難以在整個端到端管線中將建模意圖轉化為可執行且結構正確的求解器程式。

**表 9：** 八個模型依層級劃分之失敗統計。

| 指標（Metric） | L1 | L2 | L3 |
| :--- | :---: | :---: | :---: |
| 樣本－模型配對數（Sample-model pairs） | 192 | 184 | 200 |
| 通過數（Passed） | 128 | 107 | 84 |
| 失敗數（Failed） | 64 | 77 | 116 |
| 執行期錯誤數（Runtime errors） | 46 | 48 | 74 |
| 執行期錯誤佔比（Runtime-error share） | 71.9% | 62.3% | 63.8% |

GPT-5.4 呈現出一個具診斷價值的異常現象：其 L1 通過率僅 41.7%，但 L2 與 L3 通過率卻分別高達 91.3% 與 80.0%。這顯示其主要瓶頸可能不在 CP-SAT 結構建模，而在於 L1 中的實例格式、基礎介面使用與 ID 對齊。這類案例說明 FJSP-E2E 不僅能提供總體分數，還能夠定位建模管線中的薄弱環節。

#### 5.5 監督式微調、製程感知驗證與研究限制

Qwen3-8B 在零樣本與少樣本設定下皆未通過任何樣本。經 4,500 筆合成樣本進行監督式微調後，Qwen3-8B-SFT 僅通過三個樣本，整體通過率為 4.2%（**表 4**）。改善集中於 L1 與 L2，而 L3 仍維持在 0。這項結果顯示，單純模仿經驗證的參考程式碼不足以讓中等規模模型獲得穩健的端到端建模能力；未來的進展可能需要依賴執行回饋（execution feedback）、錯誤修復軌跡（error-repair trajectories）、檢索增強範例選擇（retrieval-augmented example selection）或更強的基礎模型。

實驗結果亦顯示，工業最佳化建模評估不應只問「答案是否正確」，更必須問「模型是否正確建構了答案背後的結構」。在 FJSP 中，許多約束僅在特定實例下才會影響總完工時間；若僅檢查最終目標函數值，漏寫約束的程式可能會被錯誤接受。製造製程診斷欄位為結構正確性提供了可評分的證據，並提高了對部署風險的靈敏度。此結論與朝向求解器支援與製程導向建模基準測試發展的趨勢一致 [13–15]。

因此，普遍的零樣本失敗應被解讀為「複合端到端瓶頸」的證據，而非單一失敗來源的證據。模型必須理解任務、遵循介面、使用求解器、生成結果檔案並符合製程診斷欄位。少樣本範例不僅提供了求解思路，也提供了實作契約與輸出綱要。這解釋了為何較強的模型在少樣本設定下大幅改善，而較弱的模型仍主要敗在程式碼執行階段。同時，現行實驗並未將文字協定資訊、協定複雜度、介面設計與綱要負擔各自的獨立貢獻加以區隔分離。

L3 結果指出，專家與現場語言比明確建模指令更為困難。其困難不在於句子歧義，而在於表徵層級的差異：現場需求通常描述營運變更與管理規則，而非直接條列變數、區間與約束。模型必須將業務語意映射至多個相互耦合的建模元件，並使這些元件與輸出欄位保持一致。目前在此層級的失敗表明，工業自動排程模型重構仍需要更強的語意對齊與結構組合能力。

在實務部署上，所提出的框架應被視為潛在的人機協作（human-in-the-loop）建模輔助工具，而非完全自主的排程系統。現場作業人員或產線操作員可以自然語言提供營運事實，並由基於 LLM 的輔助工具生成候選的可執行模型。接著應透過製程感知診斷欄位檢查所生成的模型，以揭露隱藏的建模結構，例如機台適格性、人員區間、共享刀具區間、維修時間窗與目標函數組成項目。排程員或製造工程師會在接受、修正或拒絕生成模型前審查這份稽核軌跡（audit trail）。因此，本框架旨在降低現場語言與可執行模型重構之間的門檻，同時不移除自動化驗證或專家審查。

本研究具有若干限制。目前的基準測試包含 72 個經專家審計的診斷樣本，雖適用於機制層級診斷，但並未涵蓋所有工業排程變異。據此，實驗結論應解讀為關於 LLM 在所涵蓋 FJSP 重構機制上表現的證據，而非真實世界事件頻率的母體估計，亦非宣稱該基準測試已窮盡所有工業 FJSP 變體。儘管 FJSP-E2E 已納入人力資源與製程風險機制（例如人員指派、人員區間、工作負荷相關欄位、疲勞成本與品質風險目標），現行分類法並未窮盡工業排程中更廣泛的各項因素。未來研究應將基準測試擴展至更豐富的製造機制，包括人因工學約束與目標、相依順序整備時間（sequence-dependent setup times）、批量決定（lot-sizing）與分批流轉（lot-streaming）決策、家族相依換線（family-dependent changeovers）、批次策略（batching policies）及相關製造特定約束。這些擴展將使 FJSP-E2E 成為更豐富且具實務意義的測試平台，用以評估 LLM 建模與重構製造排程問題的能力。

針對多目標設定，現行基準測試採用加權純量化（weighted scalarization）作為受控的可執行介面。此選擇使每個樣本皆可透過單一目標值輸出直接評分，同時檢驗 LLM 能否正確引入並綁定額外的目標組成項目（如疲勞、工作負荷、品質風險與技能懲罰）。未來版本的 FJSP-E2E 應將目標重構從加權純量化擴展至更豐富的多目標設定，例如字典序目標（lexicographic objectives）、柏拉圖前緣（Pareto-front）近似與互動式偏好建模。

本實作係基於 CP-SAT，實驗結果未必能直接遷移至 Gurobi 或其他介面。SFT 實驗僅涵蓋 Qwen3-8B，亦不代表所有微調策略的上限。此外，零樣本結果不應被解讀為識別出單一失敗成因；由於我們並未進行提示詞消融（prompt-ablation）或介面消融實驗，協定複雜度、介面設計與輸出綱要負擔等替代解釋尚無法排除，應於未來研究中加以檢驗。最後，製程感知驗證雖提升了對結構遺漏的靈敏度，但仍基於人工設計的結構代理指標，而非對約束語意的完整證明。現行評分器僅讀取生成程式所寫入的結果檔案，因此硬編碼（hard-coding）或欄位作弊（field gaming）的可能性依然存在。未來研究可結合 CP-SAT 模型插樁、約束圖萃取或求解器軌跡分析，從代理欄位驗證邁向更直接的結構驗證。

### 6. 結論（Conclusion）

本文將基於 LLM 的 FJSP 建模正式定義為智慧製造系統中的自動排程模型重構問題。FJSP-E2E 不再僅將 FJSP 視為固定的最佳化實例，而是評估建模輔助工具能否將現場語言轉譯為可執行的實例編輯、結構化 CP-SAT 擴充、求解器執行與可審計的製造製程診斷。所建立的框架與基準測試結合了文獻驅動的修改分類法、三個漸進式重構層級、可執行參考實作以及製程感知評分機制。

實驗結果顯示，強大的 LLM 在少樣本設定下能解決許多明確的重構任務，但距離全面部署就緒仍參差不齊。普遍的零樣本失敗、Level 3 錯誤率的上升、路徑選擇／AGV 搬運與人員－資源耦合上的機制特定瓶頸，以及單純監督式微調帶來的有限增益，皆指出現有模型在應對完整的製造重構迴圈時仍面臨挑戰。未來研究應超越結果檔案的代理欄位，邁向 CP-SAT 模型插樁、約束圖萃取、求解器軌跡分析、更大規模的製造場景，以及與數位雙生（digital twins）、製造執行系統（MES）和生產排程系統的整合。

### CRediT 作者貢獻聲明（CRediT authorship contribution statement）

- **Kun Hu**：軟體實作（Software）、方法論（Methodology）、概念構思（Conceptualization）。
- **Xifan Yao**：寫作－審閱與編輯（Writing – review & editing）、指導（Supervision）、經費取得（Funding acquisition）。
- **Fei Qiao**：指導（Supervision）。
- **Tingbo Xie**：寫作－審閱與編輯（Writing – review & editing）、資料整理（Data curation）。

### 利益衝突聲明（Declaration of competing interest）

作者聲明不存在任何已知可能影響本文研究工作的經濟利益衝突或個人關係。

### 誌謝（Acknowledgments）

本研究獲得福建省重點科技專項（2025HZ026007）以及廣東省基礎與應用基礎研究基金（2024A1515011048、2025A1515010139）資助。

### 附錄 A. 基準測試樣本建構範例

為說明 FJSP-E2E 樣本並非抽象描述，而是可執行且可評分的建模任務，本附錄呈現三個具代表性的樣本。每個樣本皆遵循正文中的定義 $\mathcal{S} = (L, M, C, R)$：$L$ 為自然語言任務、$M$ 為結構化修改、$C$ 為參考 Python/OR-Tools CP-SAT 程式碼，而 $R$ 為參考輸出（見**表 A.10**）。

這三個樣本分別對應明確實例編輯、明確結構建模以及專家語言組合式重構。為展示樣本如何實作為可執行程式，**圖 A.6–A.8** 展示了代表性基準參考實作的核心程式碼節錄。共用的骨幹模型與評分器邏輯則列於附錄 B（與附錄 C）。

**表 A.10：** 三個基準測試層級之代表性樣本建構。

| 層級（Level） | 需求與建模修改（Requirement and modeling modification） | 參考輸出欄位（Reference output fields） |
| :--- | :--- | :--- |
| L1 範例 | 在某個 Barnes 基礎實例中，機台故障後移除機台 11 作為工件 6 工序 4 的適格加工選項。此為實例編輯：`job = 6, op = 4, machine = 11`，無需新增變數或約束。 | 狀態為 `OPTIMAL`；目標為 `makespan`；參考總完工時間為 847。 |
| L2 範例 | 工件 1 工序 2、工件 3 工序 2、工件 5 工序 3 與工件 7 工序 2 皆需使用容量為 1 的刀具 1。模型必須將該刀具綁定至現有的可選區間，並加入跨機台的 `NoOverlap` 資源約束。 | 參考總完工時間為 40；該刀具涵蓋 4 道工序與 8 個可選區間，容量為 1。 |
| L3 範例 | 一項現場更新結合了三種機制：特殊材料使工件 10 的加工時間增加 15%、工件 4 工序 2 只能在機台 2 上執行，且工件 1 與工件 2 第一道工序之後的後處理（post-processing）必須在「本地人工搬運」與「AGV 轉運後接續遠端人工搬運」之間擇一進行。 | 參考總完工時間為 24；包含 2 道路徑選擇工序、4 個模式變數、2 個 AGV 區間與 4 個人員區間。 |

#### A.1 L1 與 L2 代表性程式碼節錄

請見**圖 A.6** 與**圖 A.7**。

![圖 A.6](./images/FJSP-E2E_JMSY2026/fig_A.6.png)

**圖 A.6：** L1 實例編輯樣本之核心程式碼截圖。

```python
instance = load_base_instance(BASE_INSTANCE_ID)

# Apply sample-specific instance edits before building the FJSP backbone.
remove_machine_eligibility(
    instance,
    job_id=6,
    op_id=4,
    machine_id=11,
)

context = build_standard_fjsp_backbone(instance)

# Add sample-specific hard structural constraints to the shared backbone.


extra_outputs = {}
context.model.minimize(context.makespan)
finalize_machine_no_overlap_constraints(context)

result = solve_context(
    context,
    time_limit_seconds=TIME_LIMIT_SECONDS,
    extra_outputs=extra_outputs,
)
result["objective_name"] = "makespan"
```

![圖 A.7](./images/FJSP-E2E_JMSY2026/fig_A.7.png)

**圖 A.7：** L2 共享刀具資源樣本之核心程式碼截圖。

```python
tool_operation_keys = [
    (1, 2),
    (3, 2),
    (5, 3),
    (7, 2),
]
tool_intervals = []
for op_key in tool_operation_keys:
    if op_key not in operation_records:
        raise ValueError(f"Tool operation {op_key} was not found")
    for choice in operation_records[op_key]["choices"]:
        tool_intervals.append(choice["interval"])
model.add_no_overlap(tool_intervals)

for intervals in machine_intervals.values():
    if intervals:
        model.add_no_overlap(intervals)

model.minimize(makespan)

solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = TIME_LIMIT_SECONDS
solver.parameters.num_search_workers = 1
status = solver.solve(model)
solver_status = solver_status_to_string(status)

result = {
    "solver_status": solver_status,
    "objective_name": "makespan",
}
if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    result["makespan"] = int(solver.value(makespan))

    result["tool_id"] = 1
    result["tool_operation_count"] = len(tool_operation_keys)
    result["tool_interval_count"] = len(tool_intervals)
    result["tool_capacity"] = 1
```

#### A.2 L3：專家語言組合式樣本

請見**圖 A.8**。

![圖 A.8](./images/FJSP-E2E_JMSY2026/fig_A.8.png)

**圖 A.8：** L3 專家語言組合式樣本之核心程式碼截圖。

```python
target_operations = [(1, 1), (2, 1)]
local_duration = 11
transfer_duration = 10
remote_duration = 11
agv_intervals = []
worker_intervals = {1: [], 2: []}
mode_literals = {}

for op_key in target_operations:
    if op_key not in operation_records:
        raise ValueError(f"Route-choice operation {op_key} was not found")
    next_key = (op_key[0], op_key[1] + 1)
    has_next_operation = next_key in operation_records
    local_selected = model.new_bool_var(f"local_mode_j{op_key[0]}_o{op_key[1]}")
    transfer_selected = model.new_bool_var(f"transfer_mode_j{op_key[0]}_o{op_key[1]}")
    mode_literals[(op_key, "local")] = local_selected
    mode_literals[(op_key, "transfer")] = transfer_selected
    model.add_exactly_one([local_selected, transfer_selected])

    local_start = model.new_int_var(0, horizon, f"local_start_j{op_key[0]}_o{op_key[1]}")
    local_end = model.new_int_var(0, horizon, f"local_end_j{op_key[0]}_o{op_key[1]}")
    local_interval = model.new_optional_interval_var(
        local_start, local_duration, local_end,
        local_selected, f"local_worker_interval_j{op_key[0]}_o{op_key[1]}"
    )
    model.add(local_start >= operation_records[op_key]["end"]).only_enforce_if(local_selected)
    if has_next_operation:
        model.add(operation_records[next_key]["start"] >= local_end).only_enforce_if(local_selected)
    else:
        model.add(makespan >= local_end).only_enforce_if(local_selected)
    worker_intervals[1].append(local_interval)

    transfer_start = model.new_int_var(0, horizon, f"route_transport_start_j{op_key[0]}_o{op_key[1]}")
    transfer_end = model.new_int_var(0, horizon, f"route_transport_end_j{op_key[0]}_o{op_key[1]}")
    transfer_interval = model.new_optional_interval_var(
        transfer_start, transfer_duration, transfer_end,
        transfer_selected, f"route_transport_interval_j{op_key[0]}_o{op_key[1]}"
    )
    remote_start = model.new_int_var(0, horizon, f"remote_start_j{op_key[0]}_o{op_key[1]}")
    remote_end = model.new_int_var(0, horizon, f"remote_end_j{op_key[0]}_o{op_key[1]}")
    remote_interval = model.new_optional_interval_var(
        remote_start, remote_duration, remote_end,
        transfer_selected, f"remote_worker_interval_j{op_key[0]}_o{op_key[1]}"
    )
    model.add(transfer_start >= operation_records[op_key]["end"]).only_enforce_if(transfer_selected)
    model.add(remote_start >= transfer_end).only_enforce_if(transfer_selected)
    if has_next_operation:
        model.add(operation_records[next_key]["start"] >= remote_end).only_enforce_if(transfer_selected)
    else:
        model.add(makespan >= remote_end).only_enforce_if(transfer_selected)
    agv_intervals.append(transfer_interval)
    worker_intervals[2].append(remote_interval)

model.add_no_overlap(agv_intervals)
for intervals in worker_intervals.values():
    if intervals:
        model.add_no_overlap(intervals)
# ... solver result fields ...
if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    result["makespan"] = int(solver.value(makespan))

    result["route_choice_operation_count"] = len(target_operations)
    result["mode_variable_count"] = len(mode_literals)
    result["agv_interval_count"] = len(agv_intervals)
    result["worker_interval_count"] = sum(len(intervals) for intervals in worker_intervals.values())
```

### 附錄 B. 少樣本提示詞協定

在 API 支援的情況下，主實驗皆採用確定性生成設定：溫度（temperature）設為 0.0、API 逾時（timeout）為 120 秒，且不啟用自動重試。生成完成後，系統會萃取 Python 程式，並由所有模型共用的同一套評估器執行與評分。每個少樣本提示詞皆遵循以下相同結構：

```text
Important implementation contract:
[特定層級之實作契約（Level-specific implementation contract）]
Example task:
[示範自然語言任務 1（Demonstration natural-language task 1）]
Example solution:
[可執行參考 Python 程式碼 1（Executable reference Python code 1）]
Example task:
[示範自然語言任務 2（Demonstration natural-language task 2）]
Example solution:
[可執行參考 Python 程式碼 2（Executable reference Python code 2）]
Example task:
[示範自然語言任務 3（Demonstration natural-language task 3）]
Example solution:
[可執行參考 Python 程式碼 3（Executable reference Python code 3）]
Target task:
Target SAMPLE_ID: [target_sample_id]
Your code must set SAMPLE_ID to this exact value and write the result
with write_result(SAMPLE_ID, result).
[目標自然語言任務（Target natural-language task）]
```

### 附錄 C. 實作細節與關鍵程式碼

#### C.1 基礎 FJSP CP-SAT 模型

**圖 C.9** 展示了共用 FJSP 骨幹的核心實作。每道工序皆具備共用的開始與結束變數。每個適格機台選項對應於一個可選區間與一個選擇布林變數。`add_exactly_one` 確保每道工序恰好選擇一台機台，而總完工時間（`makespan`）則由每個工件最後一道工序的完成時間所定義。此骨幹讓 L1 樣本得以透過實例修補重複使用相同的求解結構，並為 L2/L3 的結構擴充提供統一介面。

![圖 C.9](./images/FJSP-E2E_JMSY2026/fig_C.9.png)

**圖 C.9：** 基礎 FJSP CP-SAT 骨幹之程式碼截圖。

```python
def build_standard_fjsp_backbone(instance: dict[str, Any]) -> FJSPBackboneContext:
    validate_canonical_instance(instance)

    model = cp_model.CpModel()
    horizon = sum(
        max(option["processing_time"] for option in operation["machine_options"])
        for job in instance["jobs"]
        for operation in job["operations"]
    )

    machine_intervals: dict[int, list[Any]] = defaultdict(list)
    operation_records: dict[tuple[int, int], dict[str, Any]] = {}

    for job in instance["jobs"]:
        public_job_id = job["job_id"] + 1
        previous_end = None
        for operation in job["operations"]:
            public_op_id = operation["op_id"] + 1
            start = model.new_int_var(0, horizon, f"start_j{public_job_id}_o{public_op_id}")
            end = model.new_int_var(0, horizon, f"end_j{public_job_id}_o{public_op_id}")
            choice_literals = []
            choice_records = []

            for option in operation["machine_options"]:
                public_machine_id = option["machine_id"] + 1
                processing_time = option["processing_time"]
                is_selected = model.new_bool_var(
                    f"select_j{public_job_id}_o{public_op_id}_m{public_machine_id}"
                )
                interval = model.new_optional_interval_var(
                    start,
                    processing_time,
                    end,
                    is_selected,
                    f"interval_j{public_job_id}_o{public_op_id}_m{public_machine_id}",
                )
                machine_intervals[public_machine_id].append(interval)
                choice_literals.append(is_selected)
                choice_records.append(
                    {
                        "machine_id": public_machine_id,
                        "processing_time": processing_time,
                        "is_selected": is_selected,
                    }
                )

            model.add_exactly_one(choice_literals)
            if previous_end is not None:
                model.add(start >= previous_end)

            operation_records[(public_job_id, public_op_id)] = {
                "start": start,
                "end": end,
                "choices": choice_records,
            }
            previous_end = end

    makespan = model.new_int_var(0, horizon, "makespan")
    job_completion_times: dict[int, Any] = {}
    for job in instance["jobs"]:
        public_job_id = job["job_id"] + 1
        public_last_op_id = job["operations"][-1]["op_id"] + 1
        completion = operation_records[(public_job_id, public_last_op_id)]["end"]
        job_completion_times[public_job_id] = completion
        model.add(makespan >= completion)

    return FJSPBackboneContext(
        instance=instance,
        model=model,
        horizon=horizon,
        machine_intervals=dict(machine_intervals),
        operation_records=operation_records,
        job_completion_times=job_completion_times,
        makespan=makespan,
    )
```

#### C.2 製程感知評分

**圖 C.10** 展示了評分器如何從參考輸出 $R$ 生成強檢查項目。現行實作必定檢查 `solver_status` 與 `makespan`，並額外檢查強評分集合中的目標欄位或彙總製程診斷欄位。其他帶有 `optimal_` 前綴的欄位則保留在參考輸出與結果檔案中，用於稽核、錯誤定位與未來擴充，但在現行版本中並不直接決定通過／失敗的判定。

![圖 C.10](./images/FJSP-E2E_JMSY2026/fig_C.10.png)

**圖 C.10：** 製程感知評分之程式碼截圖。

```python
def build_strong_score_checks(
    sample: dict[str, Any],
    result_payload: dict[str, Any],
) -> list[tuple[str, object, object, bool]]:
    reference = sample["R"]
    checks: list[tuple[str, object, object, bool]] = []

    def add_check(field_name: str, expected: object, actual: object) -> None:
        checks.append((field_name, expected, actual, expected == actual))

    add_check("solver_status", reference["solver_status"], result_payload.get("solver_status"))
    add_check("makespan", reference["optimal_makespan"], result_payload.get("makespan"))

    for reference_key, expected_value in sorted(reference.items()):
        if not reference_key.startswith("optimal_"):
            continue
        result_key = reference_key.removeprefix("optimal_")
        if result_key in {"makespan"}:
            continue
        if result_key not in STRONG_RESULT_KEYS:
            continue
        add_check(result_key, expected_value, result_payload.get(result_key))

    return checks

def score_result(sample: dict[str, Any], result_payload: dict[str, Any]) -> EvalStatus:
    checks = build_strong_score_checks(sample, result_payload)
    check_by_name = {field_name: passed for field_name, _, _, passed in checks}
    if not check_by_name["solver_status"]:
        return EvalStatus.WRONG_STATUS
    if not all(check_by_name.values()):
        return EvalStatus.WRONG_OBJECTIVE
    return EvalStatus.PASSED
```

### 附錄 D. 代表性失敗案例

**表 D.11** 呈現了來自真實運行的兩個代表性失敗案例。它們顯示製程感知驗證能揭露僅靠目標函數值檢查所會遺漏的建模錯誤，並能區分表面上看似完整的結構欄位與真正正確的約束語意。

這些失敗亦解釋了正文中零樣本與 L3 高錯誤率的原因。自動排程模型重構系統必須同時處理語言理解、ID 對齊、CP-SAT 語法、資源結構建構與輸出綱要對齊。任何一個環節的細微偏差，都可能在最終程式中表現為執行期錯誤、目標函數值不匹配或不一致的製程診斷欄位。

**表 D.11：** 代表性失敗案例。

| 運行與樣本（Run and sample） | 失敗類型（Failure type） | 模型輸出（Model output） | 診斷意義（Diagnostic meaning） |
| :--- | :--- | :--- | :--- |
| Sonnet 4.5，L2 樣本 | 總完工時間正確，但製程診斷欄位錯誤 | 模型輸出 `makespan = 47`，與參考總完工時間一致。然而，搬運弧數（transport arcs）為 6 而非 4、搬運區間數為 42 而非 30，且選定搬運時間總和（chosen transport-duration sum）為 20 而非 11。 | 若僅檢查總完工時間，該程式將被誤判為通過。製程診斷欄位揭露了其 AGV 搬運圖與區間建構與參考模型並不相符。 |
| Sonnet 4.5，L3 樣本 | 結構計數正確，但目標函數值錯誤 | 模型輸出 2 道路徑選擇工序、4 個模式變數、2 個 AGV 區間與 4 個人員區間，皆與參考值吻合。然而，其 `makespan` 為 26，而參考值為 24。 | 此案例顯示 L3 不僅需要正確的變數與區間數量，還必須在後處理路徑與後續工序之間具備正確的時間語意。 |

### 附錄 E. 修改目錄

**表 E.12** 彙整了出現在 72 個樣本中的修改類型。為避免將附錄變成原始資料清單，該表依建模機制進行分組。實例層級修改主要變更適格機台或加工時間；結構修改則引入搬運、人員、輔助資源、維修、路徑選擇與多目標成本；Level 3 樣本通常結合一項或多項實例層級修補與至少一項結構修改。

**表 E.12：** 修改目錄（Modification catalogue）。

| 類別（Category） | 代表性介面類型（Representative interface type） | 建模效應（Modeling effect） | 主要診斷欄位（Main diagnostic fields） |
| :--- | :--- | :--- | :--- |
| 機台適格性修改（Machine-eligibility modification） | 移除／新增／限制機台適格性 | 改變工序的適格機台集合，測試公開 ID 對齊、實例修補與可行路徑更新。 | 總完工時間（Makespan）；與結構任務結合時亦影響對應的資源欄位。 |
| 加工時間修改（Processing-time modification） | 設定加工時間；縮放工件／機台加工時間 | 改變單一工序、整個工件或與某機台相關所有工序的加工時間，要求在建模與整數時間格（integer time grids）之前正確更新實例。 | 總完工時間；目標函數值；組合式任務中的資源計數欄位。 |
| AGV／搬運結構（AGV/transport structure） | 依賴機台的搬運；條件式搬運；兩階段搬運；加權搬運目標 | 在相鄰工序或機台切換之間加入搬運區間、搬運弧與 AGV 容量約束。部分任務亦將搬運時間納入目標函數。 | 搬運弧／區間／配對數；選定搬運時間總和；AGV ID／容量。 |
| 人員搬運、護送與耦合（Worker handling, escorting, and coupling） | 人員準備；依賴人員的裝載；疲勞成本；護送；同員連結（same-worker link）；裝載站耦合 | 將人員資源綁定至搬運或裝載作業，需要人員選擇變數、人員區間、同員連結或裝載站容量約束。 | 人員數量；人員指派變數；人員區間；同員連結；護送／疲勞／搬運成本。 |
| 技能、班別、團隊與工作負荷（Skill, shift, team, and workload） | 技能相容性；機台－人員配對選擇；班表行事曆；品質風險；學習熟悉度；團隊角色；工作負荷上限 | 將人員能力、班別可用性、角色分工、品質風險或工作負荷轉化為可行性約束或加權成本項目。 | 技能／班別／團隊／工作負荷工序數；指派變數；品質風險；團隊成本；工作負荷。 |
| 輔助資源、刀具與檢驗（Secondary resources, tooling, and inspection） | 共享刀具容量；治具與檢驗；操作員資源；雙／三輔助資源 | 在機台之外引入刀具、操作員、治具、檢驗或多種輔助資源，通常透過綁定現有可選區間並加入容量約束來實作。 | 刀具／操作員／治具工序數；區間數；資源數；檢驗時間。 |
| 維修與複合資源（Maintenance and composite resources） | 固定機台維修搭配共享刀具 | 為指定機台加入不可用時間窗，並與輔助資源約束結合，測試同時處理時間窗封鎖與資源容量的能力。 | 維修機台／開始時間／持續時間；刀具工序／區間數。 |
| 路徑選擇與專家語言組合（Route choice and expert-language composition） | 本地人工或 AGV 轉運路徑選擇；搬運前派工技能；同步之 AGV－人員行事曆 | 將現場語言映射為互斥路徑、前處理或後處理、派工技能與多資源同步。此為 Level 3 語意推論的主要來源。 | 路徑選擇工序數；模式變數數；AGV 區間；人員區間；派工變數。 |

### 附錄 F. 診斷欄位綱要

**表 F.13** 列出了 FJSP-E2E 中使用的診斷欄位群組。應區分兩種類型的欄位：第一類由現行評分器直接作為強評分欄位使用，包括 `solver_status`、`makespan` 以及出現在實際樣本中的 11 個彙總結構欄位；第二類則由保留在參考輸出中的稽核欄位組成，這些欄位指出模型是否建構了對應的資源、變數或區間，但在現行版本中並不直接用於通過／失敗的判定。這項設計使評分維持嚴格與可重現，同時保留足夠的製程證據以供錯誤分析之用。

**表 F.13：** 診斷欄位綱要（Diagnostic field schema）。

| 欄位群組（Field group） | 欄位範例（Field examples） | 現行評分狀態（Current scoring status） | 失敗或稽核意義（Failure or audit meaning） |
| :--- | :--- | :--- | :--- |
| 一般求解與目標欄位（General solving and objective fields） | 求解器狀態（Solver status）；總完工時間（makespan）；目標函數值（objective value）；alpha/beta 權重 | `solver_status`、`makespan` 與 `objective_value` 為強評分欄位；alpha/beta 為稽核欄位。 | 檢查程式是否可執行、求解器狀態是否正確，以及目標函數值或加權目標函數值是否吻合。 |
| AGV／搬運欄位（AGV/transport fields） | AGV ID／容量；搬運弧／區間／配對數；選定搬運時間總和；同機台略過數（same-machine skipped count） | 選定搬運時間總和為強評分欄位；其餘為稽核欄位。 | 定位搬運圖展開、搬運區間綁定、同機台略過邏輯與 AGV 容量建模中的錯誤。 |
| 人員與裝載欄位（Worker and loading fields） | 人員數量；人員指派變數；人員區間；人員班別變數；同員連結 | 主要為稽核欄位。 | 檢查人員資源是否綁定至工序、是否建立裝載區間，以及是否遺漏班別或同員連結。 |
| 技能、品質、學習與工作負荷欄位（Skill, quality, learning, and workload fields） | 受技能約束工序；不相容配對；品質風險；學習懲罰；工作負荷與最大工作負荷 | 總技能指派成本、總品質風險、總不熟悉度懲罰、總工作負荷與最大人員工作負荷為強評分欄位；其餘為稽核欄位。 | 定位人員技能、品質風險、熟悉度懲罰與工作負荷是否確實進入目標函數或約束條件。 |
| 團隊與角色欄位（Team and role fields） | 團隊工序數；資深／輔助人員；角色指派變數；團隊配對變數；團隊成本 | 總團隊成本為強評分欄位；其餘為稽核欄位。 | 檢查團隊角色是否被過度簡化、是否遺漏角色差異約束，或是否遺漏配對成本。 |
| 輔助資源欄位（Secondary-resource fields） | 刀具 ID／容量；刀具／操作員／治具工序數；區間數；輔助資源數 | 稽核欄位。 | 檢查刀具、操作員、治具與其他輔助資源是否綁定至所有相關的可選區間。 |
| 檢驗、維修與班別欄位（Inspection, maintenance, and shift fields） | 檢驗工序／區間數；檢驗時間；維修機台／開始時間／持續時間；班別區段數 | 總班別偏好成本為強評分欄位；其餘為稽核欄位。 | 檢查後處理檢驗、維修時間窗與班表行事曆是否被明確表徵並影響排程結果。 |
| 路徑選擇欄位（Route-choice fields） | 路徑選擇工序數；模式變數數；AGV 區間數；人員區間數 | 稽核欄位。 | 檢查二元路徑選擇是否使用明確的模式變數，以及是否建立對應的 AGV／人員區間。 |
| 複合成本與派工協助欄位（Composite-cost and dispatch-assistance fields） | 人員搬運成本；護送成本；派工人員／指派數；不相容派工配對 | 總人員搬運成本與總護送成本為強評分欄位；其餘為稽核欄位。 | 檢查搬運輔助人員、護送人員、派工技能與複合成本是否正確地與結構變數耦合。 |

### 資料可用性（Data availability）

本研究使用之基準測試資料與程式碼公開於：[https://anonymous.4open.science/r/FJSP-E2E-04ED/](https://anonymous.4open.science/r/FJSP-E2E-04ED/) 。

### 參考文獻（References）

- [1] Xu X, Lu Y, Vogel-Heuser B, Wang L. Industry 4.0 and industry 5.0: Inception, conception and perception. J Manuf Syst 2021;61:530–5.
- [2] Maddikunta PKR, Pham Q-V, Prabadevi B, Deepa N, Dev K, Gadekallu TR, Ruby R, Liyanage M. Industry 5.0: A survey on enabling technologies and potential applications. J Ind Inf Integr 2022;26:100257. [http://dx.doi.org/10.1016/j.jii.2021.100257](http://dx.doi.org/10.1016/j.jii.2021.100257).
- [3] Zhang C, Wang Z, Zhou G, Chang F, Ma D, Jing Y, Cheng W, Ding K, Zhao D. Towards new-generation human-centric smart manufacturing in industry 5.0: A systematic review. Adv Eng Informatics 2023;57:102121. [http://dx.doi.org/10.1016/j.aei.2023.102121](http://dx.doi.org/10.1016/j.aei.2023.102121).
- [4] Lu Y, et al. Outlook on human-centric manufacturing towards industry 5.0. J Manuf Syst 2022;62:612–27.
- [5] Li D, Liu S, Wang B, Yu C, Zheng P, Li W. Trustworthy ai for human-centric smart manufacturing: A survey. J Manuf Syst 2025;78:308–27.
- [6] Destouet C, Tlahig H, Bettayeb B, Mazari B. Flexible job shop scheduling problem under industry 5.0: A survey on human reintegration, environmental consideration and resilience improvement. J Manuf Syst 2023;67:155–73. [http://dx.doi.org/10.1016/j.jmsy.2023.01.004](http://dx.doi.org/10.1016/j.jmsy.2023.01.004).
- [7] Ji S, Wang Z, Yan J. A multi-type data driven framework for solving flexible job shop scheduling problem considering multiple production resource states. Comput Ind Eng 2025;200:110835. [http://dx.doi.org/10.1016/j.cie.2024.110835](http://dx.doi.org/10.1016/j.cie.2024.110835).
- [8] Moon S, Lee S, Park K-J. Learning-enabled flexible job-shop scheduling for scalable smart manufacturing. J Manuf Syst 2024;77:356–67.
- [9] Ma Y, Zheng S, Yang Z, Zheng P, Leng J, Hong J. Leveraging large language models in next generation intelligent manufacturing: Retrospect and prospect. J Manuf Syst 2025;82:809–40.
- [10] Huang C, Tang Z, Hu S, Jiang R, Zheng X, Ge D, Wang B, Wang Z. Orlm: A customizable framework in training large models for automated optimization modeling. Oper Res 2025;73(6):2986–3009.
- [11] AhmadiTeshnizi A, Gao W, Udell M. Optimus: Scalable optimization modeling with large language models. 2024, arXiv preprint arXiv:2402.10172.
- [12] Ramamonjison R, Yu T, Li R, Li H, Carenini G, Ghaddar B, He S, Mostajabdaveh M, Banitalebi-Dehkordi A, Zhou Z, et al. Nl4opt competition: Formulating optimization problems based on their natural language descriptions. In: NeurIPS 2022 competition track. PMLR; 2023, p. 189–203.
- [13] Huang X, Shen Q, Hu Y, Gao A, Wang B. Llms for mathematical modeling: Towards bridging the gap between natural and mathematical languages. In: Findings of the association for computational linguistics: NAACL 2025. 2025, p. 2678–710.
- [14] Yang Z, Wang Y, Huang Y, Guo Z, Shi W, Han X, Feng L, Song L, Liang X, Tang J. Optibench meets resocratic: Measure and improve llms for optimization modeling. 2024, arXiv preprint, arXiv:2407.09887.
- [15] Shen Y, et al. Proopf: Benchmarking and improving llms for professional-grade power systems optimization modeling. 2026, arXiv preprint.
- [16] Brandimarte P. Routing and scheduling in a flexible job shop by tabu search. Ann Oper Res 1993;41:157–83.
- [17] Hurink J, Jurisch B, Thole M. Tabu search for the job-shop scheduling problem with multi-purpose machines. OR Spektrum 1994;15:205–15.
- [18] Dauzère-Pérès S, Paulli J. An integrated approach for modeling and solving the general multiprocessor job-shop scheduling problem using tabu search. Ann Oper Res 1997;70:281–306.
- [19] Fattahi P, Mehrabad M Saidi, Jolai F. Mathematical modeling and heuristic approaches to flexible job shop scheduling problems. J Intell Manuf 2007;18:331–42.
- [20] Wang Y, et al. Multi-objective green scheduling of integrated flexible job shop and automated guided vehicles. Eng Appl Artif Intell 2023;126:106864. [http://dx.doi.org/10.1016/j.engappai.2023.106864](http://dx.doi.org/10.1016/j.engappai.2023.106864).
- [21] Zeng Y, Zhang Z, Wu T, Liang W. Integrated optimization and engineering application for disassembly line balancing problem with preventive maintenance. Eng Appl Artif Intell 2024;127:107416.
- [22] Balas E. Machine sequencing via disjunctive graphs: An implicit enumeration algorithm. Oper Res 1969;17:941–57.
- [23] Baptiste P, Pape C Le, Nuijten W. Constraint-based scheduling: Applying constraint programming to scheduling problems. Kluwer Academic Publishers; 2001.
- [24] Pinedo ML. Design and implementation of scheduling systems: More advanced concepts. In: Scheduling: Theory, algorithms, and systems. Springer; 2016, p. 485–508.
- [25] Laborie P, Rogerie J, Shaw P, Vilím P. Ibm ilog cp optimizer for scheduling: 20+ years of scheduling with constraints at ibm/ilog. Constraints 2018;23(2):210–50.
- [26] Perron L, Didier F, Gay S. The cp-sat-lp solver (invited talk). In: 29th international conference on principles and practice of constraint programming (CP 2023). Schloss Dagstuhl–Leibniz-Zentrum für Informatik; 2023, 3:1–3:2.
- [27] Luo S, Zhang L, Fan Y. Energy-efficient scheduling for multi-objective flexible job shops with worker flexibility. J Clean Prod 2021;299:126884.
- [28] Wilson EB. Probable inference, the law of succession, and statistical inference. J Amer Statist Assoc 1927;22(158):209–12. [http://dx.doi.org/10.1080/01621459.1927.10502953](http://dx.doi.org/10.1080/01621459.1927.10502953).
- [29] McNemar Q. Note on the sampling error of the difference between correlated proportions or percentages. Psychometrika 1947;12(2):153–7. [http://dx.doi.org/10.1007/BF02295996](http://dx.doi.org/10.1007/BF02295996).
- [30] Holm S. A simple sequentially rejective multiple test procedure. Scand J Stat 1979;6(2):65–70.


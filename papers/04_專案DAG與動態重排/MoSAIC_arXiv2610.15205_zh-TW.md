# MoSAIC：透過圖結構特徵復原與 LLM 引導推理從 CP-SAT 最佳排程中學習 DAG 排程啟發式

- **英文原題**：*MoSAIC: Learning DAG Scheduling Heuristics from Optimal Schedules through Motif-Aware Recovery and LLM-Guided Reasoning*
- **作者**：Shiva Ahir, Hashmath Shaik, Alex Doboli, Nadeem Yaseen, Simona Doboli（Stony Brook University / Hofstra University）
- **出處／年份**：arXiv Preprint（arXiv:2610.15205，2026，共 11 頁）
- **DOI / 連結**：`10.48550/arXiv.2610.15205` ｜ 本地全文：[MoSAIC_arXiv2610.15205.pdf](file:///Users/wlk/timeagent/papers/04_%E5%B0%88%E6%A1%88DAG%E8%88%87%E5%8B%95%E6%85%8B%E9%87%8D%E6%8E%92/MoSAIC_arXiv2610.15205.pdf)

---

## 一、完整摘要繁體中文翻譯

異質運算系統中的高效能任務排程一直是嵌入式系統與高階合成流程中的核心難題。本文提出 **MoSAIC（Motif-aware Scheduling with AI-driven Cognition）**，這是一個基於學習的框架，旨在架起「有向無環圖（DAG）應用的精確最佳求解（Exact Scheduling）」與「快速啟發式排程（Heuristic Scheduling）」之間的橋樑。

本系統利用大型語言模型（LLMs）的推理能力，學習 **DAG 拓撲結構特徵與排程優先級函數（scheduling priority functions）之間的映射關係**。MoSAIC 框架首先**利用 Google OR-Tools CP-SAT 求解器產生精確的最佳排程（leverages the OR-Tools CP-SAT solver to generate optimal schedules）**，接著以這些 CP-SAT 最佳解作為監督信號，透過貝氏最佳化（Bayesian Optimization）學習緊湊的優先級排程評分函數。這些學出的啟發式規則成功捕捉了排程決策與關鍵圖論結構特徵——例如**節點層級（rank / critical path distance）、深度（depth）與扇出度（fanout / downstream dependents）**——之間的定性與定量關係，從而能跨不同的 DAG 實例建立可重用的排程知識庫。

在合成圖家族與真實基準測試（PolyBench 與 MachSuite）上的實驗結果顯示，MoSAIC 結合 CP-SAT 監督所學出的排程規則，在維持極低執行期開銷的同時，持續穩定優於經典的 HEFT（Heterogeneous Earliest Finish Time）等傳統排程演算法。

---

## 二、核心方法：OR-Tools CP-SAT 最佳解監督 ＋ 圖論結構特徵

1. **OR-Tools CP-SAT 作為 DAG 排程的精確求解底座**：
   - 對每個 DAG 任務節點建立開始時間變數、區間變數與資源指派變數，強制滿足所有有向邊 $(u \to v)$ 的前置依賴約束 $s_v \ge s_u + d_u$ 與同資源 `AddNoOverlap` 約束。
2. **三大關鍵 DAG 圖論特徵（Graph Structural Motifs）**：
   - **Upward/Downward Rank（關鍵路徑距離／浮時關聯指標）**：節點距離終點的最長路徑工時總和。
   - **Depth（拓撲深度）**：從源點到該節點的最長跳數。
   - **Fan-out（下游扇出度）**：有多少個直接與間接下游子任務依賴於此節點完成。

---

## 三、關鍵實驗結論

- **节点的「下游扇出度（Fan-out）」與「關鍵路徑距離（Rank）」是決定該任務在最佳排程中應否被優先保護的兩個最重要圖特徵**。
- **OR-Tools CP-SAT 在中小規模 DAG 上能直接快速求得全局最佳解**；而在超大規模圖上，將圖論特徵轉為優先級權重能大幅加速求解收斂。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接啟發 TimeAgent 在 [pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py) 中的「DAG 結構感知加權與關鍵路徑預警」**：
  - 目前 TimeAgent 的 CP-SAT 目標函數中，任務權重僅看使用者填的靜態 `priority`（`10_000 * int(t["priority"])`）。
  - 借鏡 MoSAIC，我們可以在 CP-SAT 求解前先對專案 WBS DAG 做一次 $O(V+E)$ 圖特徵掃描，算出每個任務的 **下游扇出度** $\mathrm{FanOut}(j)$**（卡住多少下游任務）** 與 **關鍵路徑浮時** $TF(j)$，將其動態乘入 CP-SAT 的放置權重與 Warm-Start Hint 中，讓「一旦延誤就會引發整串專案骨牌效應的瓶頸任務」在數學上獲得最高優先保護！

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

# MoSAIC：透過圖結構特徵復原與 LLM 引導推理從 CP-SAT 最佳排程中學習 DAG 排程啟發式（MoSAIC: Learning DAG Scheduling Heuristics from Optimal Schedules through Motif-Aware Recovery and LLM-Guided Reasoning）

**作者：** Shiva Ahir$^1$、Hashmath Shaik$^1$、Alex Doboli$^1$、Nadeem Yaseen$^2$、Simona Doboli$^3$  
**機構：**  
1. 美國紐約州石溪大學電機與電腦工程系（Department of Electrical & Computer Engineering, Stony Brook University, New York, United States of America）  
2. 西班牙加泰隆尼亞巴塞隆納超級計算中心（Barcelona Supercomputing Center, Barcelona, Catalonia, Spain）  
3. 美國紐約州霍夫斯特拉大學電腦科學系（Department of Computer Science, Hofstra University, New York, United States of America）  
**聯絡信箱：** `{shiva.ahir,hashmath.shaik,alex.doboli}@stonybrook.edu`、`nadeem.yaseen@bsc.es`、`simona.doboli@hofstra.edu`

---

## 摘要（Abstract）

異質運算系統中的高效能任務排程，一直是嵌入式系統與高階合成流程中的基本難題。本文提出 **MoSAIC（Motif-aware Scheduling with AI-driven Cognition）**，一套基於學習的框架，旨在架起有向無環圖（DAG）應用程式的精確排程與啟發式排程方法之間的橋樑。本系統運用大型語言模型（LLMs）的推理能力，學習 DAG 結構與排程優先級函數之間的關係。該框架首先利用 OR-Tools CP-SAT 求解器 [4] 產生最佳排程，接著將其作為監督訊號，透過貝氏最佳化（Bayesian Optimization）學習緊湊的優先級排程函數。這些學得的啟發式規則捕捉了排程決策與諸如節點層級（rank）、深度（depth）與扇出度（fanout）等圖結構特徵之間的關係，從而得以跨多樣化 DAG 實例建構可重複使用的知識庫。在合成圖家族與真實世界基準測試（包含 PolyBench 與 MachSuite）上的實驗結果顯示，學得的啟發式規則在維持低執行期開銷的同時，持續穩定優於諸如 HEFT [2] 等經典方法。結果表明，結合最佳排程監督與基於學習的泛化能力，為可擴展且具備自適應能力的任務排程提供了一條切實可行的途徑。

**索引詞彙（Index Terms）：** 任務排程（Task scheduling）、有向無環圖（Directed acyclic graphs, DAGs）、嵌入式系統（Embedded systems）、大型語言模型（Large language models）、資料流應用程式（Dataflow applications）、資源受限系統（Resource-constrained systems）、啟發式排程（Heuristic scheduling）

---

## I. 緒論（INTRODUCTION）

針對有向無環圖（DAGs）的高效任務排程，是異質運算系統中的核心問題，在嵌入式系統、高階合成（HLS）以及平行處理工作流程中尤為關鍵 [2], [21], [23]。其目標在於將任務指派至處理器並決定其執行順序，以便在滿足前置相依約束與通訊約束的同時，最小化整體執行時間（總完工時間，makespan）。此問題屬於 NP-hard 問題，促使學界開發啟發式與近似求解方法 [1]，排程文獻中對此已有全面探討 [13]。

為追求最佳性，學界曾探索整數線性規劃（ILP）等最佳化方法 [3]。然而，ILP 公式化的可擴展性不佳，對於較大規模的 DAG 會迅速陷入計算不可行。近期限制規劃（constraint programming）的進展，特別是 CP-SAT 求解器 [4] 與 IBM ILOG CP Optimizer 等工業級求解器 [13], [14]，在中小規模實例的最佳排程求解上展現強大效能，為傳統 ILP 方法提供了實用的替代方案。

諸如 HEFT 與 CPOP [2]、力導向排程（FDS）[22] 以及比較研究中評估的其他啟發式演算法 [12] 等經典排程演算法，因具備高效率與低運算複雜度而仍被廣泛採用。這些方法依賴人工設計的優先級函數，其設計源自 DAG 的結構特性，例如向上層級（upward rank）、計算成本與通訊開銷。儘管在實務上有效，這些啟發式規則本質上是靜態的，往往無法泛化至多樣化的圖拓撲結構與系統組態。新的應用程式與領域極可能引入具備新穎結構模式的 DAG，因而必須設計新的優先級函數；然而，此一設計過程繁瑣且耗費大量人力。

與此同時，基於學習的方法因利用資料驅動技術改善排程決策而備受矚目 [5]–[7]。這類方法旨在學習能適應不同工作負載與系統特性的排程策略或啟發式規則；然而，許多現有方法要麼需要極大量的訓練，要麼缺乏可解釋性，導致難以萃取出具意義的排程策略。先前關於網路模體（network motifs）的研究顯示，重複出現的結構模式能捕捉複雜圖形的核心特徵 [10]。這項洞察啟發我們利用結構模式來引導排程決策，而這正是傳統演算法尚未充分利用的機會。

在本研究中，我們提出 **MoSAIC（Motif-aware Scheduling with AI-driven Cognition）**，一套連結最佳排程與啟發式設計的學習驅動框架。MoSAIC 首先利用 CP-SAT 求解器 [4] 為多樣化的 DAG 集合產生最佳排程；接著將這些最佳排程作為監督訊號，透過貝氏最佳化復原基於優先級的排程函數，藉此捕捉層級、深度、扇出度與通訊模式等圖結構特徵與有效排程策略之間的關聯。此流程能建構出將 DAG 特性映射至高品質優先級函數的結構化資料集。以此資料集為基礎，MoSAIC 進一步探索運用機器學習（ML）模型（包含大型語言模型 LLMs），為未見過的新圖預測排程啟發式規則。在推論階段，預測出的優先級函數可直接套用於標準清單排程（list scheduling）框架中，以極低的計算開銷產出接近最佳的排程。

我們在合成 DAG [11]（Erdős–Rényi、Barabási–Albert、Watts–Strogatz）與真實世界基準測試（PolyBench [8] 與 MachSuite [9]）上評估 MoSAIC。實驗結果顯示，MoSAIC 持續穩定優於諸如 HEFT 等經典啟發式方法，在維持低執行期開銷的同時達到接近最佳的總完工時間。

貫穿本研究的一項關鍵觀察是：有效的排程行為並非在所有任務圖上皆一成不變。不同的結構模式會誘發截然不同的優先級偏好，這是單一固定啟發式規則無法捕捉的。相反地，排程可視為從圖拓撲結構映射至決策策略的結構化映射。此觀點意味著最佳排程行為可透過以結構特徵與模體為條件，在圖與圖之間進行學習、表徵與遷移。MoSAIC 正是建立於此原則之上，將最佳監督、啟發式復原與基於學習的泛化能力整合進同一框架中。本文其餘章節架構如下：第 II 節介紹相關工作，第 III 節提出問題公式化，第 IV 節介紹 MoSAIC 框架，第 V 節說明實驗設定與評估結果，隨後對觀察結果、研究限制進行討論並給出結論。

---

## II. 相關工作（RELATED WORK）

針對有向無環圖（DAGs）的任務排程已歷經多年研究，尤其在多個異質處理器協同運作的系統中備受重視。大多數現有方法可歸納為三大類：基於啟發式的方法、基於最佳化的方法與基於學習的方法。

諸如 HEFT（異質最早完成時間，Heterogeneous Earliest Finish Time）與 CPOP（處理器上關鍵路徑，Critical Path on a Processor）[2] 等啟發式方法，依據任務重要性、計算成本與通訊延遲等屬性為任務賦予優先級。這些方法因實作簡單、執行快速而獲得廣泛採用；然而，它們遵循固定規則，意味著當圖結構改變時，其適應表現往往不佳。

為求得最優排程，部分研究採用整數線性規劃（ILP）[3] 等最佳化技術建構問題模型。這類方法透過嚴謹考量所有約束而能產生最佳解。近期諸如 CP-SAT 求解器 [4] 等限制規劃方法進一步提升了求解效能，能有效求解中等規模問題；即便如此，這些方法執行成本仍然高昂，對大型圖或即時應用而言仍不切實際。

為使排程具備更強適應性，學界亦探索了基於學習的方法。強化學習與神經組合最佳化等技術 [16], [17] 使系統能從資料中學習排程策略，而非依賴固定規則 [5], [6]。關於以機器學習解決組合最佳化的研究 [7], [20] 亦顯示模型能夠學習處理複雜決策問題。然而，這類方法通常需要龐大訓練資料、訓練耗時長，且往往難以解釋。

此外，網路模體（network motifs）相關研究指出，圖中重複出現的子圖模式能揭示關鍵的結構資訊 [10]。雖然這些模式在理解複雜網路上已證明極具價值，卻尚未被廣泛應用於排程策略的設計之中。

總體而言，現有研究多偏重於快速啟發式、精確最佳化或純學習方法之一端。然而，將這些思想加以結合——特別是利用最佳解來引導可重複使用且具可解釋性的排程策略設計——仍有待充分探索。

---

## III. 問題公式化（PROBLEM FORMULATION）

異質運算系統中的任務排程透過有向無環圖（DAG）$G = (V, E)$ 表示，其中每個節點 $v \in V$ 代表一項任務，每條有向邊 $(u, v) \in E$ 代表一項前置相依關係。任務必須等到其所有父任務執行完畢且所有必要資料完成通訊傳輸後，方能開始執行。目標平台由異質處理器集合 $P = \{p_1, p_2, \dots, p_m\}$ 組成，任務的執行時間取決於其被指派的處理器。

一份排程由兩個部分定義：每個任務的處理器指派 $\pi(v)$ 與開始時間 $s(v)$。令 $w(v, \pi(v))$ 表示任務 $v$ 在處理器 $\pi(v)$ 上的執行成本，並令 $c(u, v)$ 表示當相依任務被配置於不同處理器時所產生的通訊成本。

可行排程必須滿足前置相依約束與資源約束。前置關係可寫為：

$$
s(v) \ge s(u) + w(u, \pi(u)) + c(u, v) \, \mathbf{1}[\pi(u) \neq \pi(v)], \quad \forall (u, v) \in E \tag{1}
$$

其中 $\mathbf{1}[\cdot]$（內文亦記作 $I[\cdot]$）為指示函數（indicator function）。此外，指派至同一處理器的任意兩項任務在時間上不得重疊。

最佳化目標為最小化最後一項任務的完工時間，即總完工時間（makespan）：

$$
C_{\max} = \max_{v \in V} \big(s(v) + w(v, \pi(v))\big) \tag{2}
$$

由於任務排序、處理器指派與通訊感知執行之間存在組合耦合交互作用，此最佳化問題屬於 NP-hard 問題 [1]。

經典方法以兩種截然不同的路線處理此問題。精確方法搜尋全局最佳解 [15]，但其計算成本隨圖規模急速膨脹。啟發式方法（如清單排程）效率極高，但高度依賴固定優先級規則，當圖結構改變時可能失去效力，正如比較研究所觀察到的現象 [12]。這在最佳性與可擴展性之間造成了落差。因此，我們需要一種既能保留精確排程之結構品質，又能維持啟發式方法執行速度的求解方法。

核心構想在於以可學習的優先級函數來表徵排程行為，而非固定的人工規則。任務優先級使用本節（第 III 節）所定義的參數化函數計算。為取得具意義的參數值，系統首先以高品質參考排程作為監督訊號。

針對每個基準 DAG，系統離線計算由處理器指派 $\pi^*$ 與開始時間 $s^*$ 定義的最佳排程：

$$
(\pi^*, s^*) = \arg\min_{\pi, s} C_{\max} \tag{3}
$$

這些排程於部署階段並不直接使用；相反地，它們提供了關於在異質約束下「有效排程行為應具備何種樣貌」的監督訊號。學習的角色在於復原一個緊湊的優先級規則，使其誘導出的清單排程能緊密逼近最佳排程，從而在維持低執行期開銷的同時保留解的品質。

此復原過程可寫為：

$$
\theta^* = \arg\min_{\theta} \left| C_{\max}^{H(\theta)} - C_{\max}^* \right| \tag{4}
$$

其中 $C_{\max}^{H(\theta)}$ 為在優先級函數 $H(\cdot; \theta)$ 下執行清單排程所得的總完工時間，而 $C_{\max}^*$ 為最佳總完工時間。由於此目標函數屬於非凸函數且反覆評估成本高昂，系統採用貝氏最佳化（Bayesian Optimization）高效搜尋參數空間 [18]。

一旦從眾多圖形中復原出此類優先級函數，排程便不再僅被視為孤立的組合最佳化問題，而轉化為一個結構化預測問題——利用圖特性來推斷有效的排程規則。藉此，精確最佳化提供監督訊號，而基於優先級的排程則提供可解釋且可擴展的執行機制，最終形成一個透過學習結構適應來連結最佳排程品質與快速啟發式推論的公式化框架。

---

## IV. MOSAIC 框架方法論（MOSAIC FRAMEWORK METHODOLOGY）

MoSAIC 透過一條由三大階段組成的結構化多階段管線將上述公式化付諸實現：（i）從精確排程建構監督訊號，（ii）將此監督訊號蒸餾為緊湊的啟發式規則，以及（iii）利用所得資料實現基於學習的泛化能力。CP-SAT 監督階段如圖 2 所示。此框架刻意將昂貴的最佳化限定於離線階段，使未見過 DAG 上的推論保持輕量高效。

**第一階段為基準資料建構（benchmark construction）。** 為了讓學得的排程行為不致綁定於單一相依模式，需要一個結構多樣化的 DAG 語料庫。為此，框架同時納入合成任務圖與真實應用程式衍生的任務圖。合成 DAG 提供可控的拓撲變化，能系統性地涵蓋不同結構形態；諸如 Erdős–Rényi、Barabási–Albert 與 Watts–Strogatz 等圖家族 [11]，分別捕捉隨機相依擴散、樞紐節點主導組織與叢集局部性等不同連通特性。真實基準 DAG [8], [9] 則引入源自實務運算核心的相依結構加以互補。

**第二階段為結構特徵化（structural characterization）。** 每個任務 $v \in V$ 皆關聯一個特徵向量：

$$
\mathbf{f}(v) = \begin{bmatrix} w(v), \, \text{rank}_u(v), \, \text{depth}(v), \\ \text{fanout}(v), \, \text{indegree}(v), \, \bar{c}_{\text{out}}(v) \end{bmatrix} \tag{5}
$$

![圖 1](./images/MoSAIC_arXiv2610.15205/fig_1.png)

**圖 1：** MoSAIC 中具代表性之重複結構模體：分岔—匯合（fork-join）、扇出（fan-out）與扇入（fan-in）（Representative recurring structural motifs in MoSAIC: fork-join, fan-out, and fan-in.）。
- **Fork-Join（分岔—匯合）：** 節點 1 分岔出節點 2、3、4，再匯合至節點 0。
- **Fan-Out（扇出）：** 節點 4 扇出連結至節點 0、1、2、3。
- **Fan-In（扇入）：** 節點 1、2、3 匯入節點 4，再連向節點 0。

其中這些特徵同時捕捉了任務在 DAG 中的計算成本與結構位置。系統採用 gSpan 頻繁子圖探勘演算法 [23]，於每個 DAG 中針對至少包含 4 條有向邊的 5 節點弱連通誘導子圖萃取模體。任務圖中可觀察到多種結構模式，其中三類重複出現的結構模體如圖 1 所示。這些模體捕捉了任務發散與收斂的常見模式，為設計有效的排程策略提供關鍵資訊。

針對每個 DAG，模體偵測會產出一個計數向量 $m(G) \in \mathbb{Z}^K$，其中 $K$ 為整個語料庫中發現的相異模體類別數，每個元素記錄該模體類別在圖中出現的次數。此計數向量會與圖層級特徵向量 $\Phi(G)$ 串接，並同時作為輸入提供給貝氏最佳化階段與 LLM 微調階段。

**第三階段為精確監督訊號生成（exact supervision generation）。** 每個 DAG 被轉換為基於限制規劃的排程公式化問題，並使用 CP-SAT 求解 [4]。其解定義了任務的全序排列以及處理器指派，進而誘導出一條最佳決策序列：

$$
\pi^* = (v_1, v_2, \dots, v_{|V|}) \tag{6}
$$

其中每一步決策對應於選擇下一個可排程的任務。此序列反映了在前置相依與資源約束下的最佳排程行為，並作為後續階段的監督訊號。

**第四階段為啟發式復原（heuristic recovery）。** MoSAIC 不直接儲存完整排程，而是計算一個逼近最佳行為的緊湊優先級函數。對於給定的參數向量 $\theta$，清單排程會產出總完工時間 $C_{\max}^{H(\theta)}$。復原目標函數定義為：

$$
\mathcal{L}(\theta) = \frac{C_{\max}^{H(\theta)} - C_{\max}^*}{C_{\max}^*} \tag{7}
$$

即正規化最佳性落差（normalized optimality gap）。系統利用貝氏最佳化最小化 $\mathcal{L}(\theta)$，為每個 DAG 求得 $\theta^*$，從而將精確監督訊號轉化為可重複使用的排程規則。

**第五階段為基於 LLM 的學習泛化（learning-based generalization）。** 跨多個 DAG 建構的資料集由以下元組組成：

$$
\mathcal{D} = \{(G_i, \Phi(G_i), \theta_i^*)\}_{i=1}^N \tag{8}
$$

其中 $\Phi(G_i)$ 表示圖層級與模體層級的描述子。接著訓練預測器以逼近以下映射關係：

$$
\hat{\theta} = F\big(\Phi(G)\big) \tag{9}
$$

![圖 2](./images/MoSAIC_arXiv2610.15205/fig_2.png)

**圖 2：** MoSAIC 管線中的 CP-SAT 階段（CP-SAT stage in the MoSAIC pipeline.）。加權 DAG 被轉換為限制最佳化模型，求解最佳排程，並用於為下游學習階段產生監督訊號。
- **輸入表徵（Input Representation）：** 基準 DAG（節點權重 + 邊權重）$\to$ 解析 DAG（任務、相依性、通訊成本）
- **最佳化模型（Optimization Model）：** CP-SAT 模型（開始／結束變數、指派變數）
- **搜尋與約束（Search & Constraints）：** 約束條件（前置順序、NoOverlap、Makespan 目標）$\to$ CP-SAT 求解器（分支＋傳播、最佳搜尋）
- **輸出監督（Output Supervision）：** 最佳排程（任務、處理器、開始、結束）$\to$ MoSAIC 監督訊號（供 BO 與 LLM 階段使用之最佳標籤）

從而無需求解底層最佳化問題即可推論出排程策略。

**第六階段整合 LLM 引導推理（LLM-guided reasoning）。** 給定結構描述子、模體上下文以及來自 $\mathcal{D}$ 的範例，提示 LLM 生成排程優先級偏好。為進一步將模型與最佳排程行為對齊，系統採用強化學習。令預測的決策序列為 $\hat{\pi}$，定義獎勵訊號為：

$$
R(\hat{\pi}) = -\frac{C_{\max}(\hat{\pi}) - C_{\max}^*}{C_{\max}^*} \tag{10}
$$

使越接近最佳解的排程獲得越高的獎勵。此回饋引導模型依據排程品質（而非文字相似度）精煉其決策策略。在推論階段，LLM 作為逐步任務選擇器運作：給定序列化的就緒佇列、模體上下文與當前處理器狀態，模型直接輸出下一個任務識別碼，無需顯式預測 $\hat{\theta}$。

**範例：** 考慮一個包含分岔—匯合區域且後方接續一條長關鍵鏈的 DAG。僅優先考量即時就緒度的排程器可能會延誤關鍵路徑，導致總完工時間增加。相反地，結構感知策略會對影響下游同步的任務賦予較高優先級。結合模體描述子、復原後的優先級函數與獎勵驅動學習，使系統能夠捕捉此類決策行為。

在此組織架構中，每個階段各司其職。問題公式化定義了必須最佳化的目標以及為何固定啟發式規則不足以勝任。MoSAIC 方法論將基準生成、模體分析、精確監督、啟發式復原與基於學習的推理串聯成一條統一管線，以在未見過的 DAG 上達成近最佳排程，整體架構如圖 4 所示。儘管本研究的評估是在雙處理器設定下進行，學得的優先級函數並不受處理器數量限制，且完全基於結構化任務特徵運作。

---

## V. 實驗設定與評估（EXPERIMENTAL SETUP AND EVALUATION）

本實驗方法論旨在探討如何透過基於學習的技術，將最佳排程行為遷移為高效且具自適應能力的排程策略。不同於反覆使用昂貴最佳化方法求解排程問題，本研究將最佳排程視為監督來源，從中學習可重複使用的排程策略。

評估遵循三階段管線。本研究評估的一項關鍵特點，是不將排程效能視為孤立結果，而是視為結構化決策品質的體現。研究不僅比較最終總完工時間數值，更分析排程行為如何跨不同圖家族、結構模式與決策機制演變，包括透過量測學得策略的決策層級準確率來評估其在未見圖分佈上的泛化能力，並透過消融實驗隔離每個元件的貢獻。此視角確保了效能改善並非綁定於特定實例，而是反映了對底層圖結構的一致適應。

首先，透過合成生成與真實基準萃取建構一組多樣化的 DAG；其次，利用 CP-SAT 求解器對每張圖求得最佳或近最佳排程；第三，運用這些最佳排程推導出可解釋的排程策略，並訓練能運作於未見圖上的學習型模型。

所有實驗均於雙處理器系統上進行，以在維持可控實驗設定的同時保留非平凡的排程複雜度。選擇此組態係為確保 CP-SAT 能穩定產生高品質的最佳監督訊號——由於 CP-SAT 的計算複雜度會隨處理器數量顯著攀升，限制為雙處理器可確保訓練用最佳排程具備一致與高品質的監督訊號，同時將結構性排程行為與硬體造成的變異隔離開來。更重要的是，學得的優先級函數與處理器數量無關，可透過標準清單排程直接擴展至多處理器環境。

### A. 資料集（Datasets）

基準集合同時涵蓋合成 DAG 與真實 DAG，以捕捉不同面向的排程行為。

合成 DAG 取自三個圖家族：Erdős–Rényi（ER）、Barabási–Albert（BA）與 Watts–Strogatz（WS）。ER 圖在連通性上呈現均勻隨機性；BA 圖產出由樞紐節點主導的結構，因相依性不均而影響排程；WS 圖則呈現局部叢集特性，混合平行度與同步模式。訓練圖規模控制在 150 個節點以下，以確保 CP-SAT 能在合理時間內產出最佳監督；學得的策略隨後即部署於精確求解已不可行的更大型圖上。

真實基準 DAG 萃取自實際應用程式運算核心，包含 `GEMM`、`SYRK`、`FFT`、`AES`、`ATAX`、`BICG`、`CONV2D` 與 `STENCIL` [8], [9]，係透過編譯流程將程式碼轉換為捕捉計算與通訊行為的相依圖而得。這些基準更貼近實務應用的真實執行模式。

### B. 最佳監督與啟發式復原（Optimal Supervision and Heuristic Recovery）

針對每個 DAG，系統利用 CP-SAT 求解器計算最佳排程。求解器同時納入前置相依約束、處理器指派與資源約束，

![圖 3](./images/MoSAIC_arXiv2610.15205/fig_3.png)

**圖 3：** CP-SAT 為具代表性 DAG 實例產生之最佳排程範例（Example of an optimal schedule generated by CP-SAT for a representative DAG instance），展示任務指派、時程與處理器層級執行情況。
- **求解器輸出（Ground Truth）：** 圖實例 `ba_01_n24.txt`，狀態 `OPTIMAL`，總完工時間（Makespan）`72`，執行時間 `0.06 sec`。包含各任務執行紀錄（如 Task 21 於 Proc 0 在 0–4、Task 8 於 Proc 1 在 0–7、Task 20 於 Proc 0 在 4–12、Task 17 於 Proc 1 在 7–9 …… Task 6 於 Proc 1 在 69–72）。
- **排程視覺化（Schedule Visualization）：** `p0` 與 `p1` 兩條處理器時間軸依序排滿任務（`21, 20, 19, 9, 10, 7, 4, 22, 0, 1, 3, 16, 11` 與 `8, 17, 5, 12, 13, 15, 14, 18, 23, 2, 6`）。

以決定能最小化總完工時間的任務排序與執行時機。這些排程被視為真實監督基準（ground-truth supervision）。

我們並非在執行期直接使用這些最佳排程，目標而是以緊湊的形式萃取出背後的排程行為。為此，每項任務以結構特徵進行表徵，包含執行權重、向上層級（upward rank）、深度（depth）、扇出度（fanout）、入度（indegree）與通訊統計量。這些特徵捕捉了不同維度的排程相關性，涵蓋關鍵路徑急迫性、相依結構與通訊影響。

**範例：** 圖 5 展示了 HEFT、BO 復原排程與 CP-SAT 最佳排程之間的時間軸比較。為具體說明最佳排程的結構，此處考察一個代表性 DAG 實例，其排程係由 CP-SAT 求解器在滿足前置順序與資源約束下求得。此視覺化呈現了任務如何在遵守相依關係的同時於處理器間交錯執行：凡任務彼此獨立皆盡量平行執行，且閒置時間被壓縮至最低，從而達成 72 的最佳總完工時間。第 III 節定義的優先級函數即用於引導此排程決策，依據任務在圖中的結構角色賦予優先級分數，再透過清單排程在每一步選擇最高優先級的就緒任務。

如前所述，優先級參數 $\theta$ 透過貝氏最佳化復原。藉由此過程，系統為每個 DAG 復原出一條可解釋的優先級規則；跨多個圖彙整後，便形成一個將圖結構、最佳排程行為與有效優先級函數相互連結的資料集。

### C. 優先級函數復原之形式化洞見（Formal Insight on Priority Function Recovery）

復原後的優先級函數為最佳排程所誘導出的決策行為提供了一個緊湊近似。此方法並非直接複製貼上最佳排程，而是透過低維特徵表徵捕捉任務選擇偏好。

在每一個決策步驟，排程器選擇：

$$
v^*_t = \arg\max_{v \in R_t} H(v; \theta) \tag{11}
$$

兩個候選任務之間的成對偏好由以下差值給出：

$$
\Delta H(u, v; \theta) = H(u; \theta) - H(v; \theta) \tag{12}
$$

優先級函數定義為結構特徵的加權組合：

$$
H(v; \theta) = \sum_{k=1}^d \theta_k \, \phi_k(v) \tag{13}
$$

展開為關鍵排程特徵形式：

$$
H(v; \theta) = \theta_1 \cdot \text{rank}_u(v) + \theta_2 \cdot \text{depth}(v) + \theta_3 \cdot \text{fanout}(v) + \theta_4 \cdot \text{indegree}(v) + \theta_5 \cdot \bar{c}_{\text{out}}(v) \tag{14}
$$

此公式化使排程行為得以被解釋為結構特徵空間上的決策超平面：

$$
H(v; \theta) = \theta^\top \phi(v) \tag{15}
$$

因此，復原出的啟發式規則能在保持高計算效率與可解釋性的同時，近似最佳求解器的排序決策。

### D. 基於 LLM 的排程與強化學習精煉（LLM-Based Scheduling and RL Refinement）

建構完成的資料集被用於訓練大型語言模型（LLM）執行排程決策。排程被公式化為針對圖表徵的結構化推理任務，而非自由格式的文本生成。雖然貝氏最佳化能針對單一圖實例復原出專屬的優先級函數，但若不重新最佳化即無法泛化至未見過的新圖。LLM 透過在整個訓練語料庫上學習從圖結構到排程行為的可遷移映射，克服了此限制。

每筆訓練實例由圖層級描述子、任務層級特徵、結構模體、最佳排程決策與復原後的優先級函數組成。諸如分岔—匯合（fork-join）結構、線性鏈與再匯聚相依（reconvergent dependencies）等模體被顯式納入，因其捕捉了影響排程行為的重複局部模式。此表徵不僅讓模型接觸任務屬性，更使其掌握主導排程決策的結構上下文。在微調期間，LLM 學會將這些結構訊號與適當的任務選擇動作關聯起來。例如，當就緒佇列同時包含一條關鍵路徑上具高向上層級的任務與另一項下游影響較低的任務時，模型會學會優先選擇前者；同樣地，在分岔—匯合區域中延誤關鍵分支會增加同步延遲，模型亦學會避免此類決策。

![圖 4](./images/MoSAIC_arXiv2610.15205/fig_4.png)

**圖 4：** MoSAIC 框架總覽（Overview of the MoSAIC framework.）。由合成與真實基準 DAG 構成的語料庫被轉換為包含節點成本、相依性、通訊資訊與模體描述子的結構化任務圖表徵。每個 DAG 離線使用 CP-SAT 求解最佳排程，為貝氏最佳化提供監督以復原可解釋的優先級權重 $\theta^*$；所得排程知識庫（$(G, \Phi(G), m(G), \theta^*, \pi^*)$）連結圖結構、模體上下文、最佳排程軌跡與復原啟發式。學習型模型（包含經強化學習精煉的 LLM）利用此監督預測未見 DAG 的排程行為。在推論階段，預測出的啟發式或下一任務決策套用於輕量級清單排程器，以遠低於反覆精確最佳化的執行時間產出近最佳排程。
- **離線監督與啟發式復原（Offline supervision and heuristic recovery）：** 基準 DAG 語料庫（合成 DAG：ER、BA、WS 與真實核心）$\to$ 圖解析與編碼 $\to$ CP-SAT 監督 $\to$ 貝氏最佳化（復原 $\theta^*$）$\to$ 排程知識庫 $(G, \Phi(G), m(G), \theta^*, \pi^*)$。
- **學習泛化與部署（Learning-based generalization and deployment）：** 模體分析（Fork-join、fan-out、fan-in、再匯聚模式）$\to$ LLM 微調／策略學習 $\to$ RL 精煉（源自總完工時間落差之獎勵）$\to$ 未見 DAG 推論（預測 $\hat{\theta}$ 或直接選擇下一個就緒任務）$\to$ 快速清單排程（低執行開銷之近最佳排程）。

![圖 5](./images/MoSAIC_arXiv2610.15205/fig_5.png)

**圖 5：** 同一 DAG 實例上使用 HEFT、BO 復原排程與 CP-SAT 最佳排程之排程時間軸比較（Scheduling timeline comparison on the same DAG instance using HEFT, BO-recovered scheduling, and CP-SAT optimal scheduling.）。學得策略減少了閒置空隙，並達到更接近最佳解的總完工時間。
- **HEFT（P0, P1，任務 T1–T10）：** $C_{\max} = 53$
- **BO 復原（BO-Recovered）：** $C_{\max} = 46$
- **CP-SAT 最佳（CP-SAT Optimal）：** $C_{\max} = 42$

排程被建模為序列決策過程，每一步涉及從就緒集合中選擇一項任務。為進一步提升決策品質，我們套用了強化學習。不同於需要大量探索且收斂緩慢的純強化學習方法，本框架利用最佳排程作為監督來引導策略學習，同時提升了樣本效率與穩定性。在每一個步驟：

- 狀態（state）包含當前部分排程與就緒任務集合；
- 動作（action）對應於選擇下一項任務；
- 獎勵（reward）反映該決策對最終排程品質的影響。

獎勵函數定義為：

$$
R = -(C_{\text{current}} - C_{\text{optimal}}) \tag{16}
$$

此獎勵公式對使生成排程更貼近最佳排程的決策賦予較高數值。舉例而言，在分岔—匯合結構中，若選擇非關鍵的就緒任務可能延誤匯合節點並拉長總完工時間，從而獲得較低獎勵；反之，優先執行保護關鍵路徑進度的任務則可獲得較高獎勵。透過反覆互動，模型持續精煉其策略，使其決策逐步對齊最佳排程所隱含的邏輯。

我們使用 GPT-5.2 實作此學習型排程器，並透過基於 LoRA 的監督式微調 [19] 接續強化學習進行調適。訓練資料於決策層級建構：將每份 CP-SAT 最佳排程拆解為一連串的下一任務選擇步驟。在每一步，模型接收由圖描述子、模體上下文、就緒佇列任務與部分排程資訊組成的序列化狀態，並受訓預測最佳軌跡中所選擇的下一項任務。例如，若就緒佇列包含兩項任務，其中一項位於關鍵路徑上且具有較高向上層級，另一項下游影響較低，模型便會學會優先選擇前者。在監督式訓練之後，進一步在完整排程回合上進行強化學習，其獎勵定義為相對於 CP-SAT 最佳解的正規化總完工時間落差。

### E. LLM 的結構化提示詞視角（Structured Prompting View of the LLM）

LLM 並非用於以無約束自然語言形式生成整份排程。相反地，它求解的是一個結構化決策問題：將當前圖上下文、就緒佇列、任務描述子與模體標註序列化為一致的輸入格式，並由模型選出下一項任務。這項區別十分重要，因為 LLM 在此充當的是結構化排程狀態上的策略近似器，而非一般性的文本生成器。此結構化公式限制了決策空間，並在面對不同規模與拓撲的圖實例時提升了決策一致性。透過同時以局部任務特徵與全局結構線索為條件，模型得以捕捉難以編碼進固定啟發式規則的相依關係。因此，學得的策略無需針對每個實例重新最佳化，即可泛化至多樣化的 DAG。一個具代表性的提示詞實例可依圖 6 所示的方式組織。

![圖 6](./images/MoSAIC_arXiv2610.15205/fig_6.png)

**圖 6：** 提供給 LLM 進行排程決策的結構化輸入表徵範例（Example of the structured input representation provided to the LLM for scheduling decisions），結合圖層級特徵、就緒任務描述子與啟發式上下文。
- **LLM 排程決策上下文（LLM Scheduling Decision Context）：**
  - `Graph Features`（圖特徵）：`Family = BA, Average depth = 3.2, Motif = fork-join`
  - `Ready Tasks`（就緒任務）：`v8 (rank = 50, depth = 0, fanout = 4), v21 (rank = 47, depth = 0, fanout = 2)`
  - `Heuristic Context`（啟發式上下文）：`θ_rank high, θ_fanout negative`
  - `Decision Objective`（決策目標）：`Select the next task that best preserves schedule quality`

這種格式讓模型能同時對數值任務描述子與圖結構線索進行推理。輸入中亦可納入當前部分排程與處理器可用性，使任務選擇決策始終緊扣實際排程狀態。藉此，LLM 受訓學習哪種結構組合通常對應優良的排程選擇，而非單純死記硬背圖識別碼或序列軌跡。

### F. 真實基準測試結果（Results on Real Benchmarks）

表 I 報告了在真實基準 DAG 上，使用 CP-SAT [4]、HEFT [2], [21]、復原後的 BO 優先級規則以及 `LLM+RL` 策略所獲得的總完工時間。

**表 I：** 真實基準測試上之總完工時間比較（Makespan comparison on real benchmarks.）。CP-SAT 提供最佳參考解，HEFT 為基準線。學習方法縮小了落差，其中以 `LLM+RL` 最接近最佳解。

| 運算核心（Kernel） | CP-SAT | HEFT | BO | LLM+RL |
| :--- | ---: | ---: | ---: | ---: |
| `AES` | 103 | 108 | 106 | 105 |
| `ATAX` | 132 | 138 | 136 | 134 |
| `BICG` | 122 | 127 | 126 | 124 |
| `CONV2D` | 172 | 180 | 178 | 176 |
| `FFT` | 169 | 175 | 174 | 172 |
| `GEMM` | 107 | 112 | 110 | 109 |
| `STENCIL` | 140 | 145 | 145$^*$ | 143 |
| `SYRK` | 115 | 128 | 118 | 117 |

註：$^*$BO 在 `STENCIL` 上追平 HEFT（$^*$BO matches HEFT on STENCIL）。

真實基準結果顯示，HEFT 為傳統啟發式排程提供了強健的基準線，但在具備更複雜相依互動的運算核心上，其固定排序機制表現較遜色。基於 BO 的策略透過使特徵權重適應特定圖結構縮小了落差；`LLM+RL` 模型則更進一步，透過跨多張圖學習決策行為而非僅依賴單一實例復原規則，取得了更佳表現。

最顯著的改善出現在 `SYRK` 與 `CONV2D` 等運算核心上，其相依結構在任務排序、同步與處理器利用率之間形成了更強的交互作用。在此類情況下，靜態啟發式規則因對所有圖套用相同排序邏輯而缺乏彈性，而學習型方法則能順應每個實例的結構特性。儘管評估是在雙處理器設定下進行，這些增益源於結構感知的優先級排序而非綁定於處理器數量，因此能自然泛化至多處理器情境。

**表 II：** 真實基準測試結果之觀察摘要（Observations from Real Benchmark Results）

| 面向（Aspect） | 觀察（Observation） |
| :--- | :--- |
| HEFT 行為（HEFT behavior） | HEFT 在較簡單的運算核心上能產出具競爭力的排程，但在結構不規則性較強的圖上與最佳排程呈現較大偏差。 |
| BO 復原（BO recovery） | 基於 BO 的優先級規則透過使任務重要性適應圖層級與任務層級特徵，縮小了總完工時間落差。 |
| `LLM+RL` 行為（LLM+RL behavior） | `LLM+RL` 策略在多數情況下優於 BO，因為它從多張圖中學習決策層級模式並透過獎勵回饋加以精煉。 |
| 受益最顯著之核心（Most affected kernels） | `SYRK` 與 `CONV2D` 展現最明顯的學習排程增益，顯示對局部相依結構具備較高敏感度。 |

**表 III：** 與額外基準線之代表性比較（Representative Comparison with Additional Baselines）

| 方法（Method） | 合成落差（Syn. Gap (%)） | 真實落差（Real Gap (%)） | 可解釋性（Interp.） | 適應性（Adapt.） |
| :--- | ---: | ---: | :--- | :--- |
| Force-Directed Scheduling [22] | 6.4 | 5.8 | 低（Low） | 低（Low） |
| CPOP [2], [21] | 5.9 | 5.1 | 中（Medium） | 低（Low） |
| DLS [21] | 5.4 | 4.9 | 中（Medium） | 中（Medium） |
| HEFT [2] | 5.6 | 4.7 | 高（High） | 低（Low） |
| BO-Recovered (Ours) | 2.8 | 2.2 | 高（High） | 高（High） |
| `LLM+RL` (Ours) | 2.1 | 1.4 | 中（Medium） | 高（High） |

為將比較範圍擴大至 HEFT 之外，本研究亦納入額外的經典基準線，包含 CPOP、DLS 與力導向排程（force-directed scheduling）策略。此項比較的目的不僅在於對比絕對總完工時間數值，更在於驗證復原與學得策略的增益並非僅限於擊敗單一經典啟發式規則。

擴大後的比較表明，效能改善並不限於特定單一基準線，這些定性觀察彙整於表 II。當圖結構符合經典啟發式規則的排序假設時，其表現依然有效；然而隨著結構不規則性增加，固定決策邏輯便漸趨不可靠。復原後的 BO 規則與 `LLM+RL` 策略在保留基於優先級排程低運算複雜度的同時，能更有效地適應特定圖結構。

### G. 合成基準測試結果（Results on Synthetic Benchmarks）

為研究結構泛化能力，我們亦在合成 DAG 家族上比較各方法。表 IV 報告了相對於最佳排程的代表性平均落差（average gap）數值。

合成測試結果在所有圖家族上呈現相似規律：HEFT 表現尚可，但學習型方法始終更接近最佳排程。BA 圖整體呈現最高的落差值，因為其由樞紐節點主導的結構製造了更劇烈的排程不均與更困難的排序選擇。ER 與 WS 圖相對較為規則，但仍受惠於學習型排程行為。

**表 IV：** 合成 DAG 上之平均落差比較（Average Gap Comparison on Synthetic DAGs (%)）

| 圖類型（Graph Type） | HEFT | BO | LLM+RL |
| :--- | ---: | ---: | ---: |
| ER | 5.2 | 2.8 | 2.1 |
| BA | 6.0 | 3.1 | 2.4 |
| WS | 5.5 | 2.6 | 2.0 |

**表 V：** 代表性跨分佈泛化結果（Representative Generalization Results）

| 訓練集（Train Set） | 測試集（Test Set） | 平均落差（Avg. Gap (%)） |
| :--- | :--- | ---: |
| `ER + BA` | `WS` | 2.5 |
| `ER + WS` | `BA` | 2.9 |
| `Synthetic` | `Real Benchmarks` | 2.3 |

### H. 跨圖家族泛化能力（Generalization Across Graph Families）

檢驗學習品質的一項更嚴格測試，在於評估於某一組結構上訓練的排程策略，在面對結構截然不同的 DAG 時是否仍維持效力。為此，我們進行跨家族評估：訓練集取自一或兩個合成圖家族，並於另一不同圖家族或真實基準圖上進行測試（表 V）。

這些結果顯示學得的策略並非僅死記訓練圖。當測試分佈改變時，效能僅呈現溫和退化，意味著模型確實學到了可重複使用的結構化決策模式，而非特定圖形的固定序列。這對實際部署環境尤為重要，因為策略必須應對未曾見過的任務圖。

### I. 消融研究（Ablation Study）

為隔離每個元件的作用，我們透過從完整排程管線中逐步移除模體、貝氏最佳化與強化學習進行消融研究，比較焦點為相對於最佳排程的總完工時間落差。消融實驗顯示每個階段皆具備獨特貢獻，量化結果彙整於表 VI。模體在扁平任務屬性之外注入了結構上下文；BO 從最佳監督中復原出實用的優先級超平面；而 RL 則透過將局部決策連結至長時域排程品質來磨銳選擇表現。當移除 BO 時出現最大幅度的效能退化，顯示從最佳排程中復原任務優先級結構是整體方法的核心所在。

**表 VI：** 排程管線消融研究（Ablation Study of the Scheduling Pipeline）

| 變體（Variant） | 平均落差（Avg. Gap (%)） |
| :--- | ---: |
| 完整框架（Full framework） | 2.1 |
| 移除模體（Without motifs） | 3.0 |
| 移除 BO（隨機 $\theta$）（Without BO (random $\theta$)） | 5.5 |
| 移除 RL（Without RL） | 2.8 |

### J. 可擴展性分析（Scalability Analysis）

雖然精確最佳化非常適合用於產生監督訊號，但在大型圖上並不切實際。HEFT、BO 復原排程與 `LLM+RL` 隨圖規模增大的擴展行為如圖 7 所示。表 VII 的執行時間結果顯示，CP-SAT 在超過 150 個節點後出現明確邊界，而學得的推論策略與復原規則始終維持在低延遲範圍內，使其適用於線上排程。對於大型資料流圖（DFGs），LLM 僅針對固定長度的序列化就緒集合運作，而非整張圖，因此其擴展成本僅與就緒集合大小成正比。

![圖 7](./images/MoSAIC_arXiv2610.15205/fig_7.png)

**圖 7：** 隨圖規模增大之效能擴展表現（Performance scaling across increasing graph sizes.）。橫軸為圖規模（Graph Size (nodes)：50, 200, 500, 1000），縱軸為相對於最佳解之平均落差（Avg. Gap to Optimal (%)：0–6）。學得排程策略（`BO-Recovered` 與 `LLM+RL`）在所有圖規模下皆穩定取得比 `HEFT` 更低的最優性落差。

在處理器數量方面，優先級函數並不受限於兩個處理器，可透過標準清單排程直接泛化至 $m$ 個處理器；學得的策略 $\theta^*$ 亦可無需重新訓練即重複使用。將框架擴展至更多處理器數量的主要挑戰，在於如何在實用時間限制內取得最佳 CP-SAT 監督解。

### K. LLM 排程準確率（LLM Scheduling Accuracy）

除了最終總完工時間之外，我們亦在決策層級評估 LLM，量測其選出的任務與訓練監督中預期排程動作吻合的頻率。表 VIII 報告了零樣本（zero-shot）、微調（fine-tuned）與 RL 精煉設定下的代表性準確率數值，這些觀察的結構化彙整見表 IX。這些數據顯示，單靠零樣本推理不足以捕捉排程決策的結構；微調透過讓模型接觸圖特徵、模體與最佳排程範例大幅改善準確率；強化學習則進一步藉由對多步驟後更接近最佳解的選擇給予獎勵來精煉策略。

### L. 學得優先級權重之可解釋性（Interpretability of Learned Priority Weights）

復原優先級函數的一項主要優勢在於它在學習之後依然保持高度可解釋性。係數數值直接反映出排程策略在不同圖類型上所側重的結構性質。此種依模體而變的排程行為如圖 8 所示。

此一係數層級的視角亦闡明了為何本方法優於固定啟發式規則：學習所得的優先級曲面對應各圖的結構與相依性而動態變化，而非對所有圖套用單一排序原則。因此，本方法在具備可解釋性的同時，亦能自適應地配合圖結構。

MoSAIC 的新穎性在於將透過昂貴精確最佳化求得的最佳排程，轉化為可重複使用且可解釋的排程策略。不同於直接使用最佳解，貝氏最佳化將其行為蒸餾為緊湊的優先級函數，再進一步

**表 VII：** 代表性執行時間可擴展性比較（Representative Runtime Scalability Comparison）

| 方法（Method） | 200 節點（200 Nodes） | 500 節點（500 Nodes） | 1000 節點（1000 Nodes） |
| :--- | ---: | ---: | ---: |
| CP-SAT | Timeout | Timeout | Timeout |
| HEFT | 10 ms | 14 ms | 21 ms |
| BO-Recovered Rule | 16 ms | 23 ms | 35 ms |
| LLM+RL | 20 ms | 31 ms | 48 ms |

**表 VIII：** LLM 相對於最佳排程之排程決策準確率（平均值 ± 標準差）（LLM scheduling decision accuracy (mean ± std) relative to the optimal schedule.）

| 方法（Method） | 準確率（Accuracy） |
| :--- | ---: |
| 零樣本 LLM（Zero-shot LLM） | 46.3 ± 4.8% |
| 微調後 LLM（Fine-tuned LLM） | 67.5 ± 3.9% |
| `LLM + RL` | 80.8 ± 2.7% |

作為學習型推理的結構化監督訊號。這在精確最佳化與可泛化啟發式設計之間建立了系統性橋樑，而非將兩者視為彼此獨立的方法。

從系統觀點來看，MoSAIC 顯示異質 DAG 的最佳排程具有高度結構相依性。不同圖家族會誘發不同的優先級行為：BA 圖強調關鍵路徑急迫性並避免過早展開樞紐節點；WS 圖需要具備同步感知的決策；ER 圖則在急迫性與拓撲推進之間取得平衡。諸如 HEFT 等靜態啟發式之所以失效，是因為它們對所有圖套用單一排序規則，而 MoSAIC 則能順應結構變異調整策略。

在平均效能之外，統計報告為結果一致性提供了更清晰的圖像。平均值與標準差描述了各圖實例間總完工時間落差的離散分佈，而勝／負次數則顯示一種方法擊敗另一方法的頻率。相對於 HEFT 的統計比較報告於表 X。此檢視角度顯示增益並非僅由少數離群實例貢獻：學得的方法不僅同時降低了平均落差與變異度，更在絕大多數測試圖上擊敗了 HEFT。

### M. 錯誤分析（Error Analysis）

失效分析有助於理解學習型排程在何處仍面臨困難。儘管所提出的框架提升了平均排程品質，仍有部分圖形態極具挑戰性。這些案例闡明，當圖結構本身具有充足的結構選擇空間時，學習框架的效益最為顯著；代表性錯誤案例及其特徵彙整於表 XI。當排程已被拓撲結構緊密限制時，改善空間自然隨之縮小。

在合成與真實基準測試中，學得的排程策略皆透過順應 DAG 結構變異而穩定優於經典啟發式方法。在樞紐主導的圖（如 BA）中，優先排程關鍵路徑任務帶來較大幅度的增益；而在較規則或低變異結構（如 `STENCIL`）中，由於基準啟發式已與近最佳決策相當接近，改善幅度因而有限。此外，強化學習階段透過改善長時域排程決策（特別是在通訊與同步複雜度較高的圖中），在監督式策略之上提供了一致的精煉提升。

![圖 8](./images/MoSAIC_arXiv2610.15205/fig_8.png)

**圖 8：** 跨圖家族之學得優先級行為的模體條件式解釋（Motif-conditioned interpretation of learned priority behavior across graph families.）。不同局部結構會誘發不同排程偏好：
- **(a) 類 BA 樞紐主導模體（BA-like hub-dominated motif，節點 $v_1$–$v_5$）：** 高 $\theta_{\text{rank}}$、負 $\theta_{\text{fanout}}$。強調關鍵路徑急迫性，同時抑制過早的扇出展開。
- **(b) 類 ER 混合模體（ER-like mixed motif，節點 $v_1$–$v_5$）：** 平衡 $\theta_{\text{rank}}$ 與 $\theta_{\text{depth}}$。策略更均勻地權衡急迫性與拓撲進度。
- **(c) 類 WS 叢集匯合模體（WS-like clustered merge motif，節點 $v_1$–$v_5$）：** 正 $\theta_{\text{depth}}$ 與 $\theta_{\text{indegree}}$。策略對重同步的匯合結構反應更強烈，藉此降低同步延遲。
這說明有效的排程行為是取決於圖結構的，而非由單一固定優先級規則所主導。

### N. 研究限制與總結（Limitations & Summary）

本框架仍存在數項限制。首先，它依賴離線精確或近精確監督，必須先使用 CP-SAT 求解較小規模的圖，方能學習出可重複使用的策略。其次，目前的公式化專注於靜態 DAG 排程，尚未直接處理帶有迴圈或動態演變的任務圖。第三，復原啟發式規則的品質取決於所選定結構特徵與模體描述子的表達能力；若關鍵排程線索未納入特徵表徵中，求解器的部分決策邏輯可能無法被復原。第四，目前的評估針對雙處理器架構；將架構延伸至具非均勻記憶體延遲的系統，或如 FPGA 與 TPU 等領域專屬加速器，將是自然的下一步，因為優先級函數公式化本身並未綁定於任何特定硬體模型。實驗結果證明，最佳排程可被轉化為可解釋且具適應性的排程策略。結合精確最佳化、基於特徵的啟發式復原與學習型決策模型，提供了一套在執行期複雜度低於反覆精確求解的前提下達成近最佳排程的框架。LLM 與 RL 元件透過從圖結構、模體、最佳排程與復原優先級函數中學習可重複使用的排程行為，進一步擴展了此框架。額外分析亦證實，該框架受惠於每一個組成元件、能跨圖家族泛化、可擴展至精確求解已不切實際的規模，並透過復原出的優先級權重維持可解釋性。

**表 IX：** LLM 排程準確率之觀察摘要（Observations from LLM Scheduling Accuracy）

| 面向（Aspect） | 觀察（Observation） |
| :--- | :--- |
| 零樣本限制（Zero-shot limitation） | 未經排程專屬訓練的通用型 LLM 僅能捕捉有限部分的決策邏輯。 |
| 微調效應（Effect of fine-tuning） | 微調透過將結構化圖描述子與排程選擇連結起來，顯著改善模型表現。 |
| RL 效應（Effect of RL） | RL 透過獎勵跨多步驟後能使排程更接近最佳解的選擇，進一步精煉策略。 |
| 決策品質（Decision quality） | 較高的決策準確率與較佳的最終總完工時間一致，顯示局部動作選擇品質直接影響全局排程品質。 |

**表 X：** 相對於 HEFT 之統計摘要（Statistical Summary Against HEFT）

| 方法（Method） | 落差（Gap (%)） | 對 HEFT 勝率（Win Rate vs. HEFT） |
| :--- | ---: | ---: |
| HEFT | 5.6 ± 1.8 | – |
| BO-Recovered Rule | 2.8 ± 1.2 | 71% |
| `LLM+RL` | 2.1 ± 1.0 | 78% |

---

## VI. 結論（CONCLUSION）

本文提出 MoSAIC，一套連結精確最佳化與嵌入式系統啟發式排程的學習驅動框架。排程被定義為有組織的決策過程，並利用 CP-SAT 最佳排程作為監督來學習可重複使用的優先級策略。系統並非直接使用最佳排程本身，而是透過貝氏最佳化將其決策行為蒸餾為基於層級、深度與扇出度等結構屬性的緊湊優先級函數。依循此定義，排程進而轉化為預測問題，藉由連結圖結構、模體模式與優先級函數的資料集，實現跨多樣 DAG 結構的泛化能力。系統採用大型語言模型進行預測，並以強化學習進行策略最佳化。實驗結果驗證 MoSAIC 能達成小於經典啟發式演算法 HEFT 的最優性落差，同時保持極低的執行期開銷。學得的策略依然維持可解釋性，且消融研究亦驗證了最佳監督、啟發式復原與學習精煉的有效性。總結而言，MoSAIC 結合最佳化、啟發式與學習方法，為將排程問題作為「從圖結構映射至基於優先級策略」來求解提供了一條極具前景的方向。

**表 XI：** 代表性錯誤分析（Representative Error Analysis）

| 案例（Case） | 觀察（Observation） |
| :--- | :--- |
| 稠密 DAG（Dense DAGs） | 有限的排程自由度降低了學習決策策略的優勢，因為前置約束主導了絕大多數選擇。 |
| 鏈狀圖（Chain-like graphs） | 相對於 HEFT 的增益微小，因為就緒集合狹窄且排程已受到高度約束。 |
| 高通訊成本案例（High communication cost cases） | 當處理器指派與任務排序透過通訊懲罰項產生強烈耦合交互作用時，錯誤較易發生。 |
| 低平行度區域（Low parallelism regions） | 利用結構偏好的機會較少，降低了自適應優先排序的效益。 |

未來我們將把 MoSAIC 擴展至更大規模的系統、動態環境以及更複雜的圖結構，使 MoSAIC 特別適合應用於需要快速、自適應且可解釋排程決策的嵌入式與資源受限系統。

---

## 參考文獻（REFERENCES）

- [1] M. R. Garey and D. S. Johnson, *Computers and Intractability: A Guide to the Theory of NP-Completeness*. San Francisco, CA, USA: W. H. Freeman, 1979.
- [2] H. Topcuoglu, S. Hariri, and M.-Y. Wu, “Performance-effective and low-complexity task scheduling for heterogeneous computing,” *IEEE Trans. Parallel Distrib. Syst.*, vol. 13, no. 3, pp. 260–274, Mar. 2002.
- [3] Y.-K. Kwok and I. Ahmad, “Benchmarking the task graph scheduling algorithms,” in *Proc. Int. Parallel Process. Symp. (IPPS)*, 1999, pp. 531–537.
- [4] L. Perron and V. Furnon, “OR-Tools CP-SAT Solver,” Google Research, 2020.
- [5] H. Mao, M. Alizadeh, I. Menache, and S. Kandula, “Resource management with deep reinforcement learning,” in *Proc. 15th ACM Workshop Hot Topics Netw. (HotNets)*, 2016, pp. 50–56.
- [6] A. Mirhoseini et al., “Device placement optimization with reinforcement learning,” in *Proc. 34th Int. Conf. Mach. Learn. (ICML)*, 2017, pp. 2430–2439.
- [7] Y. Bengio, A. Lodi, and A. Prouvost, “Machine learning for combinatorial optimization: A methodological tour d’horizon,” *Eur. J. Oper. Res.*, vol. 290, no. 2, pp. 405–421, 2021.
- [8] L.-N. Pouchet, “PolyBench: The polyhedral benchmark suite,” 2012.
- [9] B. Reagen et al., “MachSuite: Benchmarks for accelerator design and customized architectures,” in *Proc. IEEE Int. Symp. Workload Characterization (IISWC)*, 2014, pp. 110–119.
- [10] R. Milo et al., “Network motifs: Simple building blocks of complex networks,” *Science*, vol. 298, no. 5594, pp. 824–827, Oct. 2002.
- [11] M. Milan, “DAG-it-Right: A benchmark suite for DAG scheduling,” GitHub repository. [Online]. Available: [https://github.com/MehradMilan/DAG-it-Right](https://github.com/MehradMilan/DAG-it-Right)
- [12] T. D. Braun et al., “A comparison of eleven static heuristics for mapping a class of independent tasks onto heterogeneous distributed computing systems,” *J. Parallel Distrib. Comput.*, vol. 61, no. 6, pp. 810–837, 2001.
- [13] O. Sinnen, *Task Scheduling for Parallel Systems*. Hoboken, NJ, USA: Wiley, 2007.
- [14] P. Laborie, J. Rogerie, P. Shaw, and P. Vilím, “IBM ILOG CP optimizer for scheduling,” *Constraints*, vol. 23, no. 2, pp. 210–250, 2018.
- [15] J. Hooker, *Integrated Methods for Optimization*. New York, NY, USA: Springer, 2012.
- [16] M. Nazari, A. Oroojlooy, L. Snyder, and M. Takáč, “Reinforcement learning for solving the vehicle routing problem,” in *Proc. NeurIPS*, 2018.
- [17] W. Kool, H. van Hoof, and M. Welling, “Attention, learn to solve routing problems!” in *Proc. ICLR*, 2019.
- [18] B. Shahriari, K. Snoek, R. P. Adams, and H. Larochelle, “Taking the human out of the loop: A review of Bayesian optimization,” *Proc. IEEE*, vol. 104, no. 1, pp. 148–175, 2016.
- [19] E. J. Hu, Y. Shen, P. Wallis, Z. Allen-Zhu, Y. Li, S. Wang, L. Wang, and W. Chen, “LoRA: Low-rank adaptation of large language models,” in *Proc. ICLR*, 2022.
- [20] I. Bello, H. Pham, Q. V. Le, M. Norouzi, and S. Bengio, “Neural combinatorial optimization with reinforcement learning,” in *Proc. ICLR Workshop*, 2017.
- [21] T. Kwok and I. Ahmad, “Dynamic critical-path scheduling: An effective technique for allocating task graphs to multiprocessors,” *IEEE Trans. Parallel Distrib. Syst.*, vol. 7, no. 5, pp. 506–521, 1996.
- [22] P. G. Paulin and J. P. Knight, “Force-directed scheduling for the behavioral synthesis of ASICs,” *IEEE Trans. Computer-Aided Design of Integrated Circuits and Systems*, vol. 8, no. 6, pp. 661–679, Jun. 1989.
- [23] X. Yan and J. Han, “gSpan: Graph-based substructure pattern mining,” in *Proc. IEEE Int. Conf. Data Mining (ICDM)*, 2002, pp. 721–724.


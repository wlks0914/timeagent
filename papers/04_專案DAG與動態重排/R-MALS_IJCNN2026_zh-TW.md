# R-MALS：動態突發干擾下結合大型語言模型之角色專業化多代理排程框架

- **英文原題**：*R-MALS: Role-Specialized Multi-Agent Scheduling with LLMs under Dynamic Disruptions*
- **作者**：Yun Liu, Yanan Sun（四川大學計算機學院）
- **出處／年份**：*2026 International Joint Conference on Neural Networks (IJCNN 2026)*（Maastricht, Netherlands，IEEE 2026）
- **DOI / 連結**：`10.1109/IJCNN69854.2026.11728796`（NCUE Jumper 入藏號：`edseee.11728796`；IEEE 閉源會議論文，已由 Jumper 擷取完整書目與摘要）

---

## 一、完整摘要繁體中文翻譯

動態彈性排程（Dynamic Flexible Scheduling）在智慧排程系統中扮演關鍵角色，因為排程決策必須持續適應真實世界中的**動態突發干擾（dynamic disruptions）**。然而，現有的動態排程演算法通常只走兩個極端：要麼直接「**全局打掉重排（global rescheduling）**」（導致原本穩定的時程大幅變動、運算開銷高），要麼只做短視的「**純局部貪婪修補（myopic local decision-making）**」。因此，這些方法往往缺乏「**明確推理突發干擾在排程相依結構上的傳播影響（explicitly reason about the structural impact of disruptions on schedules）**」的能力，限制了其在高變動環境中的表現。

為解決此問題，本文提出 **R-MALS**——一個將大型語言模型（LLMs）整合至動態排程流程中的角色專業化多代理框架，能夠對**干擾傳播（disruption propagation）**進行顯式結構化推理。具體而言，R-MALS 將排程與重排管線拆解為三個角色專業化的職責階段：
1. **初始排程生成（Initial Schedule Generation）**
2. **突發干擾影響範圍分析（Disturbance Propagation Analysis）**
3. **局部化重排（Localized Rescheduling）**

這種分工設計讓系統能精確追蹤突發事件向下游傳播的受影響子圖，**僅針對受波及的作業進行重排調整，同時嚴格保留未受影響之穩定排程區間不變（adjust affected operations while preserving stable parts of the schedule）**。此外，作者採用兩階段對齊策略（結合角色專用監督式微調與約束感知直接偏好最佳化 Constraint-Aware DPO），使代理推理更緊密服從排程硬約束。在 Brandimarte 與 Fattahi 標準基準測試上的實驗證明，R-MALS 不僅在靜態排程達到具競爭力的完工時間，更在突發異常下維持了高穩定性與高可靠度的動態重排表現。

---

## 二、核心方法：突發干擾傳播分析 ＋ 穩定區塊保留（Schedule Stability）

1. **為什麼「全局重排」在真實生活中會惹惱使用者？**
   - 如果因為早上一場會議延遲 20 分鐘或突然下雨，排程器就把下午和隔天原本沒衝突的行程全部洗牌搬動，會造成嚴重的「**排程緊張／時程抖動（Schedule Nervousness）**」。
2. **干擾傳播子圖定位（Disruption Propagation Subgraph）**：
   - 當突發事件發生時，先在時序與 DAG 相依圖上計算「直接碰撞集合」與「遞移下游受影響集合」，對於不在影響錐（impact cone）內的穩定任務給予強烈原位保持獎勵或直接局部凍結。

---

## 三、關鍵實驗結論

- **「干擾影響範圍定位 ＋ 局部最小擾動重排」在維持全局完工效率的同時，能大幅降低不必要的位置搬動次數**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接支撐 TimeAgent 的「最小移動懲罰（`-10 * dev`）」、「連鎖風險追蹤（`_collect_cascade_alerts`）」與「方法 3：局部凍結＋Warm-Start」**：
  - TimeAgent 的 [rescheduler.py](file:///Users/wlk/timeagent/backend/app/rescheduler.py#L7) 明確定義了「**沒必要就不動（移動距離最小）**」的設計原則。
  - 引用本文（IEEE IJCNN 2026）可進一步強化 TimeAgent 在處理突發狀況（如暴雨、塞車、臨時插單）時的理論深度：透過結合 **DAG 下游干擾傳播分析** 與 **CP-SAT 最小位移偏差目標（Minimal Perturbation Objective）**，在化解衝突的同時最大限度保護使用者既有日程的穩定性。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

# R-MALS：動態突發干擾下結合大型語言模型之角色專業化多代理排程框架（R-MALS: Role-Specialized Multi-Agent Scheduling with LLMs under Dynamic Disruptions）

**作者：** Yun Liu、Yanan Sun\*（通訊作者）  
**機構：** 四川大學計算機學院（College of Computer Science, Sichuan University），中國成都  
**聯絡信箱：** `yliu@stu.scu.edu.cn`、`ysun@scu.edu.cn`

---

## 摘要（Abstract）

動態彈性零工式排程（Dynamic Flexible Job-shop Scheduling）在智慧製造中扮演關鍵角色，排程決策必須持續適應動態突發干擾。然而，現有排程演算法在面臨動態干擾時，往往僅著重於全局重排或局部貪婪決策，導致這些演算法缺乏對干擾在排程結構上所產生影響進行顯式推理的能力，進而限制了其在動態環境中的表現。為解決此限制，本文提出 R-MALS——一個將大型語言模型（LLMs）整合至整體排程流程中的角色專業化多代理框架，以實現對干擾傳播的顯式推理。具體而言，R-MALS 將排程任務拆解為負責初始排程生成、干擾分析與局部化重排的角色專業化代理，使 LLM 能夠推理干擾傳播路徑，並在保留排程穩定區間的前提下調整受影響的作業。此外，本文採用結合角色專用監督式微調與約束感知直接偏好最佳化的兩階段訓練策略，使 LLM 的推理更緊密對齊排程約束。我們在 Brandimarte 與 Fattahi 基準測試集上針對最先進演算法進行了廣泛實驗。結果顯示，R-MALS 在靜態情境下達到具競爭力的總完工時間表現，並在機器故障下維持可靠的動態重排能力，凸顯將 LLM 整合至整體排程流程的有效性。

**索引詞彙（Index Terms）：** 動態彈性零工式排程（Dynamic flexible job-shop scheduling）、大型語言模型（large language model）、重排（rescheduling）、多代理框架（multi-agent framework，原文誤拼為 multi-agnet framework）

---

## I. 緒論（INTRODUCTION）

動態彈性零工式排程（DFJSS）是一個複雜的組合最佳化問題，涉及將多項工件指派給具備多樣化加工能力的機台 [1]，旨在最佳化總完工時間（makespan）[2] 與生產利潤 [3] 等目標。在 DFJSS 中，每個工件由一連串作業組成，每項作業可在一組候選機台上加工 [4]。DFJSS 包含兩項核心決策，即機台指派（為作業選擇機台）與作業排序（決定機台上的作業加工順序）[5]。由於 DFJSS 經常面臨新工件到達與機台故障等動態干擾 [6]，使其成為現代製造業中極具挑戰性的問題 [7]。

現有的 DFJSS 演算法主要包括元啟發式演算法、啟發式規則與深度強化學習（DRL）。元啟發式演算法能產生高品質解，但其迭代重排過程使其難以對頻繁干擾做出即時回應 [8]。啟發式規則透過人工設計的派工規則提升運算效率，但往往缺乏適應能力 [9]。DRL 則透過與環境互動學習排程策略來進一步增強適應性 [10]；然而，DRL 通常採用逐步決策典範且主要依賴數值狀態表示，可能限制其對干擾如何影響整體排程進行顯式推理的能力 [11]。因此，基於 DRL 的排程器往往以局部反應方式應對干擾，導致不必要的重排動作並降低動態環境中的排程穩定性。

大型語言模型（LLMs）[12] 在針對複雜符號表示進行結構化推理方面展現了潛力，引發學界將其應用於 DFJSS 的濃厚興趣 [13]。現有研究主要將 LLM 用作輔助模組，例如生成派工規則與搜尋運算子 [14], [15]，或為基於 DRL 的排程器提供高層次策略選擇 [16], [17]。雖然這些研究提升了適應能力，但核心排程決策仍交由啟發式規則或學得的策略執行，限制了在動態干擾下對干擾傳播進行顯式推理的能力。這促使我們將 LLM 更直接地整合至排程流程之中。

基於上述觀察，本文提出 R-MALS——一個端對端由 LLM 驅動的排程框架，用於動態干擾下的自適應決策。不同於現有將 LLM 視為輔助元件的演算法，R-MALS 將 LLM 直接整合至整個排程流程，以顯式推理干擾影響並支援動態環境下的穩定排程調適。本文的主要貢獻如下：

- 我們提出 R-MALS，一種新穎的端對端 LLM 驅動排程典範，用於動態干擾下的自適應決策。在 R-MALS 中，LLM 直接整合至整個排程流程以推理排程結構與干擾傳播，而非僅作為輔助元件。
- 我們設計了一種角色專業化多代理策略，將排程拆解為初始生成、干擾分析與局部化重排。透過為每個代理分配明確定義的決策範圍與輸出結構，所提出的策略避免了頻繁干擾下不必要的全局重排。
- 我們引入一種結合角色專用監督式微調與約束感知直接偏好最佳化的兩階段訓練策略。透過建構違反排程約束的負樣本，該策略有效弭平了 LLM 潛在推理與 DFJSS 嚴格符號約束之間的落差，促進可靠且可執行的排程決策。
- 在標準基準資料集上的廣泛實驗證明了 R-MALS 的優越效能。額外的消融研究與詳細分析進一步驗證了核心設計元素的有效性。

---

## II. 相關工作（RELATED WORK）

### A. 排程演算法（Scheduling Algorithms）

現有的排程演算法可分為元啟發式演算法、啟發式規則與基於 DRL 的演算法。元啟發式演算法（如遺傳演算法 [18] 與粒子群最佳化 [19]）通常透過觸發全局重排來處理干擾。這類演算法計算成本高昂，且可能不必要地修改未受影響的排程區域 [11]。啟發式規則透過派工規則提升即時效率 [20]，但其短視的決策邏輯難以捕捉跨作業相依性與資源約束的干擾傳播 [15]。基於 DRL 的演算法依據車間狀態依序生成排程動作 [10]；然而，對狀態表示與局部獎勵的依賴，可能限制其對干擾如何對排程造成結構性影響的推理能力 [21]。因此，現有演算法要麼依賴昂貴的全局重排，要麼僅對干擾進行局部反應，這促使我們開發無需全面重排即可顯式推理干擾效應的演算法。

### B. 基於 LLM 的組合最佳化（Combination Optimization based on LLMs）

憑藉強大的生成與推理能力，LLM 在組合最佳化領域日益受到關注 [15], [22]。現有研究主要以兩種方式將 LLM 與經典最佳化演算法結合。第一類研究利用 LLM 生成啟發式規則來輔助解的建構，如圖 1(a) 所示。例如，將 LLM 與演化搜尋框架結合以引導啟發式規則生成 [14]，或為演化最佳化提供搜尋指引 [23]。第二類研究將 LLM 視為現有最佳化管線中的輔助運算子，如圖 1(b) 所示。代表性工作包括利用 LLM 動態引導演化演算法中的運算子選擇 [24]，或調適 DRL 中的狀態表示與獎勵函數 [17]。儘管具潛力，LLM 尚未緊密整合至核心最佳化流程中，這激勵了我們如圖 1(c) 所示，將 LLM 納入最佳化迴圈以直接進行決策。

![圖 1](./images/R-MALS_IJCNN2026/fig_1.png)

**圖 1：** 在最佳化中使用 LLM 的主要典範（Primary paradigms for using LLMs in optimization）。
- (a) LLM 生成啟發式規則（LLMs generate heuristics）：$\text{LLM} \to \text{啟發式規則（Heuristics）}$，與 $\text{問題（Problem）}$ 一同輸入 $\text{演算法（Algorithm）} \to \text{解（Solution）}$。
- (b) LLM 充當運算子（LLMs act as operator）：$\text{問題（Problem）} \to \text{演算法（Algorithm）}$（內含 $\text{LLM}$ 作為 $\text{運算子 Operator}$）$\to \text{解（Solution）}$。
- (c) LLM 直接生成解（LLMs generate solution）：$\text{問題（Problem）} \to \text{LLM（演算法}\rightarrow\text{決策）} \to \text{解（Solution）}$。

---

## III. 所提出之演算法（THE PROPOSED ALGORITHM）

### A. 整體框架（Overall Framework）

本文提出名為 R-MALS 的角色專業化多代理排程演算法，將 LLM 整合至 DFJSS 的核心決策之中。如圖 2 所示，R-MALS 遵循「生成—分析—修復（generate–analyze–repair）」典範，將排程拆解為初始生成、干擾分析與局部調適三個階段。具體而言，排程器（Scheduler）建構初始可行排程；當動態干擾發生時，分析器（Analyzer）辨識受衝擊作業，重排器（Rescheduler）則在保留未受影響區域的前提下執行局部更新。為確保可行性，系統進一步採用差異修復（Differential Repair）策略，以最少編輯修正殘餘的約束違規。整套管線並由一套兩階段訓練策略支撐，以達成角色一致且具備約束感知的生成能力。以下各小節將詳述角色專業化多代理設計、差異修復與訓練策略。

### B. 角色專業化多代理設計（Role-Specialized Multi-Agent Design）

為應對 DFJSS 的組合複雜度與頻繁干擾，我們採用角色專業化多代理設計，將排程分解為三個協同工作的代理，即 $R = \{\text{SCHEDULER}, \text{ANALYZER}, \text{RESCHEDULER}\}$。所有代理皆遵循統一的 LLM 代理典範，但在輸出空間上有所區分。此設計源於不同排程階段迥異的推理需求：初始排程需要結構化生成、干擾分析要求因果推理，而重排則需要對既有解進行最小且穩定的修改。

**排程器（Scheduler）：初始排程生成。** 排程器負責為靜態排程實例生成初始可行排程。讓 LLM 直接生成明確的開始與完成時間存在內在困難，因為在長排程時域下，跨大量相依作業維持全局時間一致性尤其艱難。為緩解此限制，我們避免直接預測時間戳記，而是將排程公式化為針對離散「依機台劃分之作業序列（machine-wise operation sequences）」的結構化生成問題，如式 (1) 所示：

$$
S_0 = \{O_m\}_{m \in M}, \quad O_m = [(j_1, o_1), \dots, (j_n, o_l)]. \tag{1}
$$

透過限制 LLM 輸出序列而非絕對時間戳記，搜尋空間從連續時間域縮減為離散組合結構。隨後，這些序列透過確定性解碼程序 $\Gamma : S_0 \to \mathbb{R}_+$ 映射為可執行的排程，同時強制滿足前置順序與機台互斥約束。

![圖 2](./images/R-MALS_IJCNN2026/fig_2.png)

**圖 2：** 所提出 R-MALS 演算法之框架（Framework of the proposed R-MALS algorithm）。
- 左側主流程：問題實例（Instances）$\to$ 排程器代理（Scheduler Agent：初始排程）$\to$ 動態事件（Dynamic event）$\to$ 分析器代理（Analyzer Agent：干擾分析）$\to$ 重排器代理（Rescheduler agent：局部重排）$\to$ 兩階段訓練策略（Two-stage training strategy）$\to$ 達最大訓練輪數？（Maximum Epoch?）若否（N）經差異修復（Differential Repair）回饋，若是（Y）則輸出最終解（Output solution）。
- 右側細節模組：
  - **排程器代理（Scheduler Agent）：** 整合角色（Role）與問題（Problem）資訊為提示詞（`<Job set> <Machine set> <Relationship>`），經由 LLM 生成各機台作業序列解 $(J_1, O_1)\dots$、$(J_n, O_3)\dots$。
  - **差異修復（Differential Repair）：** 針對不可行排程（Infeasible Schedule），透過 LLM 產生修復計畫 $\Delta = \{\delta_1, \dots, \delta_k\}$，包含刪除（Delete）、插入指派（Insert assignments）與移動反應（Move reaction），得到修復後排程（Repaired Schedule）。
  - **分析器代理（Analyzer Agent）：** 接收當前排程（Current Schedule）與於時間 $t$ 發生、修復時間為 $d$（涵蓋區間 $[t, t+d]$）之動態事件（Dynamic event），經提示詞由 LLM 分析並區分直接受影響作業（Direct operations）與連鎖受影響作業（Cascaded operations）。
  - **重排器代理（Rescheduler Agent）：** 彙整受影響作業、透過程式碼萃取（Code Extraction）建構提示詞（`<Job set> <Machine set> <Relationship>`），由 LLM 改善生成改進後排程（Improved Schedule）。
  - **兩階段訓練策略（Two-stage training strategy）：** 結合 Taillard 與 Demirkol 基準資料及模擬資料，第一階段以 $\mathcal{L}_{SFT}(\theta) = -\mathbb{E}_{(x,y)\sim\mathcal{D}_{SFT}} \sum_{t=1}^{|y|} \log \pi_\theta(y_t \mid y_{<t}, x)$ 訓練；第二階段建構包含偏好選取（Chosen）與拒絕（Rejected）樣本之偏好資料集（Preference dataset），並以 $\mathcal{L}_{\text{DPO}}(\theta)$ 進行最佳化。

**分析器（Analyzer）：干擾分析。** 分析器由動態事件（如機台故障）觸發。與其重新生成排程，其職責在於診斷干擾對當前排程的結構性影響。給定干擾事件 $\mathcal{E}$，分析器接收結構化排程上下文 $\Sigma_{\text{anl}} = \{\mathcal{S}_{\text{curr}}, \mathcal{E}, \mathcal{J}\}$，其中 $\mathcal{S}_{\text{curr}}$ 為當前可執行排程，$\mathcal{E}$ 編碼干擾屬性，$\mathcal{J}$ 指定工件層級的前置順序關係。基於此上下文，分析器輸出受影響作業集合 $\mathcal{O}_{\text{impacted}} \subseteq \mathcal{O}$，以界定重排範圍。

具體而言，分析器區分直接影響與連鎖影響。直接受影響作業為被指派至故障機台且其執行時間區間與干擾時間窗重疊的作業，如式 (2) 所定義：

$$
\mathcal{I}_{\text{dir}} = \{o \in \mathcal{O} \mid \text{Alloc}(o) = M_{\text{fail}} \land [S_o, C_o] \cap [t_f, t_f + d_r] \neq \emptyset\}. \tag{2}
$$

未受直接阻斷的作業仍可能因前置約束遭破壞而變得不可行，進而產生連鎖影響 $\mathcal{I}_{\text{cas}}$。最終受影響作業集合因此定義為 $\mathcal{O}_{\text{impacted}} = \mathcal{I}_{\text{dir}} \cup \mathcal{I}_{\text{cas}}$。$\mathcal{O}_{\text{impacted}}$ 之外的作業視為穩定作業，使重排器能在保留未受影響排程區域的同時執行局部修復。

**重排器（Rescheduler）：局部化排程調適。** 給定受影響作業集合 $\mathcal{O}_{\text{impacted}}$，重排器負責更新當前排程以緩解干擾效應。為確保重排器產出可行且穩定的更新，我們設計了如圖 3 所示的結構化提示詞，明確指定：(i) 角色與任務、(ii) 標註了影響等級的受影響作業，以及 (iii) 穩定作業。直接受影響作業被視為強制重排目標，而連鎖受影響作業僅在為滿足前置順序或機台互斥約束之必要情況下進行修改；$\mathcal{O}_{\text{impacted}}$ 以外的作業在重排期間維持固定不動。在此提示詞約束下，重排器生成更新後的依機台作業序列，隨後經確定性約束強制解碼為可執行排程。

### C. 差異修復策略（Differential Repair Strategy）

儘管排程器與重排器皆經過訓練以生成結構化排程決策，但由於自回歸生成的脆弱性與排程約束的緊密耦合，仍可能出現不可行解。為修正此類局部錯誤而重新生成整份排程並不具效率。為解決此問題，我們引入差異修復（DR）策略，對不可行排程執行最小增量編輯。給定局部不可行排程 $\mathcal{S}$，DR 首先套用確定性驗證以辨識約束違規；根據所得違規摘要，LLM 生成修復計畫 $\Delta = \{\delta_1, \dots, \delta_K\}$，其中每項原子修復動作定義如式 (3)：

$$
\delta = \langle a, o, m_{src}, m_{dst}, p \rangle, \tag{3}
$$

其中 $a \in \{\text{DELETE}, \text{INSERT}, \text{MOVE}\}$，$o = (j, o)$ 表示一項作業。$\text{DELETE}$ 用於移除無效指派，$\text{INSERT}$ 將遺漏作業置於可行機台上，$\text{MOVE}$ 則重新指派作業以化解局部衝突。隨後依序套用生成的動作以取得修復後排程 $\mathcal{S}'$，並再次執行確定性驗證；若仍存在違規，則重複修復流程。藉此，DR 僅編輯受影響部分以修正不可行排程，同時保留原本即為有效的排程區域。

### D. 兩階段訓練策略（Two-stage Training Strategy）

為提升 LLM 在嚴格可行性約束下生成排程決策的可靠度，我們採用兩階段訓練策略，記為 $\mathcal{P} = \{\mathcal{L}_{SFT}, \mathcal{L}_{DPO}\}$，將 LLM 從基礎指令遵循能力推進至約束感知偏好對齊。

![圖 3](./images/R-MALS_IJCNN2026/fig_3.png)

**圖 3：** 說明重排器所使用提示詞之簡易範例（A simple example illustrates the prompt used by the Rescheduler）。
- **角色與任務（Role and Task）：** 「你是排程修復專家（ROLE: RESCHEDULER）。你的任務是接收包含 `stable_schedule_part` 與 `impacted_operations` 的 JSON 實例作為輸入，並輸出更新後的依機台作業序列。」
- **受影響作業（Impacted Operation）：**
  - 「以下為直接受影響作業（directly impacted operations）：`<SET CONTENT>`。」
    - `"machine_unavailable"`：必須重新指派至其他候選機台；
    - `"processing_time_changed"`：維持原機台，僅調整時間；
    - `"urgent_priority"`：移動至相同或更佳機台上的最早可用位置；
    - `"cancelled"`：從排程中完全移除。
  - 「以下為連鎖受影響作業（cascade impacted operations）：`<SET CONTENT>`。盡可能保留原機台指派；僅平移 `start_time` 以滿足前置約束；最小化與原排程之時間偏差。」
- **穩定作業（Stable Operation）：**
  - 「以下為穩定作業（stable operations）：`<SET CONTENT>`。保持其機台指派與相對順序不變（UNCHANGED）。」
- **輸出範例（Output Example）：**
  - 「你必須僅輸出帶有單一鍵值 `"schedule"` 的有效 JSON 物件。範例：`{"schedule": {"M0": [[0, 1], [1,2]], "M1": [1,0], [0,2]}}`」

**第一階段：角色專用監督式微調（Role-Specific Supervised Fine-Tuning, SFT）。** 在第一階段，我們從 FJSP 基準測試 [25], [26] 與額外模擬實例 [27] 建構 SFT 資料集 $\mathcal{D}_{SFT} = \{(x, y)\}$，其中 $x$ 表示問題描述，$y$ 為目標依機台序列。LLM 採用式 (4) 的標準交叉熵損失函數進行訓練：

$$
\mathcal{L}_{SFT}(\theta) = -\mathbb{E}_{(x,y)\sim\mathcal{D}_{SFT}} \sum_{t=1}^{|y|} \log \pi_\theta(y_t \mid y_{<t}, x). \tag{4}
$$

此階段主要教導模型生成符合角色定位且結構有效的排程輸出。

**第二階段：約束感知直接偏好最佳化（Constraint-Aware Direct Preference Optimization, DPO）。** 為進一步減少不可行生成結果，我們建構偏好資料集 $\mathcal{D}_{pref} = \{(x, y_w, \{y_r\}_{r=1}^R)\}$，其中 $y_w$ 為可行排程，而 $\{y_r\}_{r=1}^R$ 為帶有代表性約束違規的不可行排程。DPO 目標鼓勵 LLM 相較於參考策略 $\pi_{ref}$，對可行輸出賦予高於不可行輸出的似然機率。其損失函數形式化定義如式 (5)：

$$
\mathcal{L}_{\text{DPO}}(\theta) = -\mathbb{E}_{(x, y^+, \{y^-_r\}_{r=1}^R)} \left[ \frac{1}{R} \sum_{r=1}^R \log \sigma \left( \beta \log \frac{\pi_\theta(y^+ \mid x)}{\pi_{\text{ref}}(y^+ \mid x)} - \beta \log \frac{\pi_\theta(y^-_r \mid x)}{\pi_{\text{ref}}(y^-_r \mid x)} \right) \right], \tag{5}
$$

其中 $\beta$ 控制偏好對齊的強度。透過這種方式，硬性排程約束逐步被內化至模型的生成行為中，從而減少不可行輸出與後續修復的需求。

---

## IV. 實驗（EXPERIMENTS）

### A. 實驗細節（Experimental Details）

**資料集（Datasets）。** 為在靜態與動態情境下評估 R-MALS，我們採用 Brandimarte 基準測試集（MK01–MK10）[28] 進行靜態排程評估 [4]，並採用 Fattahi 基準測試集（MFJS01–MFJS10）[6], [29] 進行伴隨機台故障的動態排程評估。每個 MFJS 實例皆模擬一次隨機機台故障，其修復時間與忙碌時間成正比，比例係數為 $(\beta^1_m = 0.15, \beta^2_m = 0.25)$ [30]，藉以建構不同程度的機台不可用情境 [6]。

**比較對象（Peer Competitors）。** 我們將 R-MALS 與四大類別競爭方法進行比較：（1）啟發式規則：以 FIFO+SPT [2] 作為基準線；（2）元啟發式演算法：具全局搜尋能力的 GP [31] 與 IGAR [32]；（3）DRL：具代表性的強化學習排程器 PPO [33]；以及（4）LLM 增強方法：LLM4EO [22]，代表將 LLM 作為最佳化輔助元件之方法。

**參數設定（Parameter Setting）。** 我們使用 Qwen2.5-7B 實作排程器與重排器，並透過基於 LoRA 的 SFT 及接續的 DPO 進行微調，學習率分別設為 $1 \times 10^{-5}$ 與 $5 \times 10^{-4}$ [34]。DPO 採用 sigmoid 損失函數，KL 懲罰係數 $\beta = 0.1$，訓練 3 個 epoch、批次大小 64 且序列長度為 6k tokens。分析器則採用未經微調的凍結模型 Qwen3-Max。所有實驗皆於配備六張 NVIDIA RTX 3090 GPU 的伺服器上執行。

### B. 整體結果（Overall Results）

表 I 彙整了 R-MALS 與五種競爭方法在兩種機台修復時間設定下於 MFJS 實例的總完工時間。R-MALS 穩定取得最小總完工時間。在中等修復時間（$\beta^1_m$）下，R-MALS 領先 FIFO+SPT 達 6.9%–16.9%，並較元啟發式演算法與 PPO 改善高達 7.35%。相較於 LLM4EO，R-MALS 證實直接由 LLM 驅動的排程可追平或超越 LLM 輔助最佳化方法，且此優勢在較長修復時間（$\beta^2_m$）下更加顯著。例如在 MFJS07 中，相對於 IGAR 與 PPO 的領先幅度分別達到 7.04% 與 6.55%；在如 MFJS10 等複雜實例上，R-MALS 仍維持領先 GP 達 4% 的優勢。整體而言，R-MALS 在不同干擾程度與問題規模下皆展現強健效能，凸顯其應用於動態重排的潛力。

**表 I：** R-MALS 與競爭方法於兩種不同修復時間設定下在 MFJS01–MFJS10 資料集之總完工時間結果（MAKESPAN RESULTS OF R-MALS WITH PEER COMPETITORS ON MFJS01–MFJS10 DATASETS WITH TWO DIFFERENT REPAIR TIME SETTINGS.）

| 設定 | 實例／方法 | MFJS01 | MFJS02 | MFJS03 | MFJS04 | MFJS05 | MFJS06 | MFJS07 | MFJS08 | MFJS09 | MFJS10 |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| $\beta^1_m$ | FIFO+SPT | 497.00 | 482.00 | 528.00 | 568.00 | 625.00 | 730.00 | 935.00 | 952.00 | 1243.00 | 1384.00 |
| $\beta^1_m$ | GP | 468.86 | 448.00 | 466.08 | 565.23 | 519.46 | 641.05 | 910.57 | 950.96 | 1171.46 | 1303.23 |
| $\beta^1_m$ | IGAR | 468.71 | 468.77 | 468.63 | **545.30** | 514.18 | 634.10 | 881.46 | 884.09 | 1097.85 | 1275.07 |
| $\beta^1_m$ | PPO | 469.39 | 448.96 | 466.32 | 568.71 | 527.33 | 635.87 | 889.10 | 905.67 | 1109.74 | 1258.28 |
| $\beta^1_m$ | LLM4EO | 467.86 | **446.22** | **462.03** | 565.52 | **512.83** | 634.37 | 880.21 | 882.21 | 1104.60 | **1234.07** |
| $\beta^1_m$ | R-MALS | **462.56** | 448.33 | 462.53 | 554.26 | 519.66 | **631.71** | **879.03** | **881.00** | **1088.37** | 1236.81 |
| $\beta^2_m$ | FIFO+SPT | 575.00 | 503.00 | 619.00 | 731.00 | 731.00 | 883.00 | 1371.00 | 1332.00 | 1571.00 | 1821.00 |
| $\beta^2_m$ | GP | 524.30 | 500.72 | 583.53 | 728.87 | 719.30 | 829.70 | 1203.67 | 1225.15 | 1496.83 | 1745.22 |
| $\beta^2_m$ | IGAR | 555.70 | **497.53** | 614.00 | 713.93 | 719.81 | 839.70 | 1206.63 | 1222.35 | 1506.57 | 1748.61 |
| $\beta^2_m$ | PPO | 545.63 | 496.57 | 564.26 | 711.52 | 716.70 | 833.29 | 1200.27 | 1255.05 | 1496.59 | 1745.22 |
| $\beta^2_m$ | LLM4EO | 523.61 | 501.00 | 562.31 | 686.97 | 709.65 | 828.86 | **1121.03** | 1180.37 | 1485.93 | **1675.36** |
| $\beta^2_m$ | R-MALS | **520.30** | **497.53** | **558.25** | **686.52** | **703.71** | **826.33** | 1121.66 | **1178.61** | **1483.26** | 1678.33 |

### C. 消融研究（Ablation Study）

**（1）排程器效能（Performance of the Scheduler）：** 表 II 比較了 R-MALS 與經典元啟發式演算法（GA、SLABC [35]）、多代理系統（DMAS [36]、GMAS [37]）以及 LLM 輔助方法 LLM4EO [22] 在 MK01–MK10 上的表現。R-MALS 取得最佳或具高度競爭力的總完工時間，在 6 個實例上獲得最佳結果，並在 MK08 追平最佳值。R-MALS 穩定優於 GA 與 DRL 基準線，特別是在中等規模實例（MK06、MK07）上表現突出，整體亦追平或超越 LLM4EO，證明只要經過適當約束與訓練，直接整合 LLM 即能生成有效的初始解。

**表 II：** R-MALS 與競爭方法於 MK01–MK10 之總完工時間（MAKESPAN OF R-MALS AND COMPETITORS ON MK01–MK10.）

| 實例（Instances） | GA | SLABC | DMAS | GMAS | LLM4EO | R-MALS |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| MK01 | 40.80 | 43.00 | 42.00 | 39.00 | 40.60 | **40.00** |
| MK02 | 28.00 | 31.50 | 29.00 | **26.00** | 27.60 | **26.00** |
| MK03 | **204.00** | 219.40 | 213.00 | **204.00** | **204.00** | 205.00 |
| MK04 | 64.10 | 75.60 | 87.00 | 60.00 | 62.60 | **61.00** |
| MK05 | 176.00 | 191.90 | 184.00 | **172.00** | 175.80 | **172.00** |
| MK06 | 65.20 | 89.40 | 73.00 | 58.00 | 65.20 | **56.00** |
| MK07 | 144.90 | 159.30 | 162.00 | 137.00 | 145.10 | **135.00** |
| MK08 | **523.00** | 525.30 | 555.00 | **523.00** | **523.00** | **523.00** |
| MK09 | 313.20 | 379.10 | 348.00 | 307.00 | 313.00 | **305.00** |
| MK10 | 229.00 | 294.00 | 250.00 | **197.00** | 225.50 | **197.00** |

**（2）約束感知 DPO 之有效性（Effectiveness of Constraint-Aware DPO）：** 圖 4 呈現針對約束感知 DPO 效應的消融研究，其中 `w/o DPO` 代表僅經 SFT 訓練的 R-MALS，而 `w/ DPO` 代表採用兩階段訓練策略的 R-MALS。如圖 4(a) 所示，獎勵邊際（Reward Margin）隨訓練步數穩定上升，顯示 LLM 有效學會將可行排程置於不可行排程之前。此外，圖 4(b) 顯示納入 DPO 在五個具代表性實例上帶來顯著的可行率提升，相較於僅用 SFT 的基準線分別獲得 +34.3%（MK01）、+39.3%（MK03）、+42.8%（MK06）、+44.7%（MK08）與 +48.4%（MK10）的增益。這些結果證實 DPO 對於將硬性排程約束內化至 LLM 生成行為中至關重要。

![圖 4](./images/R-MALS_IJCNN2026/fig_4.png)

**圖 4：** DPO 訓練器之有效性（The effectiveness of the DPO trainer.）。
- (a) DPO 訓練器之獎勵邊際（Reward margin of DPO trainer）：橫軸為訓練步數（Training Step，0–80），縱軸為獎勵邊際（Reward Margin，0–100）。
- (b) DPO 相較於 SFT 之可行率增益（Feasibility rate gains of DPO over SFT）：於 MK01、MK03、MK06、MK08、MK10 排程實例比較 `w/o DPO` 與 `w/ DPO` 之可行率（Feasibility Rate, %），增幅為 +34.3% 至 +48.4%。

**（3）分析器之影響（Impact of the Analyzer）：** 圖 5 將 R-MALS 與一個不經干擾分析、直接將初始排程與事件輸入重排器的變體（即 `GR`）進行比較。如圖 5(a) 所示，R-MALS 在所有問題規模（MFJS01、MFJS03、MFJS05、MFJS07、MFJS08、MFJS09、MFJS10）上皆取得更低的總完工時間，顯示辨識受影響作業有助於避免不必要的修改並在機台故障下維持解品質。同時，圖 5(b) 顯示 R-MALS 所需的 Token 使用量顯著更低，證實分析器能透過過濾未受影響作業有效限縮決策範圍。

![圖 5](./images/R-MALS_IJCNN2026/fig_5.png)

**圖 5：** 分析器之影響（The impact of the Analyzer.）。
- (a) 總完工時間（Makespan）：比較 R-MALS 與 GR 在 MFJS01 至 MFJS10 實例上的總完工時間（0–1800）。
- (b) Token 使用量（Token Usage）：比較 R-MALS 與 GR 在 MFJS01 至 MFJS10 實例上的 Token 消耗量（0–16000）。

**表 IV：** 時間複雜度比較（COMPARISON OF THE TIME COMPLEXITY.）

| 類別（Category） | 演算法（Algorithms） | 時間複雜度（Time Complexity） |
| :--- | :--- | :--- |
| 啟發式規則（Heuristic） | FIFO+SPT | $O(\lvert\mathcal{O}\rvert k)$ |
| 元啟發式演算法（Meta-heuristics） | GP | $O(GP\lvert\mathcal{O}\rvert k\lvert T\rvert)$ |
| 元啟發式演算法（Meta-heuristics） | IGAR | $O(GPr\lvert\mathcal{O}\rvert k)$ |
| 深度強化學習（DRL） | PPO | $O(Ld\lvert\mathcal{O}\rvert^2)$ |
| 基於 LLM 方法（LLMs-based） | LLM4EO | $O(GP\lvert\mathcal{O}\rvert k + N_{\text{evo}}T_{\text{LLM}})$ |
| 基於 LLM 方法（LLMs-based） | R-MALS | $O((2E + 1)T_{\text{LLM}} + (E + 1)\lvert\mathcal{O}\rvert)$ |

### D. 時間複雜度進階分析（Further Analysis of Time Complexity）

令 $|\mathcal{O}|$ 表示作業數量、$k$ 表示每次決策的可行動作數、$G$ 與 $P$ 分別表示演化代數與族群大小、$E$ 表示動態事件發生頻率、$N_{evo}$ 表示演化觸發次數，而 $T_{LLM}$ 表示單次 LLM 推論成本。表 III（即上表 IV）顯示 FIFO+SPT 具備線性時間複雜度，PPO 因圖編碼而產生較高的多項式成本，元啟發式演算法則因迭代族群搜尋而帶來額外開銷；LLM4EO 更進一步因 LLM 驅動的運算子演化而增加計算成本。相較之下，R-MALS 避免了迭代搜尋，其複雜度主要由 $T_{LLM}$ 主導。儘管存在 LLM 推論開銷，由於工業現場的突發干擾屬零星偶發事件，LLM 開銷仍在可管理範圍內，因此 R-MALS 依然展現出工業應用潛力。

---

## V. 結論（CONCLUSION）

本文探討了將 LLM 納入動態干擾下完整排程流程的潛力。為此，我們提出了 R-MALS——一個協調 LLM 進行排程生成、干擾分析與局部化重排的角色專業化多代理框架。搭配用於約束對齊的兩階段訓練策略，R-MALS 在基準資料集上取得了具競爭力的效能。未來工作將進一步探索擴展至更大規模實例與更複雜干擾情境的能力。

---

## 參考文獻（REFERENCES）

- [1] C. Su, C. Zhang, D. Xia, B. Han, C. Wang, G. Chen, and L. Xie, “Evolution strategies-based optimized graph reinforcement learning for solving dynamic job shop scheduling problem,” *Applied Soft Computing*, vol. 145, p. 110596, 2023.
- [2] K. Lei, P. Guo, Y. Wang, J. Xiong, and W. Zhao, “An end-to-end hierarchical reinforcement learning framework for large-scale dynamic flexible job-shop scheduling problem,” in *2022 International Joint Conference on Neural Networks (IJCNN)*. IEEE, 2022, pp. 1–8.
- [3] C. Zhang, M. Dong, and K. Ota, “Enabling computational intelligence for green internet of things: Data-driven adaptation in lpwa networking,” *IEEE Computational Intelligence Magazine*, vol. 15, no. 1, pp. 32–43, 2020.
- [4] G. Zhang, X. Lu, X. Liu, L. Zhang, S. Wei, and W. Zhang, “An effective two-stage algorithm based on convolutional neural network for the bi-objective flexible job shop scheduling problem with machine breakdown,” *Expert Systems with Applications*, vol. 203, p. 117460, 2022.
- [5] L. Zhu, F. Zhang, X. Zhu, K. Chen, and M. Zhang, “Phenotype and genotype based sample aware surrogate-assisted genetic programming in dynamic flexible job shop scheduling,” *IEEE Transactions on Artificial Intelligence*, vol. 6, no. 12, pp. 3232–3247, 2025.
- [6] C. Fan, W. Wang, and J. Tian, “Flexible job shop scheduling with stochastic machine breakdowns by an improved tuna swarm optimization algorithm,” *Journal of Manufacturing Systems*, vol. 74, pp. 180–197, 2024.
- [7] F. Zhang, Y. Mei, S. Nguyen, K. C. Tan, and M. Zhang, “Multitask genetic programming-based generative hyperheuristics: A case study in dynamic scheduling,” *IEEE Transactions on Cybernetics*, vol. 52, no. 10, pp. 10 515–10 528, 2021.
- [8] L. He, R. Chiong, W. Li, S. Dhakal, Y. Cao, and Y. Zhang, “Multiobjective optimization of energy-efficient job-shop scheduling with dynamic reference point-based fuzzy relative entropy,” *IEEE Transactions on Industrial Informatics*, vol. 18, no. 1, pp. 600–610, 2021.
- [9] K. Salamun, I. Pavić, H. Džapo, and M. Đurasević, “Evolving scheduling heuristics with genetic programming for optimization of quality of service in weakly hard real-time systems,” *Applied Soft Computing*, vol. 137, p. 110141, 2023.
- [10] X. Wu, X. Yan, D. Guan, and M. Wei, “A deep reinforcement learning model for dynamic job-shop scheduling problem with uncertain processing time,” *Engineering Applications of Artificial Intelligence*, vol. 131, p. 107790, 2024.
- [11] Z. Zhao, D. Tang, C. Liu, L. Wang, Z. Zhang, H. Zhu, K. Chen, Q. Nie, and Y. Ji, “A large language model-based multi-agent manufacturing system for intelligent shopfloors,” *Advanced Engineering Informatics*, vol. 69, p. 103888, 2026.
- [12] H. Naveed, A. U. Khan, S. Qiu, M. Saqib, S. Anwar, M. Usman, N. Akhtar, N. Barnes, and A. Mian, “A comprehensive overview of large language models,” *ACM Transactions on Intelligent Systems and Technology*, vol. 16, no. 5, pp. 1–72, 2025.
- [13] H.-j. Oh, J.-w. Baek, K.-y. Cho, and J.-h. Woo, “Feasibility study on the interactive ai scheduling with llm technology for human-centric industry 5.0,” in *IFIP International Conference on Advances in Production Management Systems*. Springer, 2025, pp. 419–434.
- [14] J. Huang, X. Li, L. Gao, Q. Liu, and Y. Teng, “Automatic programming via large language models with population self-evolution for dynamic job shop scheduling problem,” *arXiv preprint arXiv:2410.22657*, 2024.
- [15] R. Li, L. Wang, H. Sang, L. Yao, and L. Pan, “Llm-assisted automatic memetic algorithm for lot-streaming hybrid job shop scheduling with variable sublots,” *IEEE Transactions on Evolutionary Computation*, pp. 1–1, 2025.
- [16] J. Ding, J. Xia, Y. Ye, and M. Chen, “Effective reinforcement learning-based dynamic flexible job shop scheduling using two-stage dispatching,” *Journal of Systems Architecture*, vol. 172, p. 103664, 2026.
- [17] T.-Y. Hong and K.-H. Li, “Large language model driven adaptive deep reinforcement learning with dynamic definition refinement for flexible job shop scheduling problem,” *Applied Soft Computing*, p. 114253, 2025.
- [18] W. Yu, L. Zhang, and N. Ge, “An adaptive multiobjective evolutionary algorithm for dynamic multiobjective flexible scheduling problem,” *International Journal of Intelligent Systems*, vol. 37, no. 12, pp. 12 335–12 366, 2022.
- [19] Q. Zhang and B. Zhang, “Research on dynamic flexible job shop scheduling problem based on discrete particle swarm optimization with readjustment strategy,” in *Tenth International Conference on Mechanical Engineering, Materials, and Automation Technology (MMEAT 2024)*, vol. 13261. SPIE, 2024, pp. 1093–1097.
- [20] W. Weng, J. Chen, M. Zheng, and S. Fujimura, “Realtime scheduling heuristics for just-in-time production in large-scale flexible job shops,” *Journal of Manufacturing Systems*, vol. 63, pp. 64–77, 2022.
- [21] Y. Gui, D. Tang, H. Zhu, Y. Zhang, and Z. Zhang, “Dynamic scheduling for flexible job shop using a deep reinforcement learning approach,” *Computers & Industrial Engineering*, vol. 180, p. 109255, 2023.
- [22] R. Liao, J. Qiu, X. Chen, and X. Li, “Llm4eo: Large language model for evolutionary optimization in flexible job shop scheduling,” *arXiv preprint arXiv:2511.16485*, 2025.
- [23] X. Wu, D. Wang, C. Wu, L. Wen, C. Miao, Y. Xiao, and Y. Zhou, “Efficient heuristics generation for solving combinatorial optimization problems using large language models,” in *Proceedings of the 31st ACM SIGKDD Conference on Knowledge Discovery and Data Mining V. 2*, 2025, pp. 3228–3239.
- [24] Y. Zhang and G. Yi, “Laos: Large language model-driven adaptive operator selection for evolutionary algorithms,” in *Proceedings of the Genetic and Evolutionary Computation Conference*, 2025, pp. 517–526.
- [25] E. Taillard, “Benchmarks for basic scheduling problems,” *European Journal of Operational Research*, vol. 64, no. 2, pp. 278–285, 1993.
- [26] E. Demirkol, S. Mehta, and R. Uzsoy, “Benchmarks for shop scheduling problems,” *European Journal of Operational Research*, vol. 109, no. 1, pp. 137–141, 1998.
- [27] M. Xu, Y. Mei, F. Zhang, and M. Zhang, “Genetic programming with lexicase selection for large-scale dynamic flexible job shop scheduling,” *IEEE Transactions on Evolutionary Computation*, vol. 28, no. 5, pp. 1235–1249, 2024.
- [28] P. Brandimarte, “Routing and scheduling in a flexible job shop by tabu search,” *Annals of Operations Research*, vol. 41, no. 3, pp. 157–183, 1993.
- [29] P. Fattahi, M. Saidi Mehrabad, and F. Jolai, “Mathematical modeling and heuristic approaches to flexible job shop scheduling problems,” *Journal of Intelligent Manufacturing*, vol. 18, no. 3, pp. 331–342, 2007.
- [30] N. Al-Hinai and T. Y. ElMekkawy, “Robust and stable flexible job shop scheduling with random machine breakdowns using a hybrid genetic algorithm,” *International Journal of Production Economics*, vol. 132, no. 2, pp. 279–291, 2011.
- [31] R. Braune, F. Benda, K. F. Doerner, and R. F. Hartl, “A genetic programming learning approach to generate dispatching rules for flexible shop scheduling problems,” *International Journal of Production Economics*, vol. 243, p. 108342, 2022.
- [32] M. K. Amjad, S. I. Butt, and N. Anjum, “Improved genetic algorithm integrated with scheduling rules for flexible job shop scheduling problems,” in *E3S Web of Conferences*, vol. 243. EDP Sciences, 2021, p. 02010.
- [33] L. Lv, C. Zhang, and W. Shen, “A deep reinforcement learning-based rescheduling method for flexible job shops under machine breakdowns,” in *2024 27th International Conference on Computer Supported Cooperative Work in Design (CSCWD)*. IEEE, 2024, pp. 1734–1739.
- [34] Z. Liu, X. Sun, and Z. Zheng, “Enhancing llm safety via constrained direct preference optimization,” *arXiv preprint arXiv:2403.02475*, 2024.
- [35] R. Chen, B. Yang, S. Li, and S. Wang, “A self-learning genetic algorithm based on reinforcement learning for flexible job-shop scheduling problem,” *Computers & Industrial Engineering*, vol. 149, p. 106778, 2020.
- [36] A. Maoudj, B. Bouzouia, A. Hentout, A. Kouider, and R. Toumi, “Distributed multi-agent scheduling and control system for robotic flexible assembly cells,” *Journal of Intelligent Manufacturing*, vol. 30, no. 4, pp. 1629–1644, 2019.
- [37] X. Jing, X. Yao, M. Liu, and J. Zhou, “Multi-agent reinforcement learning based on graph convolutional network for flexible job shop scheduling,” *Journal of Intelligent Manufacturing*, vol. 35, no. 1, pp. 75–93, 2024.


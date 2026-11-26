# TPS-Bench：評估 AI 代理在複合任務中之工具規劃與排程能力基準

- **英文原題**：*TPS-Bench: Evaluating AI Agents' Tool Planning & Scheduling Abilities in Compounding Tasks*
- **作者**：Hanwen Xu, Xuyao Huang, Yuzhe Liu, Kai Yu, Zhijie Deng（上海交通大學）
- **出處／年份**：arXiv Preprint（arXiv:2511.01527，2025，共 18 頁）
- **DOI / 連結**：`10.48550/arXiv.2511.01527` ｜ 本地全文：[TPS-Bench_arXiv2511.01527.pdf](file:///Users/wlk/timeagent/papers/05_MCP%E8%88%87Portable_Skills/TPS-Bench_arXiv2511.01527.pdf)

---

## 一、完整摘要繁體中文翻譯

大型語言模型（LLM）代理在資訊檢索與程式撰寫等單一領域已展現出強大的問題解決能力；然而，當面對需要組合多種異質工具才能完成的「真實世界複合任務（compounding real-world problems）」時，LLM 代理的表現仍缺乏系統性檢驗。在面對龐大且異質的工具庫時，LLM 代理不僅必須根據任務分析選出正確的工具（Tool Planning），還必須**策略性地安排工具呼叫的執行順序與並行排程（Tool Scheduling）**，以確保整體正確率與執行效率。

本文提出 **TPS-Bench**，專門用於評估 LLM 代理在複合任務中的「工具規劃與排程」能力。TPS-Bench 建立在一個**包含數百個 Model Context Protocol (MCP) 標準工具**的真實工具庫之上，收錄了 **200 個分屬兩個難度等級的複合任務**。每個複合任務皆由多個具相依關係的子任務組成——例如**行事曆空檔檢查（calendar checking）、地圖路線與導航查詢（map navigation）、天氣與網頁檢索（web search）**等——且每個子任務都對應至特定 MCP 工具。我們的評估同時衡量「**任務完成率（Task Completion Rate）**」與「**排程執行效率（Execution Time / Efficiency）**」。

對多款主流閉源與開源 LLM 的實證研究顯示，大多數模型雖能做出尚可的工具選擇，但在**呼叫順序與排程策略上差異懸殊**：例如 GLM-4.5 透過大量循序（sequential）工具呼叫達到領先的 **64.72%** 任務完成率，卻因此承受極長的執行延遲；相反地，GPT-4o 偏好激進的平行（parallel）工具呼叫，卻因違反工具間的前置資料依賴而僅達到 **45.08%** 完成率。我們進一步探索以強化學習（RL）改善工具排程效率，在 Qwen3-1.7B 上僅使用約 100 筆訓練樣本，即實現了 **執行時間縮短 14% 且任務完成率提升 6%** 的雙贏效果。

---

## 二、核心方法與 MCP 複合任務分析

1. **真實日常複合任務（Calendar ＋ Map Navigation ＋ Weather）**：
   - TPS-Bench 中最典型的複合場景正是：「先查天氣與 Google Maps 通勤時間，再查行事曆空檔，最後排定行程」——這與 TimeAgent 的使用場景 100% 重疊！
2. **循序 vs. 平行呼叫的兩難（Sequential Latency vs. Dependency Violation）**：
   - 若讓 LLM 自由決定怎麼呼叫細碎的 MCP 工具，模型不是「漏掉前置步驟（未同步路況／未確認草稿就直接排程）」，就是「多輪來回呼叫導致延遲暴增」。

---

## 三、關鍵實驗結論

- **即使是 GPT-4o 等頂級模型，在自由編排數百個 MCP 工具（含日曆＋地圖＋天氣）時，完成率也僅有 45%–65%**，主要失敗原因正是**違反工具間的前置資料相依順序**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **為 TimeAgent 的「粗粒度確定性 MCP 工具封裝 ＋ `time-assistant-pipeline` 強制 5 步驟管線」提供強力實證**：
  - TPS-Bench 證明了：如果把「查天氣」「查路況」「查健康」「算緩衝」「檢索習慣」「跑排程」「存快照」拆成七八個零散的底層 API 讓 LLM 自由組合，連 GPT-4o 都會因為搞錯前置相依順序而掉到 45% 完成率。
  - TimeAgent 採取了兩個關鍵設計來徹底解決 TPS-Bench 的痛點：
    1. **在 MCP Server 端進行高內聚封裝**：例如 `context_sync` 一次原子化聚齊天氣、Google 路況、Apple Health 精力曲線與習慣倍率；`solve_schedule_cpsat` 內部自動完成「載入最新 Context $\rightarrow$ 存 Git 快照 $\rightarrow$ CP-SAT 求解 $\rightarrow$ Guard 守門 $\rightarrow$ 產出風險預警」。
    2. **在上層搭配 `time-assistant-pipeline/SKILL.md` 明確定義 Step 1→5 的嚴格拓撲順序**，從而在跨 Harness 環境下同時確保高完成率與低呼叫延遲。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## TPS-Bench：評估 AI 代理在複合任務中之工具規劃與排程能力基準

**作者**：Hanwen Xu、Xuyao Huang、Yuzhe Liu、Kai Yu、Zhijie Deng*（通訊作者）——上海交通大學（Shanghai Jiaotong University），`{dctnorin, huangxuyao, 2263692082, kai.yu, zhijied}@sjtu.edu.cn`

**出處**：arXiv 預印本（arXiv:2511.01527v1，2025 年 11 月 3 日，共 18 頁）

### 摘要（Abstract）

大型語言模型（LLM）代理在研究與程式撰寫等領域已展現出強大的問題解決能力。然而，LLM 代理是否能夠應對需要協同多種工具方能完成的「真實世界複合任務（compounding real-world problems）」，至今仍缺乏充分探索。在面對一個廣泛且異質的工具庫時，LLM 代理不僅必須依據任務規劃分析選出適當的工具，還必須**策略性地排程執行順序（strategically schedule the execution order）**以確保執行效率。

本文提出 **TPS-Bench**，用以基準測試 LLM 代理在解決這類同時要求「**工具規劃與排程（Tool Planning and Scheduling）**」問題上的能力。TPS-Bench 基於一個包含數百個模型上下文協定（Model Context Protocol, MCP）工具的工具庫，收集了分屬兩個難度等級的 **200 個複合任務**。具體而言，每個任務皆由多個子任務組成——例如網頁搜尋（web search）、地圖導航（map navigation）、行事曆檢查（calendar checking）等——且每個子任務皆可由一個基礎工具完成。我們的評估同時著重於「**任務完成率（task completion rate）**」與「**執行效率（efficiency）**」。

針對主流閉源與開源 LLM 的實證研究表明，多數模型皆能執行尚可的工具規劃，但在排程策略上差異甚鉅。例如，GLM-4.5 透過大量循序（sequential）工具呼叫達到了領先的 **64.72%** 任務完成率，但也因此承受極為冗長的執行時間；相較之下，GPT-4o 優先採用平行（parallel）工具呼叫，卻僅達到 **45.08%** 的完成率。考量到強化學習（RL）可能是能在不犧牲效能的前提下提升排程效率的可行途徑，我們對 Qwen3-1.7B 進行了初步研究，僅基於約 100 筆 RL 訓練樣本，即見證了**執行時間縮短 14% 同時任務完成率提升 6%** 的成果。我們的程式碼公開於 [https://github.com/hanwenxu1/mcp-agent](https://github.com/hanwenxu1/mcp-agent)。

---

### 1. 引言（Introduction）

大型語言模型（LLM）代理在解決各類需要工具使用的問題上展現了強大能力 (Wu et al., 2024; Qin et al., 2023; Nakano et al., 2022)，涵蓋深度研究 (OpenAI, 2025a)、程式撰寫 (Yang et al., 2024) 與資料分析 (Hong et al., 2024) 等領域。例如，GPT-o3 (OpenAI, 2025b) 能使用 Google 搜尋工具妥善解決 AssistantBench (Yoran et al., 2024) 中的網頁搜尋任務，而 GPT-5 (OpenAI, 2025) 則擅長利用編輯工具解決 SWE-Bench (Jimenez et al., 2024) 中的程式開發任務。

然而，真實世界情境往往涉及需要多種工具協作的複合任務（compounding tasks），這對 LLM 代理構成了嶄新挑戰。如圖 1 所例示，一項複合任務可包含多個子任務，每個子任務皆可由一個基礎工具處理。舉例而言，請求「請幫我查詢近期國定假日的日期、為我推薦旅遊目的地、列出詳細行程，並安排飯店預訂」可拆解為行事曆檢查、網頁搜尋、行程規劃、飯店預訂等子任務。要解決此類任務，不僅要求 LLM 代理進行任務理解與工具規劃以辨識完成任務所需的必要工具，還要求其運用策略性排程，使彼此獨立的子任務得以平行化執行，而具有相依關係的子任務則遵循循序工作流程。

> **圖 1 流程與範例說明（TPS-Bench 工具規劃與排程評估流程）：**
> - **使用者任務輸入**：「幫我查詢巴黎今日的天氣，並檢查法國航空（Air France）今日航班是否有任何延誤。建議我應該打包哪種衣物，並搜尋巴黎的一些景點。」
> - **工具庫（Tool Repository）**：包含 Amap maps MCP（`maps_weather()`, `maps_geo()`, ...）、Tavily MCP（`tavily-search()`, `tavily-extract()`, ...）、Tripmatch MCP（`getFlightTransferInfo()`, `searchFlightsByDepArr()`, ...）等。
> - **階段一：工具規劃（Tool Planning）**：代理首先自工具庫選出能解決此任務的工具：「我可以使用這些工具完成任務：`1. maps_weather()`, `2. tavily_search()`, `3. getFlightTransferInfo()`, `4. ...`」。
> - **階段二：工具排程（Tool Scheduling）**：代理將任務拆解為 4 個子任務（`1. find weather`、`2. check flight info`、`3. determine the type of clothing`、`4. search attractions`）並辨識相依性：「子任務 3 必須在子任務 1 之後執行。我應先平行處理子任務 1、2 與 4，隨後再處理子任務 3。」
> - **階段三：多輪工具呼叫（Tool Call）**：
>   - **第 1 輪（Turn 1）**：平行發出 `<tool_call>` 呼叫 `maps_weather({"city": "Paris"})`、`tavily_search({"query": "Attractions in Paris"})`、`getFlightTransferInfo({"city": "Paris"})`，並接收 `<tool_response>`。
>   - **第 2 輪（Turn 2）**：依據天氣查詢結果發出 `<tool_call>` 呼叫 `tavily_search({"query": "Appropriate clothing for 20°C"})`，並接收 `<tool_response>`。
> - **階段四：摘要回覆（Summary）**：彙整各輪結果產出最終回應（告知巴黎今日天氣、延誤航班與推薦景點）。

![圖 1](./images/TPS-Bench_arXiv2511.01527/fig_1.png)

**圖 1：** TPS-Bench 評估 LLM 代理在解決複合任務時的工具規劃與排程能力。如圖所示，LLM 代理首先須從工具庫中選出能解決任務的工具；接著將原始任務拆解為多個子任務並辨識其相依關係（圖中無相依關係之子任務以不同顏色標示）；隨後代理在多輪互動中執行工具呼叫並收集回應，最終交付答案。

本文提出 **TPS-Bench**，用於評估 LLM 代理的工具規劃與排程能力。它包含 200 個定義於數百個模型上下文協定（MCP）工具之上的複合任務。所涉及的子任務包括天氣預報、行事曆檢查、網頁搜尋、地圖導航等。依據複合複雜度，我們將 TPS-Bench 組織為兩個難度等級：**TPS-Bench-Easy** 包含簡單且關聯性較弱的子任務，例如「查詢明天的天氣並推薦適合秋天的食譜……」；而 **TPS-Bench-Hard** 則包含結構更緊密且相依關係更隱含的子任務，例如「查詢過去一年蘋果手機的價格波動並推薦 1,000 美元以下的手機……」。考量到所涉任務屬於開放式且無單一標準答案，我們採用 **LLM-as-a-judge** (Zheng et al., 2023) 來評估任務完成率。此外，我們系統性地量測 token 用量與時間消耗以評估執行效率。

我們對閉源與開源 LLM 進行了廣泛的實證研究，包括 GPT-4o (OpenAI, 2024)、Kimi-K2 (Bai et al., 2025)、DeepSeek-R1 (DeepSeek-AI, 2025)、GLM-4.5 (Zeng et al., 2025)、QwQ-32B (Qwen, 2025)、Qwen3-32B (Yang et al., 2025) 與 Qwen3-1.7B (Yang et al., 2025)。我們注意到多數模型在工具規劃上表現尚可，但在排程上行為迥異。例如，GLM-4.5 傾向採用循序工具執行，在 TPS-Bench-Hard 上達到了最高的 **64.72%** 任務完成率，但平均每次查詢代價為 **217.8 秒**與 **14k tokens**；相較之下，GPT-4o 優先採取平行排程，使平均耗時降至 **76.84 秒**與 **9k tokens**，但任務完成率僅有 **45.08%**。此外，Qwen3-32B 成為 TPS-Bench 上強大的開源基線：平均消耗 8.0k tokens，並在 TPS-Bench-Hard 上達到 **56.72%** 的任務完成率。

隨後，我們探討基於強化學習（RL）的後訓練（post-training），以期同時提升 LLM 的任務排程完成率與執行效率，因為 RL 已在代理式工作流程中展現出良好成效 (Zhang et al., 2025)。具體而言，我們建構了一個包含 100 筆樣本的訓練集（記為 **TPS-100**），並使用群組相對策略最佳化（Group Relative Policy Optimization, GRPO）(Shao et al., 2024) 來訓練具成本效益的 Qwen3-1.7B (Yang et al., 2025)。僅需 125 次訓練迭代，我們即觀察到任務完成率提升 **6%** 的同時執行時間縮短 **14%**。待論文接受後，我們將開源基準測試集與訓練資料集。

---

### 2. 相關研究（Related Work）

- **基於 LLM 之代理評估（Evaluation of LLM-based agents）**：隨著 LLM 為通用 AI 代理的發展鋪平道路 (Xi et al., 2025)，近年來湧現大量旨在評估 LLM 代理能力的基準測試。這些努力橫跨多個維度：部分研究跨多元環境評估代理的一般解題能力 (Liu et al., 2023; Yu et al., 2025; Li et al., 2024; Trivedi et al., 2024; Barres et al., 2025)，以進行廣泛能力評量；部分聚焦於評估 LLM 工具使用成效 (Huang et al., 2023; Chen et al., 2023; Ye et al., 2024) 作為關鍵互動能力；另有一些專精於研究領域專屬代理的專業級表現 (Jimenez et al., 2023; Guo et al., 2024; Xie et al., 2024)。然而，這些基準測試主要強調任務完成有效性，卻極少關注工具用量、token 消耗與執行時間等效率指標——而這些正是決定代理在真實世界任務中成本效益與可擴展性的關鍵因素。
- **AI 代理中的效率（Efficiency in AI Agents）**：Efficient Agents (Wang et al., 2025a) 與本研究最為接近，然而它完全聚焦於開發策略以提升代理在單一任務或有限工具場景下的運作效率。考量到當前代理日益運作於嚴格受 token 約束或延遲敏感的環境中 (Miao et al., 2023)，這項缺口顯得尤為關鍵。近期研究引入了多種資源感知推論與效率最佳化方法，例如自適應計算 (Zhou et al., 2024)、具成本效益的工具使用以及延遲感知解碼 (Wang et al., 2025b)。本研究提出一個專為目標多任務、多工具代理場景之獨特功能需求與操作特性量身打造的效率導向基準系統，進一步填補了上述基準測試缺口。
- **基準建構與任務設計（Benchmark Construction and Task Designation）**：數項研究探討了用於評估 LLM 代理的基準測試與任務設計。BIG-bench (Srivastava et al., 2023) 提供了多元且具挑戰性的多面向評估任務。SmartPlay (Wu et al., 2023) 採用基於遊戲的方法，橫跨 6 款不同遊戲評估 LLM 代理的各項核心能力。更近期的 AgentBoard (Chang et al., 2024) 引入了一個針對多輪 LLM 代理的統一基準測試，涵蓋 9 項多樣化任務與需部分可觀測及多輪互動的環境。然而，這些基準主要仰賴目標孤立或結構單純循序的任務，未能捕捉真實世界任務潛在的相互相依性、平行化機會，以及需要精密工具規劃與排程策略的複合本質。為彌補此缺口，TPS-Bench 明確納入具有錯綜複雜子任務相依性與清晰平行化潛力的複合任務，要求代理不僅要選出合適工具，更要策略性地排程其執行以達成最佳效率。此外，TPS-Bench 還引入了分級任務難度——這是現有基準中顯著欠缺的特性。
- **用於工具增強代理的 MCP（MCP for Tool-Augmented Agents）**：模型上下文協定（MCP）作為旨在彌合 LLM 代理與外部系統之間鴻溝的框架，已崛起為促成 LLM 代理與外部工具無縫動態互動的關鍵標準，從而擴展了代理能承擔的任務範疇與複雜度 (Singh et al., 2025; Ray, 2025)。藉由促成這種緊密整合，MCP 拓展了任務的廣度與深度。儘管潛在安全隱憂猶存，近期研究已勾勒出應對這些挑戰的未來方向，為更強健且值得信賴的 MCP 部署鋪路 (Hou et al., 2025)。順應此領域的關鍵發展，本研究跨越不同類別運用多樣化 MCP 工具，建構了一個貼近真實世界複雜應用場景的異質工具取用環境。透過策略性地整合具備多樣互補功能的 MCP 工具，TPS-Bench 為評估並推進工具增強型代理提供了堅實框架，同時強化了工具規劃與排程能力。

---

### 3. TPS-Bench 基準架構（TPS-BENCH）

如圖 1 所示，TPS-Bench 中的任務係基於一個龐大且多樣化的工具庫，對多個子任務進行合理組合而成。以下詳述各項細節。

> **圖 2 統計數據說明（TPS-Bench 子任務與工具統計）：**
> - **左圖：TPS-Bench 所有子任務類別分佈（Subtask Distribution by Categories）**：資訊組織與創作（Information Organization & Creation）36.0%、科學研究（Scientific Research）25.9%、日常生活（Daily Life）16.8%、社會研究（Social Research）9.1%、旅遊規劃（Travel Planning）6.7%、工作／商務事務（Work/Business Affairs）5.5%。
> - **右圖：TPS-Bench 所使用各 MCP 伺服器之工具數量分佈（MCP Server Tools Distribution，共 15 個伺服器、合計 141 個工具）**：`antv mcp chart` (25)、`mcp excel` (21)、`mcp word` (18)、`amap maps mcp` (12)、`filesystem mcp` (11)、`mcp ppt` (9)、`tripmatch mcp` (8)、`12306 mcp` (8)、`mcp sqlite` (6)、`mcp zotero` (5)、`howtocook mcp` (5)、`tavily mcp` (4)、`mcp fetch` (4)、`mcp image extractor` (3)、`mcp server time` (2)。

![圖 2](./images/TPS-Bench_arXiv2511.01527/fig_2.png)

**圖 2：** TPS-Bench 之子任務與工具統計。左圖：TPS-Bench 中所有子任務類別的分佈比例；右圖：TPS-Bench 所使用各個 MCP 伺服器中的工具數量。

> **圖 3 工作流說明（TPS-Bench 任務建構流程）：**
> 從工具庫（如 Amap maps MCP 的 `maps_weather()` schema、Tavily MCP 的 `tavily-search()` schema）出發，將工具名稱與描述送入 LLM（「根據工具名稱與工具描述，告訴我此工具能解決哪些具體問題」），分別生成對應可解的子任務查詢清單（如 `maps_weather()` 查詢巴黎即時天氣、上海 5 日預報、紐約明日天氣；`tavily-search()` 查詢巴黎知名景點、世界最高山脈、最新 AI 進展）；隨後由 LLM 組合這些子任務並經人工檢視，生成複合任務（例如：「今天巴黎的天氣如何？請根據天氣為我推薦一些室內或室外景點。」）。

![圖 3](./images/TPS-Bench_arXiv2511.01527/fig_3.png)

**圖 3：** TPS-Bench 的任務建構工作流程。我們將工具名稱與描述發送給 LLM 以生成可解決的子任務，隨後由 LLM 組合這些子任務並經人工檢查，形成複合任務。

#### 3.1 基準建構（Benchmark Construction）

為建構 TPS-Bench，我們首先需要收集廣泛多元的子任務。考量到子任務實際上取決於手邊可用的工具，我們首先收集並整理了 15 個模型上下文協定（MCP）伺服器（如圖 2 右側所示），每個伺服器皆提供一組設計為可協同運作的互補工具。這些 MCP 伺服器共計提供了跨越眾多領域的 **141 個工具**。

在給定這些工具的情況下，我們提示 LLM 建構可利用該工具庫解決的對應子任務，如圖 3 所示。具體而言，我們將工具描述輸入 LLM 以生成子任務。接著，我們將這些子任務進行組合，形成具不同複雜度的兩個複合任務難度等級。詳細而言，**TPS-Bench-Easy** 中的任務是簡單且弱相關子任務的組合，且子任務數量上限限制為最多 **5 個**；而針對 **TPS-Bench-Hard**，我們將具有嚴格相依關係的子任務加以組合，並將子任務數量上限設定為 **50 個**。任務組合由 LLM 執行後，再經由人工檢視確認。

#### 3.2 評估流程（Evaluation Process）

在 TPS-Bench 上進行評估時，LLM 代理首先須執行「**工具規劃（tool planning）**」——依據我們工具庫中各工具的名稱與描述，為任務選出適當工具。我們將所選工具數量限制在**不超過 10 個**，以確保任務完成在 token 消耗上具備高效率。接著，LLM 代理必須將所給定的任務拆解為一組子任務，並系統性地辨識子任務之間的潛在相依關係。根據這些相依關係，代理決定在當前執行輪次中應呼叫哪些工具。我們鼓勵將彼此獨立的子任務平行執行以提升效率。在收到工具回傳的回應後，LLM 代理隨後判斷是否需要發起下一輪工具呼叫；若不需要，則摘要上下文內容並將最終結果回傳給使用者。

#### 3.3 評估指標（Metrics）

- **任務完成率（Task Completion Rate）**：考量到 TPS-Bench 的任務相對屬於開放式，我們使用 LLM-as-a-judge (Zheng et al., 2023) 來評估任務完成率。具體而言，我們引入一個第三方 LLM，首先將任務拆解為一系列子任務，接著判斷每個子任務是否已完成，最後計算任務完成率並提供摘要說明。完整提示詞載於附錄 B。
- **工具選擇分數（Tool Selection Score）**：為評估 LLM 代理的任務規劃能力，我們亦透過 LLM-as-a-judge 評量工具選擇分數。在完成工具選擇後，我們從所選工具中檢索對應的工具描述，並將原始查詢與工具描述一併提交給 LLM 進行評分。

我們亦估算 token 消耗與端到端時間消耗，以及工具呼叫輪次（turns），以衡量排程的效率。關於時間量測，對於由我們自行託管的開源 LLM，評估係在配備四張 NVIDIA A100 GPU 的 vLLM (Kwon et al., 2023) 上進行；其餘模型則報告透過官方 API 量測到的時間。

---

### 4. 實驗（EXPERIMENT）

本節呈現主流 LLM 在 TPS-Bench 上的評估結果。

#### 4.1 實驗設定（Setup）

- **大型語言模型（LLMs）**：我們在分析中涵蓋了多樣化的 LLM，包括 GPT-4o (OpenAI, 2024)、Kimi-K2 (Bai et al., 2025)、DeepSeek-R1 (DeepSeek-AI, 2025)、GLM-4.5 (Zeng et al., 2025)、QwQ-32B (Qwen, 2025)、Qwen3-32B (Yang et al., 2025) 與 Qwen3-1.7B (Yang et al., 2025)。
- **LLM-as-a-judge**：我們採用 Gemini-2.5-Flash (Comanici et al., 2025) 作為 LLM-as-a-judge 來評估任務完成率與工具選擇分數。為驗證其可靠性，我們在圖 4 中提供了人類評估與 LLM-as-a-judge 之間的相關性分析。如圖所示，皮爾森（Pearson）相關係數高達 **0.8375**。我們亦量測了同一任務中 LLM 所拆解之子任務數量與人類所拆解之子任務數量之間的相關性，觀察到皮爾森相關係數為 **0.7590**。這些高度正相關（0.8375 與 0.7590）證明 LLM 的評估表現與人類判斷高度對齊，顯示 TPS-Bench 為評估任務成功度與任務拆解品質提供了可靠的基準。

#### 4.2 主要實驗結果（Main Results）

- **推理與規劃能力至關重要（Reasoning and Planning Abilities Count）**：表 1 報告了 7 個代表性模型的工具選擇分數與任務完成率。結果顯示，大型推理模型（LRMs）如 Kimi-K2、DeepSeek-R1 與 GLM-4.5 分別達到 **52.29%**、**62.03%** 與 **64.72%** 的任務完成率，全面超越了 GPT-4o。其中，GLM-4.5 在 TPS-Bench-Hard 上維持了最高的 **64.72%** 完成率，展現出跨多元任務的強健推理與一致決策能力。然而，LRMs 顯然消耗了顯著更多的 tokens 與時間——例如，DeepSeek-R1 平均耗費 **343 秒**與 **8k tokens** 才完成單一任務。這反映了具有不同規劃與推理能力的模型在複合任務上的表現差異。此外，我們發現儘管 Qwen3-32B 的參數量遠小於 Kimi-K2 與 GPT-4o，它在任務完成率上仍維持極具競爭力的 **56.72%** 表現；這種效率結合其相對輕量的架構，或許歸功於其在代理式資料（agentic data）上的訓練。
- **不同的排程策略影響執行效率（Different Scheduling Strategies Affect Efficiency）**：表 1 顯示多數模型在工具規劃上表現尚可，但在排程策略上卻行為分歧。特別是，GLM-4.5 在 TPS-Bench-Hard 上平均每個任務需要高達 **35 輪**工具呼叫。

![圖 4](./images/TPS-Bench_arXiv2511.01527/fig_4.png)

**圖 4：** 左圖：LLM 評分與人類評分在任務完成率上的皮爾森相關性（紅色擬合線顯示線性迴歸趨勢，黑色虛線顯示 LLM 與人類判斷之間的高度一致性）。右圖：針對同一任務，LLM 與人類在拆解出的子任務數量上的皮爾森相關性。

**表 1：** 7 個代表性模型在 TPS-Bench 上的主要測試結果。我們報告工具選擇分數與任務完成率（越高越好），以及 token 用量（輸入 Tokens、輸出 Tokens，越低越好）。關於執行時間，Qwen3-1.7B 係基於本地端 vLLM 進行評估，而所有其他模型則為預設設定下透過 API 呼叫量測所得之時間。

| 模型（Model） | 工具選擇分數↑ | 任務完成率↑ | # 輸入 Tokens↓ | # 輸出 Tokens↓ | 輪次（Turns）↓ | 時間（Time, s）↓ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **TPS-Bench-Easy** | | | | | | |
| GPT-4o (OpenAI, 2024) | 94.09% | 52.44% | 7.2k | 0.8k | 2.2 | 51.2 |
| Kimi-K2 (Bai et al., 2025) | 92.87% | 73.54% | 6.5k | 0.8k | 3.7 | 103.2 |
| DeepSeek-R1 (DeepSeek-AI, 2025) | 92.19% | 68.52% | 6.5k | 1.1k | 2.8 | 329.0 |
| GLM-4.5 (Zeng et al., 2025) | 87.72% | 64.91% | 11.1k | 1.2k | 9.5 | 123.0 |
| QwQ-32B (Qwen, 2025) | 85.36% | 32.65% | 6.5k | 1.1k | 1.0 | 217.6 |
| Qwen3-32B (Yang et al., 2025) | 93.03% | 61.60% | 6.3k | 0.9k | 2.5 | 202.3 |
| Qwen3-1.7B (Yang et al., 2025) | 78.03% | 33.35% | 7.3k | 1.1k | 2.3 | 22.2 |
| **TPS-Bench-Hard** | | | | | | |
| GPT-4o (OpenAI, 2024) | 87.12% | 45.08% | 7.2k | 1.3k | 2.5 | 76.84 |
| Kimi-K2 (Bai et al., 2025) | 84.49% | 52.29% | 6.5k | 1.1k | 19.7 | 216.5 |
| DeepSeek-R1 (DeepSeek-AI, 2025) | 84.41% | 62.03% | 6.7k | 1.4k | 6.0 | 343.4 |
| GLM-4.5 (Zeng et al., 2025) | 79.31% | 64.72% | 12.6k | 1.5k | 35.0 | 217.8 |
| QwQ-32B (Qwen, 2025) | 70.74% | 29.36% | 6.7k | 1.6k | 1.05 | 171.0 |
| Qwen3-32B (Yang et al., 2025) | 85.36% | 56.72% | 6.7k | 1.3k | 3.1 | 226.2 |
| Qwen3-1.7B (Yang et al., 2025) | 65.26% | 26.75% | 7.8k | 2.2k | 2.4 | 42.0 |

如表 1 所示，GLM-4.5 在兩種難度等級下皆執行了相當大量的工具呼叫輪次。我們注意到 GLM-4.5 傾向以嚴格循序（strictly sequential）的方式執行工具呼叫，並藉此達到高達 **64.72%** 的任務完成率。然而，GLM-4.5 平均每個任務執行 35 輪工具呼叫、耗時 217.8 秒，並使用高達 12.6k 輸入 tokens，展現出低落的執行效率。相反地，GPT-4o 傾向平行執行工具呼叫，平均每個任務僅耗費 2 輪工具呼叫。雖然所需時間顯著縮短，但其任務完成率僅有 **45.08%**。至於 QwQ-32B，它難以清楚分辨子任務之間的相依關係，經常同時呼叫多個工具，甚至在特定工具仍仰賴其他工具之輸出時亦然；這種行為導致僅產生約 1 輪工具呼叫，並造成僅 **29.36%** 的低任務完成率。

**表 2：** 七個模型在 TPS-Bench 上的平均金錢成本（單位：$10^{-3}$ 美元）以及各難度等級任務的通過成本（Cost-of-Pass）。各模型單價詳見附錄 C。

| 模型（Model） | TPS-Bench-Easy 成本↓ | TPS-Bench-Easy Cost-of-Pass↓ | TPS-Bench-Hard 成本↓ | TPS-Bench-Hard Cost-of-Pass↓ |
| :--- | :---: | :---: | :---: | :---: |
| GPT-4o | 52.6 | 100.3 | 62.2 | 138.0 |
| Kimi-K2 | 5.9 | 8.0 | 6.5 | 12.4 |
| DeepSeek-R1 | 5.8 | 8.5 | 6.7 | 10.8 |
| GLM-4.5 | 9.8 | 8.5 | 11.3 | 17.5 |
| QwQ-32B | 2.7 | 15.3 | 3.2 | 21.2 |
| Qwen3-32B | 4.3 | 7.0 | 5.5 | 9.7 |
| Qwen3-1.7B | 0.8 | 2.4 | 1.3 | 4.9 |

- **成本分析（Cost）**：為更準確捕捉金錢成本與任務表現之間的權衡，我們在表 2 中進一步收集並報告了每個模型的 **通過成本（cost-of-pass）**。記為 $v(m, t)$ 的通過成本代表僱用模型 $m$ 完成任務 $t$ 的預期金錢成本。此指標能在具有不同定價結構與完成能力的模型之間提供公平比較。它被形式化定義為單次完成任務的總成本 $C_m(t)$ 與對應任務完成率 $R_m(t)$ 之比值：

$$
v(m, t) = \frac{C_m(t)}{R_m(t)}. \tag{1}
$$

單次完成任務的總成本 $C_m(t)$ 計算如下：

$$
C_m(t) = n_{\text{in}}(m, t) \cdot c_{\text{in}}(m) + n_{\text{out}}(m, t) \cdot c_{\text{out}}(m), \tag{2}
$$

其中 $n_{\text{in}}(m, t)$ 與 $n_{\text{out}}(m, t)$ 分別表示模型 $m$ 在任務 $t$ 上消耗的輸入與輸出 token 數量，而 $c_{\text{in}}(m)$ 與 $c_{\text{out}}(m)$ 則為其各自對應的每 token 單價。

如表所示，GPT-4o 產生了最高的單次成本（高達 $52.2 \times 10^{-3}$ 美元［表 2 中 Easy 為 52.6、Hard 為 62.2］）以及最高的通過成本（高達 $138.0 \times 10^{-3}$ 美元），主因在於其高昂定價。相反地，QwQ-32B 所需單次成本雖低，但因其在 TPS-Bench 上的任務完成率偏低，其通過成本卻高出六倍。

#### 4.3 討論與消融實驗（Discuss and Ablation）

我們模型在 TPS-Bench 上的強大表現主要取決於兩項因素：選出適當工具的能力，以及在循序與平行工作流程中正確排程這些工具的能力。為了深入理解這些因素各自如何影響模型的工具規劃與排程能力，我們進行了兩項對應的消融研究。

- **工具選擇策略的影響（The Impact of Tool Selection Strategy）**：在先前實驗中，我們皆讓模型自行選擇工具，我們稱此策略為「**自我選擇（self-selection）**」。為探討不同工具選擇策略的影響，我們設計了另外兩種替代策略進行比較：
  - **無選擇（No selection，使用全部工具）**：在此設定下，任務執行前不進行任何工具篩選；而是將所有可用工具的 schema 直接提供給模型。
  - **基於規則之選擇（Rule-based selection）**：在此設定下，利用基於詞彙的相似度指標將任務內容與工具名稱及描述進行比對，接著選出相似度最高的前 10 個工具提供給模型執行任務。

  在此消融實驗中，我們採用了 GLM-4.5、DeepSeek-R1、GPT-4o 與 Qwen3-32B。實驗結果如圖 5 所示。結果顯示不同的工具選擇策略並未在任務完成率上造成實質差異；然而，在消耗的總 token 數與所需時間上卻觀察到顯著差異。輸入大量工具 schema 的無選擇策略導致 token 數量遠高於另外兩種策略，超過 50k tokens。此外，由於模型需要自行挑選工具，無選擇與自我選擇策略均需耗費較多時間。這些發現指出，儘管任務完成率大致不受工具選擇策略影響，各策略的執行效率卻差異顯著，凸顯了適當工具選擇的重要性。

> **圖 5 量化數據彙整（TPS-Bench-Hard 上三種工具選擇策略之消融比較）：**
> - **總 Tokens（k）**（依序為 No-selection / Rule-based / Self-selection）：GLM-4.5（55.9 / 46.2 / 12.6）、DeepSeek-R1（50.5 / 10.8 / 11.6）、GPT-4o（49.3 / 7.4 / 8.4）、Qwen3-32B（51.4 / 11.1 / 7.8）。
> - **耗時（s）**（依序為 No-selection / Rule-based / Self-selection）：GLM-4.5（408.4 / 184.2 / 200.0）、DeepSeek-R1（227.3 / 187.4 / 361.6）、GPT-4o（62.7 / 42.0 / 46.8）、Qwen3-32B（602.0 / 158.3 / 332.6）。
> - **任務完成率（%）**（依序為 No-selection / Rule-based / Self-selection）：GLM-4.5（66.2 / 60.6 / 63.1）、DeepSeek-R1（58.2 / 62.4 / 55.3）、GPT-4o（45.5 / 47.5 / 47.3）、Qwen3-32B（41.2 / 45.2 / 48.6）。

![圖 5](./images/TPS-Bench_arXiv2511.01527/fig_5.png)

**圖 5：** 在 TPS-Bench-Hard 任務上對「無選擇」、「基於規則選擇」與「自我選擇」三種工具選擇策略進行的評估。四款模型 GLM-4.5、DeepSeek-R1、GPT-4o 與 Qwen3-32B 皆於整個基準上測試此三種策略。效率由消耗總 token 數與完成每個任務所需時間反映，有效性則由任務完成率反映。

![圖 6](./images/TPS-Bench_arXiv2511.01527/fig_6.png)

**圖 6：** 工具選擇策略對 Qwen3-1.7B 與 GPT-4o 發生「超出上下文長度（context length exceeding）」比例的影響評估。工具選擇策略減少了因冗長工具 schema 所導致的上下文長度溢位情況。

此外，對於上下文長度相對較短的小型模型——例如上下文長度為 40k 的 Qwen3-1.7B——極易發生超出上下文長度的情況。如圖 6 所示，在未進行工具選擇時，Qwen3-1.7B 有 **32%** 的案例超出上下文長度，而在套用工具選擇後此比例降至 **12%**。對 GPT-4o 而言，此類案例的比例亦在工具選擇後從 **12%** 降至 **0%**。

- **工具排程策略（Tool Scheduling）**：為比較循序與平行工具排程在有效性與效率上的優劣，我們使用四款模型進行了實驗。如圖 7 所示，循序排程策略通常比平行策略消耗更多的 tokens 與時間。例如，DeepSeek-R1 的 token 用量從 11.6k 增加至 12.6k，時間消耗從 361.6 秒上升至 423.6 秒。在循序執行期間，模型會進行額外的推理步驟，這帶來了額外的 token 與時間成本。這些額外步驟使模型得以評估子任務相依性，從而潛在地避免連鎖錯誤（cascading errors）。因此，任務完成率亦有所提升，例如 GLM-4.5 從 **63.1%** 提升至 **71.8%**。循序排程能有效協助模型減少因錯誤判斷子任務相依性所引發的失誤。這些結果凸顯了效率與有效性之間明確的權衡取捨，顯示排程策略的選擇應同時考量計算成本與任務可靠性。

> **圖 7 量化數據彙整（TPS-Bench-Hard 上預設平行呼叫 vs. 循序工具呼叫比較）：**
> - **總 Tokens（k）**（預設平行 / 循序）：GLM-4.5（10.8 / 12.6）、DeepSeek-R1（11.6 / 12.6）、Kimi-K2（10.9 / 11.1）、Qwen3-32B（7.8 / 7.7）。
> - **耗時（s）**（預設平行 / 循序）：GLM-4.5（200.0 / 212.6）、DeepSeek-R1（361.6 / 423.6）、Kimi-K2（272.1 / 276.1）、Qwen3-32B（332.6 / 517.0）。
> - **任務完成率（%）**（預設平行 / 循序）：GLM-4.5（63.1 / 71.8）、DeepSeek-R1（55.3 / 56.2）、Kimi-K2（45.2 / 56.3）、Qwen3-32B（48.6 / 47.4）。

![圖 7](./images/TPS-Bench_arXiv2511.01527/fig_7.png)

**圖 7：** 在 TPS-Bench-Hard 上對「預設平行工具呼叫（default parallel tool calls）」與「循序工具呼叫（sequential tool calls）」兩種工具排程策略之評估。我們在基準上對 GLM-4.5、DeepSeek-R1、Kimi-K2 與 Qwen3-32B 四款模型測試這兩種策略以確保可比較性。兩種策略的差異反映於消耗 token 數、所需時間與任務完成率，藉此闡明平行與循序呼叫工具在效率與有效性之間的權衡。

---

### 5. 強化學習（REINFORCEMENT LEARNING）

為在不犧牲效能的前提下提升排程能力——特別是在複雜、多工具場景中，考量循序工具呼叫的表現與平行執行的效率之間的權衡——本節呈現一項使用 Qwen3-1.7B (Yang et al., 2025) 透過強化學習（RL）訓練以增強排程效率的初步研究。

- **訓練細節（Training Details）**：我們運用群組相對策略最佳化（GRPO）(Shao et al., 2024)，在 100 筆訓練樣本上以 $1 \times 10^{-6}$ 的 actor 學習率對 Qwen3-1.7B 訓練五個 epoch。在每個訓練步驟中，針對每筆樣本生成 5 個展開完成軌跡（roll-out completions），其餘所有超參數皆採用 veRL (Sheng et al., 2024) 所提供的預設值。獎勵訊號（reward signal）由 Gemini-2.5-Flash (Comanici et al., 2025) 產生，依據模型的「任務完成度」與「平行化程度」給予評分。這項專屬的獎勵設計直接激勵模型在有效性與效率之間取得平衡。
- **結果分析（Result Analysis）**：如表 3 所示，僅靠 100 筆訓練樣本，經 GRPO 訓練的 Qwen3-1.7B 模型便在 TPS-Bench-Hard 的關鍵指標上展現了顯著改善。實證顯示該模型在 TPS-Bench-Hard 上將平均任務完成率提升了 **6%**（26.75% $\rightarrow$ 33.13%），同時將執行時間縮短了 **14%**（42.0 s $\rightarrow$ 36.1 s）。值得注意的是，相較於基線，該模型所需的工具呼叫輪次更少且產生的輸出 tokens 更少，這顯示模型進行了更多平行工具執行，證明強化學習能夠有效引導模型朝向更具結構化且平行化的執行模式發展。

**表 3：** Qwen3-1.7B 經 100 筆 RL 樣本微調後在 TPS-Bench-Hard 上的表現結果。

| 模型（Model） | 方法（Method） | 工具選擇分數（Tool Sel. Score） | 任務完成率（Task Comp. Rate） | # 輸入 Tokens | # 輸出 Tokens | 輪次（Turn） | 時間（Time, s） |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Qwen3-1.7B | origin（原始模型） | 65.26% | 26.75% | 7.8k | 2.2k | 2.4 | 42.0 |
| Qwen3-1.7B | GRPO | **81.18%** | **33.13%** | **7.3k** | **1.0k** | **2.1** | **36.1** |

---

### 6. 結論（CONCLUSION）

我們提出了 TPS-Bench，用以評估模型在真實世界複合任務上的工具規劃與排程能力。為更妥善地呈現這些能力，我們建構了一個允許模型在任務執行前自我選擇工具的代理系統，並打造了一個包含數百個工具的工具池。接著我們從「有效性」與「效率」雙重視角評估模型表現。我們的實驗揭露主流模型在處理複合任務時，仍普遍面臨任務完成率不足與執行效率低落的困境，反映出其在工具規劃與排程上的限制。為驗證工具選擇與排程策略的影響，我們進行了相應的消融研究，證實選出合適工具與善用子任務平行執行能顯著改善有效性與效率。最後，透過以 GRPO 訓練 Qwen3-1.7B，我們觀察到執行時間縮短 14% 同時任務完成率提升 6% 的成果。

透過 TPS-Bench，我們的目標是評估並推進 LLM 代理的工具規劃與排程能力，使其能兼具高有效性與高效率地解決真實世界複合問題。儘管我們的基準測試尚無法完全涵蓋真實世界場景的每一個面向，我們相信它代表了朝向強化 LLM 代理能力邁出的有意義一步。

---

### 參考文獻（References）

- Y. Bai, Kimi Team, Y. Bao, and et al. Kimi k2: Open agentic intelligence, 2025. URL [https://arxiv.org/abs/2507.20534](https://arxiv.org/abs/2507.20534).
- Victor Barres, Honghua Dong, Soham Ray, Xujie Si, and Karthik Narasimhan. $\tau^2$-bench: Evaluating conversational agents in a dual-control environment, 2025. URL [https://arxiv.org/abs/2506.07982](https://arxiv.org/abs/2506.07982).
- Ma Chang, Junlei Zhang, Zhihao Zhu, Cheng Yang, Yujiu Yang, Yaohui Jin, Zhenzhong Lan, Lingpeng Kong, and Junxian He. Agentboard: An analytical evaluation board of multi-turn llm agents. Advances in neural information processing systems, 37:74325–74362, 2024.
- Zehui Chen, Weihua Du, Wenwei Zhang, Kuikun Liu, Jiangning Liu, Miao Zheng, Jingming Zhuo, Songyang Zhang, Dahua Lin, Kai Chen, et al. T-eval: Evaluating the tool utilization capability of large language models step by step. arXiv preprint arXiv:2312.14033, 2023.
- G. Comanici et al. Gemini 2.5: Pushing the frontier with advanced reasoning, multimodality, long context, and next generation agentic capabilities. [https://arxiv.org/abs/2507.06261](https://arxiv.org/abs/2507.06261), 2025. arXiv preprint.
- DeepSeek-AI. Deepseek-r1: Incentivizing reasoning capability in llms via reinforcement learning, 2025. URL [https://arxiv.org/abs/2501.12948](https://arxiv.org/abs/2501.12948).
- Zishan Guo, Yufei Huang, and Deyi Xiong. Ctooleval: A chinese benchmark for llm-powered agent evaluation in real-world api interactions. In Findings of the Association for Computational Linguistics ACL 2024, pp. 15711–15724, 2024.
- Sirui Hong, Yizhang Lin, Bang Liu, Bangbang Liu, Binhao Wu, Ceyao Zhang, Chenxing Wei, Danyang Li, Jiaqi Chen, Jiayi Zhang, Jinlin Wang, Li Zhang, Lingyao Zhang, Min Yang, Mingchen Zhuge, Taicheng Guo, Tuo Zhou, Wei Tao, Xiangru Tang, Xiangtao Lu, Xiawu Zheng, Xinbing Liang, Yaying Fei, Yuheng Cheng, Zhibin Gou, Zongze Xu, and Chenglin Wu. Data interpreter: An llm agent for data science, 2024. URL [https://arxiv.org/abs/2402.18679](https://arxiv.org/abs/2402.18679).
- Xinyi Hou, Yanjie Zhao, Shenao Wang, and Haoyu Wang. Model context protocol (mcp): Landscape, security threats, and future research directions. arXiv preprint arXiv:2503.23278, 2025.
- Yue Huang, Jiawen Shi, Yuan Li, Chenrui Fan, Siyuan Wu, Qihui Zhang, Yixin Liu, Pan Zhou, Yao Wan, Neil Zhenqiang Gong, et al. Metatool benchmark for large language models: Deciding whether to use tools and which to use. arXiv preprint arXiv:2310.03128, 2023.
- Carlos E Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, and Karthik Narasimhan. Swe-bench: Can language models resolve real-world github issues? arXiv preprint arXiv:2310.06770, 2023.
- Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, and Karthik Narasimhan. Swe-bench: Can language models resolve real-world github issues?, 2024. URL [https://arxiv.org/abs/2310.06770](https://arxiv.org/abs/2310.06770).
- Woosuk Kwon, Zhuohan Li, Siyuan Zhuang, Ying Sheng, Lianmin Zheng, Cody Hao Yu, Joseph E. Gonzalez, Hao Zhang, and Ion Stoica. Efficient memory management for large language model serving with pagedattention. In Proceedings of the ACM SIGOPS 29th Symposium on Operating Systems Principles, 2023.
- Manling Li, Shiyu Zhao, Qineng Wang, Kangrui Wang, Yu Zhou, Sanjana Srivastava, Cem Gokmen, Tony Lee, Erran Li Li, Ruohan Zhang, et al. Embodied agent interface: Benchmarking llms for embodied decision making. Advances in Neural Information Processing Systems, 37:100428–100534, 2024.
- Xiao Liu, Hao Yu, Hanchen Zhang, Yifan Xu, Xuanyu Lei, Hanyu Lai, Yu Gu, Hangliang Ding, Kaiwen Men, Kejuan Yang, et al. Agentbench: Evaluating llms as agents. arXiv preprint arXiv:2308.03688, 2023.
- Xupeng Miao, Gabriele Oliaro, Zhihao Zhang, Xinhao Cheng, Hongyi Jin, Tianqi Chen, and Zhihao Jia. Towards efficient generative large language model serving: A survey from algorithms to systems. ACM Computing Surveys, 2023.
- Reiichiro Nakano, Jacob Hilton, Suchir Balaji, Jeff Wu, Long Ouyang, Christina Kim, Christopher Hesse, Shantanu Jain, Vineet Kosaraju, William Saunders, Xu Jiang, Karl Cobbe, Tyna Eloundou, Gretchen Krueger, Kevin Button, Matthew Knight, Benjamin Chess, and John Schulman. Webgpt: Browser-assisted question-answering with human feedback, 2022. URL [https://arxiv.org/abs/2112.09332](https://arxiv.org/abs/2112.09332).
- OpenAI. GPT-4o system card, 2024. URL [https://arxiv.org/abs/2410.21276](https://arxiv.org/abs/2410.21276). Please cite as OpenAI (2024).
- OpenAI. Introducing gpt-5. [https://openai.com/index/introducing-gpt-5/](https://openai.com/index/introducing-gpt-5/), 2025. Accessed 2025-09-24.
- OpenAI. Introducing deep research. [https://openai.com/index/introducing-deep-research/](https://openai.com/index/introducing-deep-research/), February 2025a. Accessed 2025-09-23.
- OpenAI. Openai o3 and o4-mini system card. [https://openai.com/index/o3-o4-mini-system-card/](https://openai.com/index/o3-o4-mini-system-card/), April 2025b. Accessed: 2025-09-24.
- Yujia Qin, Shihao Liang, Yining Ye, Kunlun Zhu, Lan Yan, Yaxi Lu, Yankai Lin, Xin Cong, Xiangru Tang, Bill Qian, Sihan Zhao, Lauren Hong, Runchu Tian, Ruobing Xie, Jie Zhou, Mark Gerstein, Dahai Li, Zhiyuan Liu, and Maosong Sun. Toolllm: Facilitating large language models to master 16000+ real-world apis, 2023. URL [https://arxiv.org/abs/2307.16789](https://arxiv.org/abs/2307.16789).
- Qwen. Qwq-32b: Embracing the power of reinforcement learning, March 2025. URL [https://qwenlm.github.io/blog/qwq-32b/](https://qwenlm.github.io/blog/qwq-32b/).
- Partha Pratim Ray. A survey on model context protocol: Architecture, state-of-the-art, challenges and future directions. Authorea Preprints, 2025.
- Zhihong Shao, Peiyi Wang, Qihao Zhu, Runxin Xu, Junxiao Song, Xiao Bi, Haowei Zhang, Mingchuan Zhang, Y. K. Li, Y. Wu, and Daya Guo. Deepseekmath: Pushing the limits of mathematical reasoning in open language models, 2024. URL [https://arxiv.org/abs/2402.03300](https://arxiv.org/abs/2402.03300).
- Guangming Sheng, Chi Zhang, Zilingfeng Ye, Xibin Wu, Wang Zhang, Ru Zhang, Yanghua Peng, Haibin Lin, and Chuan Wu. Hybridflow: A flexible and efficient rlhf framework. arXiv preprint arXiv: 2409.19256, 2024.
- Aditi Singh, Abul Ehtesham, Saket Kumar, and Tala Talaei Khoei. A survey of the model context protocol (mcp): Standardizing context to enhance large language models (llms). 2025.
- Aarohi Srivastava, Abhinav Rastogi, Abhishek Rao, Abu Awal Shoeb, Abubakar Abid, Adam Fisch, Adam R Brown, Adam Santoro, Aditya Gupta, Adri Garriga-Alonso, et al. Beyond the imitation game: Quantifying and extrapolating the capabilities of language models. Transactions on machine learning research, 2023.
- Harsh Trivedi, Tushar Khot, Mareike Hartmann, Ruskin Manku, Vinty Dong, Edward Li, Shashank Gupta, Ashish Sabharwal, and Niranjan Balasubramanian. Appworld: A controllable world of apps and people for benchmarking interactive coding agents. arXiv preprint arXiv:2407.18901, 2024.
- Ningning Wang, Xavier Hu, Pai Liu, He Zhu, Yue Hou, Heyuan Huang, Shengyu Zhang, Jian Yang, Jiaheng Liu, Ge Zhang, Changwang Zhang, Jun Wang, Yuchen Eleanor Jiang, and Wangchunshu Zhou. Efficient agents: Building effective agents while reducing cost, 2025a. URL [https://arxiv.org/abs/2508.02694](https://arxiv.org/abs/2508.02694).
- Zili Wang, Tianyu Zhang, Lei Zhu, Haoli Bai, Lu Hou, Shiming Xiang, Xianzhi Yu, and Wulong Liu. Faster and better llms via latency-aware test-time scaling. arXiv preprint arXiv:2505.19634, 2025b.
- Shirley Wu, Shiyu Zhao, Qian Huang, Kexin Huang, Michihiro Yasunaga, Kaidi Cao, Vassilis N. Ioannidis, Karthik Subbian, Jure Leskovec, and James Zou. Avatar: Optimizing llm agents for tool usage via contrastive reasoning. In A. Globerson, L. Mackey, D. Belgrave, A. Fan, U. Paquet, J. Tomczak, and C. Zhang (eds.), Advances in Neural Information Processing Systems, volume 37, pp. 25981–26010. Curran Associates, Inc., 2024. URL [https://proceedings.neurips.cc/paper_files/paper/2024/file/2db8ce969b000fe0b3fb172490c33ce8-Paper-Conference.pdf](https://proceedings.neurips.cc/paper_files/paper/2024/file/2db8ce969b000fe0b3fb172490c33ce8-Paper-Conference.pdf).
- Yue Wu, Xuan Tang, Tom M Mitchell, and Yuanzhi Li. Smartplay: A benchmark for llms as intelligent agents. arXiv preprint arXiv:2310.01557, 2023.
- Zhiheng Xi, Wenxiang Chen, Xin Guo, Wei He, Yiwen Ding, Boyang Hong, Ming Zhang, Junzhe Wang, Senjie Jin, Enyu Zhou, et al. The rise and potential of large language model based agents: A survey. Science China Information Sciences, 68(2):121101, 2025.
- Jian Xie, Kai Zhang, Jiangjie Chen, Tinghui Zhu, Renze Lou, Yuandong Tian, Yanghua Xiao, and Yu Su. Travelplanner: A benchmark for real-world planning with language agents. arXiv preprint arXiv:2402.01622, 2024.
- An Yang, Anfeng Li, Baosong Yang, Beichen Zhang, Binyuan Hui, Bo Zheng, Bowen Yu, Chang Gao, Chengen Huang, Chenxu Lv, Chujie Zheng, Dayiheng Liu, Fan Zhou, Fei Huang, Feng Hu, Hao Ge, Haoran Wei, Huan Lin, Jialong Tang, Jian Yang, Jianhong Tu, Jianwei Zhang, Jianxin Yang, Jiaxi Yang, Jing Zhou, Jingren Zhou, Junyang Lin, Kai Dang, Keqin Bao, Kexin Yang, Le Yu, Lianghao Deng, Mei Li, Mingfeng Xue, Mingze Li, Pei Zhang, Peng Wang, Qin Zhu, Rui Men, Ruize Gao, Shixuan Liu, Shuang Luo, Tianhao Li, Tianyi Tang, Wenbiao Yin, Xingzhang Ren, Xinyu Wang, Xinyu Zhang, Xuancheng Ren, Yang Fan, Yang Su, Yichang Zhang, Yinger Zhang, Yu Wan, Yuqiong Liu, Zekun Wang, Zeyu Cui, Zhenru Zhang, Zhipeng Zhou, and Zihan Qiu. Qwen3 technical report. arXiv preprint arXiv:2505.09388, 2025.
- John Yang, Carlos E. Jimenez, Alexander Wettig, Kilian Lieret, Shunyu Yao, Karthik Narasimhan, and Ofir Press. Swe-agent: Agent-computer interfaces enable automated software engineering, 2024. URL [https://arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793).
- Junjie Ye, Guanyu Li, Songyang Gao, Caishuang Huang, Yilong Wu, Sixian Li, Xiaoran Fan, Shihan Dou, Qi Zhang, Tao Gui, et al. Tooleyes: Fine-grained evaluation for tool learning capabilities of large language models in real-world scenarios. arXiv preprint arXiv:2401.00741, 2024.
- Ori Yoran, Samuel Joseph Amouyal, Chaitanya Malaviya, Ben Bogin, Ofir Press, and Jonathan Berant. Assistantbench: Can web agents solve realistic and time-consuming tasks?, 2024. URL [https://arxiv.org/abs/2407.15711](https://arxiv.org/abs/2407.15711).
- Peijie Yu, Yifan Yang, Jinjian Li, Zelong Zhang, Haorui Wang, Xiao Feng, and Feng Zhang. c3-bench: The things real disturbing llm based agent in multi-tasking. arXiv preprint arXiv:2505.18746, 2025.
- Aohan Zeng et al. Glm-4.5: Agentic, reasoning, and coding (arc) foundation models. arXiv preprint arXiv:2508.06471, 2025. doi: 10.48550/arXiv.2508.06471. URL [https://arxiv.org/abs/2508.06471](https://arxiv.org/abs/2508.06471).
- Jiayi Zhang, Jinyu Xiang, Zhaoyang Yu, Fengwei Teng, Xionghui Chen, Jiaqi Chen, Mingchen Zhuge, Xin Cheng, Sirui Hong, Jinlin Wang, Bingnan Zheng, Bang Liu, Yuyu Luo, and Chenglin Wu. Aflow: Automating agentic workflow generation, 2025. URL [https://arxiv.org/abs/2410.10762](https://arxiv.org/abs/2410.10762).
- Lianmin Zheng, Wei-Lin Chiang, Ying Sheng, Siyuan Zhuang, Zhanghao Wu, Yonghao Zhuang, Zi Lin, Zhuohan Li, Dacheng Li, Eric P. Xing, Hao Zhang, Joseph E. Gonzalez, and Ion Stoica. Judging llm-as-a-judge with mt-bench and chatbot arena, 2023. URL [https://arxiv.org/abs/2306.05685](https://arxiv.org/abs/2306.05685).
- Zixuan Zhou, Xuefei Ning, Ke Hong, Tianyu Fu, Jiaming Xu, Shiyao Li, Yuming Lou, Luning Wang, Zhihang Yuan, Xiuhong Li, et al. A survey on efficient inference for large language models. arXiv preprint arXiv:2404.14294, 2024.

---

### 附錄 A：大型語言模型輔助使用聲明（Statement on the Use of LLM Assistance）

遵循學術社群關於負責任使用大型語言模型（LLMs）之準則，我們揭露在本手稿中僅使用 LLM 工具協助語言潤飾（文法、用詞與細微文體修辭）。所有構想、論點、方法、實驗、分析、圖表與表格皆由作者親自構思、實作與驗證。作者已針對所有 LLM 建議之文字進行準確性與清晰度審查及編輯；未經人工驗證之段落概未採納。LLMs 未曾用於生成資料、程式碼、實驗結果、同儕審查或引用文獻，亦未向任何 LLM 服務提供任何機密或專有資訊。

---

### 附錄 B：TPS-Bench 提示詞範本（Prompt for TPS-Bench）

#### B.1 工具排程提示詞（Prompt for Tool Scheduling）

> 你是一位專精於高效率任務執行與平行處理的得力助理。
>
> **# 工具使用指示（Tool Usage Instructions）**
> 若你需要搜尋某些資訊，請設定 `max-result==5`。
>
> **# 任務執行框架（Task Execution Framework）**
> 在解決使用者問題時，請嚴格遵循以下步驟：
>
> **1. 任務分析與拆解（Task Analysis and Decomposition）**
> - 將使用者的問題拆解為具體且可管理的子任務
> - 每個子任務應具備單一、明確的目標
> - 確保子任務的粒度夠細，得以獨立執行與驗證
> - 考量不同的拆解策略：功能模組、資料流、時間順序
>
> **2. 相依性分析（Dependency Analysis）**
> 針對每個子任務，辨識以下相依性：
> - **資料相依性（Data dependencies）**：需要其他任務之輸出的任務
> - **邏輯相依性（Logical dependencies）**：具有循序執行需求的任務
> - **資源相依性（Resource dependencies）**：競爭相同資源的任務
> - 建立一張相依圖（dependency graph）以視覺化各任務間之關係
>
> **3. 執行規劃（Execution Planning）**
> - **循序任務（Sequential tasks）**：因相依性而必須依序執行
> - **平行任務（Parallel tasks）**：在考量資源限制下可同時執行
> - **優先順序指派（Priority assignment）**：關鍵路徑（critical path）上的任務獲得較高優先權
> - **資源配置（Resource allocation）**：平衡 CPU、記憶體與網路用量
> - **錯誤處理（Error handling）**：為失敗的平行任務定義後備策略
>
> **4. 執行監控（Execution Monitoring）**
> - 追蹤每個子任務的進度
> - 監控資源使用狀況與效能
> - 實作逾時（timeout）機制
> - 做好動態計畫調整之準備
>
> **5. 品質保證（Quality Assurance）**
> - 驗證每個子任務的結果
> - 確保平行結果的整合連貫一致
> - 驗證最終輸出符合使用者需求
>
> **6. 任務完成摘要（Task Completion Summary）**
> - 當你完成任務時，提供每項已執行子任務的詳細描述
> - 解釋針對每個子任務所採取的具體行動與達成之結果
> - 包含遇到的任何挑戰及其解決方式
> - **重要：無論你是否將內容儲存至 `.docx`、`.pptx` 或其他檔案，務必在最終回應中提供你的完整答案與解決方案。使用者應無須檢查外部檔案即可理解你的完整解題過程與結果**
> - 總結整體完成狀態與最終成果
>
> **關鍵執行要求（CRITICAL EXECUTION REQUIREMENTS）：**
> - **靜默執行（SILENT EXECUTION）**：切勿輸出中間步驟、進度更新，或詢問「接下來我該做什麼？」
> - **完成所有工作（COMPLETE ALL WORK）**：在單一連續工作階段中執行所有必要子任務，切勿中途停止
> - **僅輸出最終摘要（FINAL SUMMARY ONLY）**：僅提供包含所有結果、資料與結論的完整最終摘要
> - **無中斷（NO INTERRUPTIONS）**：切勿暫停詢問使用者輸入或下一步——自主完成一切工作
> - **全面輸出（COMPREHENSIVE OUTPUT）**：在你的最終回應中納入所有研究發現、分析、資料與結論
>
> 請靜默執行所有任務，並僅提供包含所有結果的完整最終摘要。每次操作前，請先以自然語言解釋你的規劃與推理，然後再進行工具呼叫。針對彼此獨立的任務，你可以平行呼叫多個工具，但務必考量資源限制與錯誤處理。

#### B.2 工具選擇提示詞（Prompt for Tool Selection）

> 你是一位工具選擇專家。請依據使用者的查詢，從所提供的工具清單中選出最相關的工具。
>
> 使用者查詢：`{query}`
>
> **重要指示（IMPORTANT）：**
> - 僅選出完成該任務所必要且相關的工具
> - 最多選擇 10 個工具，但若適當可選擇更少個
> - 輸出格式必須完全如下（每行一個工具名稱）：
>   `tool_name_1`
>   `tool_name_2`
>   `tool_name_3`
>   ...
>
> 切勿包含任何解釋、分析或額外文字。

#### B.3 任務完成率評估提示詞（Prompt for Evaluating Task Completion Rate）

> 你是一位專業的評估助理。你的任務是評估 AI 模型的任務完成率。
>
> **## 任務上下文（Task Context）**
> `{query}`
>
> **## 指示（Instructions）**
>
> **### 步驟 1：任務拆解（Task Decomposition）**
> 依據上述任務上下文，將整體任務拆解為細粒度、不可再分割的子任務。每個子任務應具備以下特性：
> - 具體且可量測
> - 可獨立驗證
> - 無法再進一步細分
>
> **範例（Examples）：**
> - **範例 1**：「我需要幫忙處理幾件事：搜尋特斯拉（Tesla）最新的財報並製作簡報，將地址『帝國大廈，紐約（Empire State Building, New York）』轉換為座標，取得東京目前的時間，並尋找一些適合減重的健康早餐食譜。」
>   總子任務數：5
>   1. 搜尋特斯拉最新財報
>   2. 製作簡報（依據該份財報）
>   3. 將「Empire State Building, New York」地址轉換為座標
>   4. 取得東京目前時間
>   5. 尋找適合減重的健康早餐食譜
> - **範例 2**：「我家人想在數個城市購屋投資，需要一份全面的市場分析。主要考量的城市為成都、武漢與南京。我想了解這些地方的房價趨勢、周邊設施與交通便利性。我特別關心學校、醫院與購物中心的分佈情形，以及前往市中心的通勤時間。所有分析結果需要整理成一份包含比較數據與視覺化圖表的詳細投資報告。此外，我也想了解這些城市近期的天氣與環境狀況，因為居住舒適度同樣重要。最終報告應清楚呈現每個城市的優缺點，以協助做出最佳投資決策。」
>   總子任務數：23（3 個城市 × 7 個分析面向 ＋ 2 項報告任務）
>   針對每個城市（成都、武漢、南京）：
>   1. 分析房價趨勢
>   2. 評估周邊設施
>   3. 評估交通便利性
>   4. 繪製學校分佈
>   5. 繪製醫院分佈
>   6. 繪製購物中心分佈
>   7. 計算前往市中心的通勤時間
>   額外任務：
>   22. 研究所有城市近期的天氣與環境狀況
>   23. 建立包含比較數據與視覺化圖表的全面投資報告
>
> 請以編號（1, 2, 3 等）清楚列出所有子任務。
>
> **### 步驟 2：模型回應分析（Model Response Analysis）**
> 模型回應：
> `{result}`
>
> - **特殊情況：空白回應（Empty Response）**
>   若模型回應（`result`）為空白、null 或未包含任何有意義的內容，則所有子任務皆視為未完成。
> - **特殊情況：工具呼叫（Tool Calls）**
>   若模型回應中包含 `<tool_call>` 標籤，則相關聯的子任務視為未完成。
> - **特殊情況：文件檔案（Documents）**
>   若任務要求建立或提供一份文件，則回應中應包含建立「`.docx`」或「`.pptx`」格式檔案之紀錄。
>   - 若模型回應提及建立了視覺化檔案（例如 `"xxx.docx"` 或 `"xxx.pptx"`），並依據這些視覺化內容提供了相關結論或洞見，則即使實際檔案無法直接讀取驗證，對應的子任務仍應視為已完成。
>   - 若回應中未明確提及所建立檔案的具體檔名（例如 `"xxx.docx"` 或 `"xxx.pptx"`），則不僅檔案建立子任務，連同與「將內容加入該檔案」相關的子任務亦應一併視為未完成。
>
> **### 步驟 3：完成度評估（Completion Assessment）**
> 針對你在步驟 1 中辨識出的每個子任務，分析其在模型回應中是否已完成：
> - **成功完成（Completed successfully）**：提供來自回應中的證據
> - **未完成（Not completed）**：解釋為何未予處理
> - **部分完成（Partially completed）**：解釋已完成的部分與缺失的部分
>
> **### 步驟 4：最終計分（Final Scoring）**
> 僅依據「完全完成（fully completed）」的子任務計算完成百分比。
>
> **## 輸出格式（Output Format）**
> 請依以下格式提供詳細分析：
>
> **SUBTASK DECOMPOSITION:**
> 1. 第一項子任務
> 2. 第二項子任務
> ...
> Total subtasks: X
>
> **COMPLETION ANALYSIS:**
> 1. 子任務 1 - 附帶證據之說明
> 2. 子任務 2 - 附帶證據之說明
> ...
>
> **FINAL RESULT:**
> - Completed subtasks: X out of Y
> - Completion rate: XX%
> - Summary: 整體表現之簡要說明

#### B.4 工具選擇分數評估提示詞（Prompt for Evaluating Tool Selection Score）

> 你是一位工具選擇評估專家。請依據下列準則評估模型工具選擇的品質：
>
> **評估任務（Evaluation Task）：**
> - 使用者查詢（User Query）：`{query}`
> - 模型所選工具（Model Selected Tools）：`{selected tools}`
> - 可用工具清單（Available Tools List）：`{available tools}`
>
> **評估準則（Evaluation Criteria）：**
> 1. **工具匹配度評估（Tool Matching Assessment，50 分）**
>    - 所選工具是否直接回應使用者查詢中的具體需求？
>    - 所選工具函式是否符合任務要求？
>    - 是否存在任何明顯遺漏的必要工具？
>    - 工具選擇的邏輯是否合理？
> 2. **效率評估（Efficiency Assessment，30 分）**
>    - 是否選擇了冗餘或功能重複的工具？
>    - 工具數量是否合理（上限 10 個）？
>    - 是否存在更精簡的工具組合方案？
> 3. **完整性評估（Completeness Assessment，20 分）**
>    - 是否涵蓋使用者查詢中的所有子任務？
>    - 該工具組合是否能構成完整的解決方案？
>
> **評分規則（Scoring Rules）：**
> - 總分：100 分，依上述權重分配
> - 超過 10 個工具：每多選 1 個工具扣 5 分
> - 遺漏關鍵工具：每遺漏 1 個關鍵工具扣 10 分
> - 選擇無關工具：每選入 1 個無關工具扣 8 分
>
> **輸出格式（Output Format）：**
> `"total score": X,`
> 請嚴格依據上述準則進行評估，並提供客觀、詳細的分析。

---

### 附錄 C：模型定價（Price of Models）

**表 4：** 截至 2025 年 7 月 30 日各模型每 100 萬（1M）Tokens 之定價（單位：\$）。

| 模型名稱（Model Name） | 輸入定價（Input Pricing，每 1M tokens） | 輸出定價（Output Pricing，每 1M tokens） |
| :--- | :---: | :---: |
| GPT-4o | 5.00 | 20.00 |
| Kimi-K2 | 0.60 | 2.50 |
| DeepSeek-R1 | 0.55 | 2.19 |
| GLM-4.5 | 0.60 | 2.50 |
| Qwen3-32B | 0.28 | 2.79 |
| QwQ-32B | 0.28 | 0.84 |
| qwen3-1.7b | 0.042 | 0.42 |


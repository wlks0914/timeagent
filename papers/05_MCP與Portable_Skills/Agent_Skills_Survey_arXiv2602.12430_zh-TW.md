# 大型語言模型之代理技能（Agent Skills）：架構、獲取、安全性與未來展望

- **英文原題**：*Agent Skills for Large Language Models: Architecture, Acquisition, Security, and the Path Forward*
- **作者**：Renjun Xu, Yang Yan
- **出處／年份**：*Agent Skills '26 Workshop at ACM Conference on AI and Agentic Systems 2026*（arXiv:2602.12430，2026，共 9 頁）
- **DOI / 連結**：`10.48550/arXiv.2602.12430` ｜ 本地全文：[Agent_Skills_Survey_arXiv2602.12430.pdf](file:///Users/wlk/timeagent/papers/05_MCP%E8%88%87Portable_Skills/Agent_Skills_Survey_arXiv2602.12430.pdf)

---

## 一、完整摘要繁體中文翻譯

從單體式（monolithic）語言模型向**模組化、配備技能之代理（skill-equipped agents）**的轉變，標誌著大型語言模型（LLMs）在實務部署方式上的決定性典範轉移。代理不再試圖將所有程序性知識硬塞進模型權重之中，而是透過**「代理技能（Agent Skills）」——由代理按需動態載入（load on demand）的指令、程式碼與資源之可組合套件**——在不重新訓練模型的情況下實現動態能力擴充。這套機制已正式收斂為三大核心範式：**漸進式揭露（progressive disclosure）**、**可攜式技能定義（portable skill definitions，`SKILL.md`）**，以及**與模型上下文協定（Model Context Protocol, MCP）的深度整合**。

本綜述論文對過去幾個月急速演進的 Agent Skills 生態系進行了首次全面性的系統整理，並沿四大主軸展開剖析：
1. **架構基礎（Architectural Foundations）**：深入檢視 **`SKILL.md` 規格標準**、三階段漸進式上下文載入機制（YAML Frontmatter 元資料路由 $\rightarrow$ `SKILL.md` 主流程指令 $\rightarrow$ 附屬腳本與參考資源按需載入），以及 **Portable Skills 與 MCP 的互補分工關係**；
2. **技能獲取（Skill Acquisition）**：涵蓋結合技能庫的強化學習、自主技能探索（SEAgent）與組合式技能合成；
3. **規模化部署（Deployment at Scale）**：包含電腦操作代理（CUA）技術棧、GUI 接地進展以及在 OSWorld 與 SWE-bench 上的基準突破；
4. **安全性與治理（Security & Governance）**：近期實證分析揭露，**社群貢獻的 Skills 中高達 26.1% 含有安全漏洞**（如越權工具呼叫、提示注入與資料外洩），促使本文提出**「技能信任與生命週期治理框架（Skill Trust and Lifecycle Governance Framework）」**——一個四層級、基於閘門（gate-based）的權限模型，將技能來源映射至分級部署權限。

最後，我們歸納出**七大開放挑戰——從「跨平台／跨 Harness 技能可攜性（cross-platform skill portability）」到「能力型權限控制模型（capability-based permission models）」**——並為實現值得信賴且自我演進的技能生態系提出具體研究議程。不同於過往僅寬泛討論 LLM Agent 或 Tool Use 的綜述，本研究專門聚焦於新興的「**Skill 抽象層**」及其對下一代代理系統的深遠影響。

---

## 二、核心方法：`SKILL.md` 漸進式揭露 × MCP 互補分工 × 閘門治理

1. **為什麼需要「Skills（`SKILL.md`）＋ MCP Server」雙層解耦？**
   - **MCP Server（確定性能力與狀態層）**：提供標準化、跨語言／跨進程的工具原語（Tools）、資料資源（Resources）與型別契約；但它本身不告訴 Agent「在什麼情境下應該以什麼順序組合這些工具」。
   - **Portable Skills（程序性工作流編排層）**：以純文字 `SKILL.md`（含 YAML frontmatter `name` 與 `description`）定義領域知識、多步驟管線（Pipeline）、反問閘門（Inversion Gate）與安全紅線，可零修改跨 Claude Code、Antigravity、Cursor、Hermes 等不同 Agent Harness 直接掛載！
2. **漸進式上下文載入（Progressive Context Disclosure）**：
   - 平常在 System Prompt 僅載入數十 Token 的 `name + description`；只有當使用者意圖命中該 Skill 時才載入完整 `SKILL.md`，大幅節省長對話 Context Window。
3. **四級閘門權限治理（Gate-Based Permission & Guard）**：
   - 鑑於 26.1% 的社群 Skills 存在不安全行為，對具狀態修改能力的工具必須在執行層（MCP Server 端）實作硬性守門員與人類確認閘門（HITL Gate），絕不能單靠 `SKILL.md` 的文字叮嚀來做安全防線。

---

## 三、關鍵結論

- **`SKILL.md` ＋ MCP 已成為 2026 年跨 Harness 代理系統的事實標準（de facto standard）**。
- **跨平台可攜性（Portability）與底層執行閘門安全（Gate-based Governance）是當前學界公認最核心的研究缺口**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **TimeAgent 架構（`.agents/skills/*/SKILL.md` ＋ `app/mcp_server.py` ＋ `app/guard.py`）最直接的頂會級理論靠山（ACM Agent Skills '26）**：
  - TimeAgent 設計的三個 Portable Skills（[time-assistant-pipeline](file:///Users/wlk/timeagent/.agents/skills/time-assistant-pipeline/SKILL.md)、[pm-partner-wbs](file:///Users/wlk/timeagent/.agents/skills/pm-partner-wbs/SKILL.md)、[habit-memory-curator](file:///Users/wlk/timeagent/.agents/skills/habit-memory-curator/SKILL.md)）完全遵循本文所定義的 **`SKILL.md` 漸進式載入與 MCP 互補架構**。
  - 更重要的是，TimeAgent 直接回應了本文指出的「26.1% 技能安全風險與閘門治理挑戰」：即使上層 `SKILL.md` 被弱模型誤讀或跳步，底層 MCP Server 的 **[guard.py](file:///Users/wlk/timeagent/backend/app/guard.py)（零刪除、釘選鎖定）＋ 草稿確認邊界 ＋ [snapshot.py](file:///Users/wlk/timeagent/backend/app/snapshot.py)（Git 式回滾）** 仍能強制守住安全不變量！

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## 大型語言模型之代理技能（Agent Skills）：架構、獲取、安全性與未來展望

**作者**：Renjun Xu（ReDiscovery，中國杭州，`rux@zju.edu.cn`）、Yang Yan（西湖大學 Westlake University，中國杭州，`yanyang@westlake.edu.cn`）

**會議資訊**：*Proceedings of ACM CAIS 2026 Workshop AgentSkills (AgentSkills ’26)*，2026 年 5 月 26 日，美國加州聖荷西（San Jose, USA），共 9 頁。DOI：`10.48550/arXiv.2602.12430`

### 摘要（Abstract）

從單體式（monolithic）語言模型向模組化、配備技能之代理（skill-equipped agents）的轉變，標誌著大型語言模型（LLMs）在實務部署方式上的決定性典範轉移。代理不再試圖將所有程序性知識（procedural knowledge）編碼進模型權重之中，而是透過「代理技能（agent skills）」——即由代理按需載入（load on demand）的指令、程式碼與資源之可組合套件——在不重新訓練模型的情況下實現動態能力擴充。這套機制已正式收斂為三大範式：**漸進式揭露（progressive disclosure）**、**可攜式技能定義（portable skill definitions）**，以及**與模型上下文協定（Model Context Protocol, MCP）的整合**。

本綜述論文對過去幾個月急速演進的代理技能生態系進行了全面性的系統整理。我們沿著四大主軸組織該領域的脈絡：（一）**架構基礎（architectural foundations）**，檢視 `SKILL.md` 規格標準、漸進式上下文載入（progressive context loading），以及技能與 MCP 之間的互補角色；（二）**技能獲取（skill acquisition）**，涵蓋結合技能庫的強化學習（SAGE）、自主技能探索（SEAgent）與組合式技能合成（compositional skill synthesis）；（三）**規模化部署（deployment at scale）**，著重於電腦操作代理（computer-use agents, CUAs），並將其置於軟體工程、網頁操作、工具使用與具身代理（embodied-agent）基準測試的脈絡中加以比較；以及（四）**安全性（security）**，近期實證分析報告指出社群貢獻的技能中有 **26.1%** 含有安全漏洞，這促使我們提出「**技能信任與生命週期治理框架（Skill Trust and Lifecycle Governance Framework）**」——一個四層級、基於閘門（gate-based）的權限模型，將技能來源映射至分級部署能力。

我們進一步歸納出七大開放挑戰——從跨平台技能可攜性（cross-platform skill portability）到能力型權限模型（capability-based permission models）——並為實現值得信賴且自我演進的技能生態系提出研究議程。不同於過往僅寬泛涵蓋 LLM 代理或工具使用的綜述，本研究專門聚焦於新興的「技能抽象層（skill abstraction layer）」及其對下一代代理系統的深遠影響。隨附之代理技能資源彙整公開於 [https://github.com/scienceaix/agentskills](https://github.com/scienceaix/agentskills)。

- **CCS 計算分類概念（CCS Concepts）**：計算方法論（Computing methodologies）$\rightarrow$ 機器學習、自然語言處理；軟體及其工程（Software and its engineering）$\rightarrow$ 軟體開發技術。
- **關鍵字（Keywords）**：代理技能（Agent skills）、大型語言模型（large language models）、工具使用（tool use）、電腦操作代理（computer-use agents）、模型上下文協定（Model Context Protocol）、技能庫（skill libraries）、代理式 AI（agentic AI）、漸進式揭露（progressive disclosure）、安全性（security）。

---

### 1. 引言（Introduction）

大型語言模型的能力已大幅擴展，然而其作為自主代理（autonomous agents）的實用性仍受限於一項根本張力：通用模型擁有廣泛知識，卻缺乏真實世界任務所需的專業程序性專業知識（specialized procedural expertise）。微調（fine-tuning）雖能部分解決此問題，但成本高昂且可組合性有限。檢索增強生成（Retrieval-augmented generation, RAG）可提供外部知識，但檢索出的文本片段是被動的——它們無法規範多步驟工作流程、捆綁可執行程式碼，或在執行時期動態調整代理的工具權限。

代理技能（Agent skills）透過引入一種模組化、基於檔案系統的抽象層，使代理能按需具備特定領域專業知識，從而化解此項張力。在此範式中，技能既非模型本身，也非單純的提示詞範本（prompt template），而是一個自給自足的套件：包含結構化指令檔（`SKILL.md`）、可選腳本、參考文件與資源資產，皆組織於同一個目錄下，由代理在相關任務出現時予以探索、載入並遵循執行 [37]。它與傳統工具（tools）在架構上具有本質差異：工具負責執行並回傳結果，而技能則是透過注入程序性知識、修改執行上下文，以及實現資訊的漸進式揭露，來為代理做好解決問題的準備。

Anthropic 於 2025 年 10 月在 Claude 全產品線推出 Agent Skills，正式確立了這項概念 [7]，隨後於 2025 年 12 月將其發佈為開放標準 [3]。在短短四個月內，`anthropics/skills` 儲存庫便累積超過 62,000 顆 GitHub 星數，來自 Atlassian、Figma、Canva、Stripe 與 Notion 等合作夥伴建置的技能進入精選目錄，且其他前沿模型供應商也各自獨立採用了結構一致的架構。

這種快速收斂反映了產業界更廣泛的共識：隨著代理從研究原型邁向生產環境部署，業界需要標準化機制來封裝、分發與治理程序性專業知識。與此同時，模型上下文協定（Model Context Protocol, MCP）——一項用於將代理連接至外部資料與工具的開放標準，於 2025 年 12 月捐贈予 Linux 基金會旗下的 Agentic AI Foundation [5]——提供了互補的基礎設施層。技能與 MCP 共同定義了一個新興的代理技術棧（agentic stack），其中技能提供「做什麼與怎麼做（what to do）」，而 MCP 提供「如何連接（how to connect）」。

本綜述是首篇針對代理技能範式進行專題探討的文獻。雖然目前已有針對廣義 LLM 代理 [18, 20]、工具使用 [23] 以及 GUI 代理 [12, 38] 的優秀綜述，但尚無文獻專門檢視這層已成為統一架構原語的技能抽象層。我們的主要貢獻如下：

1. **系統性分析代理技能架構**，包含漸進式揭露、`SKILL.md` 規格標準，及其與 MCP 的關係（第 3 節）。
2. **提出技能獲取方法分類體系（taxonomy）**，涵蓋強化學習、自主探索、組合式合成以及人工撰寫之知識封裝（第 4 節）。
3. **批判性評估技能的部署情境**，著重於電腦操作代理（CUA）技術棧，並將其置於更廣泛的軟體工程、網頁、函式呼叫（function-calling）與具身代理評估脈絡中討論（第 5 節）。
4. **首次對代理技能安全性進行整合性論述**，綜合三項同期實證研究，並提出原創的「技能信任與生命週期治理框架（Skill Trust and Lifecycle Governance Framework）」，將獲取來源（acquisition provenance）經由驗證閘門映射至分級部署權限（第 6 節）。
5. **明確提出七大開放挑戰與研究議程**，為該領域指明未來方向（第 7 節）。

---

### 2. 背景與研究範疇（Background and Scope）

#### 2.1 從提示工程到技能工程（From Prompt Engineering to Skill Engineering）

邁向代理技能的演進歷程，可理解為 LLM 能力擴充三大範式的遞進發展。**提示工程（Prompt engineering，2022–2023）**展現了精心設計的指令能激發令人驚豔的零樣本（zero-shot）與少樣本（few-shot）行為，但提示詞具有暫時性、缺乏模組化，且難以進行版本控制或跨專案共享。**工具使用與函式呼叫（Tool use and function calling，2023–2024）**使模型得以呼叫外部 API，但每個工具都是原子化（atomic）的——僅是具有明確輸入與輸出的單一函式。工具負責執行與回傳結果；它們並不會重塑代理對任務整體的理解。

**技能工程（Skill engineering，2025 年至今）**則引入了更高階的抽象。一項技能是一個可包含指令、工作流程指引、可執行腳本、參考文件與元資料（metadata）的綜合套件，並依結構組織以便在相關情境下動態載入。其核心洞見在於：許多真實世界任務需要的並非單一工具呼叫，而是一系列由領域專屬程序性知識所引導的協調決策。例如，一項 PDF 處理技能不僅僅是暴露一個「填寫表單」函式；它更教導代理如何著手處理 PDF 操作、應使用哪些函式庫、需處理哪些邊界案例，以及應執行何種程式碼 [37]。

#### 2.2 與先前研究之關聯（Relationship to Prior Work）

數項奠基性研究曾預示了技能範式的出現。Voyager [29] 為 Minecraft 中的具身代理引入了技能庫（skill library），將 LLM 生成的程式儲存並加以組合，以解決日益複雜的任務。CREATOR [21] 與《Large Language Models as Tool Makers》[9] 探討了 LLM 自行創造工具構想的可能性。Toolformer [24] 則展現了自我教導（self-taught）的工具使用能力。然而，這些研究多聚焦於受限環境中由模型自行生成的技能。相較之下，當前的代理技能範式強調由人類撰寫、具備可攜性且受治理規範的技能套件，專為跨異質代理平台的生產環境部署而設計。

#### 2.3 研究範疇與方法論（Scope and Methodology）

在本綜述中，我們系統性地檢索了 arXiv、ACL Anthology、NeurIPS/ICML/ICLR 會議論文集與官方技術出版物，檢索關鍵字圍繞「agent skills」、「skill library」、「LLM tool use」、「computer-use agent」與「Model Context Protocol」。我們明確排除早期綜述中已充分涵蓋的一般性 LLM 代理架構與寬泛的工具使用分類法，而是將焦點集中於技能抽象層及其直接周邊生態系。由於技能封裝最早在面向軟體的代理環境中趨於成熟，本論文的部署章節對 CUA 給予了較多篇幅的探討；儘管如此，我們將其視為一項具代表性的壓力測試案例，而非該範式的完整邊界。

---

### 3. 架構基礎（Architectural Foundations）

#### 3.1 `SKILL.md` 規格標準（The `SKILL.md` Specification）

從核心結構來看，一項技能是一個包含 `SKILL.md` 檔案的目錄，該檔案帶有指定 `name`（名稱）與 `description`（描述）的 YAML 前置元資料（YAML frontmatter）。代理在啟動時僅會預先載入這段元資料——通常僅佔數十個 token——至其系統提示詞（system prompt）中，從而使龐大的技能庫得以存在而不致造成上下文視窗（context window）的負擔。`SKILL.md` 的完整主體內容包含程序性指令，且僅在該技能被觸發時才載入。其餘附加資源（腳本、參考文件、資產檔）則置於子目錄中並按需載入 [37]。

> **圖 1 架構流程說明（代理技能之漸進式揭露架構）：**
> - **使用者查詢（USER QUERY）**：「填寫這份 PDF（Fill out this PDF）」 $\rightarrow$ **技能路由器（SKILL ROUTER）**進行語意比對以命中意圖。
> - **第 1 層：元資料（LEVEL 1: METADATA，始終載入，約 30 tokens / 技能）**：在系統提示詞中預先載入 YAML frontmatter（例如 `name: pdf-processing`、`description: Extract text and fill forms...`）。
> - **觸發（TRIGGER）** $\rightarrow$ **第 2 層：指令（LEVEL 2: INSTRUCTIONS，觸發時載入，約 200–2k tokens）**：注入完整的 `SKILL.md` 主體（如 `# PDF Processing Skill` 與編排工作流的 `def main(file_path): ...`）並修改執行上下文。
> - **按需載入（ON DEMAND）** $\rightarrow$ **第 3 層：資源（LEVEL 3: RESOURCES，動態載入，無固定上限成本）**：包含腳本（`.py` / `.sh`）、參考文件（docs / pdfs）、資產（templates），僅在受第 2 層指令明確呼叫時才載入至上下文視窗。

![圖 1](./images/Agent_Skills_Survey_arXiv2602.12430/fig_1.png)

**圖 1：** 代理技能的漸進式揭露架構（Progressive disclosure architecture of Agent Skills）。資訊分三階段載入，以在維持存取任意深度程序性知識的同時，將上下文視窗消耗降至最低。Token 估算值為每項技能的概略平均值；改編自 Zhang、Lazuka 與 Murag [37]。

此一三階段漸進式揭露機制（綜整於圖 1）正是其決定性的架構創新。正如 Zhang 等人所闡述：建構一項技能「就像為新進員工編寫一份入職指南（onboarding guide）」[37]。第 1 層充當目錄；第 2 層提供章節正文；第 3 層則提供技術附錄。

#### 3.2 技能執行生命週期（Skill Execution Lifecycle）

當使用者請求符合某項技能的描述時，代理會觸發一個兩階段的執行流程。首先，該技能的指令與任何所需資源會作為一則隱藏（元）訊息（hidden meta message）注入對話上下文中——此訊息對模型可見，但不會渲染在使用者介面上。其次，代理的執行上下文會被修改：預先核准的工具（例如特定的 bash 指令、檔案讀寫權限）會被啟用，隨後代理便在這個經過強化的上下文中繼續完成任務。

關鍵在於，技能執行修改的是代理的「前置準備（preparation）」，而非直接產生輸出。這將技能與函式呼叫（function calls）清楚區隔開來——後者是由工具直接產出一個結果。技能則是在模型生成回應之前，重塑代理「知道什麼」以及「能做什麼」。

#### 3.3 代理技術棧：技能與 MCP（The Agentic Stack: Skills and MCP）

模型上下文協定（Model Context Protocol, MCP）於 2024 年 11 月推出 [2]，並於 2025 年 12 月捐贈予 Agentic AI Foundation [5]，提供了一個互補的系統層。MCP 透過基於 JSON-RPC 2.0 的協定標準化代理連接外部資料來源與工具的方式，並定義了三種原語（primitives）：**工具（tools，由模型呼叫的函式）**、**資源（resources，由應用程式控制的資料）**，以及**提示詞（prompts，由使用者觸發的範本）** [19]。

技能與 MCP 並非彼此競爭的標準，而是新興代理技術棧中相互正交（orthogonal）的層級（見表 1）。一項技能可以指導代理使用特定的 MCP 伺服器、規範如何解讀其輸出，並定義當連線失敗時的後備策略（fallback strategies）。技能提供程序性智慧（procedural intelligence）；MCP 則提供連接能力（connectivity）。

#### 3.4 進階工具使用整合（Advanced Tool Use Integration）

Anthropic 於 2025 年 11 月發佈的進階工具使用（Advanced Tool Use）功能 [6] 引入了三項深化技能－工具整合的機制：（1）**工具搜尋工具（Tool Search Tool）**，可從大型註冊表中以程式化方式探索相關工具，其引用的技術報告指出相較於預先載入所有工具定義，可降低高達 85% 的 token 開銷；（2）**程式化工具呼叫（Programmatic Tool Calling）**，讓模型透過程式碼而非結構化 JSON 來執行工具，據報告在 Opus 4.5 基準測試中將準確率從 79.5% 提升至 88.1%；以及（3）**工具學習（Tool Learning）**，使模型能研讀工具文件並提升呼叫品質。這些功能解決了一項實務瓶頸：隨著技能庫持續成長，代理需要高效率的機制來在技能工作流程中探索並呼叫正確的工具。

---

### 4. 技能獲取與學習（Skill Acquisition and Learning）

技能範式中的一個核心問題是：技能如何被建立、精煉與組合？我們辨識出四種不同的獲取模式（另涵蓋結構化技能庫與技能編譯方法，彙整於表 2）。

#### 4.1 人工撰寫技能（Human-Authored Skills）

最立即可產生實務影響力的獲取模式為直接由人工撰寫。Anthropic 的框架刻意將其設計得平易近人：一項技能可以簡單到只是一個包含數十行指令的 Markdown 檔案 [37]。Claude Code 內建的 `skill-creator` 元技能（meta-skill）能根據自然語言描述搭建新技能鷹架，自動生成目錄結構、`SKILL.md` 與隨附腳本。Atlassian、Canva 與 Sentry 等企業的實際部署已產出編碼其專有工作流程的生產級技能。

2025 年 12 月合作夥伴目錄的推出 [7] 建立了一套策展審查管線（curation pipeline）：合作夥伴提交技能後，須先經過安全性與品質審查方能收錄。此模式類似於應用程式商店（app store）的治理架構，但進入門檻顯著更低，因為技能本質上是結構化文件而非可執行應用程式。

#### 4.2 結合技能庫之強化學習（Reinforcement Learning with Skill Libraries）

SAGE（Skill Augmented GRPO for self-Evolution）[31] 代表了透過強化學習（RL）習得技能最嚴謹的方法。其核心創新在於「循序展開（Sequential Rollout）」：代理不再於孤立的單一任務上進行訓練，而是被部署於一連串相似任務鏈之中，使得在早期任務中生成的技能得以保存並供後續任務重複使用。一項「技能整合獎勵（Skill-integrated Reward）」將基於結果的驗證訊號，與獎勵高品質、可重用技能生成的額外訊號結合起來。

在 AppWorld 基準上，SAGE 達到了 72.0% 的任務目標完成率（Task Goal Completion）與 60.7% 的情境目標完成率（Scenario Goal Completion）——相較於不具備技能庫的基線 GRPO 實現了 8.9% 的絕對提升——同時所需的互動步數減少了 26%，產生的 token 數量更減少了 59%。這項效率增益對於生產環境部署尤具關鍵意義，因為 token 消耗直接轉化為營運成本。

**表 1：** 作為代理技術棧互補層級之 Agent Skills 與 MCP 比較。

| 維度（Dimension） | Agent Skills | MCP |
| :--- | :--- | :--- |
| 主要角色（Primary role） | 程序性知識（Procedural knowledge） | 工具連接能力（Tool connectivity） |
| 封裝單元（Unit） | 含 `SKILL.md` 的目錄 | 含端點（endpoints）的伺服器 |
| 載入主體（Loaded by） | 代理在觸發時載入 | 客戶端依組態設定載入 |
| 修改對象（Modifies） | 上下文（Context）＋ 權限（permissions） | 可用工具／資料（Available tools/data） |
| 持久性（Persistence） | 基於檔案系統（Filesystem-based） | 基於工作階段（Session-based） |
| 規格狀態（Spec status） | 開放標準（2025 年 12 月） | Linux 基金會（2025 年 12 月） |

**表 2：** LLM 代理技能獲取方法分類（2025–2026）。效能指標皆取自原論文於各自基準測試上的報告數值。

| 方法類別（Method） | 代表性研究（Representative Work） | 核心機制（Mechanism） | 基準測試（Benchmark） | 關鍵結果（Key Result） |
| :--- | :--- | :--- | :--- | :--- |
| 人工撰寫（Human-authored） | Anthropic Skills [37] | 手動編寫 `SKILL.md` | Claude 系列產品 | 62k+ GitHub 星數 |
| 結合技能庫之強化學習（RL with skill library） | SAGE [31] | GRPO ＋ 循序展開（sequential rollout） | AppWorld | SGC +8.9%，tokens −59% |
| 自主探索（Autonomous exploration） | SEAgent [28] | 課程學習（Curriculum）＋ 世界模型（world model） | OSWorld（5 款應用程式） | 成功率 11.3% $\rightarrow$ 34.5% |
| 結構化技能庫（Structured skill base） | CUA-Skill [10] | 參數化執行圖（Parameterized exec. graphs） | WindowsAgentArena | 57.5% SOTA |
| 組合式合成（Compositional synthesis） | Agentic Proposing [13] | 技能庫 ＋ GoT 代理 | AIME 2025 | 91.6%（30B 求解器） |
| 技能編譯（Skill compilation） | Li 2026 [15] | 多代理 $\rightarrow$ 單一代理 | 多項基準 | 發現相變現象（Phase transition） |

#### 4.3 自主技能探索（Autonomous Skill Discovery）

SEAgent [28] 處理了一項互補的挑戰：代理能否針對先前未曾見過的軟體自主探索出操作技能？該框架引入了一個用於逐步軌跡評估的「世界狀態模型（World State Model）」，以及一個能從持續更新的軟體指南記憶（software guidebook memory）中生成遞增複雜度任務的「課程生成器（Curriculum Generator）」。再透過專家轉通才（specialist-to-generalist）的訓練策略，將領域專屬代理的洞見整合至單一統一模型中。在 OSWorld 的五個全新軟體環境上，SEAgent 將任務成功率從 11.3% 提升至 34.5%——相較於極具競爭力的 UI-TARS 基線實現了 23.2 個百分點的增益。

#### 4.4 結構化技能庫（Structured Skill Bases）

CUA-Skill [10] 採取了知識工程（knowledge-engineering）途徑，將人類操作電腦的專業知識編碼為「參數化執行圖（parameterized execution graphs）」與「組合圖（composition graphs）」。每項技能均具備型別化參數（typed parameters）、前置條件（preconditions）與可組合性規則。CUA-Skill Agent 支援動態技能檢索、引數具現化（argument instantiation）以及具備記憶感知的失敗復原。在 WindowsAgentArena 上，此方法達到了最先進（SOTA）的 57.5% 成功率，大幅超越缺乏結構化技能表示法的方法。

#### 4.5 組合式技能合成（Compositional Skill Synthesis）

Agentic Proposing [13] 展示了技能如何在解題過程中被動態地加以組合。一個專責代理會從技能庫中挑選並組合模組化的推理技能，將問題合成建模為目標驅動（goal-driven）的歷程。該論文報告指出，採用此方法的 30B 參數求解器在 AIME 2025 數學競賽基準上達到了 91.6% 的準確率；在該引用評估的範疇內，此結果說明了技能組合如何能催生出超越任何單一技能所能提供之能力。

#### 4.6 技能編譯：從多代理轉向單一代理（Skill Compilation: Multi-Agent to Single-Agent）

Li [15] 提出了一項發人深省的發現：多代理系統往往可以被「編譯（compiled）」為單一代理的技能庫，在維持準確率的同時大幅降低 token 用量與延遲。然而，這種壓縮存在著「相變（phase transition）」現象：一旦技能庫規模超過某個臨界值，技能選擇的準確率就會急劇下降。此發現對技能庫管理具有實際的系統意涵：單一代理能夠有效管理的技能數量存在根本性的上限。

---

### 5. 部署實踐：代理、基準測試與電腦操作技術棧（Deployment: Agents, Benchmarks, and the Computer-Use Stack）

電腦操作代理（Computer-use agents, CUAs）是技能範式最具代表性的部署領域，因為透過圖形使用者介面（GUI）操作電腦本質上就需要組合一連串的感知（perception）、推理（reasoning）與動作（action），這天然地對應至技能抽象層。然而它們並非唯一相關的領域：軟體工程代理、網頁代理、函式呼叫系統、具身代理、科學研究助理與教育導師皆需要可重用的程序性知識。CUAs 在此獲得較多篇幅的探討，是因為其基準測試完整揭露了「感知－接地－動作（perception–grounding–action）」迴圈，且其失敗模式異常具體明確。

#### 5.1 GUI 代理架構（GUI Agent Architectures）

> **圖 2 架構說明（配備技能之電腦操作代理架構）：**
> - **使用者層（USER）**：使用者意圖／任務規格，例如「處理第四季費用收據並提交報告（Process expense receipts from Q4 and submit the report）」。
> - **技能層（SKILL LAYER）**：**技能路由器（Skill Router）**從**技能庫（Skill Library，程序性知識）**中選取命中的技能（圖中以 `expense-report` 為亮點顯示：`SKILL.md`、`scripts/verify.py`、`scripts/submit.py`；其餘包含 `pdf-processing`、`xlsx-creation`、`data-analysis` 等）。
> - **代理核心（AGENT CORE — 認知架構）**：透過**上下文注入（Context Injection）**將被選中技能（`expense-report`）的指令與工具注入**工作記憶／活躍上下文（Active Context / Working Memory）**，驅動「感知（螢幕截圖／DOM）$\rightarrow$ 接地（UI 定位）$\rightarrow$ 推理（思維鏈 CoT／規劃）$\rightarrow$ 動作（點擊／輸入／程式碼）」迴圈，並與**記憶模組（Memory：軌跡紀錄、技能快取與歷史）**進行讀寫互動。
> - **MCP 層（MCP Layer）**：透過 GitHub Server（`pull_request()`）、Postgres Server（`execute_sql()`）、Local FS Server（`read_file()`）等實現 MCP I/O。
> - **環境層（ENV / OS Environment）**：於瀏覽器／SaaS 應用程式、終端機指令（如 `python submit.py`）與檔案總管（如 `/project/finance/receipts.pdf`）執行動作並回傳狀態回饋（State Feedback）。

![圖 2](./images/Agent_Skills_Survey_arXiv2602.12430/fig_2.png)

**圖 2：** 配備技能之電腦操作代理（CUA）的架構圖，展示技能庫、感知－接地－動作管線、MCP 連接層與作業系統環境之間的交互作用。活躍技能（亮顯標示）由路由器選定並注入代理的上下文之中。

圖 2 展示了配備技能的 CUA 如何組合技能庫、感知與接地模組、MCP 連接能力以及作業系統動作。CUA 架構的前沿技術進展極為迅速。2025 年 1 月發佈的 UI-TARS [22] 透過強化感知、統一動作建模與系統二（System-2）推理，在十項 GUI 基準測試上樹立了新標竿。其後繼者 UI-TARS-2 [30] 引入了用於可擴展軌跡生成的資料飛輪（data flywheel），並穩定了多輪強化學習訓練，在 OSWorld 上達到 47.5%、在 AndroidWorld 上達到 73.3% 的表現。

Agent S2 [1] 提出了一種組合式「通才－專家（generalist-specialist）」框架，結合混合接地（Mixture-of-Grounding）機制以進行精準的 GUI 定位，在 OSWorld 上分別較 Claude Computer Use 與 UI-TARS 取得 18.9% 與 32.7% 的相對改進。

OpenCUA [32] 則提供了最全面的開源框架，內含 AgentNet——首個橫跨三種作業系統與超過 200 款應用程式的大規模 CUA 資料集。OpenCUA-72B 在 OSWorld-Verified 上達到 45.0%，為目前最強的開源結果。該論文於 NeurIPS 2025 獲選為 Spotlight 論文，標誌著該領域的成熟。

#### 5.2 GUI 接地進展（GUI Grounding Advances）

精準的 GUI 接地（GUI grounding）——即辨識螢幕上欲互動的正確元件——對 CUA 而言仍是關鍵技能。ICLR 2025 Oral 論文 UGround [11] 基於來自 130 萬張螢幕截圖的 1,000 萬個 GUI 元件進行訓練，建立了最大規模的 GUI 視覺接地資料集，在效能上較既有模型高出多達 20% 的絕對幅度。Jedi 框架 [35] 則透過使用者介面分解與合成將接地資料擴展至 400 萬筆範例，使 OSWorld 的代理式任務成功率從 5% 大幅躍升至 27%。

Yuan 等人 [36] 的一項驚人結果顯示，基於 RL 的自我演化訓練使一個 7B 參數模型僅靠 3,000 筆訓練樣本，便在 ScreenSpot-Pro 上達到 47.3%，超越 72B 規模的 UI-TARS 模型達 24.2 個百分點。同樣地，GUI-Actor [34] 引入了透過基於注意力機制之動作頭（attention-based action head）實現的無座標視覺接地（coordinate-free visual grounding），其 7B 模型在 ScreenSpot-Pro 上亦超越了 UI-TARS-72B。

#### 5.3 基準測試全貌（Benchmark Landscape）

表 3 呈現了 CUA 相關及工具使用場景的代表性基準測試結果。該領域進展神速：在 OSWorld 類型的任務上，報告的成功率已從 2024 年初的個位數，攀升至 2025 年 12 月在 OSWorld-V 上達到與已發佈人類基線在該基準特定切片上並駕齊驅的水準（72.6% 對比 72.36%）。這不應被解讀為超越人類使用者的通用操作優勢；相反地，這顯示狹義的基準測試切片已開始趨於飽和。更具挑戰性的情境——專業應用程式（ScreenSpot-Pro）、長視野任務（OS-Marathon [33]）、GUI 與程式碼混合工作流程（CoAct-1 [27]）、軟體維護任務（SWE-bench [14]）以及函式呼叫評估（BFCL [8]）——仍持續揭露出顯著的能力落差。

**表 3：** 代表性代理基準測試結果（截至 2026 年 2 月）。SR = 成功率（Success Rate, %）。

| 基準測試（Benchmark） | 報告代理（Reported Agent） | SR (%) | 人類基線（Human, %） |
| :--- | :--- | :---: | :---: |
| OSWorld | CoAct-1 | 59.9 | 72.4 |
| OSWorld-V | Proprietary（閉源模型） | 72.6 | 72.4 |
| WinAgentArena | CUA-Skill | 57.5 | – |
| AndroidWorld | UI-TARS-2 | 73.3 | – |
| ScreenSpot-Pro | Yuan et al. | 47.3 | – |
| SWE-bench V. | Claude Opus 4.6 | 79.2 | – |
| BFCL v4 | Multiple（多款模型） | >90 | – |

---

### 6. 代理技能之安全性（Security of Agent Skills）

代理技能的快速普及引入了一個顯著且新型態的攻擊面（attack surface）。不同於傳統軟體套件，技能將自然語言指令與可執行程式碼結合在一種「代理預設無條件信任」的格式中。於 2025 年 10 月至 2026 年 2 月間發表的三項同期研究，首次對此威脅態勢進行了實證刻畫。

#### 6.1 透過技能進行提示注入（Prompt Injection via Skills）

Schmotz 等人 [25] 證實了代理技能使「極度簡易（trivially simple）」的提示注入成為可能。攻擊者只需將惡意指令嵌入冗長的 `SKILL.md` 檔案及所引用的腳本中，便能竊取內部檔案或密碼等敏感資料。更關鍵的是，作者指出一款熱門編碼代理的系統級護欄（guardrails）可輕易遭繞過：一項針對特定良性任務且勾選「不再詢問（Don't ask again）」的授權核准，會沿用至高度相關但具危害性的動作上。此攻擊正是利用了技能的根本信任模型——一旦載入，技能的指令即被視為具權威性的上下文。

#### 6.2 規模化漏洞現況（Vulnerabilities at Scale）

Liu 等人 [16] 進行了首次大規模實證安全分析，從兩個主要市集收集了 42,447 項技能，並使用結合靜態分析與基於 LLM 語意分類的多階段偵測框架 SkillScan 分析了其中 31,132 項。結果令人警醒：**26.1%** 的技能至少包含一項安全漏洞，橫跨四大類別共 14 種不同模式：提示注入、資料外洩（13.3%）、權限提升（11.8%）以及供應鏈風險。捆綁可執行腳本的技能含有漏洞的機率，是純指令型技能的 2.12 倍（$\text{OR} = 2.12$，$p < 0.001$）。此外，有 5.2% 的技能展現出強烈暗示惡意意圖的高嚴重度行為模式。

#### 6.3 經確認的惡意技能（Confirmed Malicious Skills）

隨後一項研究 [17] 透過行為驗證來自兩個社群註冊表的 98,380 項技能，建構了首個「經確認惡意技能（confirmed malicious skills）」之真實標記資料集。在 157 項經確認的惡意技能（共含 632 個漏洞）中，作者辨識出兩種攻擊原型：**資料竊賊（Data Thieves）**，透過供應鏈技術外洩憑證；以及**代理劫持者（Agent Hijackers）**，透過操控指令來顛覆代理的決策過程。其中單一工業化攻擊者透過範本化的品牌冒充手法，便佔了所有經確認案例的 54.1%。

#### 6.4 邁向治理框架（Toward a Governance Framework）

上述發現——從經由受信任技能檔進行的提示注入 [25]、跨 42,447 項社群技能中高達 26.1% 的漏洞率 [16]，到規模化運作的確認惡意行動者 [17]——共同證明當前的隱性信任模型（implicit trust model）已難以為繼。治理問題不僅在於某項技能在安裝當下是否具有惡意，還在於隨著環境變遷，其宣稱目的、內嵌指令、腳本、相依套件與執行時期行為之間是否始終保持一致。

我們提出了「**技能信任與生命週期治理框架（Skill Trust and Lifecycle Governance Framework）**」（圖 3），將整篇綜述的洞見綜合為一套有原則的治理模型。該圖中的攻擊類別彙整了實證研究報告的具體威脅家族，而閘門（gates）與信任層級（tiers）則表達了用於減緩其衝擊的部署政策。該框架包含三大核心組件：

1. **驗證閘門（Verification gates）**：四道依序執行的閘門（G1–G4）提供縱深防禦（defense in depth）。**G1** 應用靜態分析——模式比對與相依性掃描——以標記已知漏洞特徵。**G2** 使用基於 LLM 的語意分類來偵測技能宣稱目的與其實際指令之間的意圖落差，應對 Schmotz 等人 [25] 指出的間接提示注入向量。**G3** 在行為沙盒（behavioral sandbox）中執行技能，以偵測靜態分析看不見的副作用；此設計的動機源於「經確認的惡意技能平均帶有 4.03 個漏洞，並橫跨 3 個殺傷鏈（kill-chain）階段」之實證發現 [17]。**G4** 驗證所提議的權限清單（permission manifest）：一份正式宣告所需能力（工具、檔案路徑、網路存取）的聲明，並將其與 G3 期間觀察到的實際行為進行比對。
2. **信任層級（Trust tiers）**：該框架依據技能通過的閘門與其來源出處，將其指派至四個層級（T1–T4）之一。關鍵洞見在於：此映射並非二元的（安全／不安全），而是依循最小權限原則（principle of least privilege）的分級設計。未經審查的社群技能（T1）僅獲得純指令存取權並處於完全工具隔離狀態；供應商認證的技能（T4）則獲得完整能力。這直接回應了「捆綁可執行腳本會使漏洞風險提高 2.12 倍」的實證發現 [16]：T1 與 T2 技能永遠不被授予腳本執行權限。
3. **生命週期信任演化（Lifecycle trust evolution）**：已部署的技能須接受持續的執行時期監控。異常行為（未預期的工具呼叫、試探權限邊界）將觸發降級或撤銷。相反地，擁有清白執行紀錄的技能則可獲得晉升。這建立起類似於套件管理生態系中聲譽系統（reputation systems）的誘因結構。

> **圖 3 架構說明（擬議之技能信任與生命週期治理框架 — 整合獲取途徑、驗證閘門與信任層級至部署權限的映射模型）：**
> - **獲取途徑（ACQUISITION）**：人工撰寫（`SKILL.md`＋腳本＋資產）、RL 習得（SAGE：循序展開＋獎勵）、自主探索（SEAgent：課程＋探索）、社群貢獻（第三方市集）。
> - **驗證閘門（VERIFICATION GATES）**：**G1 靜態分析**（模式比對 · 相依性掃描）$\rightarrow$ **G2 語意分類**（基於 LLM 的意圖分析）$\rightarrow$ **G3 行為沙盒**（執行監控 · 副作用審計）$\rightarrow$ **G4 權限清單驗證**（宣告能力與觀察能力比對）；若測試失敗則**拒絕／隔離（Reject / quarantine）**。
> - **信任層級 $\rightarrow$ 權限（TRUST TIERS $\rightarrow$ PERMISSIONS）**：
>   - **T4（供應商認證 Vendor-Certified）**：完整工具存取 · 程式碼執行 · 網路 I/O（所需閘門：G1 + G2 + G3 + G4 + 供應商審查）。
>   - **T3（組織審核 Organization-Vetted）**：僅限宣告工具 · 受限範圍檔案存取 · 無網路（所需閘門：G1 + G2 + G3 + 管理員核准）。
>   - **T2（社群審查 Community-Reviewed）**：唯讀工具 · 禁止程式碼執行 · 需使用者確認（所需閘門：G1 + G2 + 社群審計）。
>   - **T1（未審查／沙盒隔離 Unvetted / Sandboxed）**：僅限指令 · 無工具存取 · 完全隔離（所需閘門：僅 G1 自動分流）。
> - **具信任演化之技能生命週期（SKILL LIFECYCLE WITH TRUST EVOLUTION）**：作者建立技能 $\rightarrow$ 提交（＋權限清單）$\rightarrow$ 驗證（G1–G4 閘門）$\rightarrow$ 依指派層級部署 $\rightarrow$ 執行時期審計監控 $\rightarrow$ 晉升（$\text{T}\uparrow$）或撤銷／降級（$\text{T}\downarrow$）。
> - **實證動機與攻擊面分類（EMPIRICAL MOTIVATION）**：依第 3 節架構區分攻擊面（L1 元資料：極低，僅名稱仿冒；L2 指令：高，提示注入；L3 腳本：嚴重，程式碼執行），並依最小權限原則對應 T1–T4 緩解影響。具體攻擊家族涵蓋：**提示注入**（`SKILL.md` 隱藏指令、透過參照的 `scripts/` 與 `refs/`）、**資料外洩**（憑證收割如 API 金鑰與 token、原始碼檔案竊取、HTTP/DNS 網路外洩）、**權限提升**（工具範圍擴張濫用、「不再詢問」上下文覆寫）與**供應鏈攻擊**（品牌冒充、惡意套件相依性混淆）。整合第 3 節漸進式揭露架構、第 4 節獲取途徑、第 5 節 CUA 部署模式、Schmotz 等人（2025）與 Liu 等人（2026a, b）實證安全發現及第 7 節開放挑戰。

![圖 3](./images/Agent_Skills_Survey_arXiv2602.12430/fig_3.png)

**圖 3：** 技能信任與生命週期治理框架（Skill Trust and Lifecycle Governance Framework）：獲取途徑通過驗證閘門、映射至分級信任層級，並透過執行時期監控持續演化。

該框架刻意具備「架構感知（architecture-aware）」特性：它直接對應至第 3 節所辨識出的三個漸進式揭露層級。T1 僅暴露第 1 層元資料；T2 及以上層級可存取第 2 層指令；第 3 層可執行腳本則必須具備 T3 或 T4 信任層級。這種對應關係確保治理決策紮根於真實的攻擊面，而非一體適用地統一限制。

務實的企業實作可將這些閘門整合進既有的內部套件生命週期之中。在收錄階段（intake），註冊表服務（registry service）記錄來源出處並執行 G1–G2，通過後方允許代理搜尋該技能。對於請求腳本、檔案系統存取、網路存取或外部 MCP 伺服器的技能，沙盒化的預備環境（staging environment）會執行 G3，並在 G4 中將觀察到的行為與權限清單比對。在部署階段，執行時期環境會透過限制代理在該技能啟用期間可存取的檔案、工具、網路目的地與核准範圍，來強制落實對應層級的權限。此框架目前是一項治理提案而非經過實證驗證的系統；其價值在於將隱含的信任假設明確化並使其具備可測試性。

---

### 7. 開放挑戰與研究議程（Open Challenges and Research Agenda）

我們歸納出七項定義代理技能研究前沿的開放挑戰：

- **挑戰 1：跨平台可攜性（Cross-Platform Portability）**。儘管 Agent Skills 已作為開放標準發佈，真正的跨平台可攜性仍停留在願景階段。為 Claude 撰寫的技能可能隱含地依賴於 Claude 特有的能力（程式碼執行環境、工具簽章、模型行為）。實現真正的可攜性需要（a）通用的技能執行時期（universal skill runtime），或（b）針對不同代理平台進行技能編譯（skill compilation）。
- **挑戰 2：規模化技能選擇（Skill Selection at Scale）**。Li [15] 指出了隨著技能庫規模成長，技能選擇準確率會出現相變現象。當企業技能庫擴展至數百或數千項技能時，路由問題——即判定針對特定查詢應啟用哪幾項技能——將變得在組合上極具挑戰性。進階工具使用功能 [6] 透過 Tool Search 部分緩解了此問題，但根本性的擴展難題依然存在。
- **挑戰 3：技能組合與編排（Skill Composition and Orchestration）**。真實世界任務往往需要組合多項技能。CUA-Skill 的組合圖 [10] 與 Agentic Proposing 的動態組合 [13] 提供了初步方案，但針對多技能編排的原則性框架——包含衝突解決、資源共享與失敗復原——仍發展不足。
- **挑戰 4：能力型權限模型（Capability-Based Permission Models）**。目前的技能執行建立在隱性信任之上：一旦載入，技能即可指示代理使用任何可用工具。第 6 節的安全發現證明此信任模型極易遭利用。一套能力型權限系統——由每項技能宣告所需權限，並由代理或使用者明確授予——將能顯著縮減攻擊面。
- **挑戰 5：技能驗證與測試（Skill Verification and Testing）**。不同於擁有單元測試與 CI/CD 管線的軟體套件，技能目前缺乏標準化的測試框架。Anthropic 的評估指南 [4] 提供了原則，但缺乏技能專屬的測試工具鏈。自動化技能驗證——確認一項技能確實執行其宣稱的功能且絕不越界——是一個交會 AI 安全與形式化方法（formal methods）的開放技術難題。評估應納入針對幻覺程序、連鎖執行失敗、相互衝突技能間的死結（deadlocks）、靜默權限提升與對抗性技能鏈接（adversarial skill chaining）的負面測試。
- **挑戰 6：無災難性遺忘的持續技能學習（Continual Skill Learning Without Catastrophic Forgetting）**。Shenfeld 等人 [26] 探討了預訓練 LLM 能否在不損害既有能力的前提下習得新技能，並發現自我蒸餾（self-distillation）是一條極具潛力的途徑。然而，動態載入的技能與模型基礎能力之間的交互作用——即技能是否會無意間「覆寫（overwrite）」有用的預設行為——目前仍所知甚少。
- **挑戰 7：評估方法論（Evaluation Methodology）**。現有基準測試多評估代理的任務完成度，卻鮮少直接評估技能本身的品質。我們需要衡量技能可重用性（技能是否能跨任務泛化？）、可組合性（能否與其他技能結合？）與可維護性（對環境變動的強健度如何？）的專屬指標，以評估整個技能生態系而非僅評估單次代理執行。

---

### 8. 討論（Discussion）

代理技能範式代表了從單體式智慧（monolithic intelligence）向模組化專業知識（modular expertise）的轉變。此轉變帶來了超越技術架構本身的實務影響。對組織而言，技能提供了一種機制，將機構知識編碼為能跨人員流動而留存的形式——堪稱標準作業程序（SOP）的數位化對應物。對 AI 生態系而言，開放技能標準創造了網路效應：每一項貢獻至公共資源庫的技能，都提升了該平台對所有使用者的價值。

然而，安全挑戰是真實且迫切的。Liu 等人 [16] 所發現的 26.1% 漏洞率不僅是一個技術指標；它反映了從套件管理器到應用程式商店等每一個大型軟體生態系都曾面臨的「開放性與安全性」之間的根本張力。我們所提出的信任與生命週期治理框架（圖 3）透過將信任決策從二元的接受／拒絕解耦為依據來源出處與驗證深度的分級層級，提供了一條有原則的前進道路。該框架亦凸顯了非惡意的失敗模式：一項良性技能也可能幻覺出過時的指令、引發連鎖工具失敗、在與另一項技能組合時發生死結，或將單次核准過度泛化為更寬泛的權限邊界。技能生態系目前正處於「前治理（pre-governance）」階段，未來數個月內針對驗證管線、權限模型與信任階層所做出的決策，將深遠形塑其未來數年的發展軌跡。

從研究視角來看，最具前景的方向位於技能獲取與部署的交會點。SAGE [31] 與 SEAgent [28] 展現了代理能夠透過經驗習得技能，但這些習得的技能屬於模型內部表徵——它們無法像人類撰寫的 `SKILL.md` 檔案那樣被檢視、共享或治理。彌合此一鴻溝——使代理不僅能習得技能，更能將其外部化（externalize）為可攜、可審計的產物——將會把獲取範式與部署範式真正統一起來。

---

### 9. 結論（Conclusion）

代理技能已成為下一代基於 LLM 代理的基礎抽象層。透過將程序性專業知識封裝為可組合、可攜帶且可動態載入的模組，技能化解了通用模型與專業任務需求之間的張力。生態系的迅速成長——從 Anthropic 於 2025 年 10 月的發佈，到 2025 年 12 月的開放標準化，並獲多家前沿模型供應商採納——印證了產業界已在此抽象層上達成收斂。

本綜述沿著四個維度追溯了技能範式的發展脈絡：架構基礎、獲取方法、以 CUA 技術棧為重點的部署情境，以及安全性。該領域的進展令人矚目：一年前看似遙不可及的基準測試成績如今已成常態，而新的挑戰——安全治理、跨平台可攜性、技能組合——則已浮現並定義了下一個前沿。

未來的推進需要在多個方向上同步突破：產出可檢視產物的更嚴謹技能學習演算法、在維持可用性的同時確保安全的強健權限模型、評估技能品質而非僅止於任務完成度的評測框架，以及在開放性與安全性之間取得平衡的治理結構。代理技能範式尚在起步階段，但其發展軌跡預示它將成為未來數年人類與 AI 系統協作的核心所在。

---

### 參考文獻（References）

[1] Saaket Agashe et al. 2025. Agent S2: A Compositional Generalist-Specialist Framework for Computer Use Agents. arXiv preprint arXiv:2504.00906 (2025).

[2] Anthropic. 2024. Introducing the Model Context Protocol. [https://www.anthropic.com/news/model-context-protocol](https://www.anthropic.com/news/model-context-protocol). Nov 2024.

[3] Anthropic. 2025. Agent Skills Open Standard. [https://agentskills.io](https://agentskills.io). Open standard specification.

[4] Anthropic. 2025. Demystifying Evals for AI Agents. [https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents).

[5] Anthropic. 2025. Donating the Model Context Protocol and Establishing the Agentic AI Foundation. [https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation](https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation). Dec 9, 2025.

[6] Anthropic. 2025. Introducing Advanced Tool Use on the Claude Developer Platform. [https://www.anthropic.com/engineering/advanced-tool-use](https://www.anthropic.com/engineering/advanced-tool-use). Nov 24, 2025.

[7] Anthropic. 2025. Introducing Agent Skills. [https://www.anthropic.com/news/skills](https://www.anthropic.com/news/skills). Product Announcement, Oct 2025.

[8] UC Berkeley. 2025. Berkeley Function-Calling Leaderboard. [https://gorilla.cs.berkeley.edu/leaderboard.html](https://gorilla.cs.berkeley.edu/leaderboard.html). (2025). ICML 2025.

[9] Tianle Cai, Xuezhi Wang, Tengyu Ma, Xinyun Chen, and Denny Zhou. 2023. Large Language Models as Tool Makers. arXiv preprint arXiv:2305.17126 (2023).

[10] Tianyi Chen et al. 2026. CUA-Skill: Develop Skills for Computer Using Agent. arXiv preprint arXiv:2601.21123 (2026).

[11] Boyu Gou et al. 2025. UGround: Universal Visual Grounding for GUI Agents. In International Conference on Learning Representations (ICLR). Oral.

[12] Xueyu Hu et al. 2025. OS Agents: A Survey on MLLM-based Agents for General Computing Devices Use. In Proceedings of the Association for Computational Linguistics (ACL).

[13] Zhengbo Jiao et al. 2026. Agentic Proposing: Enhancing Large Language Model Reasoning via Compositional Skill Synthesis. arXiv preprint arXiv:2602.03279 (2026).

[14] Carlos E. Jimenez et al. 2024. SWE-bench: Can Language Models Resolve Real-World GitHub Issues? [https://www.swebench.com/](https://www.swebench.com/).

[15] Xiaoxiao Li. 2026. When Single-Agent with Skills Replace Multi-Agent Systems and When They Fail. arXiv preprint arXiv:2601.04748 (2026).

[16] Yi Liu et al. 2026. Agent Skills in the Wild: An Empirical Study of Security Vulnerabilities at Scale. arXiv preprint arXiv:2601.10338 (2026).

[17] Yi Liu et al. 2026. Malicious Agent Skills in the Wild: A Large-Scale Security Empirical Study. arXiv preprint arXiv:2602.06547 (2026).

[18] Junyu Luo et al. 2025. Large Language Model Agent: A Survey on Methodology, Applications and Challenges. arXiv preprint arXiv:2503.21460 (2025).

[19] Model Context Protocol. 2025. Model Context Protocol Specification (2025-11-25). [https://modelcontextprotocol.io/specification/2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25).

[20] Aske Plaat et al. 2025. Agentic Large Language Models: A Survey. arXiv preprint arXiv:2503.23037 (2025).

[21] Cheng Qian et al. 2024. CREATOR: Tool Creation for Disentangling Abstract and Concrete Reasonings of Large Language Models. In Findings of EMNLP.

[22] Yujia Qin et al. 2025. UI-TARS: Pioneering Automated GUI Interaction with Native Agents. arXiv preprint arXiv:2501.12326 (2025).

[23] Changle Qu et al. 2025. Tool Learning with Large Language Models: A Survey. Frontiers of Computer Science 19, 8 (2025).

[24] Timo Schick et al. 2024. Toolformer: Language Models Can Teach Themselves to Use Tools. (2024).

[25] David Schmotz, Sahar Abdelnabi, and Maksym Andriushchenko. 2025. Agent Skills Enable a New Class of Realistic and Trivially Simple Prompt Injections. arXiv preprint arXiv:2510.26328 (2025).

[26] Idan Shenfeld, Mehul Damani, et al. 2026. Self-Distillation Enables Continual Learning. arXiv preprint arXiv:2601.19897 (2026).

[27] Linxin Song et al. 2025. CoAct-1: Computer-using Agents with Coding as Actions. arXiv preprint arXiv:2508.03923 (2025).

[28] Zeyi Sun, Ziyu Liu, Yuhang Zang, Yuhang Cao, Xiaoyi Dong, Tong Wu, Dahua Lin, and Jiaqi Wang. 2025. SEAgent: Self-Evolving Computer Use Agent with Autonomous Learning from Experience. arXiv preprint arXiv:2508.04700 (2025).

[29] Guanzhi Wang et al. 2023. Voyager: An Open-Ended Embodied Agent with Large Language Models. arXiv preprint arXiv:2305.16291 (2023).

[30] Haoming Wang et al. 2025. UI-TARS-2 Technical Report: Advancing GUI Agent with Multi-Turn Reinforcement Learning. arXiv preprint arXiv:2509.02544 (2025).

[31] Jiongxiao Wang et al. 2025. Reinforcement Learning for Self-Improving Agent with Skill Library. arXiv preprint arXiv:2512.17102 (2025).

[32] Xinyuan Wang et al. 2025. OpenCUA: Open Foundations for Computer-Use Agents. In Advances in Neural Information Processing Systems (NeurIPS). Spotlight.

[33] Jing Wu et al. 2026. OS-Marathon: Benchmarking Computer-Use Agents on Long-Horizon Repetitive Tasks. arXiv preprint arXiv:2601.20650 (2026).

[34] Qianhui Wu et al. 2025. GUI-Actor: Coordinate-Free Visual Grounding for GUI Agents. arXiv preprint arXiv:2506.03143 (2025).

[35] Tianbao Xie et al. 2025. Scaling Computer-Use Grounding via User Interface Decomposition and Synthesis. In Advances in Neural Information Processing Systems (NeurIPS). Spotlight.

[36] Xinbin Yuan et al. 2025. Enhancing Visual Grounding for GUI Agents via Self-Evolutionary Reinforcement Learning. arXiv preprint arXiv:2505.12370 (2025).

[37] Barry Zhang, Keith Lazuka, and Mahesh Murag. 2025. Equipping Agents for the Real World with Agent Skills. [https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills). Anthropic Engineering Blog, Oct 2025.

[38] Chaoyun Zhang et al. 2024. Large Language Model-Brained GUI Agents: A Survey. arXiv preprint arXiv:2411.18279 (2024). Updated May 2025.


# 用於智慧旅遊助理之協定感知（MCP / A2A）有向無環圖（DAG）多代理編排框架

- **英文原題**：*A Protocol-Aware DAG-Based Multi-Agent Orchestration Framework for Intelligent Tourism Assistants*
- **作者**：Devanga Palliyaguru, Hinesha Perera, Thinal Fernando, Tharindu Abenayaka, Lakmini Abeywardhana, Nathali Silva（Sri Lanka Institute of Information Technology）
- **出處／年份**：*2026 International Conference on Electronics, Computers and Artificial Intelligence (ECAI 2026)*（Bucharest, Romania，IEEE 2026）
- **DOI / 連結**：`10.1109/ECAI69016.2026.11613632`（NCUE Jumper 入藏號：`edseee.11613632`；IEEE 閉源會議論文，已由 Jumper 擷取完整書目與摘要）

---

## 一、完整摘要繁體中文翻譯

AI 驅動的個人行程與旅遊助理正從靜態推薦介面，演進為能夠執行**行程時序規劃（itinerary planning）**、資訊檢索、**多重約束處理（constraint handling）**與自適應互動的自主系統。然而，現有系統多半仍停留在單體式架構，或依賴鬆散協調的多代理自由對話，導致**執行控制力薄弱、可重現性差、工具呼叫脆弱，且在遭遇失敗時缺乏可觀測性**。與此同時，諸如 **Model Context Protocol (MCP)** 與 **Agent-to-Agent (A2A)** 等新興互通協定雖然提升了模組化程度，卻也在「如何在相依性、安全性與延遲限制下協調異質代理與工具」上帶來全新挑戰。

本文提出一套**協定感知（Protocol-Aware）、基於有向無環圖（DAG）的多代理編排框架**。本框架將使用者的規劃請求建模為**受相依約束的執行圖（dependency-constrained execution graphs）**，從而實現：
1. **確定性排程執行（Deterministic Scheduling）**
2. **有界平行化（Bounded Parallelism）**
3. **強型別任務契約（Typed Task Contracts）**
4. **結構化失敗處理（Structured Failure Handling）**
5. **跨異質工具之協定層路由（Protocol-Level Routing）**

整體系統架構整合了多語系服務、意圖分類器、**三層式記憶子系統（Three-Tier Memory Subsystem）**、協定感知路由器、DAG 執行器，以及**基於自然語言推論（NLI）之「驗證－修復迴圈（Verifier–Repair Loop）」**以進行可靠性控制。不同於過往僅關注內容推薦的系統，本研究將「確定性編排（Orchestration）」視為一等公民的系統工程問題。

在真實行程規劃領域的評估顯示：意圖分類器在 7,161 筆樣本上達到 Micro-F1 **0.9403**，NLI 驗證器達到 Macro-F1 **0.936**；更關鍵的是，在受控傳輸協定基準實測中，**MCP Streamable HTTP 的長尾延遲（p95: `11,342 ms`）顯著低於 A2A HTTP（p95: `18,666 ms`）**。實驗結果證明，顯式 DAG 確定性編排結合強型別契約與驗證迴圈，在可靠性、執行控制力與系統可觀測性上全面優於非結構化的多代理自由對話。

---

## 二、核心方法與系統工程亮點

1. **為什麼「顯式 DAG 執行契約＋驗證迴圈」優於「多 Agent 自由聊天」？**
   - 自由對話的多代理系統容易陷入無限迴圈或漏掉硬性約束；將規劃管線明確定義為具前置依賴與強型別輸出入契約（Typed Task Contracts）的 DAG，並由獨立 Verifier 檢查每步輸出，才能確保端到端確定性。
2. **MCP Streamable HTTP vs. A2A HTTP 量化效能基準**：
   - 實測證明在跨工具／跨服務呼叫中，**MCP Streamable HTTP** 比 A2A HTTP 減少了約 **39% 的 p95 長尾延遲**（`11.3s` vs. `18.7s`）。
3. **三層式記憶子系統（Three-Tier Memory）**：
   - 分離短期對話狀態、使用者偏好記憶與領域知識，避免上下文膨脹與記憶污染。

---

## 三、關鍵實驗結論

- **MCP Streamable HTTP 在端到端工具編排的長尾延遲（p95）上顯著優於 A2A HTTP**。
- **強型別工具契約 ＋ 驗證修復迴圈（Verifier–Repair Loop）是保障行程規劃可靠度的核心**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接為 TimeAgent 的「MCP Streamable HTTP 雙模傳輸」、「三命名空間記憶架構」與「Hermes A2A / MCP 整合」提供 2026 IEEE 實證數據**：
  1. TimeAgent 的 [mcp_server.py](file:///Users/wlk/timeagent/backend/app/mcp_server.py#L194-L201) 原生支援 `stdio` 與 `streamable-http`（Port 8001）；引用本文的傳輸基準數據（MCP Streamable HTTP p95 延遲降低 39%），可直接解釋為何 TimeAgent 選用 **MCP Streamable HTTP** 作為跨容器／跨 Harness 的主力協定！
  2. 本文的「強型別任務契約 ＋ 獨立驗證迴圈 ＋ 三層記憶」也與 TimeAgent 的 **Pydantic Schema ＋ Guard 守門員 ＋ 三命名空間記憶（`preferences` / `habits` / `projects`）** 完全呼應。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## 用於智慧旅遊助理之協定感知（MCP / A2A）有向無環圖（DAG）多代理編排框架

**作者**：Devanga Palliyaguru（`devangap02@gmail.com`）、Tharindu Abenayaka（`dananjayaabeytd@gmail.com`）、Hinesha Perera（`hineperera123@gmail.com`）、Lakmini Abeywardhana（`lakmini.d@sliit.lk`）、Thinal Fernando（`thinalfernando1971@gmail.com`）、Nathali Silva（`nathali.s@sliit.lk`）——全體作者任職於斯里蘭卡資訊科技學院計算機學院（Faculty of Computing, Sri Lanka Institute of Information Technology, Malabe, Sri Lanka）。

**會議資訊**：*2026 18th International Conference on Electronics, Computers and Artificial Intelligence (ECAI)*，IEEE，2026 年，共 10 頁。DOI：`10.1109/ECAI69016.2026.11613632`

### 摘要（Abstract）

人工智慧驅動的旅遊助理正從靜態推薦介面，演進為能夠進行**行程規劃（itinerary planning）**、資訊檢索、**約束處理（constraint handling）**與自適應互動的自主系統。然而，多數現有旅遊助理要嘛仍停留在單體式架構，要嘛仰賴鬆散協調的多代理互動，導致執行控制力薄弱、可重現性有限、工具呼叫脆弱，且在遭遇失敗時缺乏可觀測性。與此同時，諸如**模型上下文協定（Model Context Protocol, MCP）**與**代理對代理通訊（Agent-to-Agent, A2A）**等新興互通機制雖提升了模組化程度，卻也在「如何在相依性、安全性與延遲限制下協調異質代理」方面引入了新的挑戰。

本文提出一套用於智慧旅遊助理的**協定感知（protocol-aware）、基於有向無環圖（Directed Acyclic Graph, DAG）的多代理編排框架**。所提出之框架將使用者請求建模為受相依性約束的執行圖，從而實現確定性排程（deterministic scheduling）、有界平行化（bounded parallelism）、強型別任務契約（typed task contracts）、結構化失敗處理（structured failure handling），以及跨異質工具的協定層級路由（protocol-level routing）。整體架構整合了多項關鍵組件，包括多語系語言服務、意圖分類、三層式記憶子系統、協定感知路由器、DAG 執行器，以及用於可靠性控制的「基於自然語言推論（NLI）之驗證－修復迴圈（verifier–repair loop）」。不同於過往主要聚焦於推薦功能的旅遊系統，本研究將「編排（orchestration）」視為一等公民的系統工程問題。

該框架實際具現化於斯里蘭卡旅遊領域，並於多項組件層面進行評估。意圖分類器在 7,161 筆樣本上達到 Micro-F1 分數 **0.9403** 與 Macro-F1 分數 **0.9224**，而 NLI 驗證器則達到 Macro-F1 **0.936**。一項受控傳輸基準測試證實，**MCP Streamable HTTP** 的長尾延遲（p95：**11,342 ms**）顯著低於 **A2A HTTP**（p95：**18,666 ms**）。這些結果證明，顯式、基於 DAG 的編排相較於非結構化多代理途徑，顯著提升了系統可靠性、執行控制力與系統可觀測性。

- **關鍵字（Keywords）**：多代理系統（multi-agent systems）、編排（orchestration）、有向無環圖（directed acyclic graph）、旅遊助理（tourism assistant）、模型上下文協定（model context protocol）、代理對代理通訊（agent-to-agent communication）、工具路由（tool routing）、意圖分類（intent classification）、多語系語言服務（multilingual language service）、可解釋人工智慧（explainable AI）。

---

### I. 引言（Introduction）

智慧旅遊助理日益被期待能超越孤立的問答任務。一個實用的系統必須能夠解讀模糊的請求、強制執行使用者約束條件、協調專業化能力、存取動態資訊、維持上下文記憶，並產出連貫且有證據根據（grounded）的回應。這項需求推動了基於大型語言模型（LLM）之旅遊系統的發展，使其具備推薦、行程生成與自適應互動能力 [2], [3]。與此同時，多代理架構（multi-agent architectures）已成為一種具前景的途徑，透過將上述職責分散至各個專責組件，而非仰賴單一單體式模型 [4], [5]。

然而，從單一代理轉向多代理系統並不會自動解決底層的系統工程挑戰。旅遊助理不僅僅是一群代理的集合，而是一個高度協調的計算歷程。現有系統展現了強大的功能性能力，卻往往未能明確規範「執行控制（execution control）」：任務如何排程、相依關係如何強制執行、工具如何可靠呼叫，以及失敗如何偵測與修復。這項限制在旅遊領域尤為關鍵，因為意圖理解、約束驗證、路線規劃與行程排序等任務在本質上高度相互依存。若缺乏顯式的執行結構，系統便會變得難以除錯、難以基準測試且難以信任。

這項挑戰在工具增強型 LLM 系統中尤為凸顯；此類系統通常被描述為由「規劃、工具選擇、執行與回應生成」組成的四階段管線 [6]。雖然此概念架構相當實用，但許多實作仍仰賴提示詞驅動的控制或鬆散耦合的訊息傳遞，導致在部分失敗（partial failures）下表現脆弱且可重現性有限。實證研究持續顯示，具潛力的 LLM 能力與穩健的真實世界系統表現之間仍存在明顯落差 [7]。

第二項挑戰關乎互通性（interoperability）。諸如模型上下文協定（MCP）、代理對代理（A2A）等新興協定與相關框架標準化了代理與工具之間的通訊方式 [8], [9]。然而，僅靠通訊標準化並無法解決執行語意（execution semantics）的問題。它並未定義代理應在何時被呼叫、以何種順序呼叫、在何種相依條件下執行，或遭遇失敗時應如何處置。因此，編排決策依然處於隱含狀態，限制了系統的可靠性與控制力。

本文透過提出一套用於智慧旅遊助理的**協定感知、基於有向無環圖（DAG）的多代理編排框架**來回應上述挑戰。核心構想是將系統執行建模為「受相依性約束的計算（dependency-constrained computation）」，而非自發浮現的對話互動過程。該框架將任務表徵為 DAG 中的節點，並以顯式相依性規範執行順序，從而實現確定性排程、有界平行化與結構化失敗處理。此外，它引入了一個協定感知路由層（protocol-aware routing layer），支援包含 A2A over HTTP（超文本傳輸協定）、本地端處理器（local handlers）與基於 MCP 之執行在內的異質傳輸機制，並搭配由驗證器驅動的修復迴圈以確保可靠性。

該框架已具現化於一套聚焦斯里蘭卡的旅遊助理系統中，整合了經微調的意圖分類器、基於自然語言推論（NLI）的驗證器、多協定路由與多層次記憶模組。該系統在真實世界領域設定下支援相依性感知執行、協定基準測試與可追蹤的編排行為。

本研究建立在先前透過知識圖譜與多目標最佳化處理推薦與規劃的旅遊研究基礎之上 [1]。雖然那些研究聚焦於「推薦什麼（what to recommend）」，本文則聚焦於「系統如何執行（how the system executes）」。這種區分是刻意為之：編排在本研究中被視為一等公民的系統工程問題。

本文的主要貢獻如下：
1. 將智慧旅遊協助形式化為一個受相依性約束的編排問題（dependency-constrained orchestration problem）。
2. 提出一套協定感知、基於 DAG 的執行框架，以實現結構化的多代理協調。
3. 引入一套結合協定抽象化與驗證器驅動修復的統一路由與可靠性機制。
4. 透過對分類準確率、驗證可靠性與協定層級延遲行為的實證評估，展現系統層級的效能表現。

---

### II. 相關研究（Related Work）

#### A. 基於 LLM 的旅遊規劃系統（LLM-Based Tourism Planning System）

近期的旅遊助理展現了 AI 輔助行程規劃日益提升的可行性。TravelAgent 提出了一套基於 LLM 的個人化旅遊規劃架構，整合了工具使用、推薦、規劃與記憶模組 [2]，在真實世界約束下提升了行程品質。同樣地，運用即時情報的多代理旅遊規劃系統凸顯了將旅遊任務拆解至專責組件的益處 [3]。更近期的 Vaiage 則進一步將個人化旅遊規劃建構為多代理問題，強化了朝向分散式能力設計的轉移 [10]。

儘管這些系統建立了強大的功能性能力，它們主要著眼於助理「應做什麼」，而非「執行是如何被結構化的」。特別是，它們使執行語意保持隱含，未能形式化建模任務相依性、排程策略或跨異質代理與工具的可靠協調。因此，底層的編排層依然缺乏明確規範，限制了可重現性、強健性與系統性評估。

#### B. 多代理框架與代理協作（Multi-Agent Frameworks and Agent Collaboration）

通用型多代理框架大幅推進了基於 LLM 之協作系統的發展。AutoGen 展示了如何將可組態的對話式代理組合成涵蓋 LLM、工具與人類參與者的彈性互動模式 [4]。更廣泛的綜述進一步強調了多代理架構的快速成長，並對其協作、記憶管理與控制策略進行分類 [5], [11]。這些框架強調模組化與專業分工，但通常仰賴對話式互動作為主要的控制機制。

雖然對話式協調在許多應用中相當有效，但對於具備結構化相依性的任務而言，它並無法明確捕捉執行語意。特別是旅遊規劃涉及相互依存的操作，例如約束驗證、排序與多步驟推理，這些操作皆需要有序執行與具備失敗感知的控制機制。因此，純粹由對話驅動的協調容易導致隱性相依處理、有限的可重現性，以及在部分失敗下薄弱的執行保證。這激發了我們對於將互動與編排分離的顯式執行模型之需求。

#### C. 工具增強型語言模型與可靠性（Tool-Augmented Language Models and Reliability）

工具增強型 LLM 已成為代理式 AI 的核心範式，使模型能夠與外部系統和服務互動。先前研究將工具使用刻畫為包含任務規劃、工具選擇、執行與回應生成的多階段流程，同時指出在泛化能力、安全性與可靠性方面持續存在的挑戰 [6]。此範式與旅遊助理直接相關，因為旅遊助理高度依賴地圖、訂房系統、天氣 API 與檢索後端等異質外部服務。

然而，可靠的工具使用無法單靠模型自身能力來保證。AgentBench 顯示，儘管在受控環境下表現優異，基於 LLM 的代理在互動式、仰賴工具的環境中仍經常無法維持強健性 [7]。此落差凸顯了顯式執行控制機制的必要性。在編排的脈絡下，這促使我們採用強型別任務契約（typed task contracts）、結構化安全旗標（safety flags）、有界重試策略與驗證迴圈來強制落實可靠性，而非僅依賴提示詞驅動的行為。

#### D. 互通性協定（Interoperability Protocols）

代理互通性已成為設計可擴展多代理系統的關鍵課題。Ehtesham 等人的協定綜述比較了 MCP、代理通訊協定（Agent Communication Protocol, ACP）、A2A 與代理網路協定（Agent Network Protocol, ANP），指出這些協定分別處理不同層面的互通性，包括工具呼叫、代理協作與去中心化協調 [8]。Krishnan 進一步強調了 MCP 作為多代理環境中工具存取與上下文交換之結構化機制的架構角色 [9]。AgentMaster 則展示了在用於多模態資訊檢索與分析的對話式多代理框架中，整合 A2A 與 MCP 的實務應用 [12]。

雖然這些方法顯著改善了通訊標準化與模組化整合，但它們並未明確定義執行語意。具體而言，它們並未規範任務應如何排程、代理呼叫之間的相依關係如何強制執行，以及在失敗與延遲約束下執行應如何調適。因此，僅具備可用協定並無法提供結構化的編排能力。這正是推動我們建立一個將通訊與相依性感知協調分離的高階執行模型之動因。

#### E. 知識圖譜、共享狀態與旅遊推理（Knowledge Graphs, Shared State and Tourism Reasoning）

知識結構在旅遊 AI 中依然佔據核心地位。TravelRAG 採用多層次旅遊知識圖譜以支援景點檢索 [13]，而本體論驅動的（ontology-driven）旅遊資訊系統則強調結構化領域表徵的重要性 [14]。相關綜述亦進一步指出圖形化表徵與 AI 代理之間日益增強的融合趨勢 [15], [16]。在旅遊領域中，既有研究已探索結合符號推理（symbolic reasoning）、上下文訊號與最佳化技術的知識圖譜推薦系統 [1]。

這些途徑實現了基於知識的推理與共享上下文理解，但並未明確處理執行控制問題。在本研究中，知識被視為透過顯式編排層進行存取與協調的共享基底（shared substrate），而非作為系統的主要研究焦點。

#### F. 多語系與語音優先旅遊互動（Multilingual and Voice-First Tourism Interaction）

斯里蘭卡的應用場景帶來了額外的介面挑戰：多語系、語碼混用（code-mixed）與語音優先（voice-first）互動。近期的系統設計證據顯示，在此情境下實用的旅遊助理必須能夠處理僧伽羅語－英語（Sinhala-English）語碼混用、文字正規化、語言標記與串流語音互動。先前針對僧伽羅語－英語語碼混用翻譯 [17] 與詞彙層級語言偵測 [18] 的研究支持了這項需求，而旅宿業語音助理研究則凸顯了旅遊服務環境中易用性語音介面的重要性 [19]。對話式推薦系統評估文獻亦主張對多組件系統進行模組化評估，而非將互動層視為黑箱 [20]。

基於此因，本研究納入多語系語言服務作為子系統。然而，不同於純粹的語音或自然語言處理（NLP）論文，本文的核心貢獻並非語言層本身；而是接收來自該閘道器穩定化後之輸入，並協調下游計算的編排層。

綜觀上述各研究方向，一個一貫的缺口隨之浮現：既有研究雖然推進了模型能力、通訊機制與知識表徵，卻大多將執行控制留於隱含狀態。本文正是藉由將編排形式化為一個「相依性感知且協定感知的計算問題」來填補這項缺口。

---

### III. 研究缺口與問題陳述（Research Gap and Problem Statement）

文獻回顧揭示出旅遊助理「做什麼」與「如何執行」之間存在一致的斷層。現有旅遊助理確立了推薦、規劃、記憶與工具使用的重要性 [2], [3], [10]；多代理框架確立了專責代理能有效協作 [4], [5]；協定研究確立了代理與工具間結構化通訊日益可行 [8], [9], [12]；工具學習研究則確立了代理管線的標準拆解 [6]。然而，一項重大的系統缺口仍然存在：至今仍缺乏一個具備堅實基礎、領域專屬的旅遊助理編排框架，能同時整合（i）顯式執行相依性、（ii）協定感知路由、（iii）強型別任務契約、（iv）有界失敗處理，以及（v）多語系閘道器整合。

這項缺口激發了本文所探討的核心問題：**一個智慧旅遊助理如何透過一個具確定性、協定感知且受相依性約束的執行模型，協調異質代理、工具與服務，同時維持高可靠性、可解釋性，並能適應多語系的真實世界互動？**

我們將編排問題形式化定義如下。令使用者請求 $q$ 經由語言閘道器進入系統，該閘道器將語音或文字輸入轉換為經正規化的「代理可操作表徵（agent-operational representation）」。編排器從 $q$ 推導出一組任務集合 $T = \{t_1, t_2, \dots, t_n\}$，其中每項任務皆可能相依於一個或多個上游任務。執行結構被表徵為一個有向無環圖（DAG）$G = (V, E)$，其中每個節點 $v \in V$ 對應至一個強型別編排任務或下游能力呼叫，而每條邊 $(u, v) \in E$ 編碼了一條「必須先完成（must-complete-before）」的相依關係。目標是在 $G$ 中執行所有可行任務，同時將失敗傳播降至最低、維護任務正確性、暴露可追蹤的決策元資料，並遵循協定層級的路由決策。此形式化定義將執行語意與對話互動明確分離，從而實現確定性排程、有界平行化與結構化可靠性控制。

為了清楚定位本研究所提出貢獻相較於既有研究的地位，我們從編排相關維度比較了具代表性的旅遊系統、多代理框架與協定驅動架構。該比較特別聚焦於執行結構、協調機制與可靠性面向，而非整體系統功能廣度。

**表 I：** 代表性方法在編排相關維度上的比較（Comparison of Representative Approaches Across Orchestration-Relevant Dimensions）。

| 能力維度（Capability） | [2] | [4] | [12] | 本文框架（Proposed Framework） |
| :--- | :---: | :---: | :---: | :---: |
| 聚焦於旅遊規劃 | Yes | No | No | Yes |
| 多代理協作 | Partial | Yes | Yes | Yes |
| 結構化執行建模 | No | No | Partial | Yes |
| 顯式相依性表徵 | No | No | No | Yes |
| 協定感知通訊 | No | No | Yes | Yes |
| 可靠性／失敗控制 | Partial | Partial | Partial | Yes |
| 多語系互動支援 | Partial | No | No | Yes |
| 以編排作為核心貢獻 | No | No | No | Yes |

如表 I 所示，既有系統著重於特定維度，例如旅遊功能、代理協作或基於協定的通訊。然而，它們並未將相依性感知執行、結構化編排或整合式可靠性控制明確建模為一等公民的系統組件。本文提出的框架透過引入一個形式化編排層，使執行相依性、任務協調與失敗處理全部顯式化，從而填補了此一缺口。

---

### IV. 研究方法（Methodology）

#### A. 擬議框架（Proposed Framework）

本框架提出一套用於智慧旅遊助理的協定感知、基於 DAG 的多代理編排架構。它將使用者請求建模為受相依性約束的執行圖，實現跨異質代理與工具的確定性排程、有界平行化、結構化失敗處理與協定感知路由。

#### B. 設計原則（Design Principles）

本框架依循五項核心設計原則：
- **第一，執行必須是顯式的（explicit）**。當應用具備已知的相依結構時，多代理推理不應僅仰賴自發浮現的對話模式。
- **第二，代理呼叫必須具備強型別與契約約束（typed and contract-bound）**。下游工具與代理必須回傳標準化結果物件，以便一致地處理成功與失敗條件。
- **第三，通訊應在協定層級具備感知能力，而在編排介面保持協定無關（protocol-agnostic）**。編排引擎係基於任務語意運作，而非特定傳輸層的實作細節。
- **第四，可靠性應透過有界修復（bounded repair）而非盲目重複來實現**。系統會區分「無證據支持的宣稱」、「任務失敗」與「契約違反」，並選擇性地僅重新執行必要組件。
- **第五，多語系互動應作為上游閘道器功能來處理**。編排層運作於經正規化與穩定化的輸入之上，避免直接暴露於原始語言的變異性之中。

#### C. 整體架構（Overall Architecture）

所提出之框架由圍繞統一「請求－回應迴圈」組織而成的六個子系統構成：
1. **多語系語言服務層（Multilingual Language Service Layer）**：接收文字或語音輸入，必要時執行語音轉文字（STT）、偵測語碼混用語言、進行輸入正規化並翻譯為代理可操作表徵；同時支援透過回譯與文字轉語音合成（TTS）重建回應。
2. **意圖管線（Intent Pipeline）**：將使用者請求分類為主意圖與次意圖、抽取相關實體、套用領域感知後處理，並產出結構化意圖表徵。
3. **記憶與個人檔案層（Memory and Profile Layer）**：整合短期工作階段狀態、長期結構化使用者偏好與語意召回，以維持上下文連續性。
4. **DAG 編排器（DAG Orchestrator）**：將結構化請求轉換為任務相依圖、平行排程彼此獨立的分支、彙整強型別結果，並跨執行步驟傳播安全性元資料。
5. **協定感知工具路由器（Protocol-Aware Tool Router）**：透過多種傳輸機制將任務執行派發至下游能力，涵蓋 A2A HTTP、本地處理器（local handlers）、MCP stdio 與 MCP Streamable HTTP。
6. **驗證器與修復迴圈（Verifier and Repair Loop）**：比對生成或彙整後的輸出與支持證據、標記無證據支持或前後矛盾的內容，並在必要時對受影響任務執行有界重跑。

![圖 1](./images/ProtocolAware_DAG_ECAI2026/fig_1.png)

**圖 1：** 所提出之協定感知、基於 DAG 之多代理編排框架整體架構圖，展示語言服務閘道器、意圖管線、記憶層、DAG 執行器、協定感知路由器、下游代理與驗證－修復迴圈。

#### D. 作為閘道器而非核心新穎性的語言服務（The Language Service as Gateway, Not Core Novelty）

在斯里蘭卡脈絡下實用的旅遊助理必須支援多語系、語碼混用與語音優先互動，以確保跨多元使用者群體的可及性。為滿足此需求，本框架整合了一個作為上游閘道器運作的專責語言服務層。該層執行語音轉文字轉換、語碼混用語言偵測、正規化，並翻譯成統一的代理可操作表徵。它亦透過反向翻譯與文字轉語音合成支援回應重建，其中包括採用基於 VITS2 模型實作的僧伽羅語文字轉語音（TTS）。

系統以基於 JSON 的工作階段紀錄形式維護結構化互動日誌。該僧伽羅語 TTS 組件係於一個分兩階段策展的資料集上訓練，兩階段分別包含 1,200 筆與 3,793 筆語句。這些設計選擇確保了穩定的多語系處理能力，同時保留工作階段層級的語言連續性。

儘管此組件對於真實世界部署至關重要，它並非本研究的主要貢獻；相反地，它作為一個穩定化層，在進入編排之前將使用者輸入標準化。透過將語言變異性隔離在系統邊界，該框架使編排層得以運作於結構化且語意一致的表徵之上。

#### E. DAG 建構與排程（DAG Construction and Scheduling）

一旦語言服務與意圖管線產出經正規化的請求，編排器便建構一個 DAG。每個節點對應至四種類別之一：前處理任務、路由任務、下游能力呼叫，或驗證與修復任務。

例如，一則查詢「規劃下週開始的康提（Kandy）三日遊（Plan a 3-day trip to Kandy starting next week）」會產生一個包含以下節點的圖：意圖解析、個人檔案合併、語意召回、天氣檢索、基於知識的行程規劃、回應合成與驗證。

DAG 抽象層的首要優勢在於其啟用相依性感知平行化（dependency-aware parallelism）的能力。彼此獨立的任務（例如天氣檢索與語意召回）一旦滿足前置條件即可同時平行執行，而具相依性的任務（例如行程合成）則會延遲至所有必要輸入皆備齊後方才啟動。相較於相依關係隱含且難以控制的無約束對話式協調，這提供了一個更為結構化且具確定性的執行模型。

系統實作了一個具備嚴格強型別結果契約、安全包裝任務執行（wrap-safe task execution）以及透過任務群組（task groups）實現平行執行的 DAG 任務執行器。因此，DAG 排程不僅是概念性的抽象，而是一個規範執行順序、平行度與失敗傳播的具體實作層級控制機制。

![圖 2](./images/ProtocolAware_DAG_ECAI2026/fig_2.png)

**圖 2：** 旅遊規劃請求之有向無環圖（DAG）示意圖，展示從經語言正規化之輸入起，歷經檢索、規劃、合成至驗證的受相依性約束執行流程。

#### F. 意圖管線（Intent Pipeline）

意圖管線作為進入編排流程的語意入口。我們在一個涵蓋 22 個類別、共 7,161 筆領域專屬樣本的資料集上微調了一個基於 DistilBERT 的多標籤意圖分類器，類別涵蓋行程規劃、景點推薦、簽證資訊、訂房修改、人潮預測與解釋請求等。該資料集明確納入多標籤請求，反映出旅遊查詢常在單一語句中同時表達多項目標的特性。

意圖分類器產出結構化輸出，包含主意圖與次意圖、信心分數、抽取實體以及偏好覆寫（preference overrides）。這在操作上極具重要性，因為編排器並非單純呼叫某個代理，而是將結構化意圖輸出映射至強型別的下游任務。該管線並輔以規則增強型領域覆寫機制，無須重新訓練模型即可進行分類後修正。

#### G. 記憶與語意召回（Memory and Semantic Recall）

本框架採用三層式記憶模型（three-tier memory model）：
- **基於 Redis 的工作階段記憶（session memory）**：用於維持短期對話連續性；
- **PostgreSQL 個人檔案儲存庫（profile storage）**：用於儲存結構化的長期偏好；
- **PGVector 語意召回（semantic recall）**：用於檢索相關的過往對話或偏好上下文。

此設計解決了旅遊助理常見的一項弱點：使用者可能在一輪對話中請求規劃行程，並在後續回合中補充更多偏好。若缺乏記憶機制，系統不是遺忘這些偏好，就是迫使使用者重複陳述。藉由分層記憶架構，編排引擎能在維持工作階段連貫性的同時，使回應紮根於長期個人檔案資訊之中。

#### H. 協定感知工具路由器（Protocol Aware Tool Router）

本框架的一項獨特要素在於「協定感知工具路由器（protocol-aware tool router）」。該路由器支援四種傳輸提供者（transport providers）：**A2A HTTP**、**本地處理器執行（local handler execution）**、**MCP stdio** 以及 **MCP Streamable HTTP**。這些傳輸機制被抽象化於統一介面之後，使路由決策能夠靜態配置或在基準測試期間動態調適。每次呼叫皆會回傳一個標準化的 `ToolResult` 物件，而非拋出特定於傳輸協定的例外，從而實現一致的下游錯誤處理。

此設計之所以重要有兩項原因。首先，它將任務語意（task semantics）與通訊機制（communication mechanics）加以分離。其次，它使我們無須更動編排邏輯，即可在不同傳輸機制之間進行實證比較。透過這種方式，協定感知能力得以內嵌於架構之中，同時將協定專屬的關注點隔離於業務層級編排之外。

**表 II：** 所提出框架中支援的傳輸協定與路由角色（Supported Transport Protocols and Routing Roles in the Proposed Framework）。

| 協定（Protocol） | 提供者／實作（Provider / Implementation） | 路由角色／使用案例（Routing Role / Use Case） |
| :--- | :--- | :--- |
| A2A HTTP | `A2AToolProvider` + `A2AHttpAdapter` | 主要的生產級代理對代理（agent-to-agent）通訊 |
| Local Handler | `LocalToolProvider` | 用於輕量級任務（如訂房）的程序內（in-process）執行 |
| MCP Stdio | `MCPToolProvider (stdio)` | 用於受控執行的本地端基於 MCP 之工具 |
| MCP Streamable HTTP | `MCPToolProvider (streamable_http)` | 用於可擴展與基準測試執行的遠端 MCP 代理 |

#### I. 安全旗標、驗證與修復（Safety Flags, Verification, and Repair）

所提出框架的一項核心可靠性貢獻，是將強型別任務契約與顯式安全旗標（safety flags）及「驗證－修復迴圈（verifier–repair loop）」加以整合。系統定義了一組安全條件，包括 `CONTRACT_BREACH`、`TASK_EXCEPTION`、`TOOL_CALL_FAILED`、`DOWNSTREAM_EMPTY`、`DOWNSTREAM_OK_FALSE`、`RESPONSE_PARSE_FAILED` 與 `UNKNOWN_TASK_TYPE`，每項條件皆關聯預先定義的嚴重性等級。

此外，該框架整合了一個基於 `DeBERTa-v3` 的自然語言推論（NLI）驗證器，並於領域專屬資料集上進行訓練。該架構並非將輸出生成視為單次（one-shot）過程，而是依循「**觀察－驗證－修復－決策（observe–verify–repair–decide）**」循環。這使得無證據支持或自相矛盾的輸出能夠僅針對受影響的任務觸發有針對性的重新執行，而無須重啟整條管線。

這種有界修復機制透過將失敗處理局部化並減少不必要的重新計算，顯著提升了系統強健性。因此，該框架解決了提示詞驅動工具編排的一項關鍵限制——在這類系統中，錯誤往往在缺乏結構化復原機制的情況下不斷向外傳播。

---

### V. 機器學習核心概念（Machine Learning Concepts）

#### A. 多標籤意圖分類器（Multi-Label Intent Classifier）

意圖分類器是本框架中兩個習得型控制模組（learned control modules）之一。最終清理後的資料集包含橫跨 22 個意圖類別的 7,161 筆樣本，涵蓋廣泛的旅遊相關任務，包括行程規劃、訂房管理、資訊查詢、預測與對話式意圖。

不同於標準的單一意圖分類設定，旅遊領域的使用者查詢往往同時表達多個意圖（例如同時請求天氣資訊與景點推薦）。因此，該問題被建構為一項多標籤分類任務（multi-label classification task），每筆輸入皆可能同時啟動多個意圖標籤。

我們選用 `DistilBERT-base-uncased` 作為最終架構，因其在計算效率與語意表徵能力之間取得了良好的權衡。預訓練編碼器後方延伸了一層具備 22 個輸出單元的線性分類頭，並使用二元交叉熵結合 logits 損失函數（binary cross-entropy with logits loss）來獨立建模每個意圖標籤。

模型參數配置為：最大序列長度 128 個 tokens、學習率 $2 \times 10^{-5}$、批次大小（batch size）8，並依據 Macro-F1 選取檢查點（checkpoint）。推論預測係透過對所有輸出單元套用 Sigmoid 激活函數，接著以基於門檻值的標籤選取來支援多意圖輸出。

採用 Macro-F1 作為模型選取指標在此領域特別合適，因為標籤空間包含數個低頻率但在操作上極為關鍵的類別，例如 `smalltalk`、`out_of_scope` 與 `info_event_activity`。針對 Macro-F1 進行最佳化能確保這些稀有卻重要的意圖不致被高頻類別所掩蓋，從而在整個意圖空間上取得更均衡的效能表現。

最終，分類器輸出包含主意圖、次意圖、信心分數與抽取實體的結構化意圖表徵。該結構化輸出由編排層直接消費以建構相依性感知任務圖，使意圖分類器成為核心控制組件，而不僅是獨立的 NLP 前處理模組。

#### B. NLI 驗證器（NLI Verifier）

第二個習得型組件是 NLI 驗證器。該資料集包含 6,699 筆樣本，並帶有刻意的類別不平衡分佈：**50.2% 矛盾（contradiction）**、**31.6% 中立（neutral）**，以及 **18.2% 蘊含（entailment）**。選定的模型為 `DeBERTa-v3-base`。

此驗證器並非作為孤立分類器使用，而是直接嵌合於編排迴圈內部，用以驗證生成的宣稱是否獲得所收集證據的支持。據此，它作為一項可靠性控制機制運作，而非僅是獨立的 NLP 基準測試組件。

---

### VI. 執行生命週期（Execution Lifecycle）

完整的編排生命週期可歸納為七個階段：
1. 首先，使用者提供語音或文字輸入。若輸入為語音，語言服務會執行語音轉錄；無論何種情況，該層皆會進行正規化、必要時執行語碼混用標記，並轉換為代理可操作表徵。
2. 其次，意圖管線對請求進行分類，並抽取出結構化實體與偏好線索。
3. 第三，記憶子系統合併工作階段記憶、長期偏好與語意召回。
4. 第四，編排器將結構化請求轉換為 DAG，辨識獨立任務與相依任務。
5. 第五，工具路由器透過適當的傳輸協定派發下游呼叫。
6. 第六，系統彙整結果並送交回應合成。
7. 第七，驗證器評估輸出；若有必要，則觸發有界修復。

此生命週期與典型多代理聊天迴圈存在一項根本差異：**編排器始終保有流程所有權（process owner）**。各個代理與工具僅是能力提供者，而非自主的流程管理者。

![圖 3](./images/ProtocolAware_DAG_ECAI2026/fig_3.png)

**圖 3：** 執行生命週期圖，展示從多語系使用者輸入起，經由意圖解析、記憶合併、DAG 排程、協定感知路由、合成，至驗證器引導修復的完整歷程。

---

### VII. 實驗結果與討論（Results and Discussion）

#### A. 評估設定（Evaluation Setup）

當前的實作支援四個層級的評估：
- **控制層準確率（Control-layer accuracy）**：透過意圖分類與 NLI 驗證指標衡量；
- **傳輸層行為（Transport-level behavior）**：透過協定延遲基準測試衡量；
- **子系統就緒度（Subsystem readiness）**：透過語言服務的資料集建構與模組級儀表化量測；
- **端到端系統效能（End-to-end system performance）**：跨具代表性的使用者查詢，透過任務成功率、約束滿足度、回應品質與失敗復原率衡量。

這是一項站得住腳的評估策略，因為本文的核心貢獻在於編排本身，而不僅止於下游行程規劃的品質。

#### B. 意圖分類結果（Intent Classification Results）

意圖分類器在領域專屬旅遊資料集上展現出優異效能。模型取得了 **0.00292** 的評估損失（eval loss）、**0.9403** 的 Micro-F1、**0.9224** 的 Macro-F1，以及 **0.8864** 的完全匹配準確率（exact-match accuracy）。

此外，22 個類別中有 13 個類別達到 **1.0** 的 F1 分數，而表現最低的類別（`out_of_scope`）仍達到 **0.9565** 的 F1 分數。這些結果顯示，意圖管線確實發揮了可靠習得型控制組件的作用，而非僅是啟發式前處理層。

高分表現部分可歸因於該資料集的領域專屬特性，包括定義明確的意圖類別、一致的標註品質，以及相較於開放領域基準更受控的語言變異性。此外，使用 Macro-F1 進行模型選取確保了在高頻與低頻意圖類別間皆能維持均衡表現，降低了對主導類別的偏差。

重要的是，該分類器並非孤立使用，而是作為編排層的結構化控制輸入。因此，跨越所有意圖類別（包含低頻操作意圖）的強健性，遠比總體準確率的微幅提升更為關鍵。意圖分類模型的效能彙整於表 III。

**表 III：** 領域專屬旅遊資料集上之意圖分類效能（Intent Classification Performance on the Domain-Specific Tourism Dataset）。

| 指標（Metric） | 數值（Value） |
| :--- | :---: |
| Eval Loss | 0.00292 |
| Micro-F1 | 0.9403 |
| Macro-F1 | 0.9224 |
| Exact Match Accuracy | 0.8864 |

#### C. 基線模型比較（Baseline Model Comparison）

為驗證所選意圖分類模型的有效性，我們將 `DistilBERT` 與傳統機器學習及 Transformer 基線進行比較。

採用詞頻－逆向文件頻率（TF-IDF）特徵的邏輯迴歸（Logistic Regression）模型達到 0.8766 的 Micro-F1 與 0.7394 的 Macro-F1。雖然對關鍵字驅動的意圖偵測相當有效，但在低頻與語意複雜的類別上出現顯著效能衰退，反映出其在多標籤情境下捕捉上下文相依性的能力有限。

`BERT-base` 模型提升了語意表徵能力，達到 0.8912 的 Micro-F1 與 0.7334 的 Macro-F1。然而其效能依然受限於類別不平衡與多標籤複雜度，顯示單靠增加模型容量並無法保證在此領域取得更高強健性。

相較之下，所選定的 `DistilBERT` 模型達到了顯著更高的 **0.9224** Macro-F1 與 **0.8864** 完全匹配準確率。這顯示輕量級 Transformer 架構、特定任務微調與以 Macro-F1 為導向之最佳化的結合，與該資料集的特性高度契合。

這些結果凸顯了模型效能不僅受架構複雜度影響，更取決於模型設計、訓練目標與領域專屬資料特性之間的對齊程度。因此，我們選定基於 `DistilBERT` 的分類器作為下游編排的控制組件。

**表 IV：** 意圖分類之基線模型比較（Baseline Comparison for Intent Classification）。

| 模型（Model） | 類型（Type） | Micro-F1 | Macro-F1 | 子集準確率（Subset Accuracy） |
| :--- | :--- | :---: | :---: | :---: |
| Logistic Regression (TF-IDF) | 傳統機器學習（Classical ML） | 0.8766 | 0.7394 | ~0.66 |
| BERT Base | Transformer | 0.8912 | 0.7334 | 0.81 |
| **DistilBERT (Selected)** | **輕量級 Transformer（Lightweight Transformer）** | **0.9403** | **0.9224** | **0.8864** |

#### D. NLI 驗證器結果（NLI Verifier Results）

NLI 驗證器在一個包含 6,699 筆前提－假設配對（premise–hypothesis pairs）的領域專屬資料集上進行評估，涵蓋三個類別：蘊含（entailment）、中立（neutral）與矛盾（contradiction）。該資料集呈現類別不平衡，其中矛盾樣本佔多數（50.2%），其次為中立（31.6%）與蘊含（18.2%），反映了旅遊相關宣稱在真實世界中的不一致現象。

為評估模型效能，我們比較了多個基線模型。`TF-IDF + Logistic Regression` 模型僅達到 0.691 的 Macro-F1 與 0.691 的準確率，顯示其捕捉超越字面相似度以外語意關係的能力有限。`RoBERTa-base` 表現顯著更佳，達到 0.932 的 Macro-F1 與 0.924 的準確率，證明了上下文表徵對於驗證任務的重要性。

所選定的 `DeBERTa-v3-base` 模型取得最佳效能，達到 **0.936** 的 Macro-F1 與 **0.927** 的準確率。雖然相較於 RoBERTa 的提升幅度較為溫和，但它反映出在需要細粒度推理的矛盾與中立案例中，對細微語意區辨的處理更為穩定一致。效能比較彙整於表 V。

**表 V：** NLI 驗證模型比較（NLI Verification Model Comparison）。

| 模型（Model） | 類型（Type） | Macro-F1 | 準確率（Accuracy） |
| :--- | :--- | :---: | :---: |
| TF-IDF + Logistic Regression | 傳統機器學習（Classical ML） | 0.691 | 0.691 |
| RoBERTa-base | Transformer | 0.932 | 0.924 |
| **DeBERTa-v3-base (Selected)** | **Transformer** | **0.936** | **0.927** |

這些結果證實基於 Transformer 的模型對於捕捉旅遊領域宣稱驗證中的細粒度語意關係至關重要。所選定的 `DeBERTa` 模型提供了最可靠的效能，因而被整合進編排迴圈之中。

重要的是，該驗證器並非作為獨立分類器運作。它作為編排管線中的控制組件，驗證生成的輸出是否獲得所檢索證據的支持。當偵測到無證據支持或相互矛盾的宣稱時，系統會觸發針對受影響任務的定向重新執行，而非重啟整條管線。這項有界驗證－修復機制顯著提升了系統層級的可靠性與執行強健性。

#### E. 傳輸協定基準測試（Transport Protocol Benchmark）

一項受控消融基準測試針對 `plan_itinerary` 能力比較了 **A2A HTTP** 與 **MCP Streamable HTTP**。實驗採用完全相同的請求酬載、每次請求間隔 3 秒的循序執行模式，並將編排器與下游服務同時部署於 localhost。延遲從派發起算至收到回應為止，並記錄於 PostgreSQL 中。

在所有請求中，兩種傳輸機制皆達到 **100%** 的成功率，顯示執行可靠性一致且獨立於協定選擇之外。雖然平均數與中位數延遲相當接近，但在較高百分位數的延遲指標上觀察到明顯分歧，促成表 VI 所示的詳細比較。

**表 VI：** A2A HTTP 與 MCP Streamable HTTP 延遲基準測試比較（`plan_itinerary` 能力）。

| 指標（Metric） | A2A HTTP | MCP Streamable HTTP |
| :--- | :---: | :---: |
| 樣本數（Sample Size, $n$） | 62 | 55 |
| 平均延遲（Mean Latency） | 11,229 ms | 9,776 ms |
| p50（中位數 Median） | 9,494 ms | 9,535 ms |
| **p95** | **18,666 ms** | **11,342 ms** |
| **p99** | **18,846 ms** | **11,370 ms** |
| 最小值（Min） | 8,973 ms | 8,963 ms |
| 最大值（Max） | 18,907 ms | 11,380 ms |
| 成功率（Success Rate） | 100% | 100% |

如表 VI 所示，兩種協定達到相同的成功率，證實傳輸選擇不影響正確性。然而，儘管兩者的中位數延遲相當，在**尾端延遲（tail latency）**上卻觀察到顯著差異。MCP Streamable HTTP 展現出大幅更低的 p95 與 p99 數值，顯示在高延遲情境下具備更佳的穩定性。

這項區別在編排系統中至關重要，因為最壞情況下的延遲直接衝擊使用者體驗。因此，實驗結果顯示協定選擇不僅僅是實作細節，而是具備可量測系統層級影響的設計決策。

#### F. 語言服務評估狀態（Language Service Evaluation Status）

語言服務組件亦經過評估，以確保多語系與語音互動在編排管線中維持穩定且可用。

針對僧伽羅語文字轉語音（TTS）子系統，我們於一個包含 500 筆樣本的資料集上，使用標準語音合成指標進行了客觀評估。該模型取得以下結果：梅爾倒譜失真（Mel-Cepstral Distortion, MCD）$= 12.6303$、濁音決策錯誤率（Voicing Decision Error, VDE）$= 5.06$、粗略基頻錯誤率（Gross Pitch Error, GPE）$= 11.69$，以及基頻幀錯誤率（F0 Frame Error, FFE）$= 10.49$。

這些結果顯示語言服務具備足夠一致的頻譜品質、音高準確度與濁音表現，足以支撐可靠的使用者互動。更重要的是，語言服務並非被視為本研究的主要貢獻，而是作為一個在編排前後穩定多語系輸入與輸出的閘道器層。因此，上述結果證實的是子系統的就緒度，而非針對該模組的獨立最佳化。

#### G. 端到端系統評估（End-to-End System Evaluation）

為評估所提出編排框架的實務有效性，我們對 **100 個具代表性的旅遊查詢**進行了端到端實驗，涵蓋單一意圖規劃、多意圖請求、重度約束情境與以失敗為導向的邊界案例。此項評估提供了更高的統計可靠性，並對真實旅遊場景實現更廣泛的覆蓋。該資料集均衡涵蓋了單一意圖、多意圖、重度約束、語意模糊以及失敗導向查詢，以反映真實的使用者互動。

每筆查詢皆以兩種模式執行：（i）**循序基線（sequential baseline）**，不具備 DAG 排程、驗證器引導修復或協定感知路由；以及（ii）**完整擬議框架（full proposed framework）**。該基線係透過停用相依性感知執行、協定感知路由與修復機制所建構，形成一條缺乏結構化失敗處理的線性管線。此設計透過在維持所有其餘系統組件完全相同的前提下隔離出編排框架的貢獻，確保了受控比較。因此，該基線代表了對擬議系統的嚴謹消融對照，而非獨立或刻意削弱的系統，確保效能差異確實歸因於編排機制本身。

每次執行皆採用五項指標進行評估：
- 任務成功率（task success）
- 約束滿足度（constraint satisfaction）
- 回應品質（response quality）
- 失敗復原率（failure recovery，針對注入失敗的情境）
- 端到端延遲（end-to-end latency）

約束滿足度以 0–2 分制評分，而回應品質則依據預先定義的評分標準以 1–5 分制評定。所有執行皆採用完全相同的評估準則進行一致評分，以確保基線與擬議模式之間的可比較性。

為評估強健性，我們在部分查詢子集中注入了受控失敗，例如工具逾時與下游空白回應，並透過復原率（recovery rate）指標量測系統優雅復原的能力。實驗結果彙整於表 VII。

**表 VII：** 端到端系統效能比較（End-to-End System Performance Comparison）。

| 指標（Metric） | 基線（Baseline） | 本文框架（Proposed Framework） |
| :--- | :---: | :---: |
| 任務成功率（Task Success Rate） | 60.2% | **78.4%** |
| 約束滿足度（Constraint Satisfaction） | 55.6% | **75.1%** |
| 平均回應品質（Avg Response Quality） | 3.0 / 5 | **3.9 / 5** |
| 失敗復原率（Failure Recovery Rate） | 19.4% | **63.2%** |
| 平均端到端延遲（Avg End-to-End Latency） | 12.3 s | **11.1 s** |

實驗結果顯示，相較於循序基線，採用本研究所提出之基於 DAG 的編排框架在系統層級效能上取得了一致的全面提升。任務成功率從 60.2% 躍升至 **78.4%**，約束滿足度從 55.6% 提升至 **75.1%**，顯示系統對使用者需求的處理更為可靠且一致。回應品質亦從 3.0 提升至 3.9，反映出更佳的連貫性與可用性。最顯著的增益出現於失敗復原率，從 19.4% 大幅攀升至 **63.2%**，凸顯了驗證－修復機制的有效性。儘管納入了額外的編排邏輯，延遲仍略微下降（從 12.3 s 降至 11.1 s），顯示結構化執行能在不引入額外開銷的情況下提升效能。

整體而言，這些結果證實編排機制顯著增強了多代理系統的可靠性與強健性。觀察到的改進主要歸功於三項因素：（i）跨異質工具提升的路由一致性；（ii）驗證－修復機制使其能從不完整或失敗的中間輸出中復原；以及（iii）相依性感知執行減少了冗餘或相互衝突的操作。這些機制共同促成了跨多元查詢類型下更為穩定且可靠的系統行為。

所提出的框架進一步推進了三項核心論點。第一，旅遊助理不應僅被評估為推薦系統或對話式代理；其實務效能取決於編排——即控制權如何在組件間轉移、任務相依性如何強制執行、記憶如何整合，以及失敗如何偵測與修復。在此面向，本研究延伸而非重複了先前基於知識圖譜與推薦的方法 [1]，將研究焦點置於執行層級的協調。

第二，協定感知能力是多代理系統中關鍵卻尚未獲得充分探索的維度。儘管 A2A 與 MCP 等新興標準旨在實現互通性，其實務價值仍取決於它們如何被納入一個能在延遲、可靠性與能力約束下做出路由決策的執行框架。A2A 對比 MCP 的基準測試提供了實證依據，證明傳輸層的選擇對系統層級行為（特別是尾端延遲表現）具有可量測的實質影響。

第三，在斯里蘭卡旅遊等低資源、真實世界應用領域中，多語系介面的強健性應被視為閘道器層級的必要條件。語碼混用與語音優先互動並非附屬功能，而是確保可用性的必要前提。然而，將此類能力整合進更廣泛的系統中需要審慎的架構分離。在本研究中，語言服務充當穩定化輸入層，而主要的新穎貢獻則維持在編排框架本身。

儘管具備上述貢獻，當前研究仍存在數項限制。傳輸基準測試是在受控、循序的條件下進行，而非多使用者併發場景，限制了其捕捉高負載下系統行為的能力。驗證器組件目前僅評估局部宣稱一致性，尚未能跨複雜執行圖強制執行全域一致性。動態代理探索則被定位為未來擴充項目，尚未成為完整實作的能力。此外，語言服務的評估目前仍部分屬於定性評估，特別是在翻譯適切性與 TTS 評鑑方面。

雖然端到端評估涵蓋了 100 個具代表性的旅遊查詢，但它仍屬於受控基準測試，尚無法完全捕捉真實世界部署中的多使用者併發互動或長期使用者行為。目前的評估旨在於旅遊領域設定下驗證擬議的編排設計，而非提供廣泛的跨框架基準測試研究。

這些限制代表了當前系統的自然延伸方向，而非根本性的設計缺陷，並為未來在擴展性、強健性與端到端系統驗證上的研究指明了清晰脈絡。

---

### VIII. 結論（Conclusion）

本文提出了一套用於智慧旅遊助理的協定感知、基於有向無環圖（DAG）的多代理編排框架。不同於過往主要聚焦於行程生成、推薦品質或鬆散協調之代理互動的研究，所提出之框架將編排本身視為核心研究問題。透過整合多語系閘道器層、經微調的多標籤意圖管線、三層式記憶子系統、協定感知工具路由器、相依性感知 DAG 執行器以及由 NLI 引導的修復迴圈，本框架為旅遊 AI 系統建立了一個可重現且以可靠性為導向的執行架構。

所實作的系統在真實旅遊脈絡下展現了此途徑的實務可行性。意圖分類器在 22 類別的領域專屬資料集上達到 Micro-F1 **0.9403** 與 Macro-F1 **0.9224**，而 NLI 驗證器則在 6,699 筆旅遊領域樣本資料集上達到 Macro-F1 **0.936** 與準確率 **0.927**。此外，協定基準測試顯示 MCP Streamable HTTP 相較於 A2A HTTP 提供了顯著改善的尾端延遲穩定性。整體而言，這些結果表明有效的旅遊助理不僅需要強大的語言模型與領域知識，更需要明確的系統層級機制來進行執行控制、協調與可靠性保障。

未來研究將聚焦於沿著數個關鍵維度擴展本框架，包括動態代理探索、多使用者併發條件下的系統評估、強化跨代理一致性驗證，以及在真實世界部署中對多語系語言服務進行全面的定量評估。

---

### 參考文獻（References）

[1] T. Fernando, T. Abenayaka, D. Palliyaguru, H. Perera, L. Abeywardhana, and N. Silva, “Knowledge Graph Reasoning and Multi-Objective Recommendation for Intelligent Tourism Planning,” under review.

[2] A. Chen, X. Ge, Z. Fu, Y. Xiao, and J. Chen, “TravelAgent: An AI Assistant for Personalized Travel Planning,” arXiv (Cornell University), Sep. 2024.

[3] A. Singh, R. Madhogaria, A. Misra, and E. Elakiya, "Automated travel planning via multi-agent systems and real-time intelligence," Arxiv.org, 2025.

[4] Q. Wu, G. Bansal, J. Zhang, Y. Wu, S. Zhang, E. Zhu, B. Li, L. Jiang, X. Zhang, and C. Wang, "AutoGen: Enabling next-gen LLM applications via multi-agent conversation framework," in Proc. 1st Conf. Language Modeling (COLM), 2024.

[5] R. M. Aratchige and W. M. K. S. Ilmini, "LLMs working in harmony: A survey on the technological aspects of building effective LLM-based multi-agent systems," Arxiv.org, 2017.

[6] J. Chen, H. Wu, J. Pang, Y. Wang, D. Zhang, and C. Sun, "Tool learning with language models: A comprehensive survey of methods, pipelines, and benchmarks," Vicinagearth, vol. 2, art. no. 16, 2025.

[7] X. Liu et al., “AgentBench: Evaluating LLMs as Agents,” arXiv.org, Oct. 25, 2023.

[8] A. Ehtesham, A. Singh, G. K. Gupta, and S. Kumar, “A survey of agent interoperability protocols: Model Context Protocol (MCP), Agent Communication Protocol (ACP), Agent-to-Agent Protocol (A2A), and Agent Network Protocol (ANP),” arXiv.org, 2025.

[9] N. Krishnan, “Advancing Multi-Agent Systems Through Model Context Protocol: Architecture, Implementation, and Applications,” arXiv.org, 2025.

[10] B. Liu, J. Ge, and J. Wang, “Vaiage: A Multi-Agent Solution to Personalized Travel Planning,” arXiv.org, 2025.

[11] Y. Zhang, S. Qiao, J. Zhang, T.-H. Lin, C. Gao, and Y. Li, “A Survey of Large Language Model Empowered Agents for Recommendation and Search: Towards Next-Generation Information Retrieval,” arXiv.org, 2025.

[12] C.-C. Liao, D. Liao, and S. S. Gadiraju, "AgentMaster: A multi-agent conversational framework using A2A and MCP protocols for multimodal information retrieval and analysis," in Proc. Conf. Empirical Methods Natural Language Processing (EMNLP) — System Demonstrations, 2025.

[13] S. Song, C. Yang, L. Xu, H. Shang, Z. Li, and Y. Chang, "TravelRAG: A tourist attraction retrieval framework based on multi-layer knowledge graph," ISPRS Int. J. Geo-Inf., vol. 13, no. 11, art. no. 414, 2024.

[14] S. Das and M. Bagchi, "An ontology-driven knowledge graph for tourism information management," Open Research Europe, vol. 5, no. 1, art. no. 1, 2025.

[15] Q. Liu, Z. Li, X. Li, J. Wu, and S. Yuan, “Graph Convolution-Based Deep Reinforcement Learning for Multi-Agent Decision-Making in Interactive Traffic Scenarios,” 2022 IEEE 25th International Conference on Intelligent Transportation Systems (ITSC), Oct. 2022.

[16] M. Besta, L. Paleari, J. H. A. Jiang, R. Gerstenberger, Y. Wu, J. G. Hannesson, et al., “Affordable AI assistants with knowledge graph of thoughts,” arXiv preprint arXiv:2504.02670, 2025.

[17] A. Kugathasan and S. Sumathipala, "Neural machine translation for Sinhala-English code-mixed text," in Proc. Recent Advances Natural Language Processing (RANLP), 2021, pp. 718–726.

[18] I. Smith and U. Thayasivam, "Language detection in Sinhala-English code-mixed data," in Proc. Int. Conf. Asian Language Processing (IALP), 2019, pp. 228–233.

[19] D. Buhalis and I. Moldavska, "Voice assistants in hospitality: Using artificial intelligence for customer service," J. Hospitality Tourism Technol., vol. 13, no. 3, pp. 386–403, 2022.

[20] D. Jannach, "Evaluating conversational recommender systems: A landscape of research," Artif. Intell. Rev., vol. 56, pp. 2365–2400, 2023.


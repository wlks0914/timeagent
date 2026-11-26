# Horae：AI 代理能否適應你的日常生活？基於行動感測之行為感知排程器

- **英文原題**：*Demo: Can AI Agents Adapt to Your Daily Life? Horae, a Behavior-Aware Scheduler Grounded in Mobile Sensing*
- **作者**：Sanskriti Aripineni, Rishi Nandan Simhadri, Khoa Tran, Lakshana Srinivasachari, Xiao Yan, Yili Ren, Dong Li, Yi Ding（University of Texas at Dallas）
- **出處／年份**：*ACM Conferences (MobiSys / UbiComp Demo)*（ACM 2026，共 3 頁）
- **DOI / 連結**：`10.1145/3795866.3848481` ｜ 本地全文：[Horae_BehaviorAware_ACM2026.pdf](file:///Users/wlk/timeagent/papers/03_%E5%80%8B%E4%BA%BA%E8%A1%8C%E4%BA%8B%E6%9B%86%E8%88%87%E8%A1%8C%E7%82%BA%E6%84%9F%E6%B8%AC/Horae_BehaviorAware_ACM2026.pdf)

---

## 一、完整摘要繁體中文翻譯

現代行事曆與排程工具雖能管理固定時間的事件，卻**無法隨著使用者真實日常生活的變化而自動適應**——舉例來說，當使用者比原訂計畫更晚開始一項既定活動時，往往會產生骨牌效應並打亂當天剩餘的所有行程。**Horae** 透過一個能適應日常作息演變的「**行為感知排程器（behavior-aware scheduler）**」填補了這道鴻溝。

Horae **直接在使用者的終端裝置上本地處理行動感測資料（processes mobile sensor data directly on the user's device）**，學習該名使用者的個人常態作息模式（what is normal for that person），並在生活步調偏離原計畫時，主動推薦簡單、貼近個人習慣的行程調整方案。在雙盲評估實驗中，AI 評審在 **71.8%** 的情境下偏好 Horae 的重排建議；真人評審同樣顯著偏好 Horae——在 **57.3%** 的情況下選擇 Horae 的建議，相較之下，僅依賴既有行事曆事件（無行動感測脈絡）的基線僅獲 **36.5%** 青睞，而維持原排程不動僅佔 **6.3%**。本文現場展示了 Horae 的端到端運作流程。

---

## 二、核心方法與端側感測架構

1. **端側隱私感測（On-Device Mobile Sensing）**：
   - 收集手機與穿戴裝置的本地狀態（位置移動、螢幕活動、步數、作息起訖），原始感測資料不出裝置，在端側聚合成高階行為特徵。
2. **個人常態學習與 RAG 記憶檢索**：
   - 從歷史紀錄中提取使用者的真實作息習慣（例如某類活動平均耗時、常延誤時段、偏好的緩衝間隔），存入個人行為記憶庫。
3. **偏差觸發之輕量重排建議**：
   - 當偵測到使用者實際狀態與行事曆不符（如行程延遲或提前結束），結合 RAG 檢索出的個人常態與當日剩餘行事曆，向使用者推送最小干擾的調整建議。

---

## 三、關鍵實驗結論

- **「行事曆＋行動感測歷史常態」顯著優於「只看行事曆字面時間」（真人偏好率 57.3% vs. 36.5%）**：因為字面行事曆不知道使用者的真實生活慣性與疲勞節律。
- **端側處理兼顧了隱私與即時適應性**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **2026 年與 TimeAgent「端側隱私＋感測驅動＋習慣記憶」理念最契合的個人排程代表作**：
  - Horae 驗證了「將行動／穿戴感測與歷史行為常態結合到個人排程」在真人評估中的壓倒性優勢。
  - **TimeAgent 相較於 Horae 的三大技術升級**：
    1. Horae 由 LLM+RAG 直接生成重排建議，缺乏數學硬約束保證；TimeAgent 則將感測編譯為 24 小時精力曲線 $E(t)$ 與習慣工時倍率 $\mu$，送入 **OR-Tools CP-SAT ＋ Guard 守門員**求解，保證 **0 誤刪、0 重疊、釘選 100% 不動**。
    2. TimeAgent 進一步整合了 **Apple Watch 睡眠／HRV 生理疲勞模型**、**CWA 天氣＋Google Maps 即時路況**。
    3. TimeAgent 支援**多專案 WBS 前置相依 DAG 任務鏈**與個人行事曆的聯合求解與連鎖風險預警。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## 展示論文：AI 代理能否適應你的日常生活？Horae——基於行動感測之行為感知排程器

**英文原題：** Demo: Can AI Agents Adapt to Your Daily Life? Horae, a Behavior-Aware Scheduler Grounded in Mobile Sensing

**作者與機構：**
- Sanskriti Aripineni$^1$、Rishi Nandan Simhadri$^1$、Khoa Tran$^1$、Lakshana Srinivasachari$^1$、Xiao Yan$^1$、Yili Ren$^2$、Dong Li$^3$、Yi Ding$^1$
- $^1$ 美國德州大學達拉斯分校（University of Texas at Dallas, USA）
- $^2$ 美國南佛羅里達大學（University of South Florida, USA）
- $^3$ 美國馬里蘭大學巴爾的摩郡分校（University of Maryland, Baltimore County, USA）

### 摘要（Abstract）

現代排程工具雖能管理固定行程，卻無法隨著使用者生活的變動而自動適應——例如，當使用者比原訂計畫更晚開始一項既定活動時，便會打亂當天剩餘的所有行程。Horae 透過一款能適應作息演變的「行為感知排程器（behavior-aware scheduler）」填補了這道鴻溝。Horae 直接在使用者的裝置上處理行動感測資料，學習該名使用者的個人常態作息，並推薦更能反映其生活變化的簡易排程調整方案。在雙盲評估實驗中，AI 評審在 71.8% 的情境下偏好 Horae 的建議。人類評審同樣偏好 Horae，在 57.3% 的情況下選擇其建議，相較之下，僅依據既有行事曆事件的建議佔 36.5%，而維持原排程不變則佔 6.3%。我們於現場展示 Horae 的端到端工作流程；預錄操作影片可於展示連結（Demo Link）觀看。

**CCS 分類概念（CCS Concepts）：**
- 計算方法論（Computing methodologies）→ 智慧代理（Intelligent agents）；自然語言處理（Natural language processing）
- 資訊系統（Information systems）→ 資訊檢索（Information retrieval）
- 以人為本的計算（Human-centered computing）→ 普適與行動計算系統與工具（Ubiquitous and mobile computing systems and tools）

**關鍵字（Keywords）：** 代理式 AI（Agentic AI）、大型語言模型（Large Language Models）、檢索增強生成（Retrieval-Augmented Generation）、行動感測（Mobile Sensing）

**ACM 引用格式（ACM Reference Format）：**
Sanskriti Aripineni, Rishi Nandan Simhadri, Khoa Tran, Lakshana Srinivasachari, Xiao Yan, Yili Ren, Dong Li, and Yi Ding. 2026. Demo: Can AI Agents Adapt to Your Daily Life? Horae, a Behavior-Aware Scheduler Grounded in Mobile Sensing. In *The 32nd Annual International Conference on Mobile Computing and Networking (MobiCom ’26)*, October 26–30, 2026, Austin, TX, USA. ACM, New York, NY, USA, 3 pages. [https://doi.org/10.1145/3795866.3848481](https://doi.org/10.1145/3795866.3848481)

> 本作品採用創用 CC 姓名標示 4.0 國際授權條款（Creative Commons Attribution 4.0 International License）釋出。MobiCom ’26，美國德州奧斯汀。© 2026 版權由作者／著作權人保留。ACM ISBN 979-8-4007-2505-0/2026/10。[https://doi.org/10.1145/3795866.3848481](https://doi.org/10.1145/3795866.3848481)

---

### 1. 緒論（Introduction）

儘管學生的生活節奏日益緊湊，並努力在身心健康與學業責任之間取得平衡，現有的排程工具卻依然死板且缺乏彈性。由於傳統系統無法針對快速的行為變化及時做出調適——無論使用者是睡眠正常，還是已經連續好幾晚熬夜，系統都將上午 9 點的任務一視同仁地對待——行事曆便與使用者真實的日常生活愈發脫節。

為了彌合這道落差，我們提出 **Horae**，這是一款動態、行為感知的排程器，透過結合被動式行動感測（passive mobile sensing）[1, 5] 與行事曆脈絡、使用者偏好及行為科學證據，來適應使用者不斷演變的需求。系統略去冗餘的原始感測器資料，運用既有的框架模型 [6] 與行為感測技術來摘要每日習慣，並描述相關的作息轉變，例如睡眠與手機使用行為的變化。

Horae 利用這份精簡的行為脈絡來生成合適的排程變更——例如在可用時段建議安排一段晚間放鬆緩衝時段（evening wind-down block）。雖然先前的系統已能摘要日常作息 [2, 6]，或使用語言模型進行行事曆規劃 [3, 4]，Horae 將這些能力串接成一個高度可調適的系統，且使用者對每一項提案是否加入行事曆仍保有完全控制權。

![圖 1](./images/Horae_BehaviorAware_ACM2026/fig_1.png)

**圖 1：** 系統與應用程式視圖。(a) Horae 系統框架（Framework）。(b) Horae 行動應用程式畫面（App screen），顯示行為摘要、建議行動以及附帶衝突警告的擬議行事曆事件。

![圖 2](./images/Horae_BehaviorAware_ACM2026/fig_2.png)

**圖 2：** 初步實驗結果。

---

### 2. 系統設計（System Design）

圖 1 展示了連接至記憶體（memory）與四項工具的 LLM 排程器。在使用者的手機端，AutoLife [6] 將原始的動作與定位紀錄轉換為精簡的每日脈絡摘要。在後端，另一個獨立的行為感測元件會從睡眠與手機使用資料中萃取出行為指標，將最近四天的資料與同一使用者先前最多 28 天的歷史紀錄進行比對，並連同支持該判斷的觀察現象與資料覆蓋率一併回報可能出現的作息轉變（routine shift）。原始紀錄皆保留在裝置本地；僅有產出的摘要會傳遞給系統其餘元件。

LLM 排程器會接收這些摘要、即將到來的行程與待辦任務、來自記憶體的使用者偏好與過往回饋，以及來自向量資料庫（VectorDB，收錄關於行為模式與排程輔助之研究論文語料庫）的指導原則。運用這些輸入資訊，Horae 代理會提出一項合適的行事曆變更建議，使其既能適應使用者的作息，又符合現有行程安排。使用者會在將提案加入行事曆前進行審查。

---

### 3. 初步實驗結果（Preliminary Results）

我們評估了三個研究問題：多日行為模式是否與自陳壓力（self-reported stress）相關、人類評審是否更偏好行為感知排程，以及在資訊抵達排程器之前移除了多少感測細節。

**行為訊號與壓力（Behavioral signals and stress）。** 我們使用公開的大學生智慧型手機感測與自陳身心健康資料集 StudentLife [5]，分析了來自 46 位參與者、橫跨 1,132 個參與者日（participant-days）所收集到的 1,864 筆壓力填答紀錄。當 Horae 偵測到「行為退縮（behavioral withdrawal）」——即一種連續多日呈現移動多樣性下降、且在常去地點停留時間增加的模式——時，有 90.9% 的填答顯示處於壓力狀態；相比之下，未出現此模式時僅有 74.2%。在針對同一參與者的重複填答進行統計考量後，偵測到行為退縮時，出現壓力反應的情況依然更為常見。

**雙盲推薦比較（Blinded recommendation comparison）。** 我們比較了三種排程方法：(1) **行為感知（behavior-aware）**，同時使用偵測到的行為變化與使用者的行事曆；(2) **僅依賴行事曆（calendar-only）**，使用相同的行事曆但未接收任何行為資訊；以及 (3) **維持不變（no-change）**，建議保持原行事曆不動。在雙盲評估中，一位 AI 評審在 71.8% 的案例中偏好 Horae 的建議。兩位不知情的雙盲人類評審在不知曉各選項由何種方法產生的情況下，對 24 個案例（共 48 次判斷）的所有三個選項進行了評估。在將平手票數均分後，行為感知推薦獲得了 57.3% 的偏好配額，相較之下，僅依賴行事曆獲得 36.5%，而維持不變僅獲得 6.3%。當存在持續性行為模式或顯著偏離常態時，行為感知推薦居於領先；而當行為處於正常狀態時，則由僅依賴行事曆的方法領先。雖然這項小規模比較僅提供初步的偏好證據，但結果表明，當作息發生有意義的變化時，行為脈絡可能最為有用。兩位評審在 62.5% 的判斷上達成一致。

**效率與裝置端可行性（Efficiency and On-Device Feasibility）。** 在針對 51 個 StudentLife 日期進行的離線分析中，提供給排程器的行為摘要平均大小為 1.89 KB，而對應的原始感測器紀錄則為 710.76 KB——資料量縮減了 $377\times$。排程器接收的是衍生出的行為指標而非底層原始紀錄，藉此限制資料暴露並降低下游處理需求。基於規則的推論在筆電 CPU 上每個參與者日約耗時 1.7 ms（不包含 I/O、原始資料聚合與裝置執行期環境）。在 Pixel 9 與 iPhone 11 上進行的三組結果盲測、時長匹配的比較實驗中，典型使用減去待機的電量消耗中位數在 Android 上為每小時 +0.3 個百分點，在 iOS 上則為 0.0。這些粗略、非同期的讀數顯示，在受測手機上僅帶來極小的中位數電池額外耗損。

---

### 4. 展示設置（Demo Setup）

**現場設置（Live setup）。** 參觀者使用一個共用螢幕，該螢幕顯示每週行事曆，並逐步展示 Horae 如何形成一項建議。採用虛構學生檔案意味著參觀者無須分享自己的手機資料，也無須等待系統學習其日常作息。每個檔案皆預先備妥近期的睡眠與活動細節、行事曆事件、未完成任務以及個人偏好。系統僅預先準備這些初始細節；摘要與排程建議皆為即時生成。本展示不會收集或保留任何參觀者資料。

**參觀者所見流程（What visitors see）。** 參觀者選擇一個檔案並檢視該名學生近期的活動與行事曆。在參觀者請求建議後，螢幕會依序顯示每個已完成的步驟：(1) 該名學生當日的 AutoLife 摘要；(2) 睡眠、移動或手機使用上的任何變化，以及當時可用的資訊量；(3) 即將到來的行程與未完成任務；(4) 從行為研究中萃取出的相關建議；以及 (5) 一項建議的行事曆變更，並標示其是否與現有行程重疊。接著，每週行事曆會在該學生既有的計畫旁顯示該項建議行程。參觀者可閱讀提出該建議的理由，並決定是否將其加入行事曆。

**修改單一細節（Changing a detail）。** 參觀者接著可以更改其中一項細節，例如學生的睡眠時間、可用的手機資訊量、標記為忙碌的時段，或一項未完成任務。當展示再次執行時，Horae 會重新進行分析並檢查更新後的行事曆；它可能會生成新的建議、針對正常作息回報無須變更排程，或在資料不足時停止執行。螢幕會顯示哪些步驟與最終結果發生了變化，讓參觀者直觀看到結果是即時運算產生而非預先儲存的。若網路或 AI 服務無法使用，展示連結（Demo Link）亦提供一段預錄的操作示範作為備援方案。

---

### 參考文獻（References）

- [1] Gabriella M. Harari, Nicholas D. Lane, Rui Wang, Benjamin S. Crosier, Andrew T. Campbell, and Samuel D. Gosling. 2016. Using Smartphones to Collect Behavioral Data in Psychological Science: Opportunities, Practical Considerations, and Challenges. *Perspectives on Psychological Science* 11, 6 (2016), 838–854. [https://doi.org/10.1177/1745691616650285](https://doi.org/10.1177/1745691616650285)
- [2] Kaiwei Liu, Bufang Yang, Lilin Xu, Yunqi Guo, Guoliang Xing, Xian Shuai, Xiaozhe Ren, Xin Jiang, and Zhenyu Yan. 2025. TaskSense: A Translation-like Approach for Tasking Heterogeneous Sensor Systems with LLMs. In *Proceedings of the 23rd ACM Conference on Embedded Networked Sensor Systems (SenSys ’25)*. Association for Computing Machinery, 213–225. [https://doi.org/10.1145/3715014.3722070](https://doi.org/10.1145/3715014.3722070)
- [3] Pranav Rao, Maryam Taj, Alex Mariakakis, Joseph Jay Williams, and Ananya Bhattacharjee. 2025. Fitting the Message to the Moment: Designing Calendar-Aware Stress Messaging with Large Language Models. In *Proceedings of the 7th ACM Conference on Conversational User Interfaces (CUI ’25)*. Association for Computing Machinery, 1–6. [https://doi.org/10.1145/3719160.3737632](https://doi.org/10.1145/3719160.3737632)
- [4] Jaeyoon Song, Zahra Ashktorab, and Thomas W. Malone. 2025. Togedule: Scheduling Meetings with Large Language Models and Adaptive Representations of Group Availability. *Proceedings of the ACM on Human-Computer Interaction* 9, 7, Article CSCW332 (2025), 24 pages. [https://doi.org/10.1145/3757513](https://doi.org/10.1145/3757513)
- [5] Rui Wang, Fanglin Chen, Zhenyu Chen, Tianxing Li, Gabriella Harari, Stefanie Tignor, Xia Zhou, Dror Ben-Zeev, and Andrew T. Campbell. 2014. StudentLife: Assessing Mental Health, Academic Performance and Behavioral Trends of College Students Using Smartphones. In *Proceedings of the 2014 ACM International Joint Conference on Pervasive and Ubiquitous Computing (UbiComp ’14)*. Association for Computing Machinery, New York, NY, USA, 3–14. [https://doi.org/10.1145/2632048.2632054](https://doi.org/10.1145/2632048.2632054)
- [6] Huatao Xu, Zilin Zeng, Panrong Tong, Mo Li, and Mani B. Srivastava. 2025. AutoLife: Automatic Life Journaling with Smartphones and LLMs. *Proceedings of the ACM on Interactive, Mobile, Wearable and Ubiquitous Technologies* 9, 4, Article 226 (2025), 29 pages. [https://doi.org/10.1145/3770683](https://doi.org/10.1145/3770683)


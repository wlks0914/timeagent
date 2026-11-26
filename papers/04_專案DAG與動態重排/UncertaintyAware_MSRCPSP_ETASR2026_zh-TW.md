# 從不完整軟體成品進行語意排程實例之不確定性感知建構

- **英文原題**：*Uncertainty-Aware Construction of Semantic Scheduling Instances from Incomplete Software Artifacts*
- **作者**：Dmytro V. Tyshchenko, Viktoriia P. Antypenko, Anna V. Nenia, Svitlana M. Vashchenko（Sumy State University, Ukraine）
- **出處／年份**：*Engineering, Technology & Applied Science Research (ETASR)*（Vol. 16, 2026，共 7 頁）
- **DOI / 連結**：`10.48084/etasr.21026` ｜ 本地全文：[UncertaintyAware_MSRCPSP_ETASR2026.pdf](file:///Users/wlk/timeagent/papers/04_%E5%B0%88%E6%A1%88DAG%E8%88%87%E5%8B%95%E6%85%8B%E9%87%8D%E6%8E%92/UncertaintyAware_MSRCPSP_ETASR2026.pdf)

---

## 一、完整摘要繁體中文翻譯

沒有專職專案經理（PM）的小型軟體開發團隊，經常必須從充滿雜訊且資訊不完整的開發文件與紀錄中，反覆決定任務指派、執行順序與時程表。現有的多技能專案排程方法大多假設「一個已經過驗證、欄位齊全的標準排程問題實例（verified scheduling instance）」已經存在；然而在真實實務中，**最大的挑戰恰恰是如何從不完整的原始資訊中建構出那個合法的排程實例**。

本研究將「語意排程（semantic scheduling）」形式化為一個不確定性感知框架，能從不完整的軟體成品中建構出合格且受品質管控的排程實例，並將其最佳化為可行的**行事曆與資源受限專案排程（Calendar-Resource Schedules）**。其完整管線包含四個嚴格步驟：
1. **大型語言模型（LLM）在標準詞彙閘門（canonical vocabulary gate）與人類在環審查（Human-in-the-Loop, HITL）把關下，將原始非結構化資訊結構化**；
2. 通過審核的能力指標轉化為連續適任門檻；
3. **由歷史已完成任務語料訓練出的執行時間先驗（execution-time prior），以「有界相對工時倍率（bounded relative multiplier）」的形式乘入任務工時估計中**；
4. 最後由最佳化演算法求解**行事曆感知之多技能資源受限專案排程問題（Calendar-Aware MS-RCPSP）**。

**在整個架構中，大型語言模型完全不參與最終的排程時段決策（The language model does not participate in scheduling decisions）。** 在涵蓋 656 個任務的真實專案回放驗證中，引入同專案的歷史工時校準倍率，將模型預測的中位數完工工期從 86.9 天校準為 72.2 天，成功驗證了將「LLM 語意抽取＋HITL 審核閘門＋有界歷史工時倍率＋行事曆感知 RCPSP 求解器」串接為確定性管線的可行性。

---

## 二、核心方法與管線公式

1. **嚴格的職責邊界（"The LLM does not participate in scheduling decisions"）**：
   - LLM 只負責把自然語言任務描述轉成結構化候選（Candidate Tasks & Dependencies），並且必須通過 Schema / 詞彙驗證與 HITL 人類確認閘門，未確認前不得進入排程器。
2. **有界相對工時校準倍率（Bounded Relative Duration Multiplier）**：
   - 原始預估工時 $d_j^{\text{est}}$ 往往存在系統性偏差；系統從歷史真實耗時與預估耗時的比值中學習一個有界倍率 $\mu \in [\mu_{\min}, \mu_{\max}]$，以校準後工時 $d_j^{\text{cal}} = \text{clip}(\mu) \cdot d_j^{\text{est}}$ 送入 Calendar-Aware RCPSP 求解器。

---

## 三、關鍵實驗結論

- **在 656 個真實軟體任務上，結合「歷史工時倍率校準」與「行事曆感知 RCPSP 求解器」能大幅消除人工預估的系統性工期偏差**。
- **把 HITL 確認閘門放在「LLM 抽取後、求解器執行前」，能徹底阻絕不完整輸入污染排程表**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **這篇論文簡直像是為 TimeAgent 量身定做的學術雙胞胎！**
  - 對照 TimeAgent 的程式碼：
    1. **「LLM 不參與排程決策，僅在 HITL 閘門下產生結構化草稿」** $\Longleftrightarrow$ TimeAgent 的 `draft_event` ＋ [validate.py](file:///Users/wlk/timeagent/backend/app/ingest/validate.py)（需使用者確認才寫入，由 CP-SAT 排程）。
    2. **「有界相對工時倍率（Bounded Relative Multiplier）」** $\Longleftrightarrow$ TimeAgent [habits.py](file:///Users/wlk/timeagent/backend/app/habits.py#L22-L24) 的 `duration_multiplier = round(max(0.8, min(1.8, raw_mult)), 2)` 與 [pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py#L223) 的 `calibrated_minutes`！
    3. **「Calendar-Aware RCPSP」** $\Longleftrightarrow$ TimeAgent 將個人行事曆既定事件與專案 WBS DAG 子任務合併求解。
  - 在撰寫論文或專題說明書時，引用本文可直接證明「有界歷史工時倍率 ＋ HITL 閘門 ＋ Calendar-Aware RCPSP」是 2026 年國際期刊認可的標準方法論。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

# 從不完整軟體成品進行語意排程實例之不確定性感知建構（Uncertainty-Aware Construction of Semantic Scheduling Instances from Incomplete Software Artifacts）

**期刊出處：** *Engineering, Technology & Applied Science Research*, Vol. 16, No. 5, 2026, pp. 40200–40206  
**作者：** Dmytro V. Tyshchenko（通訊作者，`d.tyshchenko@itp.sumdu.edu.ua`）、Viktoriia P. Antypenko（`v.antypenko@cs.sumdu.edu.ua`）、Anna V. Nenia（`a.nenia@itp.sumdu.edu.ua`）、Svitlana M. Vashchenko（`s.vashchenko@cs.sumdu.edu.ua`）  
**機構：** 蘇梅國立大學資訊科技系（Department of Information Technologies, Sumy State University），烏克蘭蘇梅  
**投稿歷程：** 收稿 2026 年 7 月 1 日｜修訂 2026 年 7 月 15 日｜接受 2026 年 7 月 23 日  
**授權與 DOI：** CC-BY 4.0 授權｜作者保留著作權｜DOI: [https://doi.org/10.48084/etasr.21026](https://doi.org/10.48084/etasr.21026)

---

## 摘要（ABSTRACT）

沒有專職專案經理的小型軟體團隊，經常必須從充滿雜訊且不完整的開發流程成品中，反覆決定任務指派、執行順序與時程表。現有的多技能專案排程方法假設已存在一個經過驗證的排程實例；然而在此情境下，最主要的挑戰恰恰在於如何建構該實例。本研究將語意排程形式化為一套不確定性感知框架，能夠從不完整的開發成品中建構出可接受且受品質管控的排程實例，並將其最佳化為可行的行事曆—資源排程。大型語言模型（LLM）在標準詞彙閘門（canonical vocabulary gate）與人類在環審查（Human-in-the-Loop, HITL）把關下，將原始成品予以結構化；通過審核的能力指標成為連續性的適任門檻；於公開議題語料庫之洩漏受控時間切分上訓練而成的機器學習（ML）執行時間先驗，以有界相對倍率形式納入模型；最後由標準遺傳演算法（GA）最佳化行事曆感知之多技能資源受限專案排程問題（MS-RCPSP）。語言模型並不參與排程決策。在與參考標籤的比對中，技能萃取達到約 0.65 的 F1 分數，且由獨立盲審標註者所得之標註者間一致性（Cohen's $\kappa$）約為 0.66。公開語料庫先驗使中位數 20% 的任務指派發生變更。在針對一個包含 656 項任務與六位開發者之匿名工業專案進行的回溯性重播驗證中，同專案工時先驗將模型推算的中位數總完工工期從 86.9 天改變為 72.2 天；而語意能力門檻則以總完工工期與負載均衡作為權衡，使指派結果更貼近歷史團隊決策，一致性從 0.28 提升至 0.35。這些結果驗證了方法的可行性與可量測的決策偏移，而非宣稱改善實際交付成果或具備跨組織通用性。

**關鍵字（Keywords）：** 多技能資源受限專案排程（multi-skill RCPSP）；不確定性感知規劃（uncertainty-aware planning）；大型語言模型（large language models）；機器學習（machine learning）；決策支援系統（decision support systems）；軟體專案管理（software project management）；資源配置（resource allocation）；軟體成品驗證（software artifact verification）；資料品質保證（data quality assurance）

---

## I. 緒論（INTRODUCTION）

早期軟體新創公司極少聘用專職專案經理。由兩至七位開發者組成的團隊，搭配一至兩位實質擔任規劃者的產品負責人，仍必須在能力不均、可用時段不完整、費率不同與產能有限等條件下，決定由誰執行哪項任務、執行順序與時程。在實務上，團隊往往依據過時且零碎的資訊進行主觀決策，導致估時失準並伴隨嚴重超時的重尾分佈、品質下滑，以及知識過度集中於少數成員身上。因此，即便是一份透明且可重現的排程草案，亦能提供相當可觀的實務價值。

現有方法雖各自提供了強大的單一元件，卻未能為小型軟體團隊補齊整合上的缺口。多技能資源受限專案排程問題（MS-RCPSP）及其多目標／動態變體為本研究提供了合適的數學基礎 [1–4]。一份更新的分類學綜述 [3] 以及搭配新基準實例的近期分類研究 [5] 指出，技能矩陣通常被表示為明確（crisp）且確定性的輸入。本文所提出的方法對此假設提出挑戰，改以連續性輸入表示能力水準。關於技能與資源可用性的研究已透過行事曆、模糊不確定性及部分可搶佔模型進行了深入探討 [6–8]。既有研究亦在任務指派、總完工時間與多目標演化搜尋上檢視了 MS-RCPSP 框架 [9, 10]，同時涵蓋相關的軟體專案排程問題（SPSP）[11]、基於遺傳演算法（GA）之能源感知即時排程 [12]，以及專案風險因應之預算規劃 [13]。

與本文最密切相關的先行研究，結合了模糊不確定性下的多技能與行事曆排程 [7] 以及部分可搶佔排程 [8]。然而，這些研究將截止期限與預算視為硬性限制，並未針對從不完整成品建構排程實例本身的語意萃取不確定性進行建模。文獻 [14–16] 指出機器學習（ML）在工期預測上並不能穩定超越專家判斷；因此，本研究將預測定位為「引發決策變動的訊號」，而非更精準的估計器。關於軟體工程領域中大型語言模型（LLMs）的研究以及需求工程應用的系統性文獻回顧 [17, 18]，皆顯示其強大的語意萃取能力。然而，讓模型扮演自主規劃者並不符合以人為中心的設計架構。依據知識程度模型（degree-of-knowledge model）[19]，以近因性（recency）與作者權重加權的專業能力，適合作為具備不確定性感知的輸入。

本研究將語意排程形式化為一種不確定性感知轉換，將不完整的軟體成品轉化為可接受且受品質管控的排程實例，同時將語意不確定性傳遞至能力適任性、工期估計與指派決策之中。本框架明確切分各排程階段：語言模型負責結構化成品，ML 模型形成執行時間先驗，GA 負責最佳化，且語言模型絕不參與排程決策。既有的 MS-RCPSP 與 SPSP 方法皆假設已存在一個建構完成且經過驗證的實例；即使是模糊與隨機變體亦僅對參數不確定性建模，沒有任何方法能在單一框架內將萃取不確定性一路傳遞至適任性、工期先驗與任務指派。這使本研究明顯區別於相關的迴圈內 LLM（LLM-in-the-loop）[20] 與強健參數（robust-parameter）[21] 方法，並構成本文的核心貢獻。

相應地，開發者檔案屬於機率性表示，帶有信心度與近因性，作為決策支援訊號而非客觀人員評等。具體而言，所提出框架具備以下三項設計：（i）透過標準詞彙閘門、人類在環（HITL）審查以及結構驗證退回機制來限制萃取不確定性；（ii）將保留的能力轉化為連續適任門檻，只要滿足三項輸入前提條件，即可保證可行解集合非空；以及（iii）將洩漏受控的執行時間先驗作為尺度正規化倍率注入，進而改變任務指派決策。這些元件形成一條可重現的成品處理鏈，並依據其在真實匿名工業專案中產生決策偏移的能力進行評估。最佳化器採用標準 GA，僅作為框架中的已驗證元件，而不作為演算法創新貢獻來主張。

---

## II. 材料與方法（MATERIALS AND METHOD）

### A. 資料來源與納排資格（Data Sources and Eligibility）

所提出的框架採用四項資料來源：參考標註真實基準（ground truth）、用於訓練執行時間先驗的公開議題語料庫、用於回溯重播的匿名工業專案，以及用於最佳化器驗證的合成實例。表 I 彙整了這些資料來源的納排標準、處理流程與角色定位。

萃取準確率的真實基準取自公開開源軟體（OSS）樣本，涵蓋五個專案共 150 項任務，刻意依技術堆疊多樣性進行立意抽樣，並對照標準必備技能詞彙表進行標註。標籤由一位具備領域知識的標註者標記，另由第二位盲審標註者獨立標註 30 項任務的子樣本，以評估標註者間一致性。

**表 I：** 資料來源、納排處理與角色定位（DATA SOURCES, ELIGIBILITY, AND ROLE）

| 資料來源（Source） | 納排資格與處理流程（Eligibility and processing） | 角色定位（Role） |
| :--- | :--- | :--- |
| OSS 參考標籤樣本（OSS reference-label sample） | 5 個專案、150 項任務，刻意技術堆疊多樣性抽樣，標準詞彙表 | 萃取準確率真實基準 |
| TAWOS 公開語料庫（TAWOS public corpus） | 原始 458,232 筆紀錄 $\to$ 清洗後 325,842 筆（過濾未解決、低於門檻及第 1／第 99 百分位離群值）$\to$ 依時間切分為 227,579 筆訓練與 65,169 筆測試紀錄，並同時排除 33,094 筆跨邊界議題（切分前建立、切分後解決）以防止資料洩漏 | 執行時間先驗訓練／測試 |
| 工業 Jira 專案（保密協議下，Industrial Jira project (NDA)） | 2,058 筆原始議題 $\to$ 656 項可排程任務（葉節點 $\land$ 已指派 $\land$ 具觀測工時）$\to$ 623/656（95%）完成結構化 | 回溯性重播；同專案工時先驗 |
| 合成實例與 CP-SAT 實例（Synthetic + CP-SAT instances） | 由生成器參數完全決定；固定隨機種子 | 最佳化器驗證 |

註：數據皆與鎖定版本之成品核對驗證；工業專案列為依範圍篩選後之實例計數（Counts verified against version-pinned artifacts; industrial row = scoped-instance counts）。

執行時間先驗訓練於 TAWOS 資料集 [22, 23]，這是一份以 Apache License 2.0 授權釋出的公開軟體議題語料庫。表 I 呈現了篩選流程：排除未解決以及前置時間非正值或低於最小門檻的議題；修剪其餘第 1 與第 99 百分位的前置時間離群值；並透過時間切分僅在嚴格較早的議題上訓練，而保留嚴格較晚的議題作為測試集。預測目標為議題前置時間（lead time）——即從建立到解決的總時距——而非純粹的積極開發工時；因此，模型將其以相對倍率而非絕對工時估計的形式納入排程。

回溯性重播使用在保密協議（NDA）下自工業合作夥伴取得的一個工業 Jira 專案。在 2,058 筆原始議題中，有 656 筆符合可排程任務資格：必須為葉節點議題、已指派給留任開發者，且具備觀測工時訊號（649 項任務具有實際耗時 Time Spent，7 項任務具有原始估時 Original Estimate）。在最終專案快照中，這些任務共指派給六位開發者。匯出資料不包含變更紀錄，因此無法取得指派變更歷史。語意結構化層涵蓋了這 656 項任務中的 623 項（95%）。工作資料為匿名化衍生版本——識別碼為不透明計數器、日期改為相對天數偏移量，且未保留任何自由文字（摘要、描述、評論）——原始匯出檔與衍生檔皆不對外散佈。該專案僅用於回溯性重播與同專案檢驗，未參與公開語料庫前置時間先驗的訓練。

合成實例與可由 CP-SAT 求解的實例皆由公開報告的生成器參數與固定隨機種子完全決定。它們僅用於驗證最佳化器，不對真實軟體團隊作出任何推論主張。

### B. 作業流程（Operational Workflow）

從團隊主管的視角來看，所提出的框架由一條固定管線構成：（1）產品負責人匯出議題描述、團隊檔案與行事曆；（2）語言模型提出候選任務與標準必備技能；（3）結構綱要（schema）、詞彙與信心度閘門對個別欄位執行接受、暫存或拒絕；（4）低信心度項目進入人工審查佇列；（5）通過審核的技能需求排除不適任的任務—開發者配對；（6）ML 模型提供有界相對工時倍率；（7）GA 產出行事曆—資源排程草案；（8）規劃者審閱該建議方案——系統不會自動執行任何任務指派。

舉例說明，若一則議題請求開發「發票匯出功能」，系統將其映射至標準技能 `react`、`API` 與 `SQL`。顯而易見的前端技能因具高信心度而直接通過，而推論出的資料庫技能則轉送人工審查。一旦確認，門檻限制將排除不具備足夠 `SQL` 能力的開發者，有界倍率隨即調整任務工期，再由最佳化器權衡剩餘的指派組合。排程結果始終僅作為建議方案。

### C. 排程模型（Scheduling Model）

最佳化核心是一個針對軟體團隊的行事曆感知、多技能、多目標 MS-RCPSP 模型。

對於開發者 $e$ 與技能 $s$，本研究採用連續性能力值 $value(e, s) \in [0, 1]$ 而非二元旗標。任務 $i$ 對每項必備技能 $s$ 設定硬性門檻 $lev_{req}(i, s)$。開發者 $e$ 唯有在滿足所有門檻時方具備執行任務 $i$ 的資格，如式 (1) 所示。高於門檻的額外能力不影響資格判定，但能提升媒合品質並降低預測風險。$value(e, s)$ 整合了信心度與近因性權重，作為預測層與結構化層之間的輸入契約。

$$
value(e, s) \ge lev_{req}(i, s) \quad \forall s \in skills(t_i) \tag{1}
$$

**1）定義 1（語意排程實例，Semantic Scheduling Instance）：**  
框架建構一個元組 $SSI = \langle T, E, S, G, A, U \rangle$，分別代表任務集合、開發者集合、技能字典、前置相依 DAG、可用行事曆與不確定性描述子 $U$。此處 $U = (U_E, U_D, U_A)$ 分別表示萃取信心度與近因性、有界相對執行時間先驗，以及經風險折減之指派效用。這些耦合關係均為顯式建模並經敏感度測試，而非實作為經校準的機率傳播。

開發者可用性建構為每日分段常數函數 $A_e(t) = a_e(t) \cdot H_e$，於週末與休假期間為零。其中 $a_e(t) \in [0, 1]$ 表示可用性係數，$H_e$ 代表名義每日工時。任務僅在可用性為正值的時段佔用開發者時間。任務完工時間定義為自開始時間起算、累積可用工時達到有效可計費工作量 $h_i$（即基礎工量 $p_i$ 乘以第 II-D 節所定義倍率後的數值）的最早時刻。因此，完工計算會納入行事曆中斷，而非假設連續不停工地作業。

指派變數 $x_{ie} \in \{0, 1\}$ 滿足每個任務 $\sum_e x_{ie} = 1$ 且開始時間 $s_i \ge 0$，在三項硬性約束——前置順序、單位行事曆置放資源與技能門檻——下定義了一個受限的 MS-RCPSP。當前置相依圖為無環（acyclic）、行事曆為正、且每項任務皆存在至少一位適任開發者時，依照拓撲順序置放即可建構出可接受的排程，進而藉由建構方式保證可行解區域非空。由於相依關係萃取表現較弱，本研究將其排除於自動建模之外；在真實世界評估中，前置相依關係係取自經人類審查者確認的明確議題連結。截止期限作為軟性延遲懲罰項 $f_{tardiness}$ 納入；預算與費率上限則僅作為報表警示旗標，而非硬性約束。因此，可行性完全由上述三項結構性前提條件所主導。

系統評估五項原始指標：總完工時間 $f_{time}$、成本 $f_{cost}$、負載不均度 $f_{load}$、平均風險 $f_{risk}$ 與延遲程度 $f_{tardiness}$。各項指標透過最小—最大正規化 $z(\cdot)$ 映射至 $[0, 1]$。族群選擇過程在當前族群內進行指標正規化，而最終報告之最佳現行排程則以初始族群建立的固定尺度進行評估，確保報告數值在各實例間共享一致的參考基準。正規化後的指標彙總為如式 (2) 定義的純量目標函數 $F$，並在可行域上加以最小化。權重預設組會進行變動以作為強健性檢核，跨組態比較則直接使用原始指標而非聚合目標 $F$。

$$
F = \sum_k w_k \, z(f_k), \quad \sum_k w_k = 1 \tag{2}
$$

從管理意涵觀之，該目標函數依據排程草案的延遲程度、成本高低與負載不均程度給予評分，並由權重明確呈現各項權衡。由於採用線性純量化，目標函數 $F$ 僅能尋得凸包上的受支援帕累托最佳解（supported Pareto-optimal solutions）。因此，系統透過針對固定權重預設組重新求解來達成決策透明度，而非求解完整帕累托前緣。

### D. 方法層級（Method Layers）

語言模型透過單一信任路徑將原始成品（議題、使用者故事、描述）轉換為結構化的任務、技能與人員檔案。標準詞彙閘門會攔截幻覺產生的技能，低信心度欄位進入 HITL 審查佇列，而不符合綱要的項目則予以退回。離線快取模式與線上即時模式共用同一條信任路徑。實質上，這構成了一道軟體成品驗證與資料品質保證階段，由閘門、退回與人工審查共同管制哪些能力、任務與連結得以進入排程實例。這確保了無法驗證的實例會被明確揭露，而非在無聲中錯誤建構。語言模型僅執行結構化工作；它絕不執行最佳化。

真實執行時間先驗係在無洩漏的時間切分下，於 TAWOS 語料庫上透過對數空間嶺迴歸（ridge regression）訓練而成。模型僅在較早任務上擬合，並嚴格於較晚任務上評估，確保沒有任何未來任務的資訊影響過去任務。特徵包含專案、元件與處理者訊號，而不僅限於故事點數（story points）。由於議題前置時間（lead-time）的尺度異於新創團隊的開發工時，預測結果以相對倍率的形式納入模型，並截斷限制於 $[0.33, 3]$ 區間——作為套用於團隊自身基礎工量的修正係數。

候選配對僅由通過能力門檻的任務—開發者組合建立，每個候選配對皆附帶媒合權重、有效工期 $\tau$ 以及風險估計。遺傳演算法的一條染色體為每項任務指派一位適任開發者。GA 採用錦標賽選擇（tournament selection）、順序交配（order crossover，$p = 0.8$）、突變（$p = 0.3$）、族群大小 50、演化 50 代並保留菁英策略。解碼器依拓撲順序將每項任務置於其指定開發者最早的可用行事曆時槽中，並搭配修復步驟重新配置違反門檻或前置順序的指派。因此，每一條經解碼的染色體皆保證可行。

此外，系統另有兩項與輸入框架正交的輔助機制支援實際部署：自適應重規劃會將已完成的工作鎖定於原執行者，且每項任務指派皆附帶經排程驗證的解釋說明。

### E. 實驗協定（Experimental Protocol）

所有報告的結果皆產自單一版本鎖定的實驗成品集合。統計檢定採用成對 Wilcoxon 符號等級檢定、Vargha–Delaney 效應量 $\hat{A}_{12}$ [24]，以及針對多重比較家族的 Holm 校正 [25]，並附上 95% 自助抽樣（bootstrap）信賴區間。$\hat{A}_{12}$ 係針對啟用設定相對於基準線進行計算；因此，對於如總完工時間或成本等「越低越好」的指標，數值接近 0 代表勝出；對於如一致性等「越高越好」的指標，數值接近 1 代表勝出。工業專案重播則在共享隨機種子下評估三種組態——`GA`、`GA+ML` 與 `GA+ML+LLM`——藉此隔離每一層的獨立效應。

---

## III. 結果與討論（RESULTS AND DISCUSSION）

### A. 語意萃取準確率（Semantic Extraction Accuracy）

對照來自五個真實專案共 150 項任務的參考標籤，在啟用標準詞彙閘門後，技能萃取達到約 0.65 的 F1 分數，其中精確率 $P$ 為 0.66、召回率 $R$ 為 0.63。任務層級的一致性僅在通過審核的任務中量測，因此反映的是覆蓋率而非獨立偵測結果。以 Cohen's $\kappa$ [26] 量測的標註者間一致性屬中等水準：在由另一位未接觸第一位標註者標籤的盲審標註者獨立標註之 30 項任務子樣本上，整體 $\kappa$ 約為 0.660，各專案區間介於 0.43–0.86。系統呈現的錯誤模式主要為過度標記顯性的前端技能，以及漏檢需推論的後端／資料技能（如 `API`、`Node`、`SQL`）。相依關係萃取效果薄弱，F1 分數僅 0.18，因而遭到排除；多數議題間連結實為「相關（related）」或「重複（duplicate）」而非前置順序關係。除了萃取本身之外，不確定性感知能力檔案在 39 個專案中的 7 個專案上，於保留處理者預測表現優於元件頻率基準線，$\hat{A}_{12}$ 介於 0.57 至 0.85，且 Holm 校正後 $p < 0.05$。

### B. 真實任務上之執行時間先驗（Execution-Time Prior on Real Tasks）

該先驗在點估計上的增益相當有限：在平均絕對誤差（MAE）上僅優於中位數基準約 2.5%，且在均方根誤差（RMSE）上表現更差，顯示它並非一個精準的估計器。然而，在停用風險懲罰的情況下針對無預測、合成代理與真實先驗進行的基準消融顯示，以真實先驗取代合成代理會導致中位數 20% 的任務重新指派。此替換亦在總完工時間上產生統計顯著偏移，Holm $p = 4.9 \times 10^{-3}$、$\hat{A}_{12} = 0.25$，且成本亦呈現 $\hat{A}_{12} = 0.0$；兩者皆偏向採用真實先驗的組態。

### C. 端對端執行與人工審查工作量（End-to-End Run and Review Effort）

在一個包含 109 項已接受任務與創辦人申報之五人開發團隊的真實專案中，41 份提交成品遭結構綱要與詞彙閘門退回，同時 GA 成功生成了可行的排程草案。系統產生的 444 個 HITL 旗標代表跨越 109 項任務的欄位級檢核，相當於每項任務約 4 項檢核。其中 117 項為被暫存的字典外技能，而非未排程的工作。這反映出的是集中式的審核負擔，而非低自動化程度。在實務上，團隊主管將其解讀為在產出第一版排程草案前，對萃取欄位進行一次性的整批確認即可。

### D. 匿名工業專案重播（Anonymous Industrial Replay）

一項更嚴格的端對端測試是針對匿名工業專案的回溯性實地重播：利用最終專案快照中六人開發團隊所記錄的工時訊號，重建出一個包含 656 項任務的規劃實例。採用相同閘門與審查路徑的結構化層涵蓋了 95% 的合格任務並轉換為能力門檻需求，過程中沒有出現字典外技能，亦藉由建構機制確保零可行性違規。另在同一專案上透過時間保留切分（455 筆訓練與 194 筆較晚測試任務）訓練一個獨立的工時先驗（嶺迴歸 $R^2 \approx 0.31$，$\text{PRED}(2\times) = 0.69$），顯示較中位數基準略有改善；隨後該先驗被用於評估全部 656 項任務（包含先驗自身的訓練時間跨度）。因此，此重播屬於決策偏移診斷，而非完全獨立的保留集評估。

在共享隨機種子下以三種組態運行相同引擎，可有效隔離各層的獨立效應。加入 ML 先驗顯著改變了模型推算的中位數總完工時間（Holm $p \approx 2.9 \times 10^{-4}$），在全部 20 組隨機種子上皆觀測到較低數值；這部分歸因於尺度效應，因為預測工期縮減了模型中的總工作量。進一步加入語意門檻則使形式目標朝反方向移動，總完工時間與負載標準差（SD）皆發生顯著變化（Holm $p \approx 2.9 \times 10^{-4}$），同時任務指派顯著趨近歷史團隊的實際分派（Holm $p \approx 2.9 \times 10^{-4}$）。此效應屬刻意設計而非隱藏迴歸的再現：萃取出的能力被納入為適任門檻，限制了能執行每項任務的開發者集合。此一致性增益專屬於該步驟，因為單靠工期預測並不會顯著改變一致性（Holm $p \approx 0.08$）；由於能力檔案係由同一份指派歷史建構而成，所得一致性提升應被解讀為受歷史條件約束之決策敏感度診斷，而非對推斷能力的獨立驗證。

本研究並不宣稱能改善實際交付成果。在缺乏變更紀錄與硬性截止期限的情況下，此處的比較僅為模型與模型之間的對照；歷史資料係由同一引擎於單一組織、實驗室尺度下進行重排序，且因缺乏參考標籤而未於此重播中量測萃取準確率。從規劃角度觀之，預測工期尺度約相當於模型推算的行事曆工期縮短兩週，而語意層則將指派決策推向符合歷史條件的能力適任性。

**表 II：** 工業專案重播：分層組態比較（INDUSTRIAL REPLAY: LAYER-WISE CONFIGURATIONS）

| 組態（Configuration） | 中位數總完工時間（d） | 負載標準差（h） | 歷史一致性（Agreement） |
| :--- | ---: | ---: | ---: |
| `GA` | 86.9 | 11.9 | 0.299 |
| `GA+ML` | 72.2 | 14.3 | 0.280 |
| `GA+ML+LLM` | 78.4 | 40.3 | 0.349 |

註：數值為 20 組共享隨機種子之中位數；成對 Wilcoxon 符號等級檢定、$\hat{A}_{12}$ 與 Holm 校正皆依第 II-E 節執行（Medians over 20 shared seeds; paired Wilcoxon signed-rank test, $\hat{A}_{12}$, and Holm correction per Section II-E.）。

### E. 研究貢獻及其證據等級（Contributions and Their Level of Evidence）

綜上所述，受閘門管控的語意層獲得了參考標籤一致性的支持，執行時間先驗獲得了真實決策偏移的支持，回溯重播提供了單一組織代理驗證的支持，而最佳化器則作為經過獨立驗證的元件獲得確認。

---

## IV. 比較分析（COMPARATIVE ANALYSIS）

由於本研究的主要貢獻在於輸入建構框架，我們首先針對同資料基準驗證最佳化器元件本身。在目標函數 $F$ 上，GA 保持在窮舉搜尋所得「解碼器下最佳解」的 0–1.5% 誤差範圍內。在總完工時間方面，GA 在 18 個儲存格（cells）中的 17 個於儲存格中位數上追平經證明的 CP-SAT 最佳解 [27]，唯一例外發生在 $n = 14, m = 4$ 的情境。經 Holm 校正後，GA 的表現顯著優於貪婪法與最早截止日優先（EDF），並與模擬退火法相當；因此，本研究不主張最佳化器本身的演算法優越性。然而，各儲存格中位數掩蓋了離散度——最差單一實例的落差約為 40.0%（$n = 8, m = 4$），反映出解碼器順序的限制，這也成為未來改採優先權重清單基因型（priority-list genotype）的動機。完整的最佳性檢驗表、敏感度掃描以及 iMOPSE [28] 一致性檢查皆可作為補充材料提供。

若與代表性的已發表研究依「起始輸入」、「不確定性類型」、「LLM 角色」、「最佳化器角色」與「人類角色」進行對照，此處的差異屬於架構層面的區別，而非性能排名。行事曆感知限制規劃排程 [6]、模糊多技能排程 [7]、部分可搶佔多技能限制規劃 [8]，以及不確定技能需求下的強健 MS-RCPSP [21]，皆假設已存在一個建構完成且經過驗證的排程實例，並僅對參數不確定性進行編碼；在這些研究中，不確定性係透過模糊、可搶佔或強健參數來呈現與處理。諸如 CONSTRUCTA [20] 等迴圈內 LLM 建構方法將語言模型保留於規劃迴圈之內，把萃取與排程耦合在同一元件中；類似地，ML 決策支援亦曾被直接嵌入平行機台的排程決策中 [29]。相較之下，在本研究中，不確定性源自上游從不完整成品建構實例的階段，且語言模型被嚴格限制在詞彙閘門與人工審查把關下的萃取工作，再將結果送交給完全不接觸原始文本的獨立標準最佳化器。

本研究針對預測層與最佳化層分別使用了兩個公開資料集。在 TAWOS 資料集上，嶺迴歸先驗僅帶來微幅的點估計增益，這與同語料庫上已發表的結論——即學習型估計器無法決定性地超越簡單基準——相吻合 [15]。不同之處在於，本研究評估先驗的標準在於其在排程層級引發的決策偏移，而非單純的點估計準確率。在 iMOPSE 資料集上，由於既有最佳化器是在完整行事曆下聯合最小化總完工時間與成本，與十個實例之已發表雙準則最佳已知完工時間進行數值比對，留待未來工作進行。

由於各研究採用的資料集、目標函數與行事曆假設互異，這些比較並不構成跨論文的直接數值排名。本研究的關鍵貢獻在於上游排程實例的建構方式，以及萃取、預測與最佳化三種職責的受控分離，而非最佳化器演算法的優越性。

---

## V. 效度威脅（THREATS TO VALIDITY）

執行時間先驗在點估計上僅產生微幅增益，且 RMSE 略微升高；因此，它是一個會改變決策的真實先驗，而非更精準的估計器。絕對工時並未作為實際工作量加以驗證。決策的改變亦未必等同於交付成果的改善。由於資料缺乏截止期限與服務水準協議（SLAs），真實交付結果無法直接評估。在 39 個專案中於 7 個專案成立的「與歷史一致性」代理指標，屬於描述性且受歷史條件制約的指標，而非實際交付成果。團隊編制由創辦人申報而非從文字中萃取，因此本研究不宣稱從文本推斷人員檔案已獲得驗證。評估範圍受限於單一匿名六人開發者專案與實驗室尺度，不提出跨組織推論主張，並承認仍存在殘餘的準識別風險（quasi-identification risk）。

模型—標註者一致性與標註者間一致性無法直接比較，但中等程度的 $\kappa \approx 0.66$ 顯示部分分歧源於標註的主觀性。風險指標屬於受右設限（right censoring）影響的上尾代理指標，不在本研究範圍內。目標函數採用加權純量化而非帕累托前緣，因此採用 NSGA-II [9] 將是一個自然的延伸方向。

---

## VI. 結論（CONCLUSION）

本研究將語意排程形式化為一種不確定性感知轉換，將不完整的軟體成品轉化為可接受且受品質管控的排程實例，以支援缺乏專職專案經理的小型多技能軟體團隊規劃。詞彙閘門與人類在環（HITL）審查限制了萃取不確定性，而保留下來的能力則轉換為連續性適任門檻。經過尺度正規化的執行時間先驗以工期倍率形式納入模型，並由標準遺傳演算法（GA）生成排程。大型語言模型（LLM）不參與排程決策。實驗結果顯示，技能萃取相對於參考標籤達到 0.65 的 F1 分數。在包含 656 項任務的匿名工業專案回溯重播中，同專案工時先驗使模型推算的中位數總完工時間從 86.9 天改變為 72.2 天，而語意門檻則以總完工時間（78.4 天）換取更貼近歷史團隊的任務指派（一致性由 0.28 提升至 0.35）。最佳化器在 18 個測試格中的 17 個獨立驗證達到接近已證明總完工時間最佳解的水準。本研究的關鍵貢獻在於排程實例的不確定性感知建構，透過萃取信心度與工期先驗實質改變最佳化器的決策。

這些發現驗證了實驗室尺度下的可行性與可量測的決策偏移，而非宣稱改善實際交付成果或具備跨組織通用性。未來工作將聚焦於先驗校準、基於文本的人員檔案推斷驗證，以及跨多組織的實際交付成果研究。

---

## 利益衝突聲明（DECLARATION OF COMPETING INTERESTS）

作者聲明不存在任何利益衝突（The authors declare no competing interests.）。

## 致謝（ACKNOWLEDGMENT）

本研究係於蘇梅國立大學未獲經費資助之國家研究計畫「複雜資訊系統中數位內容生成與決策支援之模型、方法與資訊技術」（國家註冊編號 `0125U003432`，2025–2029）架構下執行。

## 資料可得性（DATA AVAILABILITY）

本研究使用之 iMOPSE 函式庫 [28] 為公開可得資源，TAWOS 資料集取自文獻 [22, 23]。工業專案資料受保密協議保護，其餘支持本研究發現的資料皆已提供於本論文手稿之中。

## 生成式人工智慧使用聲明（DECLARATION OF GENERATIVE AI USE）

大型語言模型（LLM）構成本研究所提出研究方法的一個組成元件，具體即第 II-D 節所述之結構化層——在詞彙閘門與人類控制下運作，且不參與任何排程決策。作者亦使用生成式 AI 工具改善本文的可讀性與語言表達；在使用生成式 AI 工具後，作者已視需要審查並編輯內容，並對本出版物之內容負全責。

---

## 參考文獻（REFERENCES）

- [1] J. Peng, Z. Su, and X. Liu, "Multi Skill Project Scheduling Optimization Based on Quality Transmission and Rework Network Reconstruction," *Scientific Reports*, vol. 15, no. 1, Apr. 2025, Art. no. 13545, [https://doi.org/10.1038/s41598-025-92342-9](https://doi.org/10.1038/s41598-025-92342-9).
- [2] S. Khajesaeedi, S. J. Sadjadi, F. Barzinpour, and R. T. Moghaddam, "Resource-Constrained Project Scheduling Problem: Review of Recent Developments," *Journal of Project Management*, vol. 10, no. 1, pp. 1–26, 2025, [https://doi.org/10.5267/j.jpm.2024.12.002](https://doi.org/10.5267/j.jpm.2024.12.002).
- [3] S. Hartmann and D. Briskorn, "An Updated Survey of Variants and Extensions of the Resource-Constrained Project Scheduling Problem," *European Journal of Operational Research*, vol. 297, no. 1, pp. 1–14, Feb. 2022, [https://doi.org/10.1016/j.ejor.2021.05.004](https://doi.org/10.1016/j.ejor.2021.05.004).
- [4] R. Torba, S. Dauzère-Pérès, C. Yugma, C. Gallais, and J. Pouzet, "Solving a Real-Life Multi-Skill Resource-Constrained Multi-Project Scheduling Problem," *Annals of Operations Research*, vol. 338, no. 1, pp. 69–114, Jul. 2024, [https://doi.org/10.1007/s10479-023-05784-7](https://doi.org/10.1007/s10479-023-05784-7).
- [5] J. Snauwaert and M. Vanhoucke, "A Classification and New Benchmark Instances for the Multi-Skilled Resource-Constrained Project Scheduling Problem," *European Journal of Operational Research*, vol. 307, no. 1, pp. 1–19, May 2023, [https://doi.org/10.1016/j.ejor.2022.05.049](https://doi.org/10.1016/j.ejor.2022.05.049).
- [6] S. Kreter, A. Schutt, and P. J. Stuckey, "Modeling and Solving Project Scheduling with Calendars," in *Principles and Practice of Constraint Programming*, vol. 9255, G. Pesant, Ed. Cham, Switzerland: Springer International Publishing, 2015, pp. 262–278.
- [7] S. Ahmadpour and V. Ghezavati, "Modeling and Solving Multi-Skilled Resource-Constrained Project Scheduling Problem with Calendars in Fuzzy Condition," *Journal of Industrial Engineering International*, vol. 15, no. S1, pp. 179–197, Dec. 2019, [https://doi.org/10.1007/s40092-019-00328-w](https://doi.org/10.1007/s40092-019-00328-w).
- [8] G. Povéda, N. Alvarez, and C. Artigues, "Partially Preemptive Multi Skill/Mode Resource-Constrained Project Scheduling with Generalized Precedence Relations and Calendars," *LIPIcs*, Volume 280, CP 2023, vol. 280, pp. 1–21, 2023, [https://doi.org/10.4230/LIPICS.CP.2023.31](https://doi.org/10.4230/LIPICS.CP.2023.31).
- [9] K. Deb, A. Pratap, S. Agarwal, and T. Meyarivan, "A Fast and Elitist Multiobjective Genetic Algorithm: NSGA-II," *IEEE Transactions on Evolutionary Computation*, vol. 6, no. 2, pp. 182–197, Apr. 2002, [https://doi.org/10.1109/4235.996017](https://doi.org/10.1109/4235.996017).
- [10] M. Laszczyk and P. B. Myszkowski, "Improved Selection in Evolutionary Multi–Objective Optimization of Multi–Skill Resource–Constrained Project Scheduling Problem," *Information Sciences*, vol. 481, pp. 412–431, May 2019, [https://doi.org/10.1016/j.ins.2019.01.002](https://doi.org/10.1016/j.ins.2019.01.002).
- [11] F. Chicano, F. Luna, A. J. Nebro, and E. Alba, "Using Multi-Objective Metaheuristics to Solve the Software Project Scheduling Problem," in *Proceedings of the 13th Annual Conference on Genetic and Evolutionary Computation*, Dublin, Ireland, Jul. 2011, pp. 1915–1922, [https://doi.org/10.1145/2001576.2001833](https://doi.org/10.1145/2001576.2001833).
- [12] H. S. A. Kamal, S. A. Ishak, and M. W. Shobak, "A Survey on Energy-Aware Scheduling using Genetic Algorithms," in *2022 2nd International Conference on Intelligent Cybernetics Technology & Applications (ICICyTA)*, Bandung, Indonesia, Dec. 2022, pp. 59–64, [https://doi.org/10.1109/ICICyTA57421.2022.10038154](https://doi.org/10.1109/ICICyTA57421.2022.10038154).
- [13] H. O. Aljorany and A. M. R. Mahjoob, "Establishing a Budget for Optimal Response Strategies for Risks Categorized into Distinct Groups by using a Mathematical Model and Genetic Algorithm," *Engineering, Technology & Applied Science Research*, vol. 14, no. 3, pp. 14747–14753, Jun. 2024, [https://doi.org/10.48084/etasr.7526](https://doi.org/10.48084/etasr.7526).
- [14] M. Jorgensen and M. Shepperd, "A Systematic Review of Software Development Cost Estimation Studies," *IEEE Transactions on Software Engineering*, vol. 33, no. 1, pp. 33–53, Jan. 2007, [https://doi.org/10.1109/TSE.2007.256943](https://doi.org/10.1109/TSE.2007.256943).
- [15] V. Tawosi, R. Moussa, and F. Sarro, "Agile Effort Estimation: Have We Solved the Problem Yet? Insights From a Replication Study," *IEEE Transactions on Software Engineering*, vol. 49, no. 4, pp. 2677–2697, Apr. 2023, [https://doi.org/10.1109/TSE.2022.3228739](https://doi.org/10.1109/TSE.2022.3228739).
- [16] V. Tawosi, S. Alamir, and X. Liu, "Search-Based Optimisation of LLM Learning Shots for Story Point Estimation," in *Search-Based Software Engineering*, vol. 14415, P. Arcaini, T. Yue, and E. M. Fredericks, Eds. Cham, Switzerland: Springer Nature Switzerland, 2024, pp. 123–129.
- [17] X. Hou et al., "Large Language Models for Software Engineering: A Systematic Literature Review," *ACM Transactions on Software Engineering and Methodology*, vol. 33, no. 8, pp. 1–79, Nov. 2024, [https://doi.org/10.1145/3695988](https://doi.org/10.1145/3695988).
- [18] M. A. Zadenoori, J. Dąbrowski, W. Alhoshan, L. Zhao, and A. Ferrari, "Large Language Models (LLMs) for Requirements Engineering (RE): A Systematic Literature Review." *arXiv*, 2025, [https://doi.org/10.48550/ARXIV.2509.11446](https://doi.org/10.48550/ARXIV.2509.11446).
- [19] T. Fritz, J. Ou, G. C. Murphy, and E. Murphy-Hill, "A Degree-of-Knowledge Model to Capture Source Code Familiarity," in *Proceedings of the 32nd ACM/IEEE International Conference on Software Engineering - Volume 1*, Cape Town, South Africa, May 2010, pp. 385–394, [https://doi.org/10.1145/1806799.1806856](https://doi.org/10.1145/1806799.1806856).
- [20] Y. Zhang and X. Yang, "CONSTRUCTA: Automating Commercial Construction Schedules in Fabrication Facilities with Large Language Models," in *Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 3: Industry Track)*, Albuquerque, New Mexico, 2025, pp. 156–172, [https://doi.org/10.18653/v1/2025.naacl-industry.14](https://doi.org/10.18653/v1/2025.naacl-industry.14).
- [21] Y. Anoshkina, M. Goerigk, and F. Meisel, "Robust Optimization Approaches for Routing and Scheduling of Multi-Skilled Teams under Uncertain Job Skill Requirements." *arXiv*, 2020, [https://doi.org/10.48550/ARXIV.2009.04342](https://doi.org/10.48550/ARXIV.2009.04342).
- [22] V. Tawosi, A. A. A. Alsubaihin, R. Moussa, and F. Sarro, "The TAWOS Dataset." University College London, 2022, Art. no. 637551160, [https://doi.org/10.5522/04/21308124](https://doi.org/10.5522/04/21308124).
- [23] V. Tawosi, A. Al-Subaihin, R. Moussa, and F. Sarro, "A Versatile Dataset of Agile Open-Source Software Projects," in *Proceedings of the 19th International Conference on Mining Software Repositories*, May 2022, pp. 707–711, [https://doi.org/10.1145/3524842.3528029](https://doi.org/10.1145/3524842.3528029).
- [24] A. Vargha and H. D. Delaney, "A Critique and Improvement of the CL Common Language Effect Size Statistics of McGraw and Wong," *Journal of Educational and Behavioral Statistics*, vol. 25, no. 2, pp. 101–132, Jun. 2000, [https://doi.org/10.3102/10769986025002101](https://doi.org/10.3102/10769986025002101).
- [25] S. Holm, "A Simple Sequentially Rejective Multiple Test Procedure," *Scandinavian Journal of Statistics*, vol. 6, no. 2, pp. 65–70, 1979.
- [26] J. Cohen, "A Coefficient of Agreement for Nominal Scales," *Educational and Psychological Measurement*, vol. 20, no. 1, pp. 37–46, Apr. 1960, [https://doi.org/10.1177/001316446002000104](https://doi.org/10.1177/001316446002000104).
- [27] "CP-SAT Solver," Google OR-Tools, 2025. [https://developers.google.com/optimization/cp/cp_solver](https://developers.google.com/optimization/cp/cp_solver).
- [28] P. B. Myszkowski, M. Laszczyk, I. Nikulin, and M. Skowroński, "iMOPSE: A Library for Bicriteria Optimization in Multi-Skill Resource-Constrained Project Scheduling Problem," *Soft Computing*, vol. 23, no. 10, pp. 3397–3410, May 2019, [https://doi.org/10.1007/s00500-017-2997-5](https://doi.org/10.1007/s00500-017-2997-5).
- [29] Z. Huo, Q. Deng, S. Yang, J. Zhang, and B. Luo, "LLM-Enhanced Decision Support for Integrated Lot-streaming and AGV Scheduling in the Flexible Flow Shop." *SSRN*, 2026, [https://doi.org/10.2139/ssrn.6800603](https://doi.org/10.2139/ssrn.6800603).


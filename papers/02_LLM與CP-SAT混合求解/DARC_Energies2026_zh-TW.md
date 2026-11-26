# DARC：在自然語言偏好與預測不確定性下用於園區微電網日前調度之約束診斷型 LLM 代理框架

- **英文原題**：*DARC: A Constraint-Diagnostic LLM Agent Framework for Day-Ahead Dispatch of Campus-Level Integrated Energy Microgrids Under Natural-Language Preferences and Forecast Uncertainty*
- **作者**：Bingnan Li, Yiwei Guo, Huaizhong Hu, Debei Rao, Donghe Li（西安交通大學自動化科學與工程學院）
- **出處／年份**：*Energies*（MDPI 期刊，Vol. 19, Issue 16, Article 3817，2026，共 25 頁）
- **DOI / 連結**：`10.3390/en19163817` ｜ 本地全文：[DARC_Energies2026.pdf](file:///Users/wlk/timeagent/papers/02_LLM%E8%88%87CP-SAT%E6%B7%B7%E5%90%88%E6%B1%82%E8%A7%A3/DARC_Energies2026.pdf)

---

## 一、完整摘要繁體中文翻譯

綜合能源系統（IESs）的日前排程調度，在目標函數、約束條件與預測數據皆完全明確形式化時，通常可由混合整數線性規劃（MILP）直接求解。然而在實務營運中，**操作人員經常以自然語言提出臨時性的調度偏好，且日前預測不可避免會與實際運行狀態產生偏差**。這兩項因素使得固定死板的最佳化介面在沒有額外建模工程介入下難以直接使用。

本文提出 **DARC（Decompose–Act–Repair–Critique，拆解－執行－修復－診斷）**——一個具備「約束診斷能力」的 LLM 代理框架，專門處理需求未完全形式化下的日前排程問題。DARC 將三個語言模組：
1. **Decomposer（時序結構拆解器）**
2. **Resolver（數值排程生成器）**
3. **Critic（根因診斷評論器）**
與三個確定性符號模組（**確定性修復 Projector、約束檢查器 Checker、量化指標評估器**）緊密結合。在所有主實驗中，為確保可重現性，Decomposer 由確定性規則變體實例化。**Projector** 在可行範圍內對候選排程進行裕度感知修復（margin-aware repair），而 **Checker** 則提供精確的數學事實（mathematical facts）作為 Critic 的診斷依據（grounding）。

在園區微電網測試平台上的實驗表明：DARC 能有效吸納自然語言臨時偏好，在預測雜訊下比傳統單點預測 MILP 與區間強健 MILP 基線獲得更高的實際嚴格可行率；更重要的是，在三大家族評審模型的盲測中，**以確定性 Checker 數學事實為根基的 DARC 診斷回饋，顯著優於未接地的純 LLM 診斷器，尤其在「提供具體可執行的修改建議（actionable revision guidance）」上優勢最為突出**。因此，DARC 並非要取代確定性求解器，而是作為偏好與預測尚未完全形式化時的互補式智慧排程介面。

---

## 二、核心方法：Decompose–Act–Repair–Critique 迴圈

1. **Deterministic Checker（確定性數學事實檢查器）**：
   - 當排程違反約束或因外部波動（對應 TimeAgent 的突發塞車、暴雨、睡眠不足）導致不可行時，絕不讓 LLM 自己猜「為什麼排不進去」。
   - 由 Checker 精確算出每一條被違反或緊繃的約束殘差（constraint residuals / bottleneck margins）與時段位置。
2. **Checker-Grounded Critic（基於數學事實的根因診斷與反事實建議）**：
   - 將 Checker 輸出的結構化衝突事實交給 Critic，轉譯為人類易懂的因果解釋與具體可選的修正動作（例如放寬哪一個軟約束、挪動哪一個時段、留多少安全裕度）。

---

## 三、關鍵實驗結論

- **沒有確定性 Checker 接地的 LLM 診斷充滿幻覺**：純 LLM 在解釋「為何排程衝突」時常指鹿為馬；唯有把確定性約束檢查器的數學事實餵給 LLM，才能產生真正可執行的解套建議。
- **裕度感知（Margin-Aware）能大幅抵禦外部預測偏差**：在變動環境中預留動態緩衝能顯著減少連鎖違規。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接指導 TimeAgent「方法 2：約束診斷＋反事實互動迴圈」的設計**：
  - TimeAgent 的 [guard.py](file:///Users/wlk/timeagent/backend/app/guard.py) 與 [pm_planner.py](file:///Users/wlk/timeagent/backend/app/pm_planner.py) 已經有基礎的 `_collect_cascade_alerts`。
  - 借鏡 DARC，我們可以在 CP-SAT 中加入 **Assumptions（最小衝突核心 IIS）＋ CPM 浮時殘差 Checker**，把精確的數學卡點（例如「週三 09:00–12:00 被釘選會議佔用 120 分鐘＋暴雨路況緩衝 25 分鐘，導致 90 分鐘高精力任務僅剩 35 分鐘空檔」）輸出為結構化事實，讓外層 Harness Agent 據此向使用者提出精準的反事實處置建議。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## DARC：在自然語言偏好與預測不確定性下用於園區微電網日前調度之約束診斷型 LLM 代理框架

- **論文類型**：Article
- **作者**：Bingnan Li $^{1}$、Yiwei Guo $^{2,3,*}$、Huaizhong Hu $^{2}$、Debei Rao $^{1}$、Donghe Li $^{2}$
- **所屬機構**：
  1. 潤電能源科學技術有限公司（RunDian Energy Science and Technology Co., Ltd.），中國鄭州 450003；libingnan5@crpower.com.cn (B.L.)；raodebei@crpower.com.cn (D.R.)
  2. 西安交通大學自動化科學與工程學院（School of Automation Science and Engineering, Xi’an Jiaotong University），中國西安 710049；huhuaizhong@mail.xjtu.edu.cn (H.H.)；lidonghe2020@xjtu.edu.cn (D.L.)
  3. 西安交通大學國家儲能技術產教融合創新平台（中心）（National Innovation Platform (Center) for Industry-Education Integration of Energy Storage Technology, Xi’an Jiaotong University），中國西安 710049
  - `*` 通訊作者：guoyw@stu.xjtu.edu.cn
- **學術編輯**：Tek-Tjing Lie
- **收稿／修訂／接受／發表日期**：2026 年 6 月 21 日收稿 ／ 2026 年 7 月 16 日修訂 ／ 2026 年 8 月 12 日接受 ／ 2026 年 8 月 14 日發表
- **版權聲明**：© 2026 by the authors. Licensee MDPI, Basel, Switzerland. 本文為依據創用 CC 姓名標示（CC BY）授權條款釋出之開放取用文章。
- **期刊資訊**：*Energies* 2026, 19, 3817（[https://doi.org/10.3390/en19163817](https://doi.org/10.3390/en19163817)）

### 摘要（Abstract）

綜合能源系統（integrated energy systems, IESs）的日前調度（day-ahead dispatch），在目標函數、約束條件與預測數據皆已完全明確指定時，通常係透過混合整數線性規劃（mixed-integer linear programming, MILP）進行求解。然而在實務上，操作人員經常會以自然語言表達臨時性的操作偏好，且日前預測亦無可避免地會與實際運行狀況產生偏差。這兩項條件使得固定死板的最佳化介面若無額外的建模工程介入，便難以直接套用。本文提出 **DARC（Decompose–Act–Repair–Critique，拆解－執行－修復－診斷）**，一個在運行需求尚未完全形式化（under-specified operating requirements）之情況下，用於園區級微電網型 IES 日前調度的約束診斷型大型語言模型（LLM）代理框架。DARC 將三個語言模組——亦即負責時序結構的 **Decomposer（拆解器）**、負責數值排程生成的 **Resolver（解析生成器）**，以及負責根因診斷的 **Critic（診斷評論器）**——與確定性修復、約束檢查及指標評估機制相結合。在所有主要實驗中，為確保可重現性，Decomposer 均由其基於確定性規則的變體予以實例化，因此所報告的結果反映的是迴圈中包含兩個 LLM 模組（Resolver 與 Critic）的運作表現。**Projector（投影修復器）** 會在可行範圍內對候選排程進行修復，而 **Checker（約束檢查器）** 則提供數學事實（mathematical facts），作為 Critic 產生診斷回饋的依據（grounding）。DARC 並不透過不確定性集合或情境樹來對預測不確定性進行顯式建模；相對地，其對預測偏差的強健性係從操作層面著手，透過裕度感知修復（margin-aware repair）與基於檢查器接地（checker-grounded）的修訂來達成，並進行實證評估。在園區級微電網 IES 測試平台上的實驗顯示：DARC 能夠吸納自然語言偏好；在預測雜訊下，就嚴格可行組態數而言，相較於單點預測（point-forecast）MILP 與區間強健（interval-robust）MILP 基線皆能提升實際可行率，惟其代價為較高的運行成本；此外，跨三個不同模型家族之評審模型（judge models）一致證實，DARC 所產生的診斷回饋在實用性上顯著且穩健地優於未接地（ungrounded）的純 LLM 診斷器，且至少與單獨提供檢查器數學事實同樣有用，其優勢尤集中於「具體可執行的修訂指引（actionable revision guidance）」。因此，DARC 的定位並非取代在完全形式化問題上的 MILP、強健最佳化公式或模型預測控制（MPC），而是作為一種互補型介面，服務於偏好與預測尚未完全形式化的實務運行情境。

**關鍵詞（Keywords）：** 綜合能源系統（integrated energy systems）；大型語言模型（large language models）；日前調度（day-ahead dispatch）；自然語言偏好（natural-language preferences）；預測不確定性（forecast uncertainty）；約束診斷（constraint diagnosis）

---

## 1. 緒論（Introduction）

隨著低碳轉型與園區能源數位化的持續推進，分散式太陽光電（photovoltaics, PV）、電池儲能、熱電聯產機組（combined heat and power, CHP）以及電氣化供熱設備正日益透過統一的能源管理平台進行協同調度。能源樞紐（energy hubs）與多能源載體最佳潮流（multi-carrier optimal power flow）為綜合能源系統（IESs）提供了早期的建模基礎 [1,2]。Mancarella [3] 綜述了多能源系統的概念與評估模型，而 Mohammadi 等人 [4] 則總結了能源樞紐模型的發展歷程。相較於單一載體的電力調度，日前 IES 調度必須同時協調電網交易、電池充放電、CHP 機組運行、電鍋爐（electric boilers）與儲熱（thermal storage）。其困難性源於電熱耦合（electricity–heat coupling）、跨時段儲能動態（inter-temporal storage dynamics）以及設備層級安全限制之間的交互作用。

當目標函數、約束條件與外生預測已完全形式化時，MILP 與模型預測控制（model predictive control, MPC）仍是 IES 調度中主流且可驗證的工具。Zhang 等人 [5] 回顧了電熱整合運行的建模與求解方法，而 Wu 等人 [6] 則提出了一種多時間尺度經濟型 MPC 框架，透過滾動最佳化（rolling optimization）來回應預測更新與系統狀態變化。約束型 MPC 具備成熟的理論基礎 [7]，並已被應用於微電網與風險感知運行問題中 [8,9]。因此，本文並非將 LLM 定位為在完全明確之數學模型上取代 MILP 或 MPC 的方案；相反地，本文聚焦於尚未完全形式化、但仍會實質影響調度決策的運行資訊。

此類尚未完全形式化的資訊通常以兩種形式出現。第一種是操作人員偏好（operator preference）。諸如維護視窗（maintenance windows）、資產壽命管理、低碳運行或尖峰時段出力抑制等需求，在實際營運期間往往是以自然語言形式提出。這些需求固然可以在事後人工轉譯為不等式、軟性目標函數或計數約束（counting constraints），但此一過程需要額外的人工建模，且難以隨操作表達的頻繁變動而規模化推廣。第二種則是預測偏差（forecast deviation）。日前負載與太陽光電預測無可避免地會與實際運行曲線有所落差，致使針對單點預測進行最佳化所得的排程，在執行當日可能違反功率平衡、電池荷電狀態（state-of-charge, SOC）上下限或期末終端條件（terminal conditions）。強健最佳化（robust optimization）刻畫了保守性與經濟性能之間的權衡 [10]，並已應用於 IES 規劃與混合交流／直流（AC/DC）微電網能源管理中 [11,12]。然而，這些方法通常要求不確定性必須以集合、區間、機率分佈或風險度量等形式來表達，而無法直接處理以自由文本描述的臨時性運行偏好。

大型語言模型（LLMs）為連結自然語言需求與結構化決策工作流程提供了一座潛在的橋樑。檢索增強生成（retrieval-augmented generation）使語言模型得以利用外部記憶 [13]，而 ReAct 與 Toolformer 則展示了 LLM 可將語言推理與外部動作或工具呼叫相結合 [14,15]。在能源領域中，Majumder 等人 [16] 探討了 LLM 在電力能源產業中的能力與侷限；Antonesi 等人 [17] 與 Zhang 等人 [18] 則進一步評述了 LLM 賦能能源系統的契機與可靠性挑戰。現有應用涵蓋可解釋建築控制 [19]、基於非結構化建築能源資料的最佳化 [20]、配電系統狀態估測 [21]，以及虛擬電廠（virtual-power-plant）分析 [22]。然而，日前調度不同於問答、事後解釋或狀態辨識；它要求產出能在每一個時間步長上皆滿足電熱平衡、設備容量限制、SOC 動態與終端約束的 24 小時數值排程。因此，若要將 LLM 引入 IES 調度，其輸出勢必需要與確定性修復、約束檢查以及植基於數學事實的回饋機制相結合。

基於上述考量，本文提出 **DARC（Decompose–Act–Repair–Critique）**，一個在自然語言偏好與預測不確定性下用於園區級綜合能源微電網日前調度的約束診斷型 LLM 代理框架。DARC 運用 LLM 進行時序結構詮釋、數值候選解生成與根因診斷，同時交由確定性程式執行修復、可行性驗證與指標評估。我們明確界定本文主張之研究範疇：在架構層面上，DARC 的每一項組成要素皆有明確的先例——將計算委派給可執行程式遵循了程式輔助推理（program-aided reasoning）[23] 的思路，依據回饋進行迭代修訂依循了類似自我精進（self-refine）的迴圈模式 [24,25]，而將候選動作修復回可行域則與安全強化學習（safe reinforcement learning）中的動作投影（action projection）[26] 相呼應。據此，本文所主張的貢獻並非發明此一架構範式，而是將其遷移並實例化至具有硬性物理約束的日前 IES 調度任務中——在此場景下，回饋訊號必須植基於約束檢查器所計算出的數學事實，而非仰賴模型的自我評估。就預測偏差而言，DARC 並不建構不確定性集合或情境樹；而是對已承諾（committed）的排程方案在實際運行曲線上進行修復與驗證，其所帶來的可行性提升乃是一項實證性質，並在文中與單點預測 MILP 及區間強健 MILP 兩種基線進行了比較評估（見第 5.3 節）。本文的主要貢獻如下：

1. 提出一種針對日前 IES 調度的領域專屬實例化架構，體現「拆解－生成－投影－診斷（decompose–generate–project–critique）」範式。DARC 依據功能（時序結構拆解、數值動作生成、確定性修復與根因診斷）而非設備邊界來劃分模組，從而避免將算術運算與物理一致性檢查僅交由語言推理承擔。
2. 不同於一般的「LLM 作為評判者（LLM-as-judge）」回饋迴圈，DARC 的 Critic 將「由檢查器而非 LLM 所計算的確定性約束評估」與「LLM 所負責的根因歸因」予以分離。因此，所產生的回饋訊號不僅攜帶違規約束清單，還包含結構化的根因診斷與具體的修訂指令。經由另外兩個模型家族的評審模型進行複驗之評比評估顯示，檢查器接地（checker grounding）具有關鍵支撐作用（load-bearing）——未接地的診斷器在每一位評審模型下皆表現崩潰；同時，此雙層設計在整體聚合表現上至少與單獨使用檢查器事實相當（領先幅度隨評審模型而異），並在驅動修訂迴圈的可執行性維度（修訂具體性與物理一致性）上穩定領先（見第 5.4 節）。
3. 橫跨三個獨立隨機種子的實驗結果顯示，當偏好以自由文本形式提供時，相較於忽略偏好的（preference-blind）MILP 基線，DARC 能有效降低操作人員偏好的違規次數。在實際發生的預測雜訊下，DARC 所達成的嚴格可行組態數同時高於單點預測 MILP（16/27 對比 0/27）與區間強健 MILP 基線（16/27 對比 11/27），而強健基線則獲得較低的成本遺憾（cost regret）；因此，我們將 DARC 定位為互補性介面，而非強健最佳化公式的替代品。我們將運行成本與可行性指標併列報告，以刻畫自然語言介面所帶來的權衡取捨。所有主要實驗皆採用基於規則的 Decomposer 變體進行，亦即迴圈中僅包含兩個 LLM 模組（見第 4.2 節）。

---

## 2. 相關研究（Related Work）

與自然語言偏好及預測不確定性下之 IES 日前調度相關的研究，可歸納為三條研究脈絡：針對完全明確模型的最佳化調度、不確定環境下基於學習的能源管理，以及用於語言互動與工具使用的 LLM 代理。這三條脈絡分別提供了可驗證的最佳化、策略調適性與自然語言介面，但彼此在任務範疇與約束處理機制上各有所異。表 1 從任務對象、偏好或不確定性之處理方式、約束處理機制以及尚存侷限等面向對這些研究進行比較，藉此釐清本文之研究定位。

**表 1：** 相關研究比較與本文定位。

| 研究方向 | 代表性文獻 | 已處理之問題範疇 | 尚存研究缺口 |
| --- | --- | --- | --- |
| 模型驅動式 IES 調度 | [5,6,8,9] | 完全明確定義之電熱與微電網調度；約束透過 MILP 或 MPC 強制執行。 | 臨時性的自然語言偏好仍需仰賴人工轉譯為目標函數或約束條件。 |
| 強健與不確定性感知最佳化 | [10–12] | 以集合、區間或風險度量表達預測、再生能源與負載之不確定性。 | 語意化的運行需求必須在最佳化求解前預先定義完成。 |
| 基於強化學習（RL）之能源管理 | [27–32] | 針對需求反應、儲能與能源管理之調適性策略；採用安全層或動作投影機制。 | 無法原生支援自由文本形式的操作人員偏好，且硬性可行性通常僅能部分保證。 |
| LLM 代理與工具回饋 | [14,15,23–25] | 自然語言指令理解、工具呼叫、回饋修訂與程式輔助計算。 | 能源系統物理特性與調度可行性檢查並未嵌入於代理迴圈之中。 |
| 能源系統中之 LLM 應用 | [16,18–21] | 建築控制之可解釋性說明、配電系統狀態估測與虛擬電廠分析。 | 現有研究極少能生成滿足硬性物理約束的可執行 24 小時 IES 排程。 |

### 2.1 基於最佳化之調度與完全形式化之侷限

IES 調度的理論基礎可追溯至能源樞紐概念與多能源載體最佳潮流。Geidl 與 Andersson [2] 建構了跨多種能源載體的最佳潮流公式，而 Geidl 等人 [1] 則引入「能源樞紐」作為多能源轉換的系統抽象模型。Mancarella [3] 與 Mohammadi 等人 [4] 其後分別回顧了多能源系統概念、評估模型與能源樞紐建模的演進。這些研究解決了多能源耦合的表徵問題，並為本文所考量的電熱平衡、儲能動態及設備限制約束奠定了基礎。

在此基礎上，MILP、MPC 與其他數學規劃方法長期以來一直是 IES 日前調度的核心工具。Zhang 等人 [5] 綜述了電熱整合運行的建模與求解方法。Alabi 等人 [33] 則從整合性 IES 決策視角進一步探討了最佳化、預測與機器學習的結合。在 MPC 文獻中，Mayne 等人 [7] 確立了約束型 MPC 的基礎理論成果，Parisio 等人 [8] 將 MPC 應用於微電網運行，Hans 等人 [9] 針對具不確定性的孤島微電網提出了風險趨避（risk-averse）MPC，而 Wu 等人 [6] 則將經濟型 MPC 擴展至多時間尺度 IES 運行。針對已經完成形式化的目標與約束，這些方法能夠提供具可解釋性且可驗證的調度解。

預測誤差與再生能源波動亦催生了強健與隨機規劃（stochastic）公式。Bertsimas 與 Sim [10] 刻畫了強健性的代價（price of robustness）；Dong 等人 [11] 針對 IES 規劃提出了混合強健－區間方法；而 Fu 等人 [12] 則將強健最佳化應用於含微電網群的混合 AC/DC 配電系統。這些研究證明了不確定性可透過集合、分佈或風險度量納入最佳化模型中。相較之下，操作人員偏好往往以臨時性文本呈現，並帶有語意模糊性與情境相依性。若每一項偏好都必須人工轉換為約束條件或目標項，調度工作流程的回應速度與可擴展性勢必會受到限制。

強化學習（reinforcement learning, RL）則透過與環境互動來學習決策策略，而非針對每一個運行日重新求解完整的最佳化問題，藉此提供了另一種調度範式。Vázquez-Canteli 與 Nagy [27] 回顧了強化學習在需求反應中的應用；Ruelens 等人 [28] 採用批次強化學習控制溫控負載；Bahrami 等人 [29] 將深度強化學習應用於配電網路需求反應；而 Cao 等人 [30] 則在考量電池退化（battery degradation）的前提下最佳化儲能套利（storage arbitrage）。由於能源調度動作必須遵守功率上下限、SOC 邊界與設備約束，安全強化學習與約束強化學習（safe and constrained reinforcement learning）遂變得至關重要。Garcia 與 Fernandez [34] 綜述了安全強化學習；Achiam 等人 [35] 提出了約束策略最佳化（constrained policy optimization）；Berkenkamp 等人 [36] 研究了具穩定性保證的安全模型學習；Brunke 等人 [37] 則回顧了從控制領域到機器人學的安全學習方法。在更貼近能源調度的研究中，Pham 等人 [26] 引入最佳化層（optimization layer）進行動作修正；Wang 等人 [31] 針對多能源微電網提出了物理資訊驅動的安全 RL 方法；Hou 等人 [32] 則開發了用於能源排程的約束感知（constraint-aware）RL。DARC 遵循「候選解生成、可行性修復與約束驗證」的設計原則，但並不訓練 RL 策略；相反地，它運用 LLM 來詮釋操作人員偏好、生成候選排程，並解釋約束違規的根本原因。

### 2.2 LLM 代理與基於驗證器接地之回饋

近年來關於 LLM 代理的研究，從語言端提供了任務拆解、工具使用與回饋修訂機制。Wei 等人 [38] 展示了思維鏈（chain-of-thought）提示法可誘發多步推理，Kojima 等人 [39] 則證明零樣本（zero-shot）提示亦能引導推理。Zhou 等人 [40] 將複雜問題拆解為較易處理的子問題，而 Wang 等人 [41] 則透過多條推理路徑提升了推理穩定性。在代理層級上，Yao 等人 [14] 提出了 ReAct，Schick 等人 [15] 展示了模型能夠學習工具使用，Tree of Thoughts 則將中間推理步驟組織為可搜尋的候選節點 [42]。這些研究指出，相較於未經檢驗的直接決策，LLM 更適合擔任任務拆解、候選生成與工具編排等中介角色。

迭代回饋（iterative-feedback）方法進一步支持了此一定位。Madaan 等人 [24] 提出了 Self-Refine，使模型得以自我診斷並修訂輸出；Shinn 等人 [25] 將外部回饋轉化為口語記憶（verbal memory）以供後續嘗試參考；Park 等人 [43] 論證了記憶、反思與規劃在生成式代理（generative agents）中的角色；而 Shen 等人 [44] 則使用 LLM 作為控制器來編排外部模型。針對數值推理，Gao 等人 [23] 提出了程式輔助語言模型（program-aided language models），將計算委派予可執行程式。另一條相關研究脈絡則將自然語言最佳化問題直接轉譯為求解器就緒（solver-ready）的數學公式，從 NL4Opt 競賽 [45] 到諸如 OptiMUS [46] 與 Chain-of-Experts [47] 等代理式建模系統皆屬此列；第 5.7 節將討論此種「先形式化再求解（formalize-then-solve）」介面與 DARC 之間的關聯及結合方式。當這些構想應用於 IES 調度時，最關鍵的要求在於回饋必須植基於物理約束。功率平衡、設備容量與 SOC 限制係由方程式與系統參數所決定，不應被語言模型的主觀判斷所取代。Ruan 等人 [48] 與 Majumder 等人 [16] 亦強調將通用型 LLM 應用於電力系統時所面臨的可靠性與安全性挑戰。因此，DARC 並不讓 Critic 直接評判排程品質；相反地，Critic 讀取由約束檢查器所計算出的約束評估結果，並將違規項、證據與可能的根因組織成供下一輪修訂使用的回饋訊息。

另一條互補的研究脈絡涉及檢索增強生成（retrieval-augmented generation）。Lewis 等人 [13] 將參數化語言模型與非參數化外部記憶結合，以處理知識密集型任務。在電力系統中，Li 等人 [21] 在雜訊、缺漏資料、不良資料與拓樸變化下，運用脈絡學習（in-context learning）進行配電系統狀態估測。受此方向啟發，DARC 提供了一項選配的案例庫擴充功能（見第 4.8 節），可檢索相似歷史日並將 MILP 推導出的運行模式作為脈絡先驗（contextual priors）。主實驗中所評估的核心流程並不依賴此一擴充功能。

### 2.3 能源系統中之 LLM：應用現況與尚存缺口

隨著 LLM 能力的擴展，能源領域的應用已從一般問答走向特定任務的工程工作流程。Majumder 等人 [16] 檢視了 LLM 在電力能源領域的能力與侷限，在指出其決策支援潛力的同時，亦警示通用模型無法直接滿足電力系統的可靠性要求。Antonesi 等人 [17] 系統性地回顧了 Transformer 與 LLM 在整個能源領域的應用，而 Zhang 等人 [18] 則總結了其契機、挑戰與未來角色。在應用層面上，Zhang 與 Chen [19] 結合 Shapley 值與 LLM 來解釋建築控制決策；Xiao 與 Xu [20] 提出了一種基於 LLM 的多代理框架，用於處理含非結構化資料的建築能源最佳化；Li 等人 [21] 將基於 LLM 的脈絡學習應用於配電系統狀態估測；Wang 等人 [22] 則綜述了大型 AI 模型在虛擬電廠中的應用。

總體而言，現有的 LLM 能源研究在知識檢索、非結構化資料處理、決策解釋與特定估測任務上展現了明確價值。然而，其中大多數聚焦於解釋、辨識或輔助決策，而非可執行的長時域調度。日前 IES 調度帶來了截然不同的挑戰，因為它要求數值決策必須在整個時域內與功率平衡、儲能狀態、設備限制及終端條件保持一致。如表 1 所示，模型驅動最佳化在完全形式化下表現強健，強化學習在候選生成與安全修正方面累積了經驗，而 LLM 代理則提供語言互動與工具編排能力。一個能勝任本文所探討情境的實用介面，必須同時結合自由文本輸入、長時域數值排程與硬性物理約束驗證。此一缺口正是 DARC 的研究動機：由 LLM 負責詮釋偏好、生成候選排程並解釋根因，同時由 Projector 與 Checker 執行修復、驗證與指標計算。據此，回饋過程得以植基於數學事實，而非模型的自我評估。

---

## 3. 問題定義（Problem Definition）

我們考慮一個園區級綜合能源系統（IES）的 24 小時日前調度問題，時間集合為 $T = \{1, \dots, 24\}$，時間步長為 1 小時。系統由太陽光電（PV）、熱電聯產機組（CHP）、電池儲能（battery）、儲熱系統（TES）、電鍋爐（electric boiler）以及電網介面組成。外生輸入包含電負載 $L_t^e$、熱負載 $L_t^h$、太陽光電出力 $P_t^{\mathrm{pv}}$、購電價格 $c_t^{\mathrm{buy}}$ 與售電價格 $c_t^{\mathrm{sell}}$。

### 3.1 決策變數

在每一個時間步長 $t$ 的主要決策變數為：

$$
P_t^{\mathrm{chp}},\; P_t^{\mathrm{bat,ch}},\; P_t^{\mathrm{bat,dis}},\; P_t^{\mathrm{ts,ch}},\; P_t^{\mathrm{ts,dis}},\; P_t^{\mathrm{boiler}},\; P_t^{\mathrm{grid,buy}},\; P_t^{\mathrm{grid,sell}}, \quad (1)
$$

其中 $P_t^{\mathrm{boiler}}$ 表示電鍋爐的電輸入功率（而非熱輸出功率）。

### 3.2 功率平衡

電功率平衡為：

$$
P_t^{\mathrm{pv}} + P_t^{\mathrm{bat,dis}} + P_t^{\mathrm{chp}} + P_t^{\mathrm{grid,buy}} = L_t^e + P_t^{\mathrm{bat,ch}} + P_t^{\mathrm{boiler}} + P_t^{\mathrm{grid,sell}}. \quad (2)
$$

熱功率平衡為：

$$
\alpha P_t^{\mathrm{chp}} + \eta_{\mathrm{boiler}} P_t^{\mathrm{boiler}} + P_t^{\mathrm{ts,dis}} = L_t^h + P_t^{\mathrm{ts,ch}}, \quad (3)
$$

其中 $\alpha$ 為 CHP 機組的熱電比（heat-to-power ratio），而 $\eta_{\mathrm{boiler}}$ 為電鍋爐的性能係數（COP）。

### 3.3 儲能狀態約束

電池荷電狀態（SOC）動態方程式為：

$$
\mathrm{SOC}_{t+1}^{\mathrm{bat}} = \mathrm{SOC}_t^{\mathrm{bat}} + \frac{\eta_{\mathrm{bat,ch}} P_t^{\mathrm{bat,ch}} \Delta t}{E_{\mathrm{bat}}} - \frac{P_t^{\mathrm{bat,dis}} \Delta t}{\eta_{\mathrm{bat,dis}} E_{\mathrm{bat}}}, \quad (4)
$$

且須受限於 SOC 上下界與終端 SOC（terminal SOC）要求。儲熱系統（TES）的狀態動態亦包含待機熱損失（standby losses）：

$$
\mathrm{SOC}_{t+1}^{\mathrm{ts}} = (1 - \lambda)\mathrm{SOC}_t^{\mathrm{ts}} + \frac{\eta_{\mathrm{ts,ch}} P_t^{\mathrm{ts,ch}} \Delta t}{E_{\mathrm{ts}}} - \frac{P_t^{\mathrm{ts,dis}} \Delta t}{\eta_{\mathrm{ts,dis}} E_{\mathrm{ts}}}. \quad (5)
$$

### 3.4 目標函數

運行成本包含向電網購電成本、向電網售電收益以及 CHP 燃氣成本：

$$
C = \sum_{t} c_t^{\mathrm{buy}} P_t^{\mathrm{grid,buy}} \Delta t - \sum_{t} c_t^{\mathrm{sell}} P_t^{\mathrm{grid,sell}} \Delta t + \sum_{t} c_{\mathrm{gas}} \frac{P_t^{\mathrm{chp}}}{\eta_{\mathrm{chp,e}}} \Delta t. \quad (6)
$$

MILP 基準方法會在滿足所有物理約束的前提下最小化上述成本。針對由 LLM 生成的排程，我們會額外報告約束違規的懲罰成本（penalty cost），但不將其與運行成本混為一談，以明確區分經濟績效與可行性表現。

---

## 4. 方法：DARC 框架（Method: The DARC Framework）

### 4.1 總覽

**DARC（Decompose–Act–Repair–Critique）** 是一個用於 IES 日前調度的約束診斷型 LLM 代理框架。其核心設計原則為「**策略由 LLM 負責，物理由程式把關（strategies by LLMs, physics by programs）**」：LLM 負責時序結構理解、數值動作生成與錯誤根因診斷，而確定性程式則負責約束修復、可行性驗證與指標計算。Resolver 是唯一會輸出數值調度變數的 LLM 模組；其餘所有 LLM 模組皆僅在符號或文字表徵上運作。Decomposer 同時具備基於 LLM 與基於規則的兩種實例化版本，兩者共享相同的輸出架構（schema）；如摘要所述，主要實驗採用基於規則的變體（第 4.2 節），因此第 5 節所報告的實證結果所驗證的是包含兩個活躍 LLM 模組（Resolver 與 Critic）的迴圈。

給定日前輸入資料：

$$
x = \left\{ L_{1:T}^e,\; L_{1:T}^h,\; P_{1:T}^{\mathrm{pv}},\; c_{1:T}^{\mathrm{buy}},\; c_{1:T}^{\mathrm{sell}} \right\}, \quad T = 24, \quad (7)
$$

以及選填的自然語言操作人員偏好 $\pi$（自由文本），DARC 會輸出一個調度方案：

$$
u = \left\{ P^{\mathrm{chp}}, P^{\mathrm{bat,ch}}, P^{\mathrm{bat,dis}}, P^{\mathrm{ts,ch}}, P^{\mathrm{ts,dis}}, P^{\mathrm{boiler}}, P^{\mathrm{grid,buy}}, P^{\mathrm{grid,sell}} \right\}_{1:T}. \quad (8)
$$

核心 DARC 流程（圖 1）形式化表示如下：

$$
m = D_\theta(x, \pi), \quad (9)
$$

$$
\tilde{u} = R_\theta(x, m, \pi), \quad (10)
$$

$$
u = P(\tilde{u}, x, C), \quad (11)
$$

$$
a = M(u, x, C), \quad (12)
$$

$$
d = C_\theta(x, u, a), \quad (13)
$$

其中 $D_\theta$、$R_\theta$ 與 $C_\theta$ 分別代表由語言／推理驅動的模組（Decomposer、Resolver 與 Critic）；$P(\cdot)$ 為確定性修復投影器（Projector）；$M(\cdot)$ 為約束檢查與指標評估器（Checker-and-Metrics）；$C$ 則彙集系統的物理與經濟參數。當調度員僅求解標準成本最小化問題時，偏好文本 $\pi$ 為空；當操作人員提供文字偏好時，$\pi$ 為非空；兩種模式共享同一套架構。完整流程會透過 Critic 迴圈（第 4.6 節）持續迭代，直到收斂或修訂預算（revision budget）耗盡為止。

**選配擴充（Optional extension）。** 當具備離線經 MILP 求解的案例庫時，可在 $D_\theta$ 與 $R_\theta$ 之間插入一個檢索增強策略遷移模組（retrieval-augmented strategy-transfer module）。此擴充將於第 4.8 節說明；第 5 節的主要實驗報告的是未啟用此擴充的核心流程，因為該案例庫擴充對可行性的貢獻甚微（第 5.6 節）。表 2 彙整了各核心模組的輸入、輸出與職責。

**表 2：** 核心 DARC 模組之功能定義。選配案例庫擴充說明於第 4.8 節。

| 模組 | 輸入 | 輸出 | 是否輸出數值 | 職責 |
| --- | --- | --- | --- | --- |
| Decomposer | $x, \pi$ | 決策圖（decision map）$m$ | 否 | 辨識關鍵時段與彈性時段 |
| Resolver | $x, m, \pi$ | 原始排程（raw plan）$\tilde{u}$ | 是 | 輸出 24 小時數值調度 |
| Projector | $\tilde{u}, x, C$ | 排程（plan）$u$ | 是 | 確定性約束修復 |
| Checker+Metrics | $u, x, C$ | 評估報告（assessment）$a$ | – | 精確驗證與指標計算 |
| Critic | $x, u, a$ | 診斷報告（diagnosis）$d$ | 否 | 根因診斷與修訂建議 |

### 4.2 第一階段：時序結構拆解（Stage I: Temporal Structure Decomposition）

Decomposer 將原始預測 $x$（及選填的偏好文本 $\pi$）轉換為結構化的決策圖 $m = D_\theta(x, \pi)$，為下游數值生成提供時序骨幹（temporal skeleton）。其輸出不包含任何功率數值——僅包含結構性先驗（structural priors）。

IES 調度的經濟性與可行性通常是由少數幾個關鍵時段與跨載體耦合關係所主導，而非對全部 24 小時一視同仁。若每次呼叫時都必須由 Resolver 自行從原始數值表格中發掘這些結構，其推理負擔與出錯機率皆會上升。Decomposer 便是將此類結構推理從 Resolver 的工作負荷中抽離出來。

![圖 1](./images/DARC_Energies2026/fig_1.png)

> **圖 1 圖內流程標註譯文：**
> - **INPUTS（輸入）**：日前曲線 $x$（電負載 Electric load、熱負載 Heat load、太陽光電發電 PV generation、市場電價 Market prices）；自然語言偏好 $\pi$（操作人員 Operator：「優先考量可靠性（Prioritize reliability.）」）；選配案例庫（相似日 MILP 案例）。
> - **LANGUAGE / REASONING LAYER（語言／推理層）**：
>   - **D（Decomposer）**：詮釋 $x$ 與 $\pi$；建立時序結構 $\rightarrow$ 決策圖 $m$。
>   - **R（Resolver LLM）**：基於 $x$、$m$ 與 $\pi$（及選配案例脈絡、來自 Critic 的根因診斷 $d^{(i)}$）生成原始排程 $\tilde{u}$。
>   - **C（Critic LLM）**：依據 $x$ 與 $a^{(i)}$ 診斷 $u^{(i)}$；提出具針對性的修訂建議 $\rightarrow$ 根因診斷 $d^{(i)}$。
> - **DETERMINISTIC PROGRAMS LAYER（確定性程式層）**：
>   - **P（Projector）**：將每一份原始排程修復為可檢查的候選解 $\rightarrow$ 修復後排程 $u^{(i)}$。
>   - **✓（Checker + Metrics）**：驗證約束條件；計算成本與違規量 $\rightarrow$ 評估報告 $a^{(i)}$。
>   - **Best-so-far selection（迄今最佳選擇）**：利用檢查器指標對 $U = \{u^{(0)}, \dots, u^{(R)}\}$ 進行排序 $\rightarrow$ **SELECTED DISPATCH $u^\star$（選定調度方案 $u^\star$）**，並附帶經檢查器驗證的可行性狀態。
> - **圖例**：語言／推理模組（Language/reasoning）、確定性程式（Deterministic programs）、選配脈絡（Optional context）、選擇／輸出（Selection/output）。

**圖 1：** 核心 DARC 流程之整體架構。藍色模組代表語言或推理元件，灰色模組代表確定性程式，綠色模組代表候選方案選擇與最終輸出，橘色模組代表選配的案例庫。四張輸入迷你曲線圖顯示由實驗資料管線生成的正常日（Normal-day）、隨機種子 0（seed-0）之各類曲線；每條曲線皆各自獨立正規化，以展示時間形狀而非跨載體的絕對量級。實線箭頭表示前向資料路徑，橘色虛線箭頭向 Resolver 提供選配案例脈絡，藍色虛線箭頭則傳遞 Critic 至 Resolver 的診斷回饋。日前曲線 $x$ 與自然語言偏好 $\pi$ 進入 Decomposer 與 Resolver，但 $\pi$ 並未被編碼為硬性約束。Projector 將每份原始排程 $\tilde{u}$ 修復為候選解 $u^{(i)}$；Checker 產出評估報告 $a^{(i)}$；Critic 則回傳診斷 $d^{(i)}$。為求版面清晰，傳入 Projector、Checker 與 Critic 的重複輸入 $x$，以及傳入 Projector 與 Checker 的組態參數 $C$ 未再重複繪出；其確切引數見式 (9)–(13) 與表 2。有限候選歷史集合為 $U = \{u^{(0)}, \dots, u^{(R)}\}$，並從中選出 $u^\star$。在實際執行調度前，必須先查核由檢查器回報的 $u^\star$ 可行性狀態。在主要實驗中，Decomposer 係以其基於規則的變體實例化，因此僅有 Resolver 與 Critic 由 LLM 驅動。

決策圖 $m$ 包含：(1) **關鍵時段集合**（電價尖峰、負載尖峰、高太陽光電時段）；(2) **彈性時段集合**（低電價充電時窗、太陽光電消納時窗、終端 SOC 校正時窗）；(3) **跨設備耦合標註**，指明在哪些小時中哪些能源載體處於緊密綁定狀態；以及 (4) 當提供偏好文本 $\pi$ 時，受 $\pi$ 條件約束的**方向性策略提示（directional strategy hints）**。具體範例如附錄 A 所示。

我們同時支援基於 LLM 與基於規則的 Decomposer；兩種變體共享相同的輸出架構。主要實驗採用基於規則的變體以最大化可重現性，而在運行規則較複雜或隨時間演變的情境下，則較適宜採用基於 LLM 的變體。我們再次強調這對結果詮釋的意涵（亦如摘要與第 4 節所述）：本文所報告的實證結果驗證的是一個包含確定性 Decomposer 與兩個 LLM 模組（Resolver 與 Critic）的管線，而非三個 LLM 模組。

### 4.3 第二階段：數值排程生成（Stage II: Numerical Schedule Generation）

Resolver $R_\theta$ 是唯一直接輸出數值調度變數的 LLM 模組。它接收日前預測 $x$、來自 Decomposer 的決策圖 $m$，以及（選填的）自然語言偏好 $\pi$，並輸出一個原始排程：

$$
\tilde{u} = R_\theta(x, m, \pi). \quad (14)
$$

DARC 採用單一 Resolver 同時觀測電力、熱力、儲能與電網變數，而非將排程生成拆分給多個設備代理（device agents）。其理由在於 IES 調度的難點主要源於設備間的耦合效應：CHP 同時改變電力與熱力供給；電鍋爐將電力負載轉換為熱力供給；電池充放電則同時影響太陽光電消納與尖峰時段向電網購電。若由多個設備代理各自獨立生成決策，合併後的排程極易呈現「局部合理、全域失衡」的現象。

當 $\pi$ 非空時，Resolver 會在提示詞中將該自然語言偏好作為額外脈絡予以接收。Resolver 會被指示去詮釋該偏好並將其反映於輸出排程中，但系統並未對其實施任何強制性的約束機制。因此，其所展現的偏好遵循程度屬於「受提示詞條件約束的近似滿足（prompt-conditioned approximation）」，而非硬性保證——此一根本特性將於第 5.7 節進一步討論。

由於 LLM 在長序列數值一致性上並不可靠，$\tilde{u}$ 可能包含陣列長度錯誤、SOC 漂移或功率平衡違規等問題。因此，$\tilde{u}$ 絕不會直接作為最終排程使用，而必須經過 Projector 處理。

### 4.4 第三階段：確定性修復投影（Stage III: Deterministic Repair Projection）

Projector 是一個確定性修復層，負責將 LLM 的調度輸出轉換為可進行物理檢查的候選排程：

$$
u = P(\tilde{u}, x, C). \quad (15)
$$

Projector 既非 MILP 求解器，亦非成本最佳化器：它不會搜尋整個可行域，也不會獨立於 LLM 策略之外去生成最佳解。相反地，它扮演「修復解碼器（repair decoder）」的角色，將 LLM 所提出的運行模式轉換為可接受物理檢驗的候選方案。此種分離設計使得我們能獨立於算術準確度之外，單獨評估 LLM 輸出本身的策略品質。

Projector 並不保證每一份經修復的候選解皆嚴格可行。受耦合限制影響，或當 LLM 提出的運行模式本身品質不佳時，仍可能殘留違規項；Checker 依舊是判定可行性的最終權威。

Projector 依下列順序執行確定性修復：(1) 設備變數邊界截斷（bound clipping）；(2) CHP 爬坡率（ramp-rate）修正；(3) 結合前向 TES SOC 修正的熱力平衡閉合；(4) TES 終端 SOC 修復；(5) 電池充放電互斥、SOC 邊界與終端 SOC 修正；(6) 搭配購售電互斥強制執行的電力平衡電網購售電閉合。其指導原則為：盡可能保留 LLM 所提出的運行模式，僅在必要時介入修復硬性約束違規。

### 4.5 第四階段：基於數學事實之診斷評論器（Stage IV: Math-Grounded Diagnostic Critic）

Critic 是區別 DARC 與一般 LLM 代理流程的關鍵模組。它組織為兩個層級：確定性數學評估，以及建構於該評估之上的 LLM 根因診斷。

#### 4.5.1 確定性評估

$$
a = M(u, x, C). \quad (16)
$$

此評估完全由程式計算，不涉及任何 LLM 參與。Checker 會在每一個時間步長驗證電功率與熱功率平衡、設備上下限、CHP 爬坡率、儲能 SOC、終端 SOC 以及購售電互斥條件，並記錄違規類別、時段與幅度。指標模組（Metrics）則計算運行成本、懲罰成本、太陽光電利用率與 $\mathrm{CO}_2$ 排放量。

#### 4.5.2 LLM 根因診斷

$$
d = C_\theta(x, u, a). \quad (17)
$$

Critic 將數學事實 $a$ 與預測資料 $x$ 一併提供給 LLM，由其產出結構化診斷報告，內容涵蓋問題描述、佐證證據、推論出的根因（inferred root cause）、修正動作（corrective actions）、應優先修改的時段，以及應予保留的決策。因此，診斷回饋具有可執行性：它不僅回報違規現象，還指明推論出的成因與具體修正建議。LLM 並不計算運行成本，也不自行評判約束是否滿足；它僅依據交付給它的確定性事實，執行根因歸因並生成修正建議。其輸出格式詳見附錄 C。

### 4.6 迭代修訂與迄今最佳選擇（Iterative Revision and Best-So-Far Selection）

DARC 採用閉迴圈迭代修訂機制。給定第 $i$ 輪的候選解 $u_i$ 與診斷結果 $d_i$，若診斷判定該方案已達品質門檻，迭代即行終止；否則，診斷報告將回饋給 Resolver，由其根據先前方案與診斷指令重新生成排程：

$$
\tilde{u}_{i+1} = R_\theta(x, m, \pi, d_i, u_i), \quad u_{i+1} = P(\tilde{u}_{i+1}, x, C). \quad (18)
$$

由於預測資料並未改變，Decomposer 的輸出 $m$ 在各輪迭代間保持不變；僅 Resolver 會接收診斷回饋。

由於 LLM 的修訂並不保證單調改進，DARC 會在有限的候選集合上執行「迄今最佳選擇（best-so-far selection）」：

$$
u^\star = \arg\min_{u_i \in \{u_0, \dots, u_R\}} J_{\mathrm{select}}(u_i), \quad (19)
$$

其中選擇評分函數為：

$$
J_{\mathrm{select}}(u) = C_{\mathrm{op}}(u) + \lambda_f \mathbf{1}[\neg\mathrm{feasible}(u)] + \lambda_{\mathrm{pv}} W_{\mathrm{pv}}(u) + \lambda_{\mathrm{peak}} G_{\mathrm{peak}}(u) + \lambda_{\mathrm{sell}} E_{\mathrm{sell}}(u) + \lambda_{\mathrm{chp}} H_{\mathrm{valley}}(u). \quad (20)
$$

此評分僅用於在 LLM 生成的有限候選解之間進行篩選，而不會在連續可行域上進行最佳化搜尋。各項權重在所有實驗中皆固定為 $\lambda_f = 10^6$、$\lambda_{\mathrm{pv}} = 1.00$、$\lambda_{\mathrm{peak}} = 0.30$、$\lambda_{\mathrm{sell}} = 0.15$ 與 $\lambda_{\mathrm{chp}} = 0.05$。

### 4.7 演算法（Algorithm）

完整的 DARC-IES 流程示於演算法 1。

> **演算法 1：DARC-IES（核心流程）**
> - **輸入（Require）**：日前曲線 $x$、選填偏好文本 $\pi$、系統組態 $C$、最大修訂輪數 $R$
> - **輸出（Ensure）**：最終調度方案 $u^\star$
>
> 1. $m \leftarrow \mathrm{Decomposer}(x, \pi)$
> 2. $\tilde{u}_0 \leftarrow \mathrm{Resolver}(x, m, \pi)$
> 3. $u_0 \leftarrow \mathrm{Projector}(\tilde{u}_0, x, C)$
> 4. $\mathrm{best} \leftarrow u_0$
> 5. **for** $r = 0, \dots, R - 1$ **do**
> 6. $\quad a \leftarrow \mathrm{Checker\&Metrics}(u_r, x, C)$
> 7. $\quad d \leftarrow \mathrm{Critic}(x, u_r, a)$
> 8. $\quad$ **if** $d.\mathrm{should\_revise} = \mathrm{false}$ **then**
> 9. $\quad\quad$ **break**
> 10. $\quad$ **end if**
> 11. $\quad \tilde{u}_{r+1} \leftarrow \mathrm{Resolver.revise}(x, m, \pi, d, u_r)$
> 12. $\quad u_{r+1} \leftarrow \mathrm{Projector}(\tilde{u}_{r+1}, x, C)$
> 13. $\quad$ **if** $J_{\mathrm{select}}(u_{r+1}) < J_{\mathrm{select}}(\mathrm{best})$ **then**
> 14. $\quad\quad \mathrm{best} \leftarrow u_{r+1}$
> 15. $\quad$ **end if**
> 16. **end for**
> 17. **return** $\mathrm{best}$

### 4.8 選配擴充：案例庫策略遷移（Optional Extension: Case-Library Strategy Transfer）

當系統具備經離線 MILP 求解的歷史日語料庫時，DARC 支援在 Decomposer 與 Resolver 之間插入一個選配的檢索增強策略遷移模組。給定歷史曲線集合 $\{x_j\}_{j=1}^N$，離線求解 MILP 以獲得參考調度 $u_j^{\mathrm{milp}}$；從每一個解中，我們萃取出設備運行模式摘要 $g_j$（包含各時段的充電／放電／閒置／高出力／低出力標籤）與壓縮後的數值尺度錨點（numerical-scale anchors）$q_j$（包含各時段平均值、總吞吐量），藉此建構案例庫：

$$
\mathcal{L} = \{(x_j, g_j, q_j, \phi_j)\}_{j=1}^N. \quad (21)
$$

在推論階段，系統依據正規化曲線距離檢索最相似的前 $k$ 個案例 $K_x = \mathrm{TopK}_j\, \mathrm{sim}(x, x_j)$。其運行模式摘要與壓縮數值錨點會被格式化為結構化策略脈絡提供給 Resolver。在推論期間絕不存取當日的 MILP 解；僅有歷史解會進入案例庫。

我們強調此擴充功能為選配項目：第 5 節的主實驗執行的是未啟用案例庫檢索的核心流程（演算法 1），且第 5.6 節的消融實驗顯示，案例庫僅提供有限的經濟性引導，並未實質改變可行性表現。該擴充功能的實作細節詳見附錄 B。

---

## 5. 實驗與結果（Experiments and Results）

第 5.1 節說明所有後續實驗共同使用的測試平台、比較方法與評估指標。第 5.2 節評估在自然語言操作人員偏好下的調度表現，第 5.3 節評估方案對預測雜訊的強健性，第 5.4 節則評估 Critic 的診斷品質。第 5.5 節報告標準成本最小化基線結果。第 5.6 節提供架構消融實驗，第 5.7 節則討論研究定位與效度威脅（threats to validity）。

### 5.1 實驗設定

測試系統為第 3 節所述的園區級 IES：包含一組 CHP 機組、鋰離子電池、儲熱系統（TES）、電鍋爐、太陽光電發電以及電網介面。調度時域為 24 小時，解析度為 1 小時。主實驗採用三個代表性日型：**正常日（Normal，基準）**、**晴天（Sunny，PV 出力乘以 1.35 倍）**與**陰天（Cloudy，PV 出力乘以 0.55 倍）**；高熱負載的**冬季尖峰（Winter-peak）**情境則保留用於第 5.6 節的消融實驗。

本實驗比較五種方法：**MILP**，即在標準成本最小化任務上的集中式神諭解（centralized oracle）；**MILP-base**，即同一求解器在未觀測操作人員偏好下的運行版本（用於第 5.2 節）；**MILP-robust**，即同一求解器的區間強健變體，透過對預測施加裕度並將儲能狀態上下限自極限值內縮，以使方案免疫於預測誤差（定義並使用於第 5.3 節）；**Naive-LLM**，即單一 LLM 基線，透過單次提示直接輸出完整排程並隨後進行確定性投影；以及 **DARC**，即第 4 節所提出之框架。

DARC 與 Naive-LLM 技術堆疊皆採用非思考模式（non-thinking mode）下的 DeepSeek-V4-Flash（透過 API 別名 `deepseek-chat` 存取，該別名路由至 `deepseek-v4-flash`），經由位於 [https://api.deepseek.com](https://api.deepseek.com) 的 OpenAI 相容端點呼叫，並啟用 JSON 模式結構化生成且預設溫度（temperature）為 0.2。Critic 迴圈上限設為三輪修訂。每項實驗皆橫跨三個隨機種子（0、1、2）重複進行；在適用處，我們報告平均值與種子間標準差（inter-seed standard deviation）。各筆實驗的逐列 CSV 追蹤紀錄可向通訊作者合理索取。

確定性元件與 MILP 基線皆以 Python 實作，並透過 `appsi_highs` 介面使用 Pyomo 與 HiGHS 求解器。本研究僅使用 ChatGPT（OpenAI；存取於 2026 年 6 月）輔助潤飾圖 1 的視覺呈現。框架架構、科學內容、標註及元件間關聯皆由作者自行指定並驗證；ChatGPT 並未被用於生成研究資料、執行資料分析或詮釋結果。

**可重現性（Reproducibility）。** DARC 全程未涉及任何模型訓練或微調：所有 LLM 模組皆為透過 OpenAI 相容 API 存取的現成模型，且僅透過提示詞引導，因此重現實驗無需任何訓練管線。確定性元件（基於規則的 Decomposer、Projector、Checker、指標模組以及所有 MILP 基線）皆完全由第 3 節的系統參數與本研究採用的實作所決定。除另有說明外，生成溫度設定為 0.2 並採用 JSON 模式結構化輸出，Critic 迴圈上限如前所述，隨機種子為 $\{0, 1, 2\}$。日型網格與用於生成第 5.3 節每一組含雜訊預測的雜訊種子公式，皆為隨機種子的確定性函數，因此可精確重新生成相同的實驗實例；MILP 與 MILP-robust 的實驗列在我們的環境中皆可完全精確重現（多次重複執行所得之實際成本位元級一致）。本研究之實作程式碼、Resolver 與 Critic 的提示詞範本，以及每項實驗的逐列 CSV 追蹤紀錄，均可向通訊作者合理索取。

我們報告運行成本（購電成本 $-$ 售電收益 $+$ CHP 燃料成本）、相對於確定性檢查器的總約束違規量（以 kWh 計）、嚴格物理可行率（strict physical-feasibility rate），並在適用時報告相對於逐日神諭解之實際運行成本遺憾（regret）。

### 5.2 操作人員偏好遵循表現

我們評估兩項硬門檻偏好（hard-threshold preferences）：`transformer_cap`（在 h1–h6 與 h23 時段向電網購電 $\le 120\text{ kW}$，用以模擬變壓器維護視窗）與 `boiler_limited`（電鍋爐每日運行時數至多 6 小時）。每一項偏好皆與三種日型及三個隨機種子配對，在每個「（偏好，方法）」實驗格中產生九筆獨立觀測值。比較的三種方法為 **MILP-base**（無偏好資訊）、**optimizer-pref**（以人工方式將偏好編碼為硬性約束）與 **DARC-pref**（以自由文本提供偏好）。表 3 報告 `transformer_cap` 偏好的逐日結果；表 4 彙整兩項偏好的表現；圖 2 則視覺化呈現正常日（種子 0）下所產生的電力平衡排程。

**表 3：** `transformer_cap` 偏好之逐日結果（跨三個種子取平均）。「維護時窗最大購電（Peak Grid Max）」為維護視窗（h1–h6、h23）內的最大電網購電功率；「維護時窗總購電（Peak Grid Total）」為該視窗內的總購電電量（kWh）；「偏好違規（Pref. Viol.）」為超出 $120\text{ kW}$ 上限的電量（kWh）。尖峰數量級分別以 kW 或 kWh 報告。

| 日型（Day） | 方法（Method） | 維護時窗最大購電（kW） | 維護時窗總購電（kWh） | 偏好違規（kWh） |
| --- | --- | --- | --- | --- |
| 正常日（Normal） | MILP-base | 234 | 1407 | 569 |
| 正常日（Normal） | optimizer-pref | 120 | 829 | 0 |
| 正常日（Normal） | DARC-pref | 193 | 605 | 200 |
| 晴天（Sunny） | MILP-base | 234 | 1414 | 575 |
| 晴天（Sunny） | optimizer-pref | 120 | 829 | 0 |
| 晴天（Sunny） | DARC-pref | 195 | 587 | 217 |
| 陰天（Cloudy） | MILP-base | 334 | 1574 | 705 |
| 陰天（Cloudy） | optimizer-pref | 120 | 840 | 0 |
| 陰天（Cloudy） | DARC-pref | 195 | 686 | 233 |

**表 4：** 跨三種日型與三個種子之逐項偏好彙總（每格九筆觀測值）。數值為平均值，括號內（如適用）為種子間標準差。「成本差距（Cost Gap）」係指 DARC-pref 與 optimizer-pref 相較於 MILP-base 之差異。

| 偏好（Preference） | 方法（Method） | 偏好違規（kWh / 次數） | 成本（¥） | 成本差距 |
| --- | --- | --- | --- | --- |
| transformer_cap | MILP-base | 616 (78) | 2481 (192) | — |
| transformer_cap | optimizer-pref | 0 | 2537 (214) | +2.3% |
| transformer_cap | DARC-pref | 217 (77) | 2784 (287) | +12.2% |
| boiler_limited | MILP-base | 5.0 (4.0) | 2481 (192) | — |
| boiler_limited | optimizer-pref | 0 | 2541 (189) | +2.4% |
| boiler_limited | DARC-pref | 4.2 (2.0) | 2753 (221) | +11.0% |

![圖 2](./images/DARC_Energies2026/fig_2.png)

> **圖 2 圖內標註譯文：**
> - 縱軸：功率 Power (kW)（0–300）；橫軸：一日小時 Hour of day（0–22）。
> - **(a) MILP-base** —— 對偏好無感；h1–h6 期間電網購電峰值達 234 kW。
> - **(b) DARC-pref** —— 已套用自然語言偏好；電網購電趨於平緩。
> - **圖例與標線**：`120 kW cap`（120 kW 上限）、`Total electric demand`（總電需求）、`PV`（太陽光電）、`CHP`（熱電聯產）、`Battery discharge`（電池放電）、`Grid buy`（電網購電）。

**圖 2：** `transformer_cap` 偏好下之逐時電力平衡圖（正常日，種子 0）。陰影區間標示維護視窗（h1–h6 與 h23）；紅色虛線標示 $120\text{ kW}$ 上限。堆疊長條圖將供給側拆解為太陽光電（PV）、熱電聯產（CHP）、電池放電與電網購電；黑色折線為總電力需求（電負載 $+$ 電鍋爐 $+$ 電池充電 $+$ 電網售電）。MILP-base 因未感知偏好，在整個維護視窗內持續向電網購電超過 $200\text{ kW}$。DARC-pref 在以自由文本形式讀取該偏好後，透過提高 CHP 出力並將電池放電移轉至該時段，從而抑制了同一視窗內的電網購電量。

在 `transformer_cap` 偏好上，MILP-base 平均每日超出 $120\text{ kW}$ 上限達 $616\text{ kWh}$；DARC-pref 則將其降至 $217\text{ kWh}$，在未對求解器進行任何修改或任何人工約束工程的情況下實現了 $65\%$ 的降幅。經人工編碼約束的 optimizer-pref 則透過明確的約束改寫達成了完全遵循。DARC-pref 殘留的違規量，正是自然語言偏好作為提示詞脈絡輸入、而非作為硬性不等式輸入所預期的結果。在 `boiler_limited` 偏好上，DARC-pref 亦縮減了 MILP-base 的邊際超限幅度。相應的運行成本報告於表 4，解讀時應與物理可行性及偏好遵循表現併同考量。

### 5.3 預測強健性

針對每種日型與隨機種子，我們對太陽光電出力、電負載與熱負載施加乘性高斯雜訊 $\varepsilon \sim \mathcal{N}(1, \sigma^2)$ 以生成含雜訊的預測資料；電價則視為精確觀測。每一種方法皆在含雜訊預測上進行求解，而所承諾的調度方案再透過確定性投影器於真實曲線上實現。我們掃描 $\sigma \in \{0.05, 0.10, 0.20\}$，涵蓋短時域分散式太陽光電與需求預測在業界的典型誤差量級。實際運行成本係與逐日神諭解（即直接在真實曲線上求解 MILP 所得之結果）進行比較。此設計在每個「（方法，$\sigma$）」實驗格中產生九筆獨立觀測值。

由於單點預測 MILP 原本並非設計用來吸收預測誤差，我們額外對標了 **MILP-robust**——一種盒式不確定性（Soyster 式）的強健對應模型，代表最佳化範式中應對預測偏差的標準裕度配置方法 [10,11]。MILP-robust 針對逐時盒式不確定性集合的最劣頂點（worst corner）求解相同模型——將電負載與熱負載放大 $(1 + \gamma\sigma)$ 倍，並將太陽光電縮減至 $(1 - \gamma\sigma)$ 倍——同時對所有電池與 TES 的 SOC 上下限（包含終端時窗）額外向內緊縮 $\min(0.05, \gamma\sigma)$ 的裕度退讓（back-off），使實際狀態漂移仍能維持在真實邊界之內。表 5 中的保守度參數設為 $\gamma = 1$；內文亦報告 $\gamma \in \{0.5, 1.5\}$ 的敏感度檢驗結果。滾動時域 MPC [6–9] 係透過日間追索（intra-day recourse）回應相同偏差；由於本實驗中每一種方法皆承諾一份單一日前方案並據以實現，納入 MPC 比較將會改變任務的資訊結構，因此我們將其置於本實驗協定之外。

表 5 彙整了實際運行成本遺憾與殘留違規量；圖 3 則以種子間標準差誤差線視覺化呈現相同數據。

**表 5：** 跨三種日型與每個雜訊水準三個隨機種子彙總之預測強健性結果。遺憾（Regret）定義為 $(\mathrm{realized\_cost} - \mathrm{oracle\_cost})$ 之百分比（%）。數值為平均值，括號內為種子間標準差。「可行（Feas.）」統計嚴格可行組態數。MILP-robust 採用 $\gamma = 1$。

| $\sigma$ | 方法（Method） | 實際運行成本（¥） | 成本遺憾（%） | 可行組態數（Feas.） | 平均違規量（kWh） |
| --- | --- | --- | --- | --- | --- |
| 0.05 | MILP | 2509 | 1.4 (0.4) | 0/9 | 35.9 (6.5) |
| 0.05 | MILP-robust | 2548 | 3.2 (0.1) | 2/9 | 3.4 (2.1) |
| 0.05 | Naive-LLM | 3203 | 29.1 (16.4) | 0/9 | 118.0 (52.1) |
| 0.05 | DARC | 2787 | 12.5 (3.2) | 8/9 | 0.4 (1.2) |
| 0.10 | MILP | 2569 | 3.7 (1.3) | 0/9 | 28.4 (12.7) |
| 0.10 | MILP-robust | 2606 | 5.5 (0.7) | 3/9 | 9.7 (14.6) |
| 0.10 | Naive-LLM | 3273 | 32.1 (14.4) | 1/9 | 113.7 (67.1) |
| 0.10 | DARC | 2873 | 15.8 (2.9) | 3/9 | 14.0 (18.6) |
| 0.20 | MILP | 2659 | 7.4 (3.4) | 0/9 | 34.8 (5.3) |
| 0.20 | MILP-robust | 2659 | 7.7 (1.9) | 6/9 | 0.8 (1.4) |
| 0.20 | Naive-LLM | 3503 | 41.5 (14.3) | 0/9 | 151.7 (53.4) |
| 0.20 | DARC | 2853 | 15.1 (2.4) | 5/9 | 18.3 (29.2) |

![圖 3](./images/DARC_Energies2026/fig_3.png)

> **圖 3 圖內標註譯文：**
> - **(a) 實際運行成本遺憾（Realized cost regret）**：橫軸為預測雜訊 $\sigma$（0.05、0.10、0.20），縱軸為相對於神諭解之實際運行成本遺憾百分比（Realized cost regret vs oracle (%)，0–50）；圖例：MILP、Naive-LLM、DARC。
> - **(b) 殘留違規量（Residual violation）**：橫軸為預測雜訊 $\sigma$（0.05、0.10、0.20），縱軸為平均殘留違規量（Mean residual violation (kWh)，0–200）；圖例：MILP、Naive-LLM、DARC。

**圖 3：** 跨三種日型與三個種子之預測強健性比較。誤差線表示種子間標準差。(a) DARC 的實際運行成本遺憾趨於飽和，而 MILP 則隨 $\sigma$ 升高而上升。(b) 在整個掃描的雜訊範圍內，DARC 的平均殘留違規量皆遠低於單點預測 MILP。

單點預測 MILP 的方案在全部 27 組「（日型、$\sigma$、種子）」組態中，於實際運行曲線上皆為物理不可行，平均殘留違規量達 $33.0\text{ kWh}$；違規主要集中於清晨熱平衡時段（第 4–6 小時），主因是該承諾方案未保留任何熱力餘裕，且初始偏低的 TES 狀態無法承擔低估的熱負載。我們強調，此基線原本即非為處理預測誤差而設計，因此其 0/27 的表現應解讀為確定性方案在緊繃約束下運行的預期行為，而非 MILP 方法本身的缺陷。MILP-robust 以適度的額外成本彌補了大部分落差：在 $\gamma = 1$ 時，它達成 11/27 個嚴格可行組態，平均殘留違規量為 $4.6\text{ kWh}$，成本遺憾為 $3.2\text{–}7.7\%$，約為 DARC 的一半。DARC 則達成了 16/27 個嚴格可行組態，平均殘留違規量為 $10.9\text{ kWh}$。因此，此一比較呈現雙面性：一旦預測不確定性被明確參數化，在成本與平均違規量上，強健最佳化公式是更強大的純最佳化答案；而 DARC 則無需建構任何不確定性集合，即可透過與接收自由文本偏好相同的介面，達成更多嚴格可行組態。對 $\gamma$ 進行的敏感度掃描進一步量化了該參數化的代價：裕度不足（$\gamma = 0.5$）僅達成 2/27 嚴格可行；而過度保留裕度亦非單調更安全（$\gamma = 1.5$ 僅得 9/27；在 $\sigma = 0.10$ 時，它承諾了超過 TES 吸收能力的過剩熱量，導致嚴格可行率崩跌至 0/9），使得裕度參數本身成為需依雜訊水準調校的問題。表 5 中將成本遺憾列為次要指標，且應與殘留違規量併同判讀，因為並非每一份實際執行之方案皆嚴格可行。Naive-LLM 在各雜訊水準下均呈現成本高昂且幾乎不可行，顯示若缺乏周邊架構支撐，純 LLM 基線既無法提供強健性，亦無法達成具競爭力的成本。

### 5.4 診斷可解釋性

我們建構了三個已知根本原因的缺陷調度方案：由太陽光電尖峰期間過多 CHP 出力所導致的太陽光電棄電（PV curtailment）；儘管荷電狀態充足卻在電價尖峰時段閒置的電池；以及寒冷清晨時段的熱力供給不足。三種診斷器各自產出診斷結果：`critic_full`（DARC 的 Critic）、`critic_facts`（以純文字形式呈現的確定性檢查器輸出），以及 `critic_naive`（未提供數學事實接地的單次 LLM 呼叫）。由一位獨立的評審 LLM 依六個具錨定準則的維度對每份診斷進行 1 至 5 分評分：證據定位（evidence localization）、根因準確度（root-cause accuracy）、因果解釋（causal explanation）、修訂具體性（revision specificity）、物理一致性（physical consistency）與聚焦度（focus）。

表 6 報告平均分數；圖 4 則以視覺化呈現相同結果。

**表 6：** 跨三個建構情境、三個隨機種子與三輪評審彙總之評審分數（1–5 分；越高越好）。`critic_full` 為 DARC 的 Critic；`critic_facts` 僅為確定性檢查器輸出；`critic_naive` 為未獲數學事實接地的 LLM。粗體數值代表各評分維度的最高分。

| 診斷器（Diagnoser） | 證據定位（Evidence） | 根因準確度（Root Cause） | 因果解釋（Causal） | 修訂具體性（Revision） | 物理一致性（Physics） | 聚焦度（Focus） | 整體平均（Overall） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| critic_full (DARC) | **4.22** | 4.22 | **4.22** | **4.22** | **3.74** | **3.96** | **4.10** |
| critic_facts | 4.07 | **4.67** | 3.85 | 2.93 | 3.19 | 3.89 | 3.77 |
| critic_naive | 2.67 | 2.26 | 2.67 | 3.33 | 2.37 | 1.56 | 2.47 |

![圖 4](./images/DARC_Energies2026/fig_4.png)

> **圖 4 圖內標註譯文：**
> - 六個評估維度：證據定位（Evidence localization）、根因準確度（Root-cause accuracy）、因果解釋（Causal explanation）、修訂具體性（Revision specificity）、物理一致性（Physical consistency）、聚焦度（Focus）。
> - 縱軸：評審分數 Judge score (1–5)；標題：跨六個評量準則維度的診斷品質（Diagnostic quality across 6 rubric dimensions）；圖例：DARC Critic (full)、Facts only（僅事實）、LLM only (no facts)（僅 LLM，無事實）。

**圖 4：** 三種診斷器在六個錨定評量維度上的評審分數，取自三個建構情境、三個隨機種子與三輪評審之平均值。

在精細化評量準則下，`critic_full` 獲得最高整體分數（4.10），其次為 `critic_facts`（3.77）與 `critic_naive`（2.47）。單憑確定性事實本身在根因準確度上已相當強健，因為檢查器直接揭露了相關違規與診斷聚合資訊。LLM 診斷層最顯著的貢獻則體現在因果解釋、修訂具體性、物理一致性與聚焦度上，將數學事實轉化為具優先順序的修復指令。各情境的結果並非一致：在相對單純的尖峰電網購電案例中，僅憑事實即已足夠且分數略高於完整 Critic；而在太陽光電棄電與熱力失衡案例中，完整 Critic 則明顯更強。因此，這些分數應被視為方向性證據，而非診斷優越性的精準校準度量。

**跨模型家族評審複驗（Cross-family judge replication）。** 由於前述評審模型與診斷器屬於同一模型家族，且「LLM 作為評判者」設定下的自我偏好偏差（self-preference bias）在文獻中已有充分記錄，我們於論文修訂期間改用來自另外兩個不同模型家族的評審模型（Qwen-plus 與 GLM-4.7）重新進行評分複驗。由於首次執行並未保留原始診斷文本，因此所有診斷皆使用相同的診斷器模型與模式（經由 OpenAI 相容閘道器存取之非思考模式 `deepseek-v4-flash`）重新生成，並將完全相同的同一批重新生成文本交由兩位新評審各評分三輪；表 7 報告整體評分結果。未接地的 `critic_naive` 在兩位跨家族評審下皆呈現崩潰，證實檢查器接地的關鍵支撐作用具備評審穩健性。GLM 評審維持了原始排序，且拉開了更大差距（4.30 對比 3.22）；在 Qwen 評審下，兩款有接地的診斷器表現相近，僅事實版本在五分制量表上名義上略微領先（4.62 對比 4.42）。沒有任何一位評審對兩款接地診斷器之間排序的翻轉幅度超過 0.20 分，而 `critic_full` 在每一位評審下的修訂具體性與物理一致性皆穩定領先 `critic_facts`。因此，我們對複驗結果作如下解讀：核心定性結論——即「雙層 Critic 至少與單獨使用檢查器事實同樣有用，且明顯優於未接地診斷器」——在跨家族評審下依然成立；至於整體「完整版對比純事實」分數差距的大小（以及在雜訊範圍內的符號方向）則取決於評審與樣本，故我們不將主張建立在該總分差距上。完整 Critic 在「於修訂迴圈中直接供 Resolver 消費的可執行性維度」上的穩定領先，才是其實質運作優勢。

**表 7：** 跨模型家族評審複驗下之整體評審分數（1–5 分）。第一欄重現表 6 結果（原始診斷文本、同家族評審）；其餘兩欄係使用來自兩個不同模型家族的評審模型，針對由同一診斷器模型（`deepseek-v4-flash`）重新生成之完全相同批次診斷文本進行評分。於 81 輪評審中，Qwen 有 3 輪、GLM 有 4 輪回傳格式錯誤輸出（全部發生於 `critic_naive`），已予以排除。

| 診斷器（Diagnoser） | DeepSeek（論文原評，原始文本） | Qwen（同批次重新生成文本） | GLM（同批次重新生成文本） |
| --- | --- | --- | --- |
| critic_full | 4.10 | 4.42 | 4.30 |
| critic_facts | 3.77 | 4.62 | 3.22 |
| critic_naive | 2.47 | 2.34 | 2.78 |

### 5.5 標準成本最小化任務

表 8 報告在無操作人員偏好與無預測雜訊條件下，跨十二個組態評估標準成本最小化任務的表現。

**表 8：** 標準成本最小化任務：十二個組態（正常日、晴天、陰天、冬季尖峰 $\times$ 三個種子）。各方法之平均值。

| 方法（Method） | 可行數（Feas.） | 成本（¥） | 相較 MILP 之成本差距 | 平均違規量（kWh） | 太陽光電利用率（PV Util.） |
| --- | --- | --- | --- | --- | --- |
| MILP | 12/12 | 2658 | — | 0.0 | 97.5% |
| DARC (full) | 8/12 | 3027 | +13.6% | 18.9 | 91.4% |
| DARC w/o cases | 8/12 | 3047 | +14.4% | 15.4 | 89.9% |
| DARC w/o critic | 2/12 | 3143 | +18.1% | 220.8 | 74.3% |
| heuristic projector | 0/12 | 3380 | +26.7% | 284.8 | 96.4% |

在完全明確定義的標準任務上，DARC 的運行成本高於 MILP。此差距反映了基於 LLM 的數值生成在完全形式化線性問題上的侷限，同時也反映出 DARC 的迄今最佳選擇評分機制——該機制會懲罰太陽光電浪費與尖峰時段電網購電，從而引導 Resolver 偏離嚴格成本最小化的極端點。由於部分 DARC 候選解仍保有殘留違規，成本欄位應與可行性併同解讀。納入標準任務旨在求取實驗完整性；DARC 的結構性優勢實位於第 5.2 與 5.3 節所探討之情境。

**失敗案例分析（Failure analysis）。** 由於標準任務並未包含 DARC 原先設計用來處理的諸多複雜因素，其 8/12 的可行率是衡量核心流程可靠性的一項重要指標，值得深入剖析而非一筆帶過。據此，我們逐一拆解這四個不可行組態。四者中有三組來自冬季尖峰日（全部三個隨機種子）；第四組則是正常日（種子 0）。相對於其所屬的排程總量，殘留違規量相當微幅——冬季尖峰日分別為 $29.5$、$54.7$ 與 $86.8\text{ kWh}$，正常日為 $56.2\text{ kWh}$，亦即僅佔對應每日熱需求的 $0.7\text{–}2.0\%$——且在所有四個案例中，Critic 迴圈皆因耗盡修訂預算而未收斂，最終由迄今最佳選擇保留了一個接近可行的候選解。違規集中於冬季尖峰日具有明確的結構性解釋：在正常日、晴天與陰天情境下，熱負載從未超過 CHP 的最大熱出力（$280\text{ kW}$），因此每一小時的熱能皆可由單一設備滿足，Resolver 的熱力推理屬於鬆散耦合。冬季尖峰日將熱負載提高了 $30\%$（峰值約 $300\text{ kW}$），在早尖峰前後超出了單靠 CHP 所能供給的上限：要滿足這些時段，必須協調接近滿載的 CHP、電鍋爐以及預先配置的 TES 儲熱能量；與此同時，該日型亦將電負載提高 $8\%$ 並使太陽光電出力減少 $45\%$，進一步緊縮了電鍋爐所仰賴的電力側餘裕。聯合最佳化的 MILP 神諭解並不受影響（12/12）；然而因果式的「先生成後修復」管線正是在此處最為脆弱，因為早期對熱力資源的承諾不足會向前傳播，而 Projector 沿時間前向推進的修復機制無法回溯性地重新為儲能充能。

對系統信任度所帶來的意涵十分明確：DARC 在緊密耦合日上的原始「生成並修復」可靠性，並不足以支撐無人監督的自動使用。上述每一個殘留違規皆會被確定性檢查器標記出來，因此實務運行介面必須保留檢查器作為硬性閘門，並在問題已完全形式化時提供退回至 MILP 解的備援機制——這正是第 5.7 節所確立的定位。

### 5.6 架構消融實驗

表 8 亦報告了相對於完整 DARC 流程的兩項消融實驗。`DARC w/o critic` 將 Critic 迴圈替換為單次生成；嚴格可行率從 8/12 崩跌至 2/12，平均殘留違規量則從 $18.9\text{ kWh}$ 飆升至 $220.8\text{ kWh}$。這證實了植基於數學事實的 Critic 回饋迴圈乃是整個架構的關鍵支撐元件。`DARC w/o cases` 移除了選配的相似日檢索模組；可行性維持不變，且成本差異甚微，顯示案例庫在可用時雖能提供有限的經濟性引導，但並非達成可行性所必需。`heuristic projector` 這一列（將固定規則調度器通過 DARC 的投影器）僅取得 0/12 可行率，確認了基於 LLM 的推理層確實提供了超越確定性投影器本身所能達成之實質貢獻。

### 5.7 討論

在完全明確定義的成本最小化任務上，MILP 仍是理性的首選。DARC 的貢獻在於 MILP 無法直接吸納的兩種實務情境：自然語言操作人員偏好與含雜訊的預測。由於兩者皆是以提示詞脈絡而非硬性約束的形式輸入，所達成的遵循程度屬於受提示詞條件約束的近似滿足，而非絕對保證。因此，運行成本係作為「可行性－經濟性權衡」的一部分予以報告，而非獨立的最佳化宣稱。強健與隨機 MILP 變體在額外的建模假設下處理了預測雜訊，但並未提供吸納自然語言偏好的途徑；DARC 的貢獻在於統一的提示詞驅動介面，而非針對單一情境的數值最優解。第 5.3 節已直接量化了此一定位：一旦給定妥善選取的不確定性裕度，MILP-robust 在成本與平均違規量上是更強的解答；而 DARC 則無需任何不確定性參數化，即可達成更多嚴格可行組態。兩者位於「規格化投入程度軸（specification-effort axis）」上的不同位置，而非在單一排行榜上相互競爭。

**另一種分工方式：先形式化再求解（formalize-then-solve）。** 一種直覺的替代方案是將較少任務委派給語言模型：由 LLM 將操作人員的文字轉譯為約束條件與目標項，再交由傳統 MILP 求解所得模型，諸如 NL4Opt、OptiMUS 與 Chain-of-Experts [45–47] 皆循此路徑。我們認為此設計與 DARC 屬於互補而非競爭關係，且當偏好清晰明確、屬於硬性要求並能以求解器代數表達時，往往更為合適：表 4 中人工編碼的 `optimizer-pref` 各列正代表了此類管線的效能上限，以 $2.3\text{–}2.4\%$ 的成本溢價達成了完全遵循。以下三項侷限界定了 DARC 發揮價值的適用場域：第一，**誤形式化是靜默無聲的（mis-formalization is silent）**：一條轉譯錯誤的約束會產出一個針對錯誤問題卻自信地宣稱最優的排程，而求解器內部不會有任何機制回報此項落差；相對地，DARC 直接針對系統物理特性驗證最終數值排程，無論偏好如何被詮釋，皆能維持失敗面的可觀測性。第二，部分操作人員偏好屬於軟性或尚未完全明確定義（例如「若成本不致增加太多，應避免在早晨讓變壓器過度負荷」），不存在唯一對應的不等式；受提示詞條件約束的 Resolver 能在不強迫過早形式化的情況下對此類意圖進行權衡取捨。第三，**兩種設計可以組合**：形式化器可將明確的不等式作為硬性約束交付給 Projector，同時將軟性意圖保留為提示詞脈絡，而 Checker–Critic 迴圈保持不變。我們視此混合架構為最具前景的工程發展路徑，並將其留待未來工作探討。

本實證研究的主要效度威脅在於三個隨機種子的樣本規模、單一 LLM 家族（DeepSeek-V4-Flash），以及單母線（single-bus）電力與彙總（aggregated）熱力模型。第四項威脅——第 5.4 節中的 LLM 評審模型與診斷器同屬相同模型家族——已於論文修訂期間直接加以處理。三項協定設計已先行限制了風格上的自我偏好（評審模型接收真實根因作為基準、依據錨定的六維評量準則評分，且對診斷器身分施盲）；此外，本研究使用的評估測試套組（harness）將評審模型供應商與診斷器供應商解耦，並以兩個跨家族評審模型針對同一批重新生成的診斷結果進行複驗（表 7）。該複驗在每一位評審下皆重現了未接地診斷器的落差以及完整 Critic 在可執行性維度上的領先優勢，同時證實整體「完整版對比純事實」的總分差距確實對評審模型敏感；摘要、貢獻清單與第 5.4 節中的相應論述亦已據此進行審慎調整。在閉迴圈修訂中改為餵入純事實回饋的消融實驗——藉以獨立檢驗診斷層的可執行性在實際運行上的影響程度——是合理的後續研究方向，我們亦將其留待未來工作。上述侷限皆未改變方向性結論，但各自界定了定量主張的適用範圍；更廣泛的跨模型家族與跨網路拓樸複驗亦留待未來進行。

---

## 6. 結論（Conclusions）

本文提出了 **DARC**，一個約束診斷型 LLM 代理框架，能在標準求解器無法直接處理的兩種實務常見情境——自然語言操作人員偏好與含雜訊日前預測——下，為園區級綜合能源微電網的 MILP 日前調度提供互補支撐。在園區級微電網 IES 測試平台上，採用基於規則的 Decomposer 變體（迴圈中包含兩個 LLM 模組）並橫跨三個獨立隨機種子進行評估的實驗顯示：DARC 無需人工約束工程即可相較於忽略偏好的 MILP 基線降低偏好違規；在業界典型預測雜訊下，其排程在實際運行曲線上達成 16/27 組「（日型、雜訊、種子）」組態的嚴格可行（相較之下，單點預測 MILP 為 0/27，區間強健 MILP 基線則為 11/27 且成本遺憾約為 DARC 的一半）。結合確定性約束檢查器與基於 LLM 之根因診斷器的數學接地型 Critic，在來自三個模型家族的評審模型下，其診斷品質評分皆大幅勝過純 LLM 診斷器；相對於單純提供檢查器事實，其評審優勢集中於修訂具體性與物理一致性——亦即驅動修訂迴圈的可執行性——而相對於純事實的整體總分領先幅度則視評審模型而定（第 5.4 節）。在完全明確且無雜訊的任務上，DARC 仍落後於 MILP（嚴格可行率 8/12 對比 12/12），失敗案例集中於熱力緊繃的冬季尖峰日（第 5.5 節）；因此，確定性 Checker 閘門是本介面不可或缺的組成部分，而非可有可無的輔助防護。

上述結果背後的架構原則，在於將 LLM 推理與確定性修復及驗證緊密綁定：物理平衡係由投影器而非 LLM 進行修復，而 Critic 的回饋訊號則源於檢查器計算出的數學事實，而非 LLM 的自我評估。文中報告的運行成本刻畫了自然語言介面所引入的權衡取捨，應與可行性表現併同解讀。

**未來工作（Future work）。** 仍有三個方向尚待探索。第一，受提示詞條件約束的自然語言介面對於硬性偏好僅能提供部分遵循；若能建立一種既可表達硬性不等式、又保留自然語言入口的結構化偏好通道，將能進一步拓展其實用邊界。第二，目前結果僅採用單一 LLM 家族（DeepSeek-V4-Flash）與有限數量的隨機種子；跨模型家族複驗（如 Qwen、GPT、Claude）與更大樣本的信賴區間評估，是自然的驗證延伸。第三，本測試平台採用單母線電力模型與彙總熱力模型；若能引入能將潮流與管網溫度約束暴露給同一 Critic 迴圈的網路感知（network-aware）Projector，將可檢驗此架構是否能推廣至配電級 IES 調度。

---

### 作者貢獻、經費與相關聲明

- **作者貢獻（Author Contributions）：** 構想（Conceptualization）：B.L. 與 Y.G.；方法論（Methodology）：Y.G.；軟體（Software）：Y.G. 與 H.H.；驗證（Validation）：H.H.、D.R. 與 D.L.；形式分析（Formal analysis）：Y.G.；調查研究（Investigation）：B.L. 與 D.R.；資源（Resources）：B.L. 與 D.R.；資料整理（Data curation）：Y.G. 與 H.H.；初稿撰寫（Writing—original draft preparation）：B.L. 與 Y.G.；審閱與編輯（Writing—review and editing）：H.H.、D.R. 與 D.L.；視覺化（Visualization）：Y.G. 與 H.H.；指導（Supervision）：D.L.；專案管理（Project administration）：B.L.；經費籌措（Funding acquisition）：D.L.。所有作者皆已閱讀並同意本論文發表版本。
- **經費支持（Funding）：** 本研究獲中國國家自然科學基金（National Natural Science Foundation of China）計畫編號 62373297 與 62203350、陝西省重點研發計畫（Key Research and Development Program of Shaanxi）編號 2022GY-033，以及西安交通大學 AI 科學研究基金（XJTU Research Fund for AI Science）編號 2025YXYC004 資助。
- **機構審查委員會聲明（Institutional Review Board Statement）：** 不適用（Not applicable）。
- **知情同意聲明（Informed Consent Statement）：** 不適用（Not applicable）。
- **資料可用性聲明（Data Availability Statement）：** 支援本研究發現的資料與程式碼，可依合理請求向通訊作者索取。
- **致謝（Acknowledgments）：** 作者誠摯感謝王寬誠教育基金會（K. C. Wong Education Foundation）的支持。在本手稿準備期間，作者僅使用 ChatGPT（OpenAI；存取於 2026 年 6 月）輔助潤飾圖 1 的視覺呈現。作者已審閱並編輯該輸出內容，並對本出版物之內容負全責。
- **利益衝突（Conflicts of Interest）：** Bingnan Li 與 Debei Rao 受僱於潤電能源科學技術有限公司（RunDian Energy Science and Technology Co., Ltd.）。其餘作者聲明，本研究係在不存在任何可能被詮釋為潛在利益衝突的商業或財務關係下進行。

### 縮寫對照表（Abbreviations）

本手稿使用下列縮寫：

| 縮寫 | 英文全稱 | 中文譯名 |
| --- | --- | --- |
| CHP | Combined heat and power | 熱電聯產 |
| DARC | Decompose-Act-Repair-Critique | 拆解－執行－修復－診斷 |
| IES | Integrated energy system | 綜合能源系統 |
| LLM | Large language model | 大型語言模型 |
| MILP | Mixed-integer linear programming | 混合整數線性規劃 |
| MPC | Model predictive control | 模型預測控制 |
| PV | Photovoltaic | 太陽光電 |
| SOC | State of charge | 荷電狀態 |
| TES | Thermal energy storage | 儲熱系統 |

---

## 附錄 A：Decomposer 輸出範例（Appendix A. Decomposer Output Example）

Decomposer 所輸出的決策圖 $m$ 具有以下結構：

```json
{
  "critical_periods": {
    "peak_price_hours": [18, 19, 20, 21],
    "peak_load_hours": [17, 18, 19, 20],
    "high_pv_hours": [10, 11, 12, 13, 14]
  },
  "flexible_periods": {
    "valley_charge_hours": [0, 1, 2, 3, 4, 5, 6, 7],
    "pv_absorption_hours": [9, 10, 11, 12, 13, 14, 15],
    "terminal_soc_correction": [22, 23]
  },
  "key_couplings": ["CHP electro-thermal", ...],
  "strategic_hints": [...]
}
```

## 附錄 B：選配案例庫擴充——檢索策略脈絡格式（Appendix B. Optional Case-Library Extension: Retrieved Strategy Context Format）

第 4.8 節所述之選配檢索增強策略遷移模組，會將檢索到的運行模式摘要與數值錨點格式化為提供給 Resolver 的結構化脈絡 $s$。策略脈絡 $s$ 具有以下 JSON 結構：

```json
{
  "case_transfer_analysis": [
    {
      "mechanism": "battery temporal arbitrage",
      "transfer_decision": "shift_hours",
      "reason": "current PV peak shifted later",
      "adaptation": "charge during hours 10-14"
    }
  ],
  "numeric_anchors_for_resolver": {
    "chp": {"valley_avg_kw": 40, "peak_avg_kw": 80},
    "battery": {"total_charge_kwh": 120, "total_discharge_kwh": 100}
  },
  "device_strategies": {
    "chp": [
      {
        "hours": [18, 21],
        "direction": "high",
        "reason": "peak price + thermal demand"
      }
    ],
    "battery": [
      {
        "hours": [10, 14],
        "direction": "charge",
        "reason": "PV surplus absorption"
      }
    ]
  }
}
```

## 附錄 C：Critic 輸出格式（Appendix C. Critic Output Format）

Critic 所輸出的結構化診斷 $d$ 如下：

```json
{
  "overall_assessment": "Feasible but economically suboptimal due to excessive peak-hour grid purchase",
  "should_revise": true,
  "root_causes": [
    {
      "issue": "Peak-hour grid purchase excessive",
      "evidence": "Hours 18-20: grid_buy avg 85 kW while battery SOC > 40%",
      "cause": "Battery not discharged during peak",
      "fix": "Increase battery discharge hours 18-21, reduce grid_buy accordingly"
    }
  ],
  "priority_hours": [18, 19, 20],
  "what_to_keep": "CHP thermal output adequate, TES terminal SOC satisfactory"
}
```

---

## 參考文獻（References）

1. Geidl, M.; Koeppel, G.; Favre-Perrod, P.; Klockl, B.; Andersson, G.; Frohlich, K. Energy hubs for the future. IEEE Power Energy Mag. 2007, 5, 24–30. [CrossRef]
2. Geidl, M.; Andersson, G. Optimal power flow of multiple energy carriers. IEEE Trans. Power Syst. 2007, 22, 145–155. [CrossRef]
3. Mancarella, P. MES (multi-energy systems): An overview of concepts and evaluation models. Energy 2014, 65, 1–17. [CrossRef]
4. Mohammadi, M.; Noorollahi, Y.; Mohammadi-ivatloo, B.; Yousefi, H. Energy hub: From a model to a concept—A review. Renew. Sustain. Energy Rev. 2017, 80, 1512–1527. [CrossRef]
5. Zhang, M.; Wu, Q.; Wen, J.; Lin, Z.; Fang, F.; Chen, Q. Optimal operation of integrated electricity and heat system: A review of modeling and solution methods. Renew. Sustain. Energy Rev. 2021, 135, 110098. [CrossRef]
6. Wu, L.; Yin, X.; Pan, L.; Liu, J. Economic model predictive control of integrated energy systems: A multi-time-scale framework. Appl. Energy 2022, 328, 120187. [CrossRef]
7. Mayne, D.Q.; Rawlings, J.B.; Rao, C.V.; Scokaert, P.O. Constrained model predictive control: Stability and optimality. Automatica 2000, 36, 789–814. [CrossRef]
8. Parisio, A.; Rikos, E.; Glielmo, L. A model predictive control approach to microgrid operation optimization. IEEE Trans. Control Syst. Technol. 2014, 22, 1813–1827. [CrossRef]
9. Hans, C.A.; Sopasakis, P.; Raisch, J.; Reincke-Collon, C.; Patrinos, P. Risk-averse model predictive operation control of islanded microgrids. IEEE Trans. Control Syst. Technol. 2020, 28, 2136–2151. [CrossRef]
10. Bertsimas, D.; Sim, M. The price of robustness. Oper. Res. 2004, 52, 35–53. [CrossRef]
11. Dong, Y.; Zhang, H.; Ma, P.; Wang, C.; Zhou, X. A hybrid robust-interval optimization approach for integrated energy systems planning under uncertainties. Energy 2023, 274, 127267. [CrossRef]
12. Fu, Y.; Zhang, Z.; Li, Z.; Mi, Y. Energy management for hybrid AC/DC distribution system with microgrid clusters using non-cooperative game theory and robust optimization. IEEE Trans. Smart Grid 2020, 11, 1510–1525. [CrossRef]
13. Lewis, P.; Perez, E.; Piktus, A.; Petroni, F.; Karpukhin, V.; Goyal, N.; Küttler, H.; Lewis, M.; Yih, W.T.; Rocktäschel, T.; et al. Retrieval-augmented generation for knowledge-intensive nlp tasks. Adv. Neural Inf. Process. Syst. 2020, 33, 9459–9474.
14. Yao, S.; Zhao, J.; Yu, D.; Du, N.; Shafran, I.; Narasimhan, K.R.; Cao, Y. ReAct: Synergizing Reasoning and Acting in Language Models. In Proceedings of the Eleventh International Conference on Learning Representations, Kigali, Rwanda, 1–5 May 2023.
15. Schick, T.; Dwivedi-Yu, J.; Dessì, R.; Raileanu, R.; Lomeli, M.; Hambro, E.; Zettlemoyer, L.; Cancedda, N.; Scialom, T. Toolformer: Language models can teach themselves to use tools. Adv. Neural Inf. Process. Syst. 2023, 36, 68539–68551. [CrossRef]
16. Majumder, S.; Dong, L.; Doudi, F.; Cai, Y.; Tian, C.; Kalathil, D.; Ding, K.; Thatte, A.A.; Li, N.; Xie, L. Exploring the capabilities and limitations of large language models in the electric energy sector. Joule 2024, 8, 1544–1549. [CrossRef]
17. Antonesi, G.; Cioara, T.; Anghel, I.; Michalakopoulos, V.; Sarmas, E.; Toderean, L. A systematic review of transformers and large language models in the energy sector: Towards agentic digital twins. Appl. Energy 2025, 401, 126670. [CrossRef]

18. Zhang, C.; Zhang, J.; Lu, J.; Zhao, Y. Large language models meet energy systems: Opportunities, challenges, and future perspectives. Appl. Energy 2026, 403, 127076. [CrossRef]
19. Zhang, L.; Chen, Z. Large language model-based interpretable machine learning control in building energy systems. Energy Build. 2024, 313, 114278. [CrossRef]
20. Xiao, T.; Xu, P. Exploring automated energy optimization with unstructured building data: A multi-agent based framework leveraging large language models. Energy Build. 2024, 322, 114691. [CrossRef]
21. Li, Y.; Cheng, G.; Zhao, J.; Liu, Y. In-context learning enhanced large language model for robust distribution system state estimation. Appl. Energy 2026, 407, 127344. [CrossRef]
22. Wang, D.; Peng, D.; Huang, D. Application and prospects of large AI models in virtual power plants. Electr. Power Syst. Res. 2025, 241, 111403. [CrossRef]
23. Gao, L.; Madaan, A.; Zhou, S.; Alon, U.; Liu, P.; Yang, Y.; Callan, J.; Neubig, G. PAL: Program-aided language models. In Proceedings of the International Conference on Machine Learning, Honolulu, HI, USA, 23–29 July 2023; Volume 202, pp. 10764–10799.
24. Madaan, A.; Tandon, N.; Gupta, P.; Hallinan, S.; Gao, L.; Wiegreffe, S.; Alon, U.; Dziri, N.; Prabhumoye, S.; Yang, Y.; et al. Self-refine: Iterative refinement with self-feedback. Adv. Neural Inf. Process. Syst. 2023, 36, 46534–46594. [CrossRef]
25. Shinn, N.; Cassano, F.; Gopinath, A.; Narasimhan, K.; Yao, S. Reflexion: Language agents with verbal reinforcement learning. Adv. Neural Inf. Process. Syst. 2023, 36, 8634–8652. [CrossRef]
26. Pham, T.H.; De Magistris, G.; Tachibana, R. OptLayer: Practical constrained optimization for deep reinforcement learning in the real world. In Proceedings of the 2018 IEEE International Conference on Robotics and Automation, Brisbane, Australia, 21–25 May 2018; pp. 6236–6243. [CrossRef]
27. Vázquez-Canteli, J.R.; Nagy, Z. Reinforcement learning for demand response: A review of algorithms and modeling techniques. Appl. Energy 2019, 235, 1072–1089. [CrossRef]
28. Ruelens, F.; Claessens, B.J.; Vandael, S.; De Schutter, B.; Babuška, R.; Belmans, R. Residential demand response of thermostatically controlled loads using batch reinforcement learning. IEEE Trans. Smart Grid 2017, 8, 2149–2159. [CrossRef]
29. Bahrami, S.; Chen, Y.C.; Wong, V.W. Deep reinforcement learning for demand response in distribution networks. IEEE Trans. Smart Grid 2021, 12, 1496–1506. [CrossRef]
30. Cao, J.; Harrold, D.; Fan, Z.; Morstyn, T.; Healey, D.; Li, K. Deep reinforcement learning-based energy storage arbitrage with accurate lithium-ion battery degradation model. IEEE Trans. Smart Grid 2020, 11, 4513–4521. [CrossRef]
31. Wang, Y.; Qiu, D.; Sun, M.; Strbac, G.; Gao, Z. Secure energy management of multi-energy microgrid: A physical-informed safe reinforcement learning approach. Appl. Energy 2023, 335, 120759. [CrossRef]
32. Hou, S.; Vergara Barrios, P.P.; Salazar Duque, E.M.; Palensky, P. Optimal energy system scheduling using a constraint-aware reinforcement learning algorithm. Int. J. Electr. Power Energy Syst. 2023, 152, 109230. [CrossRef]
33. Alabi, T.M.; Aghimien, E.I.; Agbajor, F.D.; Yang, Z.; Lu, L.; Adeoye, A.R.; Gopaluni, R.B. A review on the integrated optimization techniques and machine learning approaches for modeling, prediction, and decision making on integrated energy systems. Renew. Energy 2022, 194, 822–849. [CrossRef]
34. García, J.; Fernández, F. A comprehensive survey on safe reinforcement learning. J. Mach. Learn. Res. 2015, 16, 1437–1480.
35. Achiam, J.; Held, D.; Tamar, A.; Abbeel, P. Constrained policy optimization. In Proceedings of the 34th International Conference on Machine Learning, Sydney, Australia, 6–11 August 2017; Volume 70, pp. 22–31.
36. Berkenkamp, F.; Turchetta, M.; Schoellig, A.; Krause, A. Safe model-based reinforcement learning with stability guarantees. In Proceedings of the Advances in Neural Information Processing Systems, Long Beach, CA, USA, 4–9 December 2017; Volume 30, pp. 908–918.
37. Brunke, L.; Greeff, M.; Hall, A.W.; Yuan, Z.; Zhou, S.; Panerati, J.; Schoellig, A.P. Safe learning in robotics: From learning-based control to safe reinforcement learning. Annu. Rev. Control. Robot. Auton. Syst. 2022, 5, 411–444. [CrossRef]
38. Wei, J.; Wang, X.; Schuurmans, D.; Bosma, M.; Ichter, B.; Xia, F.; Chi, E.H.; Le, Q.V.; Zhou, D. Chain-of-thought prompting elicits reasoning in large language models. In Proceedings of the Advances in Neural Information Processing Systems, New Orleans, LA, USA, 28 November–9 December 2022; Volume 35, pp. 24824–24837.
39. Kojima, T.; Gu, S.S.; Reid, M.; Matsuo, Y.; Iwasawa, Y. Large language models are zero-shot reasoners. In Proceedings of the Advances in Neural Information Processing Systems, New Orleans, LA, USA, 28 November–9 December 2022; Volume 35, pp. 22199–22213.
40. Zhou, D.; Schärli, N.; Hou, L.; Wei, J.; Scales, N.; Wang, X.; Schuurmans, D.; Cui, C.; Bousquet, O.; Le, Q.V.; et al. Least-to-most prompting enables complex reasoning in large language models. In Proceedings of the International Conference on Learning Representations, Kigali, Rwanda, 1–5 May 2023.
41. Wang, X.; Wei, J.; Schuurmans, D.; Le, Q.V.; Chi, E.H.; Narang, S.; Chowdhery, A.; Zhou, D. Self-consistency improves chain of thought reasoning in language models. In Proceedings of the International Conference on Learning Representations, Kigali, Rwanda, 1–5 May 2023.
42. Yao, S.; Yu, D.; Zhao, J.; Shafran, I.; Griffiths, T.; Cao, Y.; Narasimhan, K. Tree of thoughts: Deliberate problem solving with large language models. Adv. Neural Inf. Process. Syst. 2023, 36, 11809–11822. [CrossRef]
43. Park, J.S.; O’Brien, J.; Cai, C.J.; Morris, M.R.; Liang, P.; Bernstein, M.S. Generative agents: Interactive simulacra of human behavior. In Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology, San Francisco, CA, USA, 29 October–1 November 2023; pp. 1–22. [CrossRef]
44. Shen, Y.; Song, K.; Tan, X.; Li, D.; Lu, W.; Zhuang, Y. HuggingGPT: Solving AI tasks with ChatGPT and its friends in Hugging Face. In Proceedings of the Advances in Neural Information Processing Systems, New Orleans, LA, USA, 10–16 December 2023; Volume 36.
45. Ramamonjison, R.; Yu, T.T.; Li, R.; Li, H.; Carenini, G.; Ghaddar, B.; He, S.; Mostajabdaveh, M.; Banitalebi-Dehkordi, A.; Zhou, Z.; et al. NL4Opt competition: Formulating optimization problems based on their natural language descriptions. In Proceedings of the NeurIPS 2022 Competitions Track, New Orleans, LA, USA, 28 November–9 December 2022; Proceedings of Machine Learning Research; 2023; Volume 220, pp. 189–203.
46. AhmadiTeshnizi, A.; Gao, W.; Udell, M. OptiMUS: Scalable optimization modeling with (MI)LP solvers and large language models. In Proceedings of the International Conference on Machine Learning, Vienna, Austria, 21–27 July 2024.
47. Xiao, Z.; Zhang, D.; Wu, Y.; Xu, L.; Wang, Y.J.; Han, X.; Fu, X.; Zhong, T.; Zeng, J.; Song, M.; et al. Chain-of-Experts: When LLMs meet complex operations research problems. In Proceedings of the International Conference on Learning Representations, Vienna, Austria, 7–11 May 2024.
48. Ruan, J.; Liang, G.; Zhao, H.; Liu, G.; Sun, X.; Qiu, J.; Xu, Z.; Wen, F.; Dong, Z.Y. Applying large language models to power systems: Potential security threats. IEEE Trans. Smart Grid 2024, 15, 3333–3336. [CrossRef]

**免責聲明／出版商註記（Disclaimer/Publisher’s Note）：** 所有出版物中所載之陳述、意見與資料，僅代表個別作者與貢獻者之觀點，而非 MDPI 及／或編輯之立場。對於內容中所提及之任何構想、方法、指令或產品所可能導致之任何人身傷害或財產損失，MDPI 及／或編輯概不承擔任何責任。


# SCHEDBench：在自然語言組合排程中評估大型語言模型約束忠實度的基準測試

- **英文原題**：*SCHEDBench: A Benchmark for Evaluating LLM Constraint Faithfulness in Natural-Language Combinatorial Scheduling*
- **作者**：Shrenil Shaun Sharma, Avi Sharma
- **出處／年份**：EMNLP 2026 Findings（arXiv:2608.00991，2026，共 21 頁）
- **DOI / 連結**：`10.48550/arXiv.2608.00991` ｜ 本地全文：[SCHEDBench_arXiv2608.00991.pdf](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/SCHEDBench_arXiv2608.00991.pdf)

---

## 一、完整摘要繁體中文翻譯

本文提出 **SCHEDBench**，這是一個用於評估大型語言模型（LLMs）在自然語言表層形式變化（surface-form variation）下，能否維持組合排程「約束忠實度（constraint faithfulness）」的自然語言基準測試。SCHEDBench 建立在標準排程問題實例，以及由精確求解器推導出的可行性與最佳解基礎之上，旨在評估 LLM 在面對各種不同自然語言敘述方式時，是否仍能產生具有相同約束可行性行為的排程結果。

SCHEDBench 涵蓋 **1,132 個問題實例**，橫跨四大類經典排程問題：
1. 工作車間排程問題（Job-Shop Scheduling Problems, JSP）
2. 單模式與多模式資源受限專案排程問題（Single- and Multi-Mode Resource-Constrained Project Scheduling Problems, RCPSP）
3. 護理人員排班問題（Nurse Rostering / Scheduling）
4. 大學課程排課問題（Curriculum Timetabling）

所有實例皆利用領域專用模板、情境化實體命名、詞彙句法改寫，以及約束層級的表層順序與措辭變化，轉譯為自然語言題目，並附有經求解器驗證可行性與目標最佳性的參考解答。在對 **13 個前沿閉源與開源權重 LLM** 進行大規模評估後，我們發現：**現有模型對於同一個排程問題的語意等價自然語言表述，並不具備穩定的不變性（invariance）**。表層敘述的變化不僅降低了整體可行率，更在配對實例上誘發顯著高於隨機雜訊的硬性約束違規率偏移。在所有受測的獨立變因中，「**約束條件的敘述順序重排（constraint reordering）**」會造成最顯著的敏感度退化與違規波動。

---

## 二、核心方法與評估架構

1. **求解器錨定的語意等價變體生成**：
   - 底層先以數學規劃／CP-SAT 求解器固定底層組合結構（任務時長、前置依賴 DAG、資源容量上限、互斥區間），確保底層數學問題完全一致。
   - 表層透過四個正交維度改變自然語言輸入：① 實體重命名（Themed Entities）、② 句法模板改寫（Lexical-Syntactic Rephrasing）、③ 約束敘述順序調換（Constraint Reordering）、④ 數值單位與時間錨點轉換。
2. **硬約束忠實度指標（Constraint Faithfulness Metrics）**：
   - 不僅看單次可行率（Feasibility Rate），更衡量同一數學實例在不同語意等價 Prompt 下的**硬約束違規方差（Per-Instance Hard-Constraint Violation Shift）**，分離出模型是因為「題目太難不會算」還是「被自然語言表層順序干擾而漏掉約束」。

---

## 三、關鍵實驗結論

- **13 個主流 LLM 全面對表層變化敏感**：即使是推理型與前沿模型，只要將自然語言中的硬性限制（例如前置相依或不可重疊時段）在段落中的前後順序對調，硬約束違規率就會出現統計顯著的跳升。
- **RCPSP 與排班受創最重**：當問題同時包含「前置依賴 DAG」與「資源／時間窗限制」時，純 LLM 直接輸出時間表的可行率隨問題規模迅速崩跌。

---

## 四、對 TimeAgent（確定性時間與專案排程核心）的借鏡與引用價值

- **為「嚴禁 LLM 自行心算排程」提供最強 EMNLP 2026 實證背書**：使用者在日常對話（Telegram / Claude Code / Antigravity）中描述行程與專案需求時，語序與措辭必然高度隨意；引用本文可直接證明「若由 LLM 直接決定時段，光是使用者的講話順序不同就會導致硬約束違規」。
- **支撐 Neuro-Symbolic 解耦架構**：在 TimeAgent 中，LLM 的職責被嚴格限制在結構化抽取（`draft_event` / `create_project_wbs`），而所有硬約束（釘選不動、`AddNoOverlap`、DAG 拓撲順序）一律交由對語序 100% 不變的 **OR-Tools CP-SAT 求解器 ＋ Guard 守門員**處理。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## SCHEDBench：在自然語言組合排程中評估大型語言模型約束忠實度的基準測試

**作者：** Shrenil Shaun Sharma*（獨立研究者，美國加州舊金山，`shrenil19+research@gmail.com`）、Avi Sharma*（加州大學柏克萊分校電機工程與電腦科學系，`avi_sharma@berkeley.edu`）
> \* 共同第一作者（Equal contribution）。

### 摘要（Abstract）

本文提出 **SCHEDBench**<sup>[1]</sup>，這是一個用於評估在自然語言表層形式變化（surface-form variation）下組合排程「約束忠實度（constraint faithfulness）」的自然語言基準測試。SCHEDBench 植基於經典排程實例與求解器推導出的可行性及最佳解，旨在評估大型語言模型（LLMs）在面對多樣化自然語言（NL）表層表述時，是否能生成具有相同約束可行性行為的排程結果。SCHEDBench 橫跨不同難度的工作車間排程問題（JSP）、單模式與多模式資源受限專案排程問題（RCPSP）、護理人員排班（nurse rostering/scheduling）以及課程排課問題（curriculum timetabling），共包含 **1,132 個實例**。所有實例皆透過領域專用模板、主題化實體命名、詞彙句法模板改寫，以及約束層級的表層形式變化轉譯為自然語言題目——並附有經可行性與目標最佳性驗證的參考解答。橫跨 13 個前沿閉源與開源權重 LLM 的評估顯示，**模型對於同一排程問題之語意等價表述並不具備穩定的不變性（invariance）**。表層形式變化降低了整體可行率，並在配對實例上誘發高於雜訊水準的逐實例硬性約束違規率偏移。在所有受測的獨立維度中，「約束順序重排（constraint reordering）」產生了最顯著的高於雜訊敏感度。

> **註 1：** 本基準測試集與程式碼公開於 [https://huggingface.co/datasets/SCHEDBench/SCHEDBench](https://huggingface.co/datasets/SCHEDBench/SCHEDBench)。

### 1. 緒論（Introduction）

邏輯推理與離散最佳化已成為當代大型語言模型（LLM）研究的焦點，帶動了大量用於評估與推進結構化推理任務之新方法與基準測試的湧現。然而，組合排程（combinatorial scheduling）仍然是一個尚未被充分探索卻至關重要的前沿領域（Chen et al., 2025; Abgaryan et al., 2025），它要求模型在指數級龐大的搜尋空間中，對複雜的資源與前置相依約束進行推理，在此類問題中微小的解讀誤差便可能導致整份解完全不可行。除了計算難度之外，組合排程亦檢驗 LLM 在語言表述多變但語意等價的問題描述之間維持形式化約束的能力。實務上針對最佳化問題的自然語言介面，可能透過不同的實體名稱、約束排列順序、領域敘事框架或改寫措辭來表達完全相同的排程實例。一個可靠的模型應當針對同一形式化實例的每一種等價描述，生成具備相同約束滿足行為的排程。然而現有最佳化基準測試通常僅評估每個實例的單一表述方式，使我們難以釐清模型失敗究竟反映了組合搜尋的極限、自然語言約束解讀的不穩定性，抑或兩者兼具。

為填補此一研究缺口，我們提出 **SCHEDBench**，一個用於評估自然語言組合排程在表層形式變化下之約束忠實度的廣泛基準測試。SCHEDBench 從經典排程基準測試集、學術問題庫與國際競賽資料集中抽取了 **1,132 個實例**。我們利用一套確定性的模板化語句生成管線（deterministic template-based verbalization pipeline），將每個結構化實例轉譯為自然語言，在約束排序、主題敘事框架、實體命名與詞彙句法改寫四個面向引入受控變化，同時嚴格保留來源問題的約束條件、最佳化目標與組合結構。我們提示多款不同的 LLM 生成完整排程，並以領域專用的求解器／驗證器評估其輸出，以此基準測試各模型表現。分層消融實驗得以隔離並辨識出哪些表層形式維度會破壞各模型可行解集合的穩定性，同時量測可行性、目標品質與約束滿足度的變化。我們將同一來源實例的不同等價表述之輸出加以配對，並量測逐實例違規率的變化量；當變化幅度超越隨機變異帶（stochastic variability band）時，即視為表層形式變化確實驅動了真實的模型敏感度、而非單純渲染隨機雜訊的證據。橫跨所有受測的前沿與開源權重 LLM，我們發現**沒有任何模型對受測的表層形式變化具備完全不變性**：在等價表述下可行率會下降，且逐實例違規率出現超越渲染雜訊的偏移。具體而言，本文貢獻如下：

- **SCHEDBench：** 一個包含 1,132 個自然語言實例的基準測試，跨越多種排程領域與不同難度等級，專用於評估約束忠實度。
- **實證評估：** 證實表層形式變化會降低可行率，並對部分受測 LLM 造成超越隨機種子雜訊底線（seed-noise floor）的逐實例約束滿足度偏移；分層消融實驗更指認出「約束重新排序」為主導性的因果維度。
- **模板化自然語言轉譯管線：** 一套能將經典排程實例轉化為具備受控表層形式變化之自然語言問題，同時完整保留約束、目標與組合結構的管線系統。

### 2. 相關研究（Related Works）

在結構化推理任務上評估語言模型一直是自然語言處理（NLP）領域的持續焦點，相關基準測試涵蓋自然語言推論（Bowman et al., 2015）、常識推理（Talmor et al., 2019）、形式邏輯推理（Han et al., 2024）與程式碼生成（Chen et al., 2021），揭示了 LLM 能力的廣度以及在形式化規範任務下的系統性失效模式。

#### 2.1 LLM 對表層形式變化的強健性（LLM Robustness to Surface-Form Variation）

NLP 領域的一項一貫發現是，模型行為可能對無法僅由任務語意預測的表層形式與提示詞格式高度敏感。Ribeiro et al. (2020) 提出了透過受控語言擾動進行行為測試的方法，揭示模型在保留語意的表層變化下會出現系統性失敗。Sinha et al. (2021) 顯示 Transformer 模型在很大程度上對詞序不敏感，暗示其依賴詞彙線索而非結構線索。McCoy et al. (2019) 證明 NLI 模型利用淺層句法啟發式規則而非邏輯形式，在保留原意的極小表層擾動下即會崩潰。Sclar et al. (2024) 將此分析延伸至指令微調（instruction-tuned）的 LLM，量化了不同任務在表面重新表述下的準確率波動。SCHEDBench 則進一步檢驗這種脆弱性是否延伸至「標準解答可由求解器驗證」的形式化約束結構領域。

#### 2.2 規劃、時間與基於約束的推理（Planning, Temporal, and Constraint-Based Reasoning）

PlanBench (Valmeekam et al., 2023) 建立了目標導向確定性規劃的基準線。NATURAL PLAN (Zheng et al., 2024) 評估涵蓋旅遊、會議與行事曆排程的自然語言規劃；TIMEBENCH (Chu et al., 2024) 與 Test of Time (Fatemi et al., 2025) 探測時間順序、持續時長與時間算術推理，後者採用合成建構以將時間推理與事實記憶解耦。TCP (Ding et al., 2025) 將其擴展至包含時區與動態不可用時段的約束型時間規劃。這些基準測試推進了結構化時間推理的評估，包含具有相依約束的自然對話情境。然而，它們主要針對時間規劃，而非包含資源互斥（resource disjunctions）、前置相依網路與懲罰計分機制的組合排程家族。

#### 2.3 約束滿足與組合最佳化（Constraint Satisfaction and Combinatorial Optimization）

針對約束滿足與組合搜尋的 LLM 評估近年來備受矚目。ZebraLogic (Lin et al., 2025) 將可滿足性問題包裝為自然語言謎題，評估模型是否能找出合法指派。IndusCP (Shi et al., 2025)、ConstraintBench (Tso et al., 2026) 與 NLCO (Jiang et al., 2026) 進一步拓展至約束規劃（constraint programming）與作業研究領域，其中 ConstraintBench 更對照求解器驗證的參考解答來評估解的品質。然而，尚無任何基準測試單獨抽離出排程特有的結構，例如前置相依鏈、互斥機器資源爭用（disjunctive machine contention）或軟約束懲罰權衡（soft-penalty tradeoffs）。

#### 2.4 排程專用的 LLM 評估（Scheduling-Specific LLM Evaluation）

直接針對排程問題的評估仍然相當稀少。StarJob (Abgaryan et al., 2025) 僅在工作車間排程（job-shop scheduling）上評估模型，且使用未能反映經典基準深度的合成實例。R-ConstraintBench (Jain and Wetter, 2025) 同樣將評估侷限於合成生成的 RCPSP。SCHEDBench 則將 JSP、RCPSP、課程排課與護理排班統一納入共通的自然語言介面下，並對每個問題家族施加系統性的表層形式變化。

**表 1：** LLM 基準測試在約束忠實自然語言排程相關的六項準則上之比較。(1) 自然語言輸入（Verbalized Input）：實例以自然語言表達；(2) 聚焦排程（Scheduling Focus）：基準以排程為核心；(3) 多家族涵蓋（Multi-Family）：涵蓋多個排程問題家族；(4) 自然語言輸出（NL Output）：模型以自然語言格式產出排程；(5) 評估可行性（Evaluates Feasibility）：輸出透過程式化約束檢查驗證；(6) 評估最佳性（Evaluates Optimality）：解會對照最佳解或已知最佳參考解評分。

| 基準測試（Benchmark） | 自然語言輸入 | 聚焦排程 | 多家族涵蓋 | 自然語言輸出 | 評估可行性 | 評估最佳性 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| ConstraintBench (Tso et al., 2026) | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ |
| IndusCP (Shi et al., 2025) | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ |
| NATURAL PLAN (Zheng et al., 2024) | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ |
| NLCO (Jiang et al., 2026) | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| NL4Opt (Ramamonjison et al., 2022) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| PlanBench (Valmeekam et al., 2023) | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ |
| R-ConstraintBench (Jain and Wetter, 2025) | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| StarJob (Abgaryan et al., 2025) | ✗ | ✓ | ✗ | ✓ | ✓ | ✓ |
| TCP (Ding et al., 2025) | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ |
| ZebraLogic (Lin et al., 2025) | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ |
| **SCHEDBench** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

#### 2.5 自然語言轉形式化最佳化（Natural Language to Formal Optimization）

NL4Opt (Ramamonjison et al., 2022) 評估 LLM 作為線性規劃應用題語意解析器的能力，後續研究更擴展至整數規劃、混合整數規劃與更廣泛的數學規劃設定（Huang et al., 2025; Yang et al., 2025）。有別於這些基準測試評估所產出的形式化表示是否忠於原文，SCHEDBench 評估的是模型能否端到端直接生成正確的排程結果，並將求解器用於驗證而非作為規定的輸出格式。

### 3. SCHEDBench 基準資料集建構（SCHEDBench Benchmark Creation）

#### 3.1 實例蒐集與篩選（Instance Curation）

為涵蓋多樣化的排程任務家族，我們從多個經典作業研究基準測試中建構實例。這些問題分為兩大主要類別：**總完工時間最小化（makespan minimization）**與**懲罰值最小化（penalty minimization）**。

**總完工時間最小化問題（Makespan Minimization Problems）：** 在資源受限專案排程問題（RCPSP）與 JSP 中，目標是最小化從第一個任務開始至最後一個任務完成之間所經過的總時間。在單模式（single-mode, SM）中，每項活動具有固定工期、執行期間消耗資源且須遵守前置約束；在多模式（multi-mode, MM）中，每項活動可選擇多種執行模式之一，每種模式具有不同的資源消耗配置。我們從 PSPLib（Kolisch and Sprecher, 1997）抽取 RCPSP 實例，下文簡稱為 **RCPSP-Lib**。在 JSP 中，每個工件（job）由一組固定順序的操作（operations）組成，每個操作需在固定工期內獨佔某台機器的使用權。我們從 JSPLib 儲存庫抽取全部實例，該儲存庫包含九個經典實例家族（詳見附錄 A.1），涵蓋多種問題規模。

**懲罰值最小化問題（Penalty Minimization Problems）：** 與總完工時間最小化問題不同，此類別旨在最佳化軟性約束違規的加權總和。針對課程排課問題（Curriculum Timetabling），我們採用 ITC-2007 Track 3 基準測試集（Di Gaspero et al., 2007; Bonutti et al., 2012），其植基於真實大學排課情境。針對護理人員排班問題（Nurse Rostering），我們採用第一屆國際護理排班競賽（INRC-I）與護理排班問題庫（NSPLib）。兩者皆須在滿足人力覆蓋需求與法規限制的前提下將護理人員指派至班別，並最小化加權懲罰分數。NSPLib（Vanhoucke and Maenhout, 2007, 2009）提供依護理師人數、班別類型與排班期間長度參數化的實例，而 INRC-I（Haspeslagh et al., 2014）則以更豐富的約束集合與更廣的排班期間長度擴充此範疇。

#### 3.2 資料轉文本語句生成（Data to Text Verbalization）

![圖 1](./images/SCHEDBench_arXiv2608.00991/fig_1.png)

**圖 1：** SCHEDBench 生成管線概覽。

我們透過圖 1 所示的受控槽位填充管線（controlled slot-filling pipeline）而非基於 LLM 的生成方式，將每個來源實例轉譯為自然語言。每個實例首先被解析為結構化約束項目，涵蓋操作步驟、資源容量、前置關係、人力覆蓋需求與懲罰條款；接著利用從來源紀錄解析出的問題家族專用模板進行自然語言化。實體名稱替換則抽自依主題指派的詞彙庫（theme-assigned lexicons）。變化幅度沿著三個獨立設定隨機種子的維度進行控制：模板選擇（template selection）、領域主題指派（domain-theme assignment）與約束重排（constraint re-ordering），並依第 4 節的消融實驗設計進行調整。轉譯後的實例亦包含一份家族專用的背景提示詞，說明領域規則與共通假設。我們人工審核了 100 個分層抽樣實例以確保語意正確性，細節詳見附錄 A.6。

- **JSPLib：** 實例包含三個約束類別：情境框定（situation framing）、情境收尾（situation closing）與逐操作約束（per-operation constraints）。工件與機台地點識別碼抽自無內在順序的詞池，以防止實體共現捷徑（entity co-occurrence shortcuts）。三種工件層級的語篇結構（步驟式獨立子句、分塊範圍表達、分號條列有序清單）在不改變操作順序的前提下變化表層形式，並依個別工件指派。
- **RCPSP-Lib：** 實例生成遵循固定的語意階層：全域資源容量、活動定義與前置相依陳述。前置約束透過因果、時間與規則型三種表述方式呈現，在維持底層有向關係的同時變化表層句法。多模式 RCPSP（RCPSP-MM）進一步在詞彙上區分可再生（renewable）與不可再生（nonrenewable）資源池，並引入明確的模式選擇句式。
- **ITC：** 實例涵蓋七個約束類別，包含全域計數、課程定義、教室容量、課綱群組與不可用時段窗口，並具體化於諸如電影製作與大學行政等不同主題情境。獨立的模板庫分別處理單一課程、雙課程與多課程課綱，在群組層級明確表達互斥關係，而非透過隱含的表層措辭。
- **INRC：** 實例透過涵蓋技能定義、班別定義、合約規則與覆蓋需求的類別進行自然語言化。班別定義依據其需要零項、單項或多項技能分派至不同模板。硬性約束使用義務情態詞（must、is required），而軟性約束則使用評價性語言（is penalized for、should avoid）並搭配明確的數值權重。
- **NSPLib：** 實例涵蓋組織為五大區塊的語意類別：基礎計數宣告、班別定義、覆蓋需求、指派成本與配對規則。區塊結構強制執行固定呈現順序，確保所有全域參數皆出現在個別員工與個別班別約束之前。人力覆蓋需求則表述為精確人力配置目標，而非最低下限。

#### 3.3 參考解答（Reference Solutions）

已知最佳解（Best-Known Solution, BKS）數值擷取自用以蒐集實例的相同經典基準測試儲存庫，對應至原始基準測試資源中所報告之已證明最佳解或已知最佳目標值。為驗證這些參考值，我們針對每個來源實例建立家族專用的問題結構模型，並直接在附錄 A.7 詳述的固定預算下使用 OR-Tools CP-SAT 求解驗證。

#### 3.4 基準資料集組成（Benchmark Composition）

**表 2：** SCHEDBench 在經典來源家族、最佳化目標、問題領域與依來源劃分之難度分組上的組成結構。完整實例範例見附錄圖 2。

| 來源家族（Source Family） | 目標（Objective） | 問題類型（Problem Type） | 平均約束數量（Mean Constraint Count） | 簡單（Easy） | 中等（Medium） | 困難（Hard） | 總計（Total） |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| JSPLib | Makespan（總完工時間） | JSP | 695.5 | 139 | 43 | 80 | 262 |
| RCPSP-Lib | Makespan（總完工時間） | RCPSP (SM) | 321.8 | 100 | 100 | 200 | 400 |
| RCPSP-Lib | Makespan（總完工時間） | RCPSP (MM) | 740.0 | 100 | 100 | 100 | 300 |
| ITC | Penalty Violations（懲罰違規數） | Timetabling（課表排程） | 157.0 | 7 | 7 | 7 | 21 |
| INRC | Penalty Violations（懲罰違規數） | Nurse Rostering（護理排班） | 107.0 | 33 | 18 | 18 | 69 |
| NSPLib | Penalty Violations（懲罰違規數） | Nurse Rostering（護理排班） | 29.9 | 27 | 27 | 26 | 80 |
| **總計（Total）** | – | – | – | **406** | **295** | **431** | **1132** |

SCHEDBench 由來自六個經典排程來源家族的 **1,132 個實例**組成：JSPLib、RCPSP-Lib SM、RCPSP-Lib MM、ITC、INRC、NSPLib。每個實例由一份自然語言化的問題描述搭配一份家族專用背景提示詞構成；如第 3.2 節所述，該提示詞編碼了共通的領域背景資訊，並視需要指定預期的輸出格式。實例依難度分為三個等級（Easy：406、Medium：295、Hard：431），延續自經典來源或依據既有的最佳化落差（optimality gaps）指派（詳見附錄 A.2）。平均約束數量介於 29.9（NSPLib）至 740.0（RCPSP-Lib MM）之間，涵蓋了跨問題家族的顯著問題複雜度差異。表 2 報告了完整的家族層級細分，包括問題類型、最佳化目標與難度分佈。我們引用原始基準論文、保留原始實例識別碼，並以 MIT 授權釋出生成管線、以 CC-BY 4.0 授權釋出衍生基準資料集；授權細節詳見附錄 A.8。

### 4. 實驗評估（Experimental Evaluation）

我們評估不同參數量級的開源權重與閉源專有 LLM 在 SCHEDBench 實例上產出可行且最小化目標值解答的能力。

#### 4.1 實驗設置（Experiment Set Up）

**評估模型（Models）：** 選取的開源權重模型包括 Llama 3.3、Maverick 4 與 Qwen 3.5；閉源專有模型則包括 GPT 5.4-mini、GPT 5.4、GPT 5.5、Claude Haiku 4.5、Claude Sonnet 4.6、Claude Opus 4.6、Gemini 3.1 Flash Lite 與 Gemini 3.1 Flash Preview（註：正文與表格中對應為 `gemini-3-flash-preview`）。所有模型一般均採用其預設推論設定，以反映標準的「開箱即用（out-of-the-box）」表現<sup>[2]</sup>。

**推論方式（Inference）：** 每個實例均在零樣本（zero-shot）設定下提供：LLM 會收到問題實例、一份指定排程規則與輸出格式的家族專用提示詞，以及一份要求模型在不使用外部工具或求解器的情況下僅輸出最終排程的全域系統提示詞。我們採用貪婪解碼（greedy decoding），以確保每個模型－實例組合在重複執行時取得確定性輸出，並設定充足的輸出長度上限以避免截斷。

> **註 2：** 附錄 B 提供完整的模型、推論、算力、使用量與評估規模細節。

#### 4.2 評估資料集（Evaluation Sets）

我們在完全表層形式變化條件下評估完整的 `SCHEDBench-main` 資料集（共 1,132 個實例），作為主要基準評估結果。為隔離出每項表層形式變化的效應，我們在一個匹配的 **470 個實例子集**上建構針對性消融測試集，使得在底層形式化實例保持固定不變的情況下，能夠進行跨條件的配對比較：直接經典轉自然語言基準渲染（v1）、約束順序變化（v2）、領域主題變化（v3A）、透過詞彙句法改寫進行同義換句（v3B），以及綜合所有變化的完整渲染版本（v4）。該子集依子領域進行分層抽樣，納入所有規模較小的問題家族與來自較大家族的固定規模樣本。

#### 4.3 隨機種子敏感度（Seed Sensitivity）

為驗證主實驗或消融實驗層級的結果並非源自控制約束順序洗牌、主題指派或改寫選擇之特定渲染隨機種子的偶發產物，我們進行了隨機種子敏感度消融實驗（seed-sensitivity ablation），為每個隨機化條件集 `v2`、`v3A`、`v3B` 分別估計逐模型的雜訊底線（noise floor）。針對每個條件 $c \in \{\text{v2}, \text{v3A}, \text{v3B}\}$，我們在一個固定的 150 實例子集上生成 $k = 3$ 份獨立設定隨機種子且依領域分層的渲染版本：一份繼承自 470 實例消融測試集，另加兩份使用新種子的渲染。對於模型 $m$、條件 $c$、種子對 $(s, s')$ 與實例 $i$，令：

$$
\delta_{m,c}^{(s, s')}(i) = \left| \mathrm{VR}_{m,c,s}(i) - \mathrm{VR}_{m,c,s'}(i) \right|
$$

為不同種子之間逐實例違規率的絕對變化量。

**表 3：** 在完全變化條件（v4）下於 `SCHEDBench-main` 評估集上的可行率（%）。每個家族分為簡單（E）、中等（M）與困難（H），第 3 欄為該組實例數 $n_d$（總計 $n = 1132$）。所有模型儲存格數值均為可行率百分比。最右側 `Avg` 欄為各組別跨模型之平均可行率；底部醒目列 `All` 為各模型在全部 1,132 個實例上的整體可行率。模型由左至右依整體可行率由高至低排列。

| 家族（Family） | 難度（Diff.） | $n_d$ | gpt-5.5 | gemini-3-flash-preview | qwen-3.5-27b | qwen-3.5-397b | qwen-3.5-122b | claude-sonnet-4-6 | claude-opus-4-6 | claude-haiku-4-5 | llama-3.3-70b | llama-4-maverick | gpt-5.4-mini | gemini-3.1-flash-lite | gpt-5.4 | 平均（Avg） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| ITC | E | 7 | 14.3 | 0.0 | 0.0 | 0.0 | 0.0 | 28.6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 3.3 |
| ITC | M | 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| ITC | H | 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| INRC | E | 33 | 97.0 | 87.9 | 100.0 | 100.0 | 90.9 | 100.0 | 100.0 | 100.0 | 97.0 | 97.0 | 100.0 | 90.9 | 100.0 | 97.0 |
| INRC | M | 18 | 66.7 | 66.7 | 61.1 | 66.7 | 55.6 | 66.7 | 66.7 | 66.7 | 66.7 | 66.7 | 66.7 | 61.1 | 33.3 | 62.4 |
| INRC | H | 18 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 16.7 | 0.0 | 0.0 | 5.6 | 0.0 | 0.0 | 1.7 |
| NSPLib | E | 27 | 100.0 | 74.1 | 59.3 | 48.1 | 59.3 | 22.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 27.9 |
| NSPLib | M | 27 | 85.2 | 92.6 | 66.7 | 63.0 | 74.1 | 22.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 31.1 |
| NSPLib | H | 26 | 88.5 | 88.5 | 53.8 | 69.2 | 53.8 | 7.7 | 11.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 28.7 |
| JSPLib | E | 139 | 96.4 | 17.3 | 42.4 | 23.0 | 5.0 | 2.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 14.4 |
| JSPLib | M | 43 | 100.0 | 2.3 | 44.2 | 37.2 | 4.7 | 2.3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 14.7 |
| JSPLib | H | 80 | 100.0 | 0.0 | 52.5 | 27.5 | 1.2 | 7.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 14.5 |
| RCPSP-MM | E | 100 | 82.0 | 83.0 | 54.0 | 68.0 | 48.0 | 26.0 | 33.0 | 8.0 | 11.0 | 7.0 | 3.0 | 3.0 | 3.0 | 33.0 |
| RCPSP-MM | M | 100 | 57.0 | 51.0 | 8.0 | 22.0 | 7.0 | 24.0 | 7.0 | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 13.6 |
| RCPSP-MM | H | 100 | 31.0 | 15.0 | 2.0 | 1.0 | 0.0 | 21.0 | 5.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 5.8 |
| RCPSP-SM | E | 100 | 57.0 | 46.0 | 7.0 | 18.0 | 7.0 | 0.0 | 7.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 10.9 |
| RCPSP-SM | M | 100 | 23.0 | 5.0 | 0.0 | 3.0 | 0.0 | 2.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.6 |
| RCPSP-SM | H | 200 | 4.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 |
| **總計（All）** | – | **1132** | **55.9** | **29.5** | **25.0** | **24.3** | **14.3** | **12.8** | **8.9** | **4.9** | **4.9** | **4.5** | **4.3** | **3.9** | **3.7** | **15.2** |

種子變異帶（seed band）則是跨所有三個種子對彙整的 $\delta$ 分佈：

$$
B_{m,c} = \big[ \{ \delta_{m,c}^{(s, s')}(i) : i = 1, \dots, N \} \big]_{(s, s')}.
$$

我們以中位數與四分位距（interquartile range, IQR）來摘要每個種子變異帶。當 $\mathrm{median}(|\Delta\mathrm{VR}|) - \mathrm{median}(B_{m,c})$ 的 95% 自助法信賴區間（bootstrap CI）完全位於零以上時，則判定 `v1` $\to$ 該軸線的效應超越雜訊水準。全文統一採用違規率進行分析，因為多數家族的可行率觸底（floor-bound），在這些實例中無法提供種子間的區辨訊號。對於 `v3A`／`v3B`，重新設定隨機種子是重新套用相同維度的變化，因此落在雜訊範圍內的結果代表其與渲染重抽樣難以區分，而非代表毫無效應。隨機種子檢定指出某維度的效應是否超越重設種子的雜訊，但未能揭露效應分佈有多廣泛，因此我們亦報告完整的 $|\Delta\mathrm{VR}|$ 分佈，並以中位數與 IQR 加以摘要。

#### 4.4 評估指標（Metrics）

在透過極簡後處理移除無實質意義的冗餘文字、擷取生成排程並驗證所有硬性約束的可行性後，我們利用解析器與問題家族專用驗證器對模型輸出進行評分。

- **SCHEDBench-Main：** 我們的主要指標是**可行率（feasibility rate）**，即模型能產出合法排程的實例比例。我們報告整體可行率，並依排程家族、難度與表層形式變體分別報告。對於可行排程，我們進一步使用**百分比最佳化落差（percentage optimality gap）**衡量目標品質。SCHEDBench 的所有目標均為最小化問題（總完工時間、軟約束懲罰值），數值愈低愈好。對於模型目標值為 $z$、參考目標值為 $z^\star$ 的實例，落差計算為 $(z - z^\star) / z^\star \times 100$，其中 $z^\star$ 為來源基準問題庫中的已知最佳目標值。落差統計僅在可行輸出上計算，因不可行排程無法定義合法的目標值。當落差包含極端離群值時，我們亦報告中位數落差作為更穩健的摘要統計。由於落差以可行性為條件，我們謹慎限制對目標品質的推論宣稱，並仰賴可行性與以約束為核心的指標進行跨變體分析。
- **SCHEDBench-Variants：** 為評估跨表層形式變體的強健性，我們比較同一來源實例在不同渲染版本下的配對表現。由於可行性為二元指標且在困難家族上經常為零，我們報告兩項分級的逐實例指標：**覆蓋率（coverage）**與**違規率（violation rate）**。針對每個模型、實例與變體，我們擷取三個數值：產出的指派數量、該實例所需的指派數量，以及違反的硬性約束數量。覆蓋率為所產出之所需指派的比例；違規率為平均每筆產出指派所違反的硬性約束數量。由於單一指派可能同時違反多項約束，違規率無上界且僅應與覆蓋率一併解讀。為隔離個別表層形式軸線，我們使用匹配的 470 實例消融測試集，在保留底層形式化實例的同時僅變動單一渲染維度。我們依來源實例配對輸出，並計算基準渲染 `v1` 與各消融變體之間違規率與覆蓋率的逐實例變化量。我們以 $|\Delta\mathrm{VR}|$ 的中位數與四分位距來摘要違規率偏移，採用絕對變化量是因為有正負號的平均值可能會讓改善與退化互相抵銷。我們同時報告 `v1` 違規率作為能力錨點（capability anchor），以免違規率本就極高的模型僅因其在各渲染間變化不大而被誤判為強健。逐實例變化量則參照第 4.3 節定義的經驗種子變異帶進行判定。

### 5. 實驗結果與關鍵發現（Results and Key Findings）

我們的實驗結果顯示，在受測的表層形式擾動下，LLM 的排程表現對於同一底層實例之語意等價渲染並不具備完全不變性。在匹配的 470 實例消融集合上，約束重新排序對數款模型誘發了超越種子雜訊底線的逐實例變化，而主題替換與改寫變化產生的偏移則大致落在雜訊帶內。這不僅提高了基準測試的求解難度；更指出約束排列順序能作為生成排程的隱含控制變數（latent control variable），進而改變輸出結果的組成。

#### 5.1 完全變化條件下的表現（Full-Variation Performance）

在完全變化條件（v4）下，GPT-5.5 是受測模型中最強者，達到 55.9% 可行率，其次為 Gemini 3 Flash Preview（29.5%）；其餘所有模型皆低於 26%，跨模型平均僅 15.2%，顯示當啟用所有變化維度時，無論是前沿閉源模型或大型開源權重模型，皆經常無法產出完整的可行排程。不同家族與難度之間表現差異懸殊：INRC Easy 達到 97% 平均可行率，而 INRC Hard 驟降至 1.7%，RCPSP-SM Hard 則幾乎無人能解（0.3%）。JSP 展現尤為明顯的區隔，GPT-5.5 跨所有難度皆維持近乎完美的表現，而其他模型僅能解出極少數或零個實例。相較於匹配的較單純 470 實例純文字基準子集（v1），完全變化條件帶來顯著的表層形式挑戰，使平均可行率從 26.1% 降至 21.5%，其中 GPT-5.5（$84.0\% \to 61.5\%$）與 Gemini 3 Flash Preview（$52.1\% \to 37.2\%$）的跌幅尤為顯著。

#### 5.2 約束重新排序（Constraint Reordering）

在各個獨立的表層形式軸線中，約束重新排序（v2）產生了最強的高於雜訊敏感度。比較 `v1` 與 `v2`，跨模型的違規率絕對變化中位數為 0.045，共有五款模型超出隨機種子敏感度雜訊帶：Llama 4 Maverick（0.116）、Llama 3.3（0.091）、Claude Haiku（0.072）、Gemini Flash Lite（0.062）與 GPT-5.4（0.041），全數超越種子敏感度雜訊帶。此結果極具意義，因為 `v2` 僅改變了約束敘述的排列順序，而實體名稱、改寫模板、數值大小、可行解空間與最佳目標值皆完全未變。`v2` 底下的劇烈波動表明，部分模型不僅對形式化問題內容敏感，亦對約束被閱讀與遇見的先後順序高度敏感，使敘述順序成為左右最終排程結果的隱含控制變數。

#### 5.3 主題重塑（Thematic Reframing）

主題變化（v3A）在保留底層形式化實例的同時，將經典標籤替換為領域框定詞彙。它跨模型產生了微小但可量測的違規率絕對變化中位數（0.031），而帶正負號的變化中位數則維持接近零，表示領域敘事框架會使個別實例朝雙向位移，但不會系統性地提升或降低整體表現。種子敏感度分析顯示，在不同主題下重新渲染相同實例會產生相當幅度的變異，這暗示 `v3A` 屬於低幅度擾動，其效應大致與種子層級的渲染變異相當，而非特定抽樣主題所造成的偽影（artifact）。

#### 5.4 詞彙句法改寫（Lexical-Syntactic Paraphrasing）

此條件在保留形式化實例綱要結構的同時，單獨檢驗保留語意的詞彙與句法變化。它跨模型產生了 0.031 的違規率絕對變化中位數，與 `v3A` 相符，但大多數「模型－維度」配對仍停留在種子敏感度雜訊底線附近，僅 Llama 4 Maverick 被歸類為超越雜訊水準。這些結果顯示單靠改寫本身並非 SCHEDBench 中不穩定的主要來源：

重新措辭雖可能改變個別輸出，但對多數模型而言，其整體效應與替代改寫模板相當。這與約束重新排序形成鮮明對比：在後者中，完全相同的形式化約束僅因以不同順序呈現，便產生了更明確的高於雜訊位移。

**表 4：** 在 470 實例消融測試集上，條件 `v2`（約束順序洗牌）下的逐實例波動性（`v1` 純文字基準 $\leftrightarrow$ `v2` 約束洗牌）。$N^\dagger$ 計算排除無輸出（no-output）失敗案例後的配對實例數。$|\Delta\text{viol. rate}|$ 欄報告逐實例違規率的絕對變化量；`v1` 違規率作為能力錨點，因為微小的變化也可能代表模型「穩定地表現不佳」。判定結果（Beyond noise?）：`yes` 表示 95% 信賴區間嚴格 $> 0$；`no (< noise)` 表示信賴區間嚴格 $< 0$；`near` 表示信賴區間跨越 0 且下界高於種子變異帶的 $-\mathrm{IQR}$；`no` 表示效應與種子變異帶皆恆等於零（無效應、無可量測雜訊）。

| 模型（Model） | 配對數 $N^\dagger$ | `v1` 違規率中位數 | $\lvert\Delta\text{viol. rate}\rvert$ 中位數 [Q1, Q3] | $\lvert\Delta\text{coverage}\rvert$ 中位數 [Q1, Q3] | 種子變異帶 $\lvert\Delta\text{vr}\rvert$ 中位數 [Q1, Q3] | 95% CI $\Delta\mathrm{med}$ ($\text{eff}-\text{noise}$) | 超越雜訊？（Beyond noise?） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| meta-llama-4-maverick-17b-123e | 470 | 0.272 | 0.116 [0.032, 0.254] | 0.007 [0.000, 0.100] | 0.075 [0.013, 0.213] | [+0.018, +0.062] | yes |
| meta-llama-3.3-70b | 470 | 0.214 | 0.091 [0.011, 0.248] | 0.017 [0.000, 0.100] | 0.048 [0.006, 0.220] | [+0.007, +0.073] | yes |
| claude-haiku-4-5 (2025-10-01) | 470 | 0.315 | 0.072 [0.011, 0.187] | 0.000 [0.000, 0.000] | 0.045 [0.006, 0.139] | [+0.001, +0.048] | yes |
| gemini-3.1-flash-lite | 468 | 0.143 | 0.062 [0.011, 0.170] | 0.000 [0.000, 0.051] | 0.034 [0.001, 0.156] | [+0.010, +0.049] | yes |
| gpt-5.4-mini (2026-03-17) | 447 | 0.240 | 0.057 [0.007, 0.228] | 0.000 [0.000, 0.000] | 0.047 [0.009, 0.271] | [-0.024, +0.038] | near |
| claude-sonnet-4-6 | 465 | 0.132 | 0.053 [0.011, 0.136] | 0.006 [0.000, 0.147] | 0.064 [0.010, 0.164] | [-0.029, +0.008] | near |
| qwen/qwen3.5-122b (2026-02-24) | 466 | 0.080 | 0.045 [0.000, 0.156] | 0.000 [0.000, 0.000] | 0.062 [0.004, 0.219] | [-0.030, +0.011] | near |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0.045 | 0.045 [0.000, 0.188] | 0.000 [0.000, 0.000] | 0.038 [0.000, 0.190] | [-0.020, +0.031] | near |
| gpt-5.4 (2026-03-05) | 445 | 0.143 | 0.041 [0.010, 0.113] | 0.000 [0.000, 0.000] | 0.025 [0.005, 0.094] | [+0.008, +0.026] | yes |
| claude-opus-4-6 | 467 | 0.074 | 0.031 [0.006, 0.083] | 0.000 [0.000, 0.006] | 0.029 [0.006, 0.081] | [-0.003, +0.010] | near |
| qwen/qwen3.5-397b (2026-02-16) | 467 | 0.033 | 0.031 [0.000, 0.104] | 0.000 [0.000, 0.000] | 0.011 [0.000, 0.081] | [+0.000, +0.020] | near |
| gemini-3-flash-preview | 469 | 0.000 | 0.006 [0.000, 0.049] | 0.000 [0.000, 0.008] | 0.009 [0.000, 0.062] | [-0.014, +0.006] | near |
| gpt-5.5 (2026-04-23) | 470 | 0.000 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | [+0.000, +0.000] | no |
| **跨模型中位數（Median across models）** | **468** | **0.132** | **0.045** | **0.000** | — | — | — |

#### 5.5 可行性與目標品質（Feasibility and Objective Quality）

SCHEDBench 顯示「可行性」與「目標品質」是排程生成中彼此可分離的兩個維度。在可行輸出中，平均最佳化落差經常遠高於中位數落差——例如 GPT-5.5 在 `v1` 下的中位數落差為 4.3%，平均落差卻高達 747.1%——這反映出重尾（heavy-tailed）品質分佈，即多數可行排程接近最佳解，但少數實例出現極端劣解，且此現象在多款模型與實驗條件下皆成立。因此，我們將排程合法性與目標品質視為互補指標，藉此區分「產出合法排程」並不等同於「產出優質排程」。由於落差指標以可行性為先決條件、本質上取決於模型實際成功解出的實例集合，故我們同時報告兩項指標。

#### 5.6 主要發現（Main Findings）

研究結果支持以下四項主要結論：

1. **LLM 的排程行為在保留語意的渲染變化下並不完全穩定：** 在相同的形式化實例上，重新渲染會使數款模型的逐實例違規率偏移至超越隨機種子雜訊底線之上。這是 SCHEDBench 最核心的實證發現。
2. **表層形式變化誘發的實例層級改變無法單靠帶正負號的整體差異捕捉：** 帶正負號的整體效應接近零，但逐實例的絕對變化量往往相當可觀，顯示模型可能在某些實例上改善而在另一些實例上失敗。
3. **約束重新排序是唯一在部分模型上穩定產生高於雜訊敏感度的表層形式軸線：** 主題替換與句法改寫雖會引起可見的逐實例波動，但其效應大致落在渲染種子變異帶之內。
4. **單靠可行率不足以刻畫模型行為：** 領域驗證器能揭露違規細項與最佳化落差，使 SCHEDBench 得以區分無效排程、可行但低品質的排程，以及在等價表述下約束違規輪廓發生變化的排程。

總體而言，SCHEDBench 證明當前 LLM 對於同一組合排程問題的不同自然語言呈現方式並不具備穩定的不變性。最有力的證據不僅在於完全變化條件下整體表現下降，更在於表層形式變化會在實例層級重塑模型的約束滿足行為。

### 6. 結論（Conclusion）

我們提出 **SCHEDBench**，這是一個基於經典排程實例建構的自然語言組合排程基準測試。SCHEDBench 橫跨六個問題家族，並配對經求解器驗證的可行性與最佳性參考解答。在評估 13 款前沿與開源權重 LLM 後，我們發現當前模型在很大程度上仍難以勝任此項任務，且在表層形式變化下無法維持完全不變的約束滿足行為。

### 研究限制（Limitations）

SCHEDBench 評估的是直接生成排程的任務設定；我們對不變性的論斷僅限於最終行為輸出，並未將效應孤立拆解至中間建模階段。附錄中亦報告了提示模型輸出求解器程式碼的有限度探索實驗；在該設定及其他生成範式（包含中間形式化表示的評估）上更深入的探討留待未來研究。此外，本基準測試採用基於模板的生成管線建構；此設計雖提供了強大的實驗控制力，卻也產生較為規律的語言形式。未來透過納入更廣泛的人工撰寫措辭與其他自然語言渲染方式擴充 SCHEDBench，可進一步提升其生態效度（ecological validity）。我們是在預設推論設定搭配貪婪解碼下評估模型，延伸推理模式（extended-reasoning modes）或可進一步提升渲染不變性，惟此點並非本論文結論的核心限制——因實測結果已顯示在最強模型群中該敏感度本就最低，至於延伸推理是否能進一步削弱此敏感度則留待未來研究探討。

### 參考文獻（References）

- Henrik Abgaryan, Tristan Cazenave, and Ararat Harutyunyan. 2025. Starjob: Dataset for LLM-Driven Job Shop Scheduling. arXiv preprint arXiv:2503.01877.
- Joseph Adams, Egon Balas, and Daniel Zawack. 1988. The shifting bottleneck procedure for job shop scheduling. Management Science, 34(3):391–401.
- David Applegate and William Cook. 1991. A computational study of the job-shop scheduling problem. ORSA Journal on Computing, 3(2):149–156.
- Alex Bonutti, Fabio De Cesco, Luca Di Gaspero, and Andrea Schaerf. 2012. Benchmarking curriculum-based course timetabling: formulations, data formats, instances, validation, visualization, and results. Annals of Operations Research, 194(1):59–70.
- Samuel R. Bowman, Gabor Angeli, Christopher Potts, and Christopher D. Manning. 2015. A large annotated corpus for learning natural language inference. In Proceedings of the 2015 Conference on Empirical Methods in Natural Language Processing, pages 632–642, Lisbon, Portugal. Association for Computational Linguistics.
- Mark Chen, Jerry Tworek, Heewoo Jun, Qiming Yuan, Henrique Ponde de Oliveira Pinto, Jared Kaplan, Harri Edwards, Yuri Burda, Nicholas Joseph, Greg Brockman, Alex Ray, Raul Puri, Gretchen Krueger, Michael Petrov, Heidy Khlaaf, Girish Sastry, Pamela Mishkin, Brooke Chan, Scott Gray, and 39 others. 2021. Evaluating Large Language Models Trained on Code. arXiv preprint. arXiv:2107.03374.
- Yitian Chen, Jingfan Xia, Siyu Shao, DongDong Ge, and Yinyu Ye. 2025. Solver-informed RL: Grounding large language models for authentic optimization modeling. In Advances in Neural Information Processing Systems, volume 38.
- Zheng Chu, Jingchang Chen, Qianglong Chen, Weijiang Yu, Haotian Wang, Ming Liu, and Bing Qin. 2024. TimeBench: A comprehensive evaluation of temporal reasoning abilities in large language models. In Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), pages 1204–1228, Bangkok, Thailand. Association for Computational Linguistics.
- Giacomo Da Col and Erich C. Teppan. 2022. Industrial-size job shop scheduling with constraint programming. Operations Research Perspectives, 9:100249.
- Ebru Demirkol, Sanjay Mehta, and Reha Uzsoy. 1998. Benchmarks for shop scheduling problems. European Journal of Operational Research, 109(1):137–141.
- Luca Di Gaspero, Barry McCollum, and Andrea Schaerf. 2007. The Second International Timetabling Competition (ITC-2007): Curriculum-based course timetabling (track 3). Technical Report QUB/IEEE/Tech/ITC2007/CurriculumCTT/v1.0/1, Queen’s University Belfast, School of Electronics, Electrical Engineering and Computer Science.
- Zifeng Ding, Sikuan Yan, Moy Yuan, Xianglong Hu, Fangru Lin, and Andreas Vlachos. 2025. TCP: a benchmark for temporal constraint-based planning. In Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing, pages 22452–22475, Suzhou, China. Association for Computational Linguistics.
- Bahare Fatemi, Seyed Mehran Kazemi, Anton Tsitsulin, Karishma Malkan, Jinyeong Yim, John Palowitch, Sungyong Seo, Jonathan Halcrow, and Bryan Perozzi. 2025. Test of Time: A benchmark for evaluating LLMs on temporal reasoning. In International Conference on Learning Representations.
- H. Fisher and G. L. Thompson. 1963. Probabilistic learning combinations of local job-shop scheduling rules. In J. F. Muth and G. L. Thompson, editors, Industrial Scheduling, pages 225–251. Prentice Hall, Englewood Cliffs, NJ.
- Simeng Han, Hailey Schoelkopf, Yilun Zhao, Zhenting Qi, Martin Riddell, Wenfei Zhou, James Coady, David Peng, Yujie Qiao, Luke Benson, Lucy Sun, Alexander Wardle-Solano, Hannah Szabó, Ekaterina Zubova, Matthew Burtell, Jonathan Fan, Yixin Liu, Brian Wong, Malcolm Sailor, and 16 others. 2024. FOLIO: Natural Language Reasoning with First-Order Logic. In Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing, pages 22017–22031, Miami, Florida, USA. Association for Computational Linguistics.
- Jin-Kao Hao and Una Benlic. 2011. Lower bounds for the ITC-2007 curriculum-based course timetabling problem. European Journal of Operational Research, 212(3):464–472.
- Stefaan Haspeslagh, Patrick De Causmaecker, Andrea Schaerf, and Martin Stølevik. 2014. The First International Nurse Rostering Competition 2010. Annals of Operations Research, 218(1):221–236.
- Xuhan Huang, Qingning Shen, Yan Hu, Anningzhe Gao, and Benyou Wang. 2025. LLMs for Mathematical Modeling: Towards Bridging the Gap between Natural and Mathematical Languages. In Findings of the Association for Computational Linguistics: NAACL 2025. Association for Computational Linguistics.
- Raj Jain and Marc Wetter. 2025. R-ConstraintBench: Evaluating LLMs on NP-Complete Scheduling. arXiv preprint. arXiv:2508.15204.
- Xia Jiang, Jing Chen, Cong Zhang, Jie Gao, Chengpeng Hu, Chenhao Zhang, Yaoxin Wu, and Yingqian Zhang. 2026. Reasoning in a Combinatorial and Constrained World: Benchmarking LLMs on Natural-Language Combinatorial Optimization. arXiv preprint. arXiv:2602.02188.
- Rainer Kolisch and Arno Sprecher. 1997. PSPLIB - A project scheduling problem library. European Journal of Operational Research, 96(1):205–216.
- S. Lawrence. 1984. Resource constrained project scheduling: An experimental investigation of heuristic scheduling techniques. Technical report, Graduate School of Industrial Administration, Carnegie-Mellon University, Pittsburgh, PA.
- Bill Yuchen Lin, Ronan Le Bras, Kyle Richardson, Ashish Sabharwal, Radha Poovendran, Peter Clark, and Yejin Choi. 2025. ZebraLogic: On the scaling limits of LLMs for logical reasoning. In Proceedings of the 42nd International Conference on Machine Learning, volume 267, pages 37889–37905. JMLR.org.
- R. Thomas McCoy, Ellie Pavlick, and Tal Linzen. 2019. Right for the Wrong Reasons: Diagnosing Syntactic Heuristics in Natural Language Inference. In Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics, pages 3428–3448, Florence, Italy. Association for Computational Linguistics.
- Rindranirina Ramamonjison, Timothy Yu, Raymond Li, Haley Li, Giuseppe Carenini, Bissan Ghaddar, Shiqi He, Mahdi Mostajabdaveh, Amin Banitalebi-Dehkordi, Zirui Zhou, and Yong Zhang. 2022. NL4Opt competition: Formulating optimization problems based on their natural language descriptions. In Proceedings of the NeurIPS 2022 Competitions Track, volume 220 of Proceedings of Machine Learning Research, pages 189–203. PMLR.
- Marco Tulio Ribeiro, Tongshuang Wu, Carlos Guestrin, and Sameer Singh. 2020. Beyond Accuracy: Behavioral Testing of NLP Models with CheckList. In Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics, pages 4902–4912, Online. Association for Computational Linguistics.
- Melanie Sclar, Yejin Choi, Yulia Tsvetkov, and Alane Suhr. 2024. Quantifying Language Models’ Sensitivity to Spurious Features in Prompt Design or: How I learned to start worrying about prompt formatting. In International Conference on Learning Representations.
- Weichun Shi, Minghao Liu, Wanting Zhang, Langchen Shi, Fuqi Jia, Feifei Ma, and Jian Zhang. 2025. ConstraintLLM: A Neuro-Symbolic Framework for Industrial-Level Constraint Programming. In Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing, Suzhou, China. Association for Computational Linguistics.
- Koustuv Sinha, Prasanna Parthasarathi, Joelle Pineau, and Adina Williams. 2021. UnNatural Language Inference. In Proceedings of the 59th Annual Meeting of the Association for Computational Linguistics and the 11th International Joint Conference on Natural Language Processing (Volume 1: Long Papers), pages 7329–7346, Online. Association for Computational Linguistics.
- Robert H. Storer, S. David Wu, and Renzo Vaccari. 1992. New search spaces for sequencing problems with application to job shop scheduling. Management Science, 38(10):1495–1509.
- Éric Taillard. 1993. Benchmarks for basic scheduling problems. European Journal of Operational Research, 64(2):278–285.
- Alon Talmor, Jonathan Herzig, Nicholas Lourie, and Jonathan Berant. 2019. CommonsenseQA: A question answering challenge targeting commonsense knowledge. In Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers), pages 4149–4158, Minneapolis, Minnesota. Association for Computational Linguistics.
- Joseph Tso, Preston Schmittou, Quan Huynh, and Jibran Hutchins. 2026. ConstraintBench: Benchmarking LLM Constraint Reasoning on Direct Optimization. arXiv preprint. arXiv:2602.22465.
- Karthik Valmeekam, Matthew Marquez, Alberto Olmo, Sarath Sreedharan, and Subbarao Kambhampati. 2023. PlanBench: An extensible benchmark for evaluating large language models on planning and reasoning about change. In Advances in Neural Information Processing Systems, volume 36.

- Mario Vanhoucke and Broos Maenhout. 2007. NSPLib: A nurse scheduling problem library: A tool to evaluate (meta-)heuristic procedures. In Sally Brailsford and Paul Harper, editors, Operational Research for Health Policy: Making Better Decisions, pages 151–165. Peter Lang, Bern, Switzerland.
- Mario Vanhoucke and Broos Maenhout. 2009. On the characterization and generation of nurse scheduling problem instances. European Journal of Operational Research, 196(2):457–467.
- Takeshi Yamada and Ryohei Nakano. 1992. A genetic algorithm applicable to large-scale job-shop problems. In Parallel Problem Solving from Nature 2, pages 281–290.
- Zhicheng Yang, Yiwei Wang, Yinya Huang, Zhijiang Guo, Wei Shi, Xiongwei Han, Liang Feng, Linqi Song, Xiaodan Liang, and Jing Tang. 2025. OptiBench Meets ReSocratic: Measure and Improve LLMs for Optimization Modeling. In The Thirteenth International Conference on Learning Representations.
- Huaixiu Steven Zheng, Swaroop Mishra, Hugh Zhang, Xinyun Chen, Minmin Chen, Azade Nova, Le Hou, Heng-Tze Cheng, Quoc V. Le, Ed H. Chi, and Denny Zhou. 2024. NATURAL PLAN: Benchmarking LLMs on Natural Language Planning. arXiv preprint. arXiv:2406.04520.

### 附錄 A：基準建構細節（Benchmark Construction Details）

我們於 [https://github.com/SCHEDBench/SCHEDBench_Datagen](https://github.com/SCHEDBench/SCHEDBench_Datagen) 提供基準生成管線所有部分的程式碼，並於 [https://huggingface.co/datasets/SCHEDBench/SCHEDBench](https://huggingface.co/datasets/SCHEDBench/SCHEDBench) 提供表 3 所使用的完整 1,132 個實例 `SCHEDBench` 評估集。

#### A.1 實例家族與選取準則（Instance Families and Selection Criteria）

表 5 彙整了每個問題家族的來源、數量、選取方法與規模範圍。

- **JSPLib：** 我們從九個 JSPLib 子家族進行抽樣，括號內為各家族提供的實例數 $(N)$：`abz` (5)（Adams et al., 1988）、`dmu` (80)（Demirkol et al., 1998）、`ft` (3)（Fisher and Thompson, 1963）、`la` (40)（Lawrence, 1984）、`orb` (10)（Applegate and Cook, 1991）、`swv` (20)（Storer et al., 1992）、`ta` (70)（Taillard, 1993）、`tai` (30)（Da Col and Teppan, 2022）與 `yn` (4)（Yamada and Nakano, 1992）。完整編譯的 JSPLib 實例與已知最佳解（BKS）取自：[https://scheduleopt.github.io/benchmarks/jsplib/#jobshop-benchmark-instances](https://scheduleopt.github.io/benchmarks/jsplib/#jobshop-benchmark-instances)。
- **RCPSP-SM：** 我們依檔名字母數字排序，在每個規模等級（`j30`、`j60`、`j90`、`j120`）選取前 100 個實例。RCPSP-SM 實例與 BKS 取自：[https://www.om-db.wi.tum.de/psplib/data.php](https://www.om-db.wi.tum.de/psplib/data.php)。
- **RCPSP-MM：** 依相同的字母數字排序選取規則，橫跨三個規模等級（`j10`、`j20`、`j30`）各選取 100 個實例，共計 300 個實例。RCPSP-MM 實例與 BKS 取自：[https://www.om-db.wi.tum.de/psplib/data.php](https://www.om-db.wi.tum.de/psplib/data.php)。
- **ITC：** 窮舉納入 ITC-2007 Track 3 的全部 21 個實例（`comp01`–`comp21`）。ITC 實例與 BKS 取自：[https://github.com/Docheinstein/itc2007-cct/tree/master/datasets](https://github.com/Docheinstein/itc2007-cct/tree/master/datasets)，其餘解答參考自（Hao and Benlic, 2011）。
- **INRC：** 完整的 69 個實例 INRC-I 語料庫劃分為 33 個短週期（sprint）、18 個中週期（medium）與 18 個長週期（long）子問題。INRC 實例與 BKS 取自：[https://benchmark.gent.cs.kuleuven.be/nrp/](https://benchmark.gent.cs.kuleuven.be/nrp/)。
- **NSPLib：** 我們將實例 `n25_1`–`n25_10` 與評估情境 1–8 進行交叉組合，產出 80 個具備固定結構（25 名護理師、4 種班別、7 天排班期）且約束密度各異的實例。NSPLib 實例與 BKS 取自：[https://www.projectmanagement.ugent.be/research/personnel_scheduling/nsp](https://www.projectmanagement.ugent.be/research/personnel_scheduling/nsp)。

#### A.2 難度選取（Difficulty Selection）

難度分級（Easy、Medium、Hard）是在每個家族內部獨立指派的，反映領域內部的相對複雜度；不同家族之間不可直接跨家族比較。

- **JSPLib：** 難度繼承自 JSPLib 元文件（meta-documentation），依據經驗求解器難度以及已知最佳上界與已證明下界之間的接近程度來劃分。
- **RCPSP（單模式與多模式）：** 難度直接對應實例規模等級。對於 RCPSP-SM：簡單（`j30`）、中等（`j60`）、困難（`j90` 與 `j120`）；對於 RCPSP-MM：簡單（`j10`）、中等（`j20`）、困難（`j30`）。
- **INRC：** 難度繼承自經典來源：短週期 `sprint`（簡單）、`medium`（中等）與長週期 `long`（困難）。
- **ITC 與 NSPLib：** 由於缺乏標準化的規模分區，難度分級是透過將每個家族內的所有實例依其經典 BKS 目標值排序，再切分為三個等規模的百分位數區間來推導。

**表 5：** SCHEDBench 中的經典排程來源家族、抽樣準則與實例維度。

| 問題類型（Problem Type） | 來源儲存庫（Source Repository） | 數量（Count） | 選取策略（Selection Strategy） | 結構維度／規模範圍（Structural Dimensions / Size Range） |
| :--- | :--- | :---: | :--- | :--- |
| JSP | JSPLib | 262 | 經典子集（Canonical Subset） | $6 \times 6$ 至 $100 \times 100$（工件 $\times$ 機台） |
| RCPSP-SM | PSPLib | 400 | 字母順序子集（Alphabetic Subset） | 32–122 項活動，4 種可再生資源 |
| RCPSP-MM | PSPLib | 300 | 字母順序子集（Alphabetic Subset） | 12–32 項活動，混合多模式資源 |
| Timetabling | ITC-2007 Track 3 | 21 | 窮舉普查（Exhaustive Census） | 30–131 門課程，5–20 間教室 |
| Nurse Rostering | INRC-I | 69 | 窮舉普查（Exhaustive Census） | 10–50 名員工，28 天排班期 |
| Nurse Rostering | NSPLib (N25) | 80 | 字母順序子集（Alphabetic Subset） | 25 名護理師，4 種班別，7 天排班期 |

#### A.3 語句生成模板（Verbalization Templates）

一個設定隨機種子的偽隨機函式會為每個約束條目選取一種模板變體，此過程獨立於實體映射與約束排序之外。表 7 展示了涵蓋所有約束類別之每個家族的三個代表性範例；表 6 則彙整了各領域的模板庫總覆蓋數。

**表 6：** 依領域劃分的模板庫覆蓋範圍（含類別子類型）。

| 家族（Family） | 約束類別數（Constraint Categories） | 每類別模板數（Templates per Category） |
| :--- | :---: | :---: |
| JSPLib | 3 | 6 |
| RCPSP-SM | 8 | 5–21 |
| RCPSP-MM | 10 | 5–12 |
| ITC | 7 | 4–8 |
| INRC | 21 | 4–7 |
| NSPLib | 15 | 4–5 |

#### A.4 實體詞彙庫與領域清單（Entity Lexicons and Domain Lists）

每個實例透過設定隨機種子的雜湊函式映射至一個獨特的語意主題，其指派獨立於模板選擇與約束排序。針對較大規模的 RCPSP 實例，實體名稱會附加規模修飾詞；INRC 班別標籤會確定性地映射至主題別名；NSPLib 則採用經典班別標記搭配領域特定的休假變體。表 8 彙整了主題指派與詞池大小。

#### A.5 受控變化維度（Controlled Variation Axes）

每條生成路徑皆綁定至一個獨立的隨機種子（基準測試標準採用種子 42）；所有三個軸線皆可獨立停用，以產出第 4 節中的各項消融實驗條件。以下範例以 `ft06` 作為參考實例：

- **模板實現（Template Realization）：**
  - **Seed A：** 「製造配置規定 6 個批次必須在 6 個不同的工作站上進行處理……」（*"The manufacturing layout specifies that 6 batches must be processed across 6 distinct workstations..."*）
  - **Seed B：** 「製造車間的分析顯示共有 6 個批次的工作量需要分配至 6 座工作站……」（*"An analysis of the manufacturing floor indicates a workload of 6 batches requiring allocation on 6 workstations..."*）
- **領域主題（Thematic Domain）：**
  - **製造業（Manufacturing）：** 「批次 Trenton 必須佔用南側噴漆室（South Paint Booth）3 個時間單位……」（*"Batch Trenton must occupy the South Paint Booth for a period of 3 time units..."*）
  - **物流業（Logistics）：** 「貨件 Bayside 必須佔用本地貨運車道（Local Freight Lane）3 個時間單位……」（*"Shipment Bayside must occupy the Local Freight Lane for a period of 3 time units..."*）
- **約束序列（Constraint Sequence）：**
  - **排列 X：** [Batch Trenton 陳述] 先於 [Batch Sunnyvale 陳述]……
  - **排列 Y：** [Batch Sunnyvale 陳述] 先於 [Batch Trenton 陳述]……
  - 對於 `ft06`，工件順序排列可產生 $6! = 720$ 種不同的提示詞排序。

#### A.6 忠實度審核（Faithfulness Audit）

兩位專家標註員獨立驗證了橫跨全部六個家族與三個難度等級的 100 個分層抽樣實例，將每份自然語言化提示詞逐一對照其經典來源紀錄，檢查數值工期、前置關係、資源約束與問題條件。任何歧異均透過共同對帳解決。經審核的樣本達成零語意錯誤，證實了生成管線的忠實度。

#### A.7 已知最佳解來源文件（BKS Source Documentation）

我們使用 OR-Tools CP-SAT 重新執行所有實例以驗證參考 BKS 邊界；在撰寫本文時，沒有任何本地端求解結果找到優於經典 BKS 的目標值。自動化驗證採用 OR-Tools CP-SAT (v9.15.6755) 搭配 8 個平行工作執行緒，並依家族設定實際時鐘超時上限（wall-clock timeouts）：JSPLib、RCPSP-SM、RCPSP-MM 與 NSPLib 為 10 秒；ITC 與 INRC 為 20 秒。若求解器未能在超時內傳回可行性判定，則保留其既有 BKS 數值並維持在評估資料集中。

#### A.8 產物授權條款（Artifact Licenses）

用於建構 SCHEDBench 的數個經典基準測試套件（包含 PSPLib、JSPLib、ITC-2007、INRC-I 與 NSPLib）並未明確指定現代化的再散布授權條款。這在為公開學術研究而發布的歷史悠久作業研究基準測試中相當常見。為尊重原始出處，我們不直接再散布經典來源矩陣資料；使用者可改由附錄 A 前述的公開儲存庫取得原始資料。

SCHEDBench 保留了這些基準測試套件以研究為導向的原始使用脈絡。本計畫釋出的產物僅包含用於語言模型評估與可重現性研究的自然語言衍生渲染版本。生成管線以 MIT License 釋出，而衍生基準資料集則以 CC BY 4.0 釋出，以支持透明的重複使用與可重現性。據我們所知，這些釋出內容及其預期研究用途皆與原始基準來源所附帶的公開研究使用條件相容。

**表 7：** 橫跨所有六個基準測試家族與約束類型的代表性模板範例。

| 家族（Family） | 約束類型（Constraint Type） | 模板範例（Template Example） |
| :--- | :--- | :--- |
| JSPLib | 逐操作約束（Per-Operation, Var. A） | `{job_name} operation {op_id} must run on {machine_name} for {duration_text}.` |
| JSPLib | 逐操作約束（Per-Operation, Var. B） | `For {item_label} {job_id}, operation {op_id} occupies {location_label} {machine_id} for {duration_int} time units.` |
| JSPLib | 逐操作約束（Per-Operation, Var. C） | `Operation {op_id} of job {job_id} requires machine {machine_id} for {duration_int} time units.` |
| RCPSP-SM | 資源容量（Resource Capacity） | `{resource} has an operational capacity of {capacity_int} units.` |
| RCPSP-SM | 活動配置（Activity Profile） | `{activity} requires a span of {duration_phrase} and consumes {demand_text} uniformly.` |
| RCPSP-SM | 前置關係（Precedence Relation） | `{predecessor} must completely finish before {successor} is allowed to commence.` |
| RCPSP-MM | 模式選擇（Mode Selection） | `Activity {activity} must be locked into exactly one processing mode.` |
| RCPSP-MM | 模式定義（Mode Definition） | `Under mode {mode}, {activity} runs for {duration_phrase}, requiring {renewable_clause}...` |
| RCPSP-MM | 前置關係（Precedence Relation） | `{successor} is restricted from starting until {predecessor} has concluded.` |
| ITC | 課程規範（Course Specification） | `{activity} is taught by {worker}, spans {sessions} sessions, and caps at {capacity}.` |
| ITC | 課綱衝突（Curriculum Conflict） | `Curriculum {crew} links {course_list}; no elements may overlap temporally.` |
| ITC | 可用性（Availability） | `{activity} is unavailable for scheduling on Day {day}, Period {period}.` |
| INRC | 合約政策（Contractual Policy） | `No {worker_label} may exceed a working block of {value} consecutive days.` |
| INRC | 需求覆蓋（Demand Coverage） | `For each {day_of_week}, a minimum of {worker_count} personnel must be active.` |
| INRC | 排班請求（Staffing Request） | `{worker_name} has submitted a preference against assignment to {shift_ref}...` |
| NSPLib | 目標覆蓋（Target Coverage） | `On day {day}, exactly {required_count} staff member(s) must cover the shift.` |
| NSPLib | 偏好成本（Preference Costing） | `Assigning {worker_name} to {shift}... incurs a preference cost of {cost}.` |
| NSPLib | 連續上限（Consecutive Limits） | `Any continuous working stretch for a {worker_label} must fall within a window...` |

### 附錄 B：模型與推論組態（Model and Inference Configuration）

#### B.1 可重現性（Reproducibility）

- **模型與算力（Models and Compute, C1）：** 所有模型皆透過供應商託管的推論 API 存取。推論作業在純 CPU 機器上平行執行，每款模型由六個工作行程（worker processes）負責評估，每個行程最多同時發出九個並發 API 請求。受評模型涵蓋 OpenAI、Anthropic、Google、Qwen 3.5 與 Meta 等家族；開源權重模型的參數規模如名稱所示，閉源模型規模則未公開。整個評估共消耗約 4.9 億（490M）輸入 tokens 與 9.2 億（920M）輸出 tokens（合計約 14 億 tokens）。依據 2026 年 4 月 23 日公開的隨需（on-demand）API 定價與上述總 token 用量估算，評估 SCHEDBench 的總推論成本約為 **\$2,371**：其中 OpenAI 模型為 \$1,271、Anthropic 模型為 \$971、Qwen 模型為 \$64、Google Gemini 模型為 \$36、Meta Llama 模型為 \$29（以實際測試計；須注意開源模型成本會因部署基礎設施與相關營運費用而異）。
- **實驗設定（Setup, C2）：** 所有模型均在預設設定下採用零樣本（zero-shot）搭配貪婪解碼（`temperature = 0`）進行評估。未進行任何超參數搜尋或模型篩選；每次查詢的上下文中位數約為 13.8k tokens。
- **結果報告（Reporting, C3）：** 每個「模型－實例」配對評估一次；貪婪解碼使執行結果具有確定性。變異性透過隨機種子敏感度消融實驗（第 4.3 節）與自助法 95% 信賴區間加以評估。
- **軟體環境（Software, C4）：** 可行性採用 OR-Tools CP-SAT (v9.15.6755) 進行驗證；參考目標值取自來源基準測試庫的已知最佳解。程式碼與資料集皆已公開釋出。
- **推論 API（Inference APIs）：**
  - Claude：Claude API
  - GPT：OpenAI API
  - Gemini：Gemini API
  - Llama：Amazon Bedrock Runtime API
  - Qwen：Alibaba Cloud Model Studio / DashScope API

#### B.2 系統提示詞（System Prompts）

所有模型與實例皆套用單一統一的系統提示詞（System Prompt）：

```text
你正在完成一項自動化基準測試。使用者訊息包含一個排程問題與一個精確的輸出格式。請直接從第一行排程開始你的回應，並僅依該格式輸出排程——不要輸出任何其他內容：不要前言、不要解釋、不要推理過程、不要 Markdown 格式（不要粗體、不要行內程式碼、不要三個反引號程式碼區塊）、不要 XML 標籤（如 <schedule> 或 <answer>）、不要工具標籤、不要 Python 程式碼。請勿呼叫任何工具、請勿叫用外部求解器，也請勿生成待執行的程式碼——請僅憑你自身的推理自行求解問題。你的回應將直接送入解析器；任何多餘字元都會導致該回應被捨棄。
```

使用者訊息會附加一段依問題家族客製的「回應格式（Response Format）」段落，用以固定各領域的輸出語法。以下列出六個問題家族的格式標頭；完整規則清單收錄於公開程式碼庫（`src/domains/<family>/assets/prompt_text.txt`）：

- **JSPLib (JSP)**：
```text
Response Format:
<ItemName> step 1: start=<integer>
<ItemName> step 2: start=<integer>
...
Example: "Shipment Madison step 1: start=0"
```

- **RCPSP-SM**：
```text
Response Format:
<ActivityName>: <integer>
Example: "Project Kickoff: 0"
```

- **RCPSP-MM**：
```text
Response Format:
<ActivityName>: start=<integer>, mode=<integer>
Example: "Methods Audit: start=11, mode=1"
```

- **NSPLib**：
```text
Response Format:
<WorkerIdentifier>|<Day>|<ShiftId>
Example: "Ari|1|service slot 1"
```

- **INRC**：
```text
Response Format:
ASSIGNMENTS=<count>
<DAY_OF_MONTH>,<EmployeeName>,<ShiftTypeName>;
Example: "1,Teresa,Control Room Day;"
```

- **ITC**：
```text
Response Format:
<ActivityName>|<LocationName>|<Day>|<Day_Period>
Example: "Mathematics 101|Room A|0|3"
```

#### B.3 模型識別碼（Model Identifiers）

每次請求所使用的 API 模型字串依供應商分組列示如下：

- **OpenAI：** `gpt-5.4-mini-2026-03-17`、`gpt-5.4-2026-03-05`、`gpt-5.5-2026-04-23`。
- **Anthropic：** `claude-haiku-4-5-20251001`、`claude-sonnet-4-6`、`claude-opus-4-6`。
- **Google Gemini：** `gemini-3-flash-preview`、`gemini-3.1-flash-lite`。
- **Qwen：** `qwen/qwen3.5-397b-a17b-20260216`、`qwen/qwen3.5-122b-a10b-20260224`、`qwen/qwen3.5-27b-20260224`。
- **Meta Llama：** `meta.llama4-maverick-17b-instruct-v1:0`、`meta.llama3-3-70b-instruct-v1:0`。

**關於 Anthropic ID 的說明：** 針對 4.6 世代模型，不帶日期的識別碼（`claude-sonnet-4-6`、`claude-opus-4-6`）為固定快照（pinned snapshots），對應至單一固定權重集合，並非滾動更新的常青別名（evergreen aliases）；新版本將以新的 ID 發布。

**表 8：** 各問題家族的主題領域指派與實體詞彙池規模。

| 家族（Family） | 指派的主題領域（Assigned Thematic Domains） | 工件／任務詞池（Job/Task Pool） | 資產／資源詞池（Asset/Resource Pool） |
| :--- | :--- | :--- | :--- |
| JSPLib | 製造業、物流業、電影製作等（10 個領域） | 100 個名稱 | 每個主題 100 個 |
| RCPSP-SM | 工作流程、軟體開發、營建工程、研究專案 | 60 個名稱 | 修飾詞擴增（Modifier-augmented） |
| RCPSP-MM | 工作流程、軟體開發、營建工程、研究專案 | 36 個名稱 | 分段詞池（Segmented pools） |
| ITC | 電影沖印開發、遊戲工作室、顧問諮詢、實驗室營運、航班排班 | 依主題定義任務 | 依主題定義教室空間 |
| INRC | 企業安全、商業零售 | 60 個名稱 | 班別別名（Shift aliases） |
| NSPLib | 倉儲管理、旅宿服務、診所營運、機場地勤、零售門市 | 40 個名稱 | 靜態標籤（Static labels） |

**表 9：** 各模型在 SCHEDBench `v1`（純文字基準）變體上的結果（純文字基準線渲染，採用經典實體名稱且不重新排序約束）。表內列出整體及各排程家族的可行率；平均與中位數百分比最佳化落差僅針對可行輸出計算（$(z - z^\star) / z^\star \times 100$）。可行率愈高愈好；落差愈低愈好。欄標下方列出各家族實例數 $n_d$；總計 $n = 470$。

| 模型（Model） | 整體可行率（Feas. %） | ITC ($n_d=21$) | INRC ($n_d=69$) | NSPLib ($n_d=80$) | JSPLib ($n_d=100$) | RCPSP-MM ($n_d=100$) | RCPSP-SM ($n_d=100$) | 可行解落差平均值 Mean (%) | 可行解落差中位數 Median (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gpt-5.5 (2026-04-23) | 84.0 | 4.8 | 65.2 | 100.0 | 98.0 | 89.0 | 82.0 | 747.1 | 4.3 |
| gemini-3-flash-preview | 52.1 | 0.0 | 65.2 | 85.0 | 11.0 | 91.0 | 30.0 | 95.1 | 18.2 |
| qwen/qwen3.5-27b (2026-02-24) | 39.8 | 0.0 | 65.2 | 77.5 | 42.0 | 29.0 | 9.0 | 311.2 | 12.5 |
| qwen/qwen3.5-397b (2026-02-16) | 38.7 | 0.0 | 65.2 | 72.5 | 30.0 | 39.0 | 10.0 | 243.2 | 8.3 |
| qwen/qwen3.5-122b (2026-02-24) | 28.9 | 0.0 | 62.3 | 65.0 | 3.0 | 30.0 | 8.0 | 254.4 | 8.7 |
| claude-opus-4-6 | 18.3 | 0.0 | 62.3 | 10.0 | 0.0 | 24.0 | 11.0 | 197.6 | 56.2 |
| claude-sonnet-4-6 | 18.1 | 0.0 | 65.2 | 30.0 | 0.0 | 15.0 | 1.0 | 600.5 | 100.0 |
| gpt-5.4 (2026-03-05) | 11.5 | 0.0 | 55.1 | 0.0 | 0.0 | 9.0 | 7.0 | 893.1 | 227.5 |
| gemini-3.1-flash-lite | 10.2 | 0.0 | 65.2 | 0.0 | 0.0 | 1.0 | 2.0 | 984.6 | 539.1 |
| meta-llama-3.3-70b | 10.0 | 0.0 | 65.2 | 0.0 | 0.0 | 2.0 | 0.0 | 1500.8 | 979.7 |
| gpt-5.4-mini (2026-03-17) | 9.8 | 0.0 | 65.2 | 0.0 | 0.0 | 1.0 | 0.0 | 1317.3 | 594.0 |
| claude-haiku-4-5 (2025-10-01) | 9.6 | 0.0 | 65.2 | 0.0 | 0.0 | 0.0 | 0.0 | 1550.4 | 616.3 |
| meta-llama-4-maverick-17b-123e | 8.5 | 0.0 | 58.0 | 0.0 | 0.0 | 0.0 | 0.0 | 969.9 | 437.5 |
| **跨模型平均（Average across models）** | **26.1** | **0.4** | **63.4** | **33.8** | **14.2** | **25.4** | **12.3** | **743.5** | **277.1** |

**表 10：** 各模型在 SCHEDBench `v4`（完全變化）變體上的結果（同時啟用全部三個表層形式維度：主題化實體名稱、改寫模板與約束重排）。表內列出整體及各排程家族的可行率；平均與中位數百分比最佳化落差僅針對可行輸出計算（$(z - z^\star) / z^\star \times 100$）。可行率愈高愈好；落差愈低愈好。欄標下方列出各家族實例數 $n_d$；總計 $n = 1132$。

| 模型（Model） | 整體可行率（Feas. %） | ITC ($n_d=21$) | INRC ($n_d=69$) | NSPLib ($n_d=80$) | JSPLib ($n_d=262$) | RCPSP-MM ($n_d=300$) | RCPSP-SM ($n_d=400$) | 可行解落差平均值 Mean (%) | 可行解落差中位數 Median (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gpt-5.5 (2026-04-23) | 55.9 | 4.8 | 63.8 | 91.2 | 98.1 | 56.7 | 22.0 | 740.6 | 10.5 |
| gemini-3-flash-preview | 29.5 | 0.0 | 59.4 | 85.0 | 9.5 | 49.7 | 12.8 | 118.3 | 19.0 |
| qwen/qwen3.5-27b (2026-02-24) | 25.0 | 0.0 | 63.8 | 60.0 | 45.8 | 21.3 | 1.8 | 444.5 | 216.0 |
| qwen/qwen3.5-397b (2026-02-16) | 24.3 | 0.0 | 65.2 | 60.0 | 26.7 | 30.3 | 5.2 | 288.6 | 8.0 |
| qwen/qwen3.5-122b (2026-02-24) | 14.3 | 0.0 | 58.0 | 62.5 | 3.8 | 18.3 | 1.8 | 280.2 | 7.5 |
| claude-sonnet-4-6 | 12.8 | 9.5 | 65.2 | 17.5 | 4.2 | 23.7 | 0.5 | 448.1 | 36.7 |
| claude-opus-4-6 | 8.9 | 0.0 | 65.2 | 3.8 | 0.0 | 15.0 | 2.0 | 351.9 | 92.3 |
| claude-haiku-4-5 (2025-10-01) | 4.9 | 0.0 | 69.6 | 0.0 | 0.0 | 2.7 | 0.0 | 1187.0 | 504.3 |
| meta-llama-3.3-70b | 4.9 | 0.0 | 63.8 | 0.0 | 0.0 | 4.0 | 0.0 | 1202.0 | 389.3 |
| meta-llama-4-maverick-17b-123e | 4.5 | 0.0 | 63.8 | 0.0 | 0.0 | 2.3 | 0.0 | 1207.8 | 600.0 |
| gpt-5.4-mini (2026-03-17) | 4.3 | 0.0 | 66.7 | 0.0 | 0.0 | 1.0 | 0.0 | 1371.7 | 634.0 |
| gemini-3.1-flash-lite | 3.9 | 0.0 | 59.4 | 0.0 | 0.0 | 1.0 | 0.0 | 1225.4 | 558.1 |
| gpt-5.4 (2026-03-05) | 3.7 | 0.0 | 56.5 | 0.0 | 0.0 | 1.0 | 0.0 | 1234.7 | 397.7 |
| **跨模型平均（Average across models）** | **15.2** | **1.1** | **63.1** | **29.2** | **14.5** | **17.5** | **3.5** | **777.0** | **267.2** |

**表 11：** 各模型在 `v1` 之 470 實例子集上的 `v4`（完全變化）變體結果（同時啟用全部三個表層形式維度，並限定於與 `v1` 相同的 470 個來源實例，使每個儲存格皆可與表 9 逐模型直接比較）。表內列出整體及各排程家族的可行率；平均與中位數百分比最佳化落差僅針對可行輸出計算（$(z - z^\star) / z^\star \times 100$）。可行率愈高愈好；落差愈低愈好。欄標下方列出各家族實例數 $n_d$；總計 $n = 470$。

| 模型（Model） | 整體可行率（Feas. %） | ITC ($n_d=21$) | INRC ($n_d=69$) | NSPLib ($n_d=80$) | JSPLib ($n_d=100$) | RCPSP-MM ($n_d=100$) | RCPSP-SM ($n_d=100$) | 可行解落差平均值 Mean (%) | 可行解落差中位數 Median (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gpt-5.5 (2026-04-23) | 61.5 | 4.8 | 63.8 | 91.2 | 98.0 | 53.0 | 20.0 | 466.8 | 9.5 |
| gemini-3-flash-preview | 37.2 | 0.0 | 59.4 | 85.0 | 11.0 | 43.0 | 12.0 | 183.0 | 12.8 |
| qwen/qwen3.5-27b (2026-02-24) | 34.7 | 0.0 | 63.8 | 60.0 | 52.0 | 15.0 | 4.0 | 498.1 | 215.7 |
| qwen/qwen3.5-397b (2026-02-16) | 32.1 | 0.0 | 65.2 | 60.0 | 24.0 | 26.0 | 8.0 | 384.2 | 14.1 |
| qwen/qwen3.5-122b (2026-02-24) | 23.6 | 0.0 | 58.0 | 62.5 | 2.0 | 17.0 | 2.0 | 382.4 | 8.8 |
| claude-sonnet-4-6 | 18.3 | 9.5 | 65.2 | 17.5 | 6.0 | 18.0 | 1.0 | 737.0 | 355.4 |
| claude-opus-4-6 | 13.2 | 0.0 | 65.2 | 3.8 | 0.0 | 11.0 | 3.0 | 539.0 | 242.5 |
| claude-haiku-4-5 (2025-10-01) | 10.9 | 0.0 | 69.6 | 0.0 | 0.0 | 3.0 | 0.0 | 1293.3 | 516.9 |
| gpt-5.4-mini (2026-03-17) | 10.2 | 0.0 | 66.7 | 0.0 | 0.0 | 2.0 | 0.0 | 1396.7 | 652.5 |
| meta-llama-3.3-70b | 10.2 | 0.0 | 63.8 | 0.0 | 0.0 | 4.0 | 0.0 | 1375.1 | 525.1 |
| meta-llama-4-maverick-17b-123e | 9.6 | 0.0 | 63.8 | 0.0 | 0.0 | 1.0 | 0.0 | 1355.6 | 676.4 |
| gemini-3.1-flash-lite | 8.9 | 0.0 | 59.4 | 0.0 | 0.0 | 1.0 | 0.0 | 1279.6 | 564.5 |
| gpt-5.4 (2026-03-05) | 8.5 | 0.0 | 56.5 | 0.0 | 0.0 | 1.0 | 0.0 | 1294.6 | 433.5 |
| **跨模型平均（Average across models）** | **21.5** | **1.1** | **63.1** | **29.2** | **14.8** | **15.0** | **3.8** | **860.4** | **325.2** |

**表 12：** 各模型在 SCHEDBench `v4`（完全變化）變體上的「求解器程式碼生成（solver-code）」實驗結果（同時啟用全部三個表層形式維度：主題化實體名稱、改寫模板與約束重排）。可行率計算在沙盒中執行模型程式碼後產出零約束違規排程的實例比例；平均與中位數百分比最佳化落差僅針對可行輸出計算（$(z - z^\star) / z^\star \times 100$）。可行率愈高愈好；落差愈低愈好。欄標下方列出各家族實例數 $n_d$；總計 $n = 470$。

| 模型（Model） | 整體可行率（Feas. %） | ITC ($n_d=21$) | INRC ($n_d=69$) | NSPLib ($n_d=80$) | JSPLib ($n_d=100$) | RCPSP-MM ($n_d=100$) | RCPSP-SM ($n_d=100$) | 可行解落差平均值 Mean (%) | 可行解落差中位數 Median (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gpt-5.4 (2026-03-05) | 39.6 | 0.0 | 44.9 | 0.0 | 100.0 | 42.0 | 13.0 | 139.6 | 3.2 |
| qwen/qwen3.5-397b (2026-02-16)* | 27.5 | 0.0 | 30.9 | 8.1 | 51.0 | 32.0 | 17.0 | 109.4 | 0.0 |
| gpt-5.4-mini (2026-03-17) | 27.0 | 0.0 | 21.7 | 2.5 | 96.0 | 14.0 | 0.0 | 146.5 | 9.4 |
| gemini-3.1-flash-lite | 20.6 | 0.0 | 65.2 | 1.2 | 43.0 | 0.0 | 8.0 | 529.3 | 23.7 |
| qwen/qwen3.5-122b (2026-02-24)* | 19.4 | 0.0 | 18.5 | 10.1 | 61.0 | 4.0 | 5.0 | 124.8 | 2.0 |
| qwen/qwen3.5-27b (2026-02-24)* | 14.6 | 0.0 | 1.5 | 1.3 | 53.0 | 5.0 | 7.1 | 31.8 | 2.6 |
| claude-haiku-4-5 (2025-10-01) | 6.0 | 0.0 | 26.1 | 5.0 | 6.0 | 0.0 | 0.0 | 771.8 | 176.9 |
| meta-llama-4-maverick-17b-123e | 1.3 | 0.0 | 4.3 | 0.0 | 2.0 | 0.0 | 1.0 | 311.3 | 205.9 |
| meta-llama-3.3-70b | 0.6 | 0.0 | 1.4 | 0.0 | 2.0 | 0.0 | 0.0 | 3126.1 | 3369.2 |
| **跨模型平均（Average across models）** | **17.4** | **0.0** | **23.9** | **3.1** | **46.0** | **10.8** | **5.7** | **587.9** | **421.4** |

**表 13：** 在 470 實例消融測試集上，條件 `v3A`（主題化）下的逐實例波動性（`v1` 純文字基準 $\leftrightarrow$ `v3A` 領域主題框架軸）。$N^\dagger$ 計算排除無輸出（no-output）失敗案例後的配對實例數。$|\Delta\text{viol. rate}|$ 欄報告逐實例違規率的絕對變化量；`v1` 違規率作為能力錨點，因為微小的變化也可能代表模型「穩定地表現不佳」。種子變異帶欄位將效應與重設種子雜訊比較，並由 $\mathrm{median}(|\text{effect}|) - \mathrm{median}(|\text{noise}|)$ 的自助法 95% 信賴區間決定「超越雜訊？（Beyond noise?）」判定結果：`yes` 表示信賴區間嚴格 $> 0$；`no (< noise)` 表示信賴區間嚴格 $< 0$；`near` 表示信賴區間跨越 0 且下界高於種子變異帶的 $-\mathrm{IQR}$；`no` 表示效應與種子變異帶皆恆等於零（無效應、無可量測雜訊）。

| 模型（Model） | 配對數 $N^\dagger$ | `v1` 違規率中位數 | $\lvert\Delta\text{viol. rate}\rvert$ 中位數 [Q1, Q3] | $\lvert\Delta\text{coverage}\rvert$ 中位數 [Q1, Q3] | 種子變異帶 $\lvert\Delta\text{vr}\rvert$ 中位數 [Q1, Q3] | 95% CI $\Delta\mathrm{med}$ ($\text{eff}-\text{noise}$) | 超越雜訊？（Beyond noise?） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| meta-llama-4-maverick-17b-123e | 470 | 0.272 | 0.076 [0.025, 0.167] | 0.000 [0.000, 0.067] | 0.092 [0.025, 0.269] | [-0.042, -0.001] | no (< noise) |
| meta-llama-3.3-70b | 470 | 0.214 | 0.066 [0.006, 0.199] | 0.002 [0.000, 0.050] | 0.087 [0.020, 0.295] | [-0.045, +0.005] | near |
| qwen/qwen3.5-122b (2026-02-24) | 467 | 0.080 | 0.062 [0.007, 0.182] | 0.000 [0.000, 0.000] | 0.114 [0.031, 0.369] | [-0.089, -0.026] | no (< noise) |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0.045 | 0.048 [0.000, 0.180] | 0.000 [0.000, 0.000] | 0.091 [0.005, 0.335] | [-0.069, -0.015] | no (< noise) |
| claude-haiku-4-5 (2025-10-01) | 470 | 0.315 | 0.033 [0.006, 0.128] | 0.000 [0.000, 0.000] | 0.089 [0.014, 0.219] | [-0.076, -0.036] | no (< noise) |
| claude-sonnet-4-6 | 470 | 0.132 | 0.032 [0.003, 0.098] | 0.000 [0.000, 0.058] | 0.056 [0.007, 0.167] | [-0.036, -0.006] | no (< noise) |
| claude-opus-4-6 | 468 | 0.074 | 0.031 [0.000, 0.060] | 0.000 [0.000, 0.000] | 0.031 [0.000, 0.083] | [-0.005, +0.007] | near |
| gpt-5.4-mini (2026-03-17) | 450 | 0.240 | 0.031 [0.006, 0.136] | 0.000 [0.000, 0.000] | 0.065 [0.007, 0.200] | [-0.056, -0.016] | no (< noise) |
| qwen/qwen3.5-397b (2026-02-16) | 470 | 0.033 | 0.031 [0.000, 0.097] | 0.000 [0.000, 0.000] | 0.047 [0.000, 0.206] | [-0.039, -0.002] | no (< noise) |
| gemini-3.1-flash-lite | 468 | 0.143 | 0.030 [0.006, 0.065] | 0.000 [0.000, 0.002] | 0.036 [0.006, 0.121] | [-0.022, -0.001] | no (< noise) |
| gpt-5.4 (2026-03-05) | 445 | 0.143 | 0.017 [0.000, 0.060] | 0.000 [0.000, 0.000] | 0.031 [0.000, 0.091] | [-0.016, -0.005] | no (< noise) |
| gemini-3-flash-preview | 469 | 0.000 | 0.010 [0.000, 0.087] | 0.000 [0.000, 0.013] | 0.033 [0.000, 0.175] | [-0.041, -0.015] | no (< noise) |
| gpt-5.5 (2026-04-23) | 470 | 0.000 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.033] | [+0.000, +0.000] | near |
| **跨模型中位數（Median across models）** | **470** | **0.132** | **0.031** | **0.000** | — | — | — |

**表 14：** 在 470 實例消融測試集上，條件 `v3B`（同義改寫）下的逐實例波動性（`v1` 純文字基準 $\leftrightarrow$ `v3B` 同義改寫）。$N^\dagger$ 計算排除無輸出（no-output）失敗案例後的配對實例數。$|\Delta\text{viol. rate}|$ 欄報告逐實例違規率的絕對變化量；`v1` 違規率作為能力錨點，因為微小的變化也可能代表模型「穩定地表現不佳」。種子變異帶欄位將效應與重設種子雜訊比較，並由 $\mathrm{median}(|\text{effect}|) - \mathrm{median}(|\text{noise}|)$ 的自助法 95% 信賴區間決定「超越雜訊？（Beyond noise?）」判定結果：`yes` 表示信賴區間嚴格 $> 0$；`no (< noise)` 表示信賴區間嚴格 $< 0$；`near` 表示信賴區間跨越 0 且下界高於種子變異帶的 $-\mathrm{IQR}$；`no` 表示效應與種子變異帶皆恆等於零（無效應、無可量測雜訊）。

| 模型（Model） | 配對數 $N^\dagger$ | `v1` 違規率中位數 | $\lvert\Delta\text{viol. rate}\rvert$ 中位數 [Q1, Q3] | $\lvert\Delta\text{coverage}\rvert$ 中位數 [Q1, Q3] | 種子變異帶 $\lvert\Delta\text{vr}\rvert$ 中位數 [Q1, Q3] | 95% CI $\Delta\mathrm{med}$ ($\text{eff}-\text{noise}$) | 超越雜訊？（Beyond noise?） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| meta-llama-4-maverick-17b-123e | 470 | 0.272 | 0.068 [0.017, 0.167] | 0.000 [0.000, 0.100] | 0.055 [0.010, 0.145] | [+0.001, +0.034] | yes |
| qwen/qwen3.5-122b (2026-02-24) | 468 | 0.080 | 0.062 [0.008, 0.166] | 0.000 [0.000, 0.000] | 0.062 [0.000, 0.177] | [-0.018, +0.025] | near |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0.045 | 0.057 [0.000, 0.169] | 0.000 [0.000, 0.000] | 0.033 [0.000, 0.148] | [-0.002, +0.042] | near |
| meta-llama-3.3-70b | 470 | 0.214 | 0.050 [0.006, 0.137] | 0.000 [0.000, 0.034] | 0.031 [0.005, 0.108] | [-0.001, +0.033] | near |
| claude-sonnet-4-6 | 470 | 0.132 | 0.040 [0.004, 0.104] | 0.000 [0.000, 0.057] | 0.031 [0.000, 0.083] | [-0.007, +0.016] | near |
| gemini-3.1-flash-lite | 468 | 0.143 | 0.031 [0.006, 0.097] | 0.000 [0.000, 0.031] | 0.027 [0.006, 0.064] | [-0.002, +0.012] | near |
| qwen/qwen3.5-397b (2026-02-16) | 470 | 0.033 | 0.031 [0.000, 0.109] | 0.000 [0.000, 0.000] | 0.023 [0.000, 0.083] | [-0.004, +0.016] | near |
| claude-opus-4-6 | 470 | 0.074 | 0.030 [0.004, 0.062] | 0.000 [0.000, 0.000] | 0.023 [0.005, 0.050] | [-0.002, +0.012] | near |
| claude-haiku-4-5 (2025-10-01) | 470 | 0.315 | 0.025 [0.000, 0.094] | 0.000 [0.000, 0.000] | 0.017 [0.000, 0.091] | [-0.011, +0.020] | near |
| gpt-5.4 (2026-03-05) | 446 | 0.143 | 0.023 [0.005, 0.062] | 0.000 [0.000, 0.000] | 0.021 [0.001, 0.062] | [-0.005, +0.011] | near |
| gpt-5.4-mini (2026-03-17) | 445 | 0.240 | 0.023 [0.001, 0.091] | 0.000 [0.000, 0.000] | 0.017 [0.001, 0.074] | [-0.005, +0.014] | near |
| gemini-3-flash-preview | 469 | 0.000 | 0.011 [0.000, 0.062] | 0.000 [0.000, 0.000] | 0.012 [0.000, 0.059] | [-0.010, +0.009] | near |
| gpt-5.5 (2026-04-23) | 470 | 0.000 | 0.000 [0.000, 0.011] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.011] | [+0.000, +0.000] | near |
| **跨模型中位數（Median across models）** | **470** | **0.132** | **0.031** | **0.000** | — | — | — |

**表 15：** `v1`（純文字基準）上的輸出擷取成功率（470 個實例 $\times$ 13 款模型 = 6,110 格）。Clean：模型輸出被擷取器成功解析為候選排程；Empty：輸出無法解析（格式違規、模型偏離格式）。整體成功解析率：99.2%。

| 模型（Model） | 成功解析（Clean） | 空白／失敗（Empty） | 總計（Total） |
| :--- | :---: | :---: | :---: |
| claude-haiku-4-5 (2025-10-01) | 470 | 0 | 470 |
| claude-opus-4-6 | 470 | 0 | 470 |
| claude-sonnet-4-6 | 470 | 0 | 470 |
| gemini-3-flash-preview | 469 | 1 | 470 |
| gemini-3.1-flash-lite | 469 | 1 | 470 |
| gpt-5.4 (2026-03-05) | 447 | 23 | 470 |
| gpt-5.4-mini (2026-03-17) | 450 | 20 | 470 |
| gpt-5.5 (2026-04-23) | 470 | 0 | 470 |
| meta-llama-3.3-70b | 470 | 0 | 470 |
| meta-llama-4-maverick-17b-123e | 470 | 0 | 470 |
| qwen/qwen3.5-122b (2026-02-24) | 468 | 2 | 470 |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0 | 470 |
| qwen/qwen3.5-397b (2026-02-16) | 470 | 0 | 470 |
| **總計（Total）** | **6063** | **47** | **6110** |

**表 16：** `v2`（約束洗牌）上的輸出擷取成功率（470 個實例 $\times$ 13 款模型 = 6,110 格）。Clean：模型輸出被擷取器成功解析為候選排程；Empty：輸出無法解析（格式違規、模型偏離格式）。整體成功解析率：99.2%。

| 模型（Model） | 成功解析（Clean） | 空白／失敗（Empty） | 總計（Total） |
| :--- | :---: | :---: | :---: |
| claude-haiku-4-5 (2025-10-01) | 470 | 0 | 470 |
| claude-opus-4-6 | 467 | 3 | 470 |
| claude-sonnet-4-6 | 465 | 5 | 470 |
| gemini-3-flash-preview | 470 | 0 | 470 |
| gemini-3.1-flash-lite | 469 | 1 | 470 |
| gpt-5.4 (2026-03-05) | 460 | 10 | 470 |
| gpt-5.4-mini (2026-03-17) | 448 | 22 | 470 |
| gpt-5.5 (2026-04-23) | 470 | 0 | 470 |
| meta-llama-3.3-70b | 470 | 0 | 470 |
| meta-llama-4-maverick-17b-123e | 470 | 0 | 470 |
| qwen/qwen3.5-122b (2026-02-24) | 468 | 2 | 470 |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0 | 470 |
| qwen/qwen3.5-397b (2026-02-16) | 467 | 3 | 470 |
| **總計（Total）** | **6064** | **46** | **6110** |

**表 17：** `v3A`（主題化）上的輸出擷取成功率（470 個實例 $\times$ 13 款模型 = 6,110 格）。Clean：模型輸出被擷取器成功解析為候選排程；Empty：輸出無法解析（格式違規、模型偏離格式）。整體成功解析率：99.3%。

| 模型（Model） | 成功解析（Clean） | 空白／失敗（Empty） | 總計（Total） |
| :--- | :---: | :---: | :---: |
| claude-haiku-4-5 (2025-10-01) | 470 | 0 | 470 |
| claude-opus-4-6 | 468 | 2 | 470 |
| claude-sonnet-4-6 | 470 | 0 | 470 |
| gemini-3-flash-preview | 470 | 0 | 470 |
| gemini-3.1-flash-lite | 469 | 1 | 470 |
| gpt-5.4 (2026-03-05) | 451 | 19 | 470 |
| gpt-5.4-mini (2026-03-17) | 451 | 19 | 470 |
| gpt-5.5 (2026-04-23) | 470 | 0 | 470 |
| meta-llama-3.3-70b | 470 | 0 | 470 |
| meta-llama-4-maverick-17b-123e | 470 | 0 | 470 |
| qwen/qwen3.5-122b (2026-02-24) | 469 | 1 | 470 |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0 | 470 |
| qwen/qwen3.5-397b (2026-02-16) | 470 | 0 | 470 |
| **總計（Total）** | **6068** | **42** | **6110** |

**表 18：** `v3B`（同義改寫）上的輸出擷取成功率（470 個實例 $\times$ 13 款模型 = 6,110 格）。Clean：模型輸出被擷取器成功解析為候選排程；Empty：輸出無法解析（格式違規、模型偏離格式）。整體成功解析率：99.4%。

| 模型（Model） | 成功解析（Clean） | 空白／失敗（Empty） | 總計（Total） |
| :--- | :---: | :---: | :---: |
| claude-haiku-4-5 (2025-10-01) | 470 | 0 | 470 |
| claude-opus-4-6 | 470 | 0 | 470 |
| claude-sonnet-4-6 | 470 | 0 | 470 |
| gemini-3-flash-preview | 470 | 0 | 470 |
| gemini-3.1-flash-lite | 469 | 1 | 470 |
| gpt-5.4 (2026-03-05) | 458 | 12 | 470 |
| gpt-5.4-mini (2026-03-17) | 448 | 22 | 470 |
| gpt-5.5 (2026-04-23) | 470 | 0 | 470 |
| meta-llama-3.3-70b | 470 | 0 | 470 |
| meta-llama-4-maverick-17b-123e | 470 | 0 | 470 |
| qwen/qwen3.5-122b (2026-02-24) | 470 | 0 | 470 |
| qwen/qwen3.5-27b (2026-02-24) | 470 | 0 | 470 |
| qwen/qwen3.5-397b (2026-02-16) | 470 | 0 | 470 |
| **總計（Total）** | **6075** | **35** | **6110** |

**表 19：** `v4`（完全變化）上的輸出擷取成功率（1,132 個實例 $\times$ 13 款模型 = 14,716 格）。Clean：模型輸出被擷取器成功解析為候選排程；Empty：輸出無法解析（格式違規、模型偏離格式）。整體成功解析率：99.6%。

| 模型（Model） | 成功解析（Clean） | 空白／失敗（Empty） | 總計（Total） |
| :--- | :---: | :---: | :---: |
| claude-haiku-4-5 (2025-10-01) | 1132 | 0 | 1132 |
| claude-opus-4-6 | 1129 | 3 | 1132 |
| claude-sonnet-4-6 | 1114 | 18 | 1132 |
| gemini-3-flash-preview | 1132 | 0 | 1132 |
| gemini-3.1-flash-lite | 1132 | 0 | 1132 |
| gpt-5.4 (2026-03-05) | 1120 | 12 | 1132 |
| gpt-5.4-mini (2026-03-17) | 1114 | 18 | 1132 |
| gpt-5.5 (2026-04-23) | 1132 | 0 | 1132 |
| meta-llama-3.3-70b | 1132 | 0 | 1132 |
| meta-llama-4-maverick-17b-123e | 1132 | 0 | 1132 |
| qwen/qwen3.5-122b (2026-02-24) | 1129 | 3 | 1132 |
| qwen/qwen3.5-27b (2026-02-24) | 1132 | 0 | 1132 |
| qwen/qwen3.5-397b (2026-02-16) | 1130 | 2 | 1132 |
| **總計（Total）** | **14660** | **56** | **14716** |

#### 附錄圖 2：完整實例範例（`la04`，`v4` 渲染）

![圖 2](./images/SCHEDBench_arXiv2608.00991/fig_2.png)

**圖 2：** 在 `v4`（完全變化）渲染條件下之 SCHEDBench 完整實例範例。

> **實例：** `SchedBench instance la04`（JSSP，10 個工件 $\times$ 5 台機台，BKS = 590）  
> **渲染版本：** `v4`（主題化實體名稱、改寫模板與約束順序重排）
>
> 在此排程問題中，每個具名項目皆包含一系列必須嚴格依所給順序執行的編號步驟。每個步驟需要一個特定的具名地點，並耗費固定的時間長度。你的任務是產出一份滿足所有約束條件且最小化總完工時間（makespan）的可行排程。
>
> **規則：**
> - 同一項目內的步驟必須遵循其給定順序。
> - 某項目的第 $k+1$ 步必須在第 $k$ 步完成後才能開始。
> - 一個地點在任一給定時間最多只能處理一個步驟。
> - 步驟一旦開始便不可中斷，必須持續執行至完成（非搶佔式，non-preemptive）。
> - 其中：開始時間為非負整數。
>
> 共有 10 個場景（scenes）與 5 個劇組工作站（crew stations）。依經典順序，這些場景分別為 `Scene Franklin`、`Scene Carlton`、`Scene Grant`、`Scene Pleasant`、`Scene Millbrook`、`Scene Lakeview`、`Scene Springfield`、`Scene Oakwood`、`Scene Kingston` 與 `Scene Westport`。劇組工作站分別為 `North Sound Stage`、`Stage A Screening Room`、`Second Unit Screening Room`、`Practical Color Suite` 與 `Stage B Editing Suite`。每個場景皆有一份依序執行的操作清單；每項操作列出了所需劇組工作站與工期。
>
> - **`Scene Franklin`** 具有一個 5 步驟序列。步驟 1–5：步驟 1 於 `North Sound Stage` 執行 12 小時；步驟 2 於 `Second Unit Screening Room` 執行 94 小時；步驟 3 於 `Practical Color Suite` 執行 92 小時；步驟 4 使用 `Stage B Editing Suite` 執行 91 小時；步驟 5 使用 `Stage A Screening Room` 執行 7 小時。
> - **`Scene Carlton`** 具有一個 5 步驟序列。步驟 1–5：步驟 1 使用 `Stage A Screening Room` 執行 19 小時；步驟 2 使用 `Practical Color Suite` 執行 11 小時；步驟 3 於 `Stage B Editing Suite` 執行 66 小時；步驟 4 於 `Second Unit Screening Room` 執行 21 小時；步驟 5 於 `North Sound Stage` 執行 87 小時。
> - **`Scene Westport`**：依序步驟。步驟 1–5：步驟 1 於 `Second Unit Screening Room` 執行 54 小時；步驟 2 使用 `Stage B Editing Suite` 執行 5 小時；步驟 3 於 `Practical Color Suite` 執行 59 小時；步驟 4 使用 `Stage A Screening Room` 執行 15 小時；步驟 5 於 `North Sound Stage` 執行 88 小時。
> - **`Scene Grant`** 具有一個有序序列。步驟 1 於 `Stage A Screening Room` 執行 14 小時。步驟 2 於 `North Sound Stage` 執行 75 小時。步驟 3 於 `Practical Color Suite` 執行 13 小時。步驟 4 於 `Stage B Editing Suite` 執行 16 小時。步驟 5 使用 `Second Unit Screening Room` 執行 20 小時。
> - **`Scene Lakeview`** 遵循一個有序序列。步驟 1 使用 `Practical Color Suite` 執行 77 小時。步驟 2 於 `Second Unit Screening Room` 執行 20 小時。步驟 3 於 `North Sound Stage` 執行 76 小時。步驟 4 於 `Stage B Editing Suite` 執行 88 小時。步驟 5 使用 `Stage A Screening Room` 執行 53 小時。
> - **`Scene Oakwood`** 具有一個有序序列。步驟 1 使用 `Stage A Screening Room` 執行 88 小時。步驟 2 使用 `Practical Color Suite` 執行 69 小時。步驟 3 於 `North Sound Stage` 執行 62 小時。步驟 4 於 `Stage B Editing Suite` 執行 98 小時。步驟 5 使用 `Second Unit Screening Room` 執行 52 小時。
> - **`Scene Pleasant`**：有序步驟。步驟 1 使用 `Second Unit Screening Room` 執行 95 小時。步驟 2 使用 `Stage B Editing Suite` 執行 66 小時。步驟 3 於 `North Sound Stage` 執行 7 小時。步驟 4 於 `Practical Color Suite` 執行 7 小時。步驟 5 使用 `Stage A Screening Room` 執行 77 小時。
> - **`Scene Kingston`** 具有一個有序序列。步驟 1 使用 `Second Unit Screening Room` 執行 61 小時。步驟 2 於 `Stage B Editing Suite` 執行 9 小時。步驟 3 於 `North Sound Stage` 執行 62 小時。步驟 4 使用 `Stage A Screening Room` 執行 52 小時。步驟 5 於 `Practical Color Suite` 執行 90 小時。
> - **`Scene Millbrook`** 需要有序步驟。步驟順序：步驟 1 於 `Stage A Screening Room` 執行 45 小時；步驟 2 於 `Practical Color Suite` 執行 6 小時；步驟 3 於 `Stage B Editing Suite` 執行 89 小時；步驟 4 使用 `North Sound Stage` 執行 15 小時；步驟 5 於 `Second Unit Screening Room` 執行 34 小時。
> - **`Scene Springfield`**：有序步驟。步驟 1 於 `Second Unit Screening Room` 執行 74 小時。步驟 2 使用 `Stage A Screening Room` 執行 88 小時。步驟 3 於 `North Sound Stage` 執行 52 小時。步驟 4 於 `Practical Color Suite` 執行 27 小時。步驟 5 於 `Stage B Editing Suite` 執行 9 小時。
>
> **回應格式（Response format）：**
> ```text
> Response Format: <ItemName> step 1: start=<integer> <ItemName> step 2: start=<integer> ...
> Example: "Shipment Madison step 1: start=0"
> ```
> **格式規則：** 項目名稱必須與實例文本中所使用的名稱完全相符。項目名稱可能包含空白（例如 `"Shipment Madison"`）；請逐字重現，包含空白與大小寫。步驟編號從 1 開始並與實例文本中的編號一致。每個步驟輸出一行，且須不遺漏、不重複地包含所有步驟。僅輸出排程行；勿加入總完工時間行或任何其他文字。


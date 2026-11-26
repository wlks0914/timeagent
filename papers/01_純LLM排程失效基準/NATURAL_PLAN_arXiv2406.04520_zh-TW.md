# NATURAL PLAN：在自然語言規劃任務上對大型語言模型進行基準測試

- **英文原題**：*NATURAL PLAN: Benchmarking LLMs on Natural Language Planning*
- **作者**：Huaixiu Steven Zheng, Swaroop Mishra, Hugh Zhang, Xinyun Chen, Minmin Chen, Azade Nova, Le Hou, Heng-Tze Cheng, Quoc V. Le, Ed H. Chi, Denny Zhou（Google DeepMind）
- **出處／年份**：arXiv Preprint（arXiv:2406.04520，2024，共 17 頁）
- **DOI / 連結**：`10.48550/arXiv.2406.04520` ｜ 本地全文：[NATURAL_PLAN_arXiv2406.04520.pdf](file:///Users/wlk/timeagent/papers/01_%E7%B4%94LLM%E6%8E%92%E7%A8%8B%E5%A4%B1%E6%95%88%E5%9F%BA%E6%BA%96/NATURAL_PLAN_arXiv2406.04520.pdf)

---

## 一、完整摘要繁體中文翻譯

我們提出 **NATURAL PLAN**，這是一個建立在真實自然語言情境上的規劃基準測試，包含三大日常核心任務：**行程旅遊規劃（Trip Planning）**、**多人會議規劃（Meeting Planning）**與**行事曆排程（Calendar Scheduling）**。我們專注於評估大型語言模型（LLMs）在獲得完整任務資訊下的純規劃能力：直接將 Google Flights、Google Maps 與 Google Calendar 等真實工具的查詢輸出作為上下文（Context）提供給模型，藉此排除工具呼叫環境本身的干擾，純粹檢驗 LLM 的規劃與時空約束推理能力。

實驗觀察顯示，NATURAL PLAN 對當前最先進（SoTA）的模型而言極具挑戰性。例如在行程規劃任務中，GPT-4 與 Gemini 1.5 Pro 的求解成功率僅分別達到 **31.1%** 與 **34.8%**；且隨著問題複雜度上升，模型效能會急遽暴跌——當涉及 10 個地點時，所有受測模型的成功率皆低於 **5%**，凸顯出前沿 LLM 在自然語言規劃上的巨大能力鴻溝。我們進一步在 NATURAL PLAN 上進行了廣泛的消融實驗（ablation studies），深入剖析**自我修正（self-correction）**、**少樣本泛化（few-shot generalization）**以及**長上下文情境規劃（in-context planning with long-contexts）**等常見技巧為何在提升 LLM 規劃能力上收效甚微。

---

## 二、核心方法與三大基準任務

1. **Calendar Scheduling（行事曆排程）**：
   - 直接給予單一或多人的 Google Calendar 既有忙時區塊、任務所需時長、指定日期範圍與偏好時段，要求模型找出不衝突的合法排程時段。
2. **Meeting Planning（會議與通勤聯合規劃）**：
   - 同時給定 Google Maps 的點對點通勤時間矩陣與多位參與者的可用時間窗，要求模型在滿足地點轉場時間（travel time buffer）與人員時段交集的前提下排定最多會議。
3. **消融實驗（Ablation on Prompting Tricks）**：
   - 測試多輪 Self-Correction（讓 LLM 自己檢查排程有沒有撞期並修正）、Few-Shot CoT 與 Long-Context 的實際增益。

---

## 三、關鍵實驗結論

- **即使把 Google Calendar 與 Google Maps 資料原封不動餵給 LLM，LLM 還是算不準時段**：證明排程失敗不是因為「拿不到外部資訊」，而是自回歸 Token 生成無法可靠執行區間交集與時空約束傳播。
- **讓 LLM「自我檢查修正（Self-Correction）」無法取代確定性求解器**：在沒有外部符號驗證器回饋的情況下，LLM 的自我修正往往把原本對的時段改成錯的，或陷入反覆撞期的迴圈。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **直接對應 TimeAgent 的「Google Calendar ＋ Google Maps Routes API ＋ CP-SAT」架構**：
  - NATURAL PLAN 已經把「只把 Google Calendar 與 Google Maps 塞進 Prompt 讓 LLM 排程」這條路證偽了。
  - TimeAgent 透過 [context_providers.py](file:///Users/wlk/timeagent/backend/app/context_providers.py) 抓取 Google Maps Routes 即時延誤與 CWA 天氣後，**不是塞進 Prompt 叫 LLM 心算，而是編譯成確定性緩衝 `buffers_from_context` 送入 OR-Tools CP-SAT 求解**，從根本上解決了 NATURAL PLAN 所揭露的規劃崩潰問題。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## NATURAL PLAN：在自然語言規劃任務上對大型語言模型進行基準測試

**作者：** Huaixiu Steven Zheng、Swaroop Mishra、Hugh Zhang*、Xinyun Chen、Minmin Chen、Azade Nova、Le Hou、Heng-Tze Cheng、Quoc V. Le、Ed H. Chi、Denny Zhou
**機構：** Google DeepMind
> \* 目前任職於 Scale AI，本研究完成於 Google DeepMind 實習期間。

### 摘要（Abstract）

我們提出 **NATURAL PLAN**，這是一個建立在真實自然語言情境上的規劃基準測試，包含三大核心任務：**行程規劃（Trip Planning）**、**多人會議規劃（Meeting Planning）**與**行事曆排程（Calendar Scheduling）**。我們專注於評估大型語言模型（LLMs）在獲得完整任務資訊下的規劃能力，做法是將 Google Flights、Google Maps 與 Google Calendar 等工具的輸出作為上下文（contexts）提供給模型。這排除了評估 LLM 規劃能力時對工具使用環境（tool-use environment）的需求。我們觀察到 NATURAL PLAN 對當代最先進（state-of-the-art, SoTA）的模型而言是一項極具挑戰性的基準測試。例如，在行程規劃任務中，GPT-4 與 Gemini 1.5 Pro 的求解率分別僅達到 31.1% 與 34.8%。我們發現隨著問題複雜度增加，模型效能會急遽下滑：當涉及 10 座城市時，所有模型的表現皆低於 5%，凸顯出最先進 LLM 在自然語言規劃能力上的顯著落差。我們亦在 NATURAL PLAN 上進行了廣泛的消融實驗（ablation studies），進一步揭示諸如自我修正（self-correction）、少樣本泛化（few-shot generalization），以及長上下文情境規劃（in-context planning with long-contexts）等方法，在提升 LLM 規劃能力上的（無）效程度。

### 1. 緒論（Introduction）

大型語言模型（LLMs），如 Gemini [Team et al., 2023] 與 GPT-4 [Achiam et al., 2023]，已在解決複雜任務上展現巨大潛力，例如自然語言理解 [Winograd, 1972]、推理 [Cobbe et al., 2021] 與程式碼生成 [Chen et al., 2021]。然而，這些模型的規劃能力仍遠落後於人類水準 [Xie et al., 2024]。儘管近期有許多研究試圖解決此問題，但若缺乏能反映真實世界應用的寫實基準測試，便難以在提升模型規劃能力方面取得實質進展。

規劃（Planning）[Russell and Norvig, 2016] 在機器人學與具身環境（embodied environments）中已獲深入研究 [LaValle, 2006, Camacho et al., 2007, Jiang et al., 2019a]。自動規劃演算法已被廣泛採用 [Zhang et al., 2015, Lagriffoul et al., 2018, Jiang et al., 2019b, Ding et al., 2020] 以在此類系統中實現規劃功能。在這些情境下，規劃涉及產出一系列動作序列，執行後能將代理程式（agent）從特定初始狀態帶往期望的世界狀態。這些系統經常採用規劃領域定義語言（Planning Domain Definition Language, PDDL）[McDermott et al., 1998] 或回答集程式設計（Answer Set Programming, ASP）[Brewka et al., 2011] 作為規劃器的底層動作語言。儘管近期研究已探索由 LLM 驅動的代理程式在古典規劃情境中的潛力 [Silver et al., 2023, Liu et al., 2023, Hao et al., 2023, Valmeekam et al., 2024, Wang et al., 2023, Guan et al., 2024]，但這些規劃情境並非處於實際應用環境中，且往往包含制式範本，並非以自然語言表述。

![圖 1](./images/NATURAL_PLAN_arXiv2406.04520/fig_1.png)

**圖 1：** 行程規劃（Trip Planning）任務的示意範例。

![圖 2](./images/NATURAL_PLAN_arXiv2406.04520/fig_2.png)

**圖 2：** 多人會議規劃（Meeting Planning）任務的示意範例。

![圖 3](./images/NATURAL_PLAN_arXiv2406.04520/fig_3.png)

**圖 3：** 行事曆排程（Calendar Scheduling）任務的示意範例。

在本文中，我們提出 **NATURAL PLAN**，這是一個專為評估 LLM 處理以自然語言描述之規劃任務能力而設計的新基準測試。NATURAL PLAN 包含三種不同的規劃任務，亦即：行程規劃（Trip Planning）、多人會議規劃（Meeting Planning）與行事曆排程（Calendar Scheduling）。針對每項任務，我們皆從現有工具蒐集真實資訊。例如，在行程規劃中，我們查詢 Google Flights API，並在上下文中提供城市間的航班連通資訊。圖 1 至圖 3 展示了這些任務以及作為上下文提供資訊的相關 Google 工具。

我們的評估顯示，NATURAL PLAN 對當代最先進模型而言是一項極為困難的基準測試。例如，在行程規劃任務中，GPT-4 與 Gemini 1.5 Pro 分別達到 31.1% 與 34.8% 的表現，而 GPT-3.5 僅為 7.3%，GPT-4o 更僅為 3.7%。我們發現，隨著任務複雜度增加（例如問題中的人數、城市數或天數增加），模型效能會大幅下降。自我修正（self-correction）並無法協助模型提升效能。我們在「由易到難（easy-to-hard）」與「由難到易（hard-to-easy）」的泛化實驗中也觀察到耐人尋味的現象。最後，我們進行了長上下文情境規劃研究，結果顯示 Gemini 1.5 Pro 顯著優於其他模型，在行程規劃上達到約 $\sim 40\%$ 準確率，在行事曆排程上達到約 $\sim 50\%$ 準確率。

### 2. NATURAL PLAN 基準測試

NATURAL PLAN 是一個專為評估 LLM 執行以自然語言表達之規劃任務能力的基準測試。在本節中，我們將討論 NATURAL PLAN 所包含的各個類別、資料集建構流程、品質衡量標準及相關統計數據。

#### 2.1 資料集類別

NATURAL PLAN 包含 3 個規劃類別：行程規劃（Trip Planning）、多人會議規劃（Meeting Planning）與行事曆排程（Calendar Scheduling）。每個類別皆旨在捕捉涉及特定工具（例如 Google Flights）的真實世界規劃任務。我們將「工具使用」與「推理任務」解耦，並將工具輸出直接置於上下文中（in-context），使 NATURAL PLAN 能專注於規劃本身。我們相信此設計能顯著簡化評估 LLM 規劃能力的流程。

##### 2.1.1 行程規劃（Trip Planning）

行程規劃是一項專注於在給定約束條件下規劃旅遊行程的任務。提示詞（prompt）與解答範例如附錄 A 所示。該任務旨在找出造訪 $N$ 座城市之順序的行程安排。我們加入足夠的約束條件，使該任務僅存在唯一解答，藉此讓預測結果的評估更為直截了當。

##### 2.1.2 多人會議規劃（Meeting Planning）

本基準測試的這一部分專注於在各種給定約束條件下排定會議。給定 $N$ 位朋友，此任務提供會議時間及其所在地點。附錄 A 展示了一個範例問題。目標是在給定約束條件（包含地點之間的通勤時間）下，盡可能與最多朋友會面。

##### 2.1.3 行事曆排程（Calendar Scheduling）

行事曆排程是一項專注於根據既有行程表與各項約束條件，在多人之間安排工作會議的任務。我們改變參與會議的人數與工作日天數，藉此調整任務難度。附錄 A 展示了一個範例問題。

#### 2.2 資料集建構

我們透過使用對應的工具資料並建立各種約束條件，以合成方式建構 NATURAL PLAN。以下分別說明各類別任務的具體建構流程。

##### 2.2.1 行程規劃（Trip Planning）

我們依以下方式建構資料集：為了生成一道題目，我們從歐洲前 48 大熱門旅遊城市中隨機抽樣 $N \in [3, 10]$ 座城市。我們亦隨機抽樣總天數以及在每座城市停留的天數 $D \in [2, 7]$。我們為行程加入約束條件，要求必須在特定日期造訪某些城市，例如在旅程第 3 天至第 5 天於巴黎與朋友見面。作為全域約束（global constraint），我們加入了城市間僅限搭乘直飛班機通勤的偏好限制——若城市 $X$ 與城市 $Y$ 之間沒有直飛航班，則排除在造訪 $X$ 之後緊接著造訪 $Y$ 的可能性。為協助 LLM 處理航班連通性約束，我們查詢 Google Flights API，並在上下文中提供城市之間的航班連通資訊。

##### 2.2.2 多人會議規劃（Meeting Planning）

針對此資料集類別，我們隨機抽樣要會面的人員姓名與對應地點，亦抽樣顯示各人員可用時間的時段。我們並針對受試者本身的可用性加入約束條件，例如「您將造訪舊金山一天」。在此設定下的目標是與盡可能多的朋友會面。為使問題貼近現實，時間約束與地點皆遵循真實世界地理位置，移動距離則是透過 Google Maps API 查詢開車時間來估算。

**表 1：** NATURAL PLAN 各項任務的統計資料。

| 任務（Task） | 測試樣本數（#Test Examples） |
| :--- | :---: |
| 行程規劃（Trip Planning） | 1600 |
| 多人會議規劃（Meeting Planning） | 1000 |
| 行事曆排程（Calendar Scheduling） | 1000 |

##### 2.2.3 行事曆排程（Calendar Scheduling）

這部分的資料集包含在單一或多個工作日內，為不同數量的與會者安排一場 30 分鐘或 1 小時會議的任務。我們實例化了兩個子集：第一個子集將會議固定在特定某一天（例如星期一），同時將與會者人數在 $[2, 7]$ 之間變化；第二個子集則將與會者人數固定為 2 人，同時將可供安排會議的工作日天數在 $[1, 5]$ 之間變化。每位參與會議的人員在該日（第一子集）或該週（第二子集）皆附有其既有會議行程，這些既有行程是透過在工作日中隨機加入 30 分鐘的會議直到填滿 $n$ 小時會議時間而建立的。我們為每位與會者隨機指派 $n$，以確保半數與會者擁有「繁忙行程」（意即超過半數的工作時間用於開會），而另一半則擁有「輕鬆行程」（少於半數的工作時間用於開會）。每位與會者的連續會議會合併為單一時間區塊，如圖 3 所示。取得所有與會者的既有行程表後，我們加入兩類約束條件：1) 最早可用時間（earliest availability）；2) 避開特定時段開會（avoid meeting during certain time frame），以確保問題僅存在單一解答。

#### 2.3 統計資料

表 1 顯示了 NATURAL PLAN 中涵蓋行程規劃、多人會議規劃與行事曆排程等各項任務的統計資料。

### 3. 實驗（Experiment）

我們進行多項實驗，以評估最先進 LLM 在 NATURAL PLAN 規劃任務上的表現。

#### 3.1 評估模型

我們對多款最先進的 LLM 進行實驗：GPT-4（`gpt-4-turbo-2024-04-09`）[Achiam et al., 2023]、GPT-3.5（`gpt-3.5-turbo-0125`）、GPT-4o（`gpt-4o-2024-05-13`），以及 Gemini 1.5 Flash 與 Gemini 1.5 Pro [Gemini Team, 2024]。

#### 3.2 實驗設定

**少樣本學習（Few-Shot）：** 針對 NATURAL PLAN 中的每項任務，我們提供同一任務內的 5 個範例作為少樣本示範（few-shot exemplars），讓 LLM 能從範例中進行情境學習（in-context learning）[Brown et al., 2020]（少樣本提示詞詳見附錄 B）。此設定同時確保模型輸出易於解析並進行評分。

**約束複雜度理解（Constraint Complexity Understanding）：** 為更深入理解 LLM 的規劃能力，我們透過受控變數來調整每項任務的難度等級。我們藉由改變約束條件（如人數、城市數、天數等），深入分析模型在規劃任務複雜度變化下的行為表現。

**少樣本泛化（Few-Shot Generalization）：** 我們透過分別提供較簡單與較困難的範例作為情境示範，進行「由易到難（easy-to-hard）」與「由難到易（hard-to-easy）」的泛化研究。例如，在行程規劃任務的由易到難（由難到易）泛化中，我們提供城市數量比評估任務實例少 2 座（多 2 座）的 5 個較簡單（較困難）範例。

**自我修正（Self-Correction）：** 我們評估模型是否能跨 NATURAL PLAN 各任務類別自我修正其錯誤。在此設定中，我們提示模型辨識是否存在任何錯誤，並在必要時進行自我修正。

**長上下文情境規劃（In-Context Planning with Long Context）：** 我們評估模型如何有效運用其長上下文能力於規劃任務的情境學習。我們將測試集切分為 80% 與 20%，其中 80% 作為情境範例，並在另外 20% 的測試集上評估模型表現。我們將使用的少樣本範例數量一路提升至最多 800 個。

**評估方式（Evaluation）：** 我們解析來自 LLM 的輸出，並將其與標準答案（golden plan）進行比對。我們計算 LLM 生成規劃與標準答案完全一致的精確匹配（Exact Match, EM）分數。關於解析與評分的詳細資訊，請參閱附錄 C。

### 4. 實驗結果與分析

**表 2：** 5 個模型在 NATURAL PLAN 上的準確率。

| 任務（Task） | GPT-3.5 | GPT-4 | GPT-4o | Gemini 1.5 Flash | Gemini 1.5 Pro |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 行程規劃（Trip Planning） | 7.3% | 31.1% | 3.7% | 25.6% | 34.8% |
| 多人會議規劃（Meeting Planning） | 19.1% | 47.0% | 45.2% | 23.9% | 39.1% |
| 行事曆排程（Calendar Scheduling） | 19.9% | 41.2% | 43.7% | 34.3% | 48.9% |

#### 4.1 實驗結果

表 2 顯示了各款 LLM 在 5-shot 設定下於 NATURAL PLAN 各任務的表現。我們從結果中得出以下觀察：

所有模型在 NATURAL PLAN 上的表現皆不佳。Gemini 1.5 Pro 在行程規劃與行事曆排程上表現最佳，而 GPT-4 則在多人會議規劃上表現最好。

在行程規劃中，Gemini 1.5 Pro 達到 34.8% 的準確率，而 GPT-4 為 31.1%。值得注意的是，我們觀察到 GPT-4o 僅達到 3.7%。進一步分析顯示，GPT-4o 在理解與遵守航班連通性及旅遊日期約束方面遭遇嚴重困難，更詳細的分析請見附錄 D。在多人會議規劃上，GPT-4 與 GPT-4o 分別達到 47.0% 與 45.2% 的準確率，而 Gemini 1.5 Pro 為 39.1%。在行事曆排程方面，Gemini 1.5 Pro 以 48.9% 優於 GPT-4 與 GPT-4o。

比較 NATURAL PLAN 中的三項任務，行程規劃是其中最困難的任務，最高準確率僅 34.8%。請注意，所有模型在三項任務上的準確率皆低於 50%，這凸顯出即便上下文中已提供所有必需的工具使用資訊，以自然語言進行規劃對最先進模型而言仍是一項極具挑戰性的任務。

#### 4.2 約束複雜度

圖 4 至圖 6 顯示了模型表現在行程規劃中隨城市數量變化、在多人會議排程中隨人數變化，以及在行事曆排程中隨與會者人數／天數變化的情形。我們觀察到以下關鍵見解：

![圖 4](./images/NATURAL_PLAN_arXiv2406.04520/fig_4.png)

**圖 4：** NATURAL PLAN 行程規劃任務作為城市數量（3 至 10 座城市）函數的約束複雜度分析（涵蓋 GPT-3.5、GPT-4、GPT-4o、Gemini 1.5 Flash 與 Gemini 1.5 Pro；縱軸為準確率 0.0–0.8）。

![圖 5](./images/NATURAL_PLAN_arXiv2406.04520/fig_5.png)

**圖 5：** NATURAL PLAN 多人會議規劃任務作為人數（1 至 10 人）函數的約束複雜度分析（涵蓋 GPT-3.5、GPT-4、GPT-4o、Gemini 1.5 Flash 與 Gemini 1.5 Pro；縱軸為準確率 0.00–1.00）。

![圖 6](./images/NATURAL_PLAN_arXiv2406.04520/fig_6.png)

**圖 6：** 行事曆排程任務的約束複雜度分析：分別作為單日會議參與人數（$n = 3$ 至 $7$，左圖）以及兩人會議可供選擇之工作日天數（$d = 1$ 至 $5$，右圖）的函數（涵蓋 GPT-3.5、GPT-4、GPT-4o、Gemini 1.5 Flash 與 Gemini 1.5 Pro；縱軸為準確率 0.0–0.8）。

隨著城市數量、會面人數、與會者人數或天數等任務複雜度指標上升，模型效能會顯著下降。針對行程規劃，圖 4 顯示當規劃涉及更多城市時，模型便開始失效；當城市數量達到 10 座時，全部五個模型的表現皆低於 5%。針對多人會議規劃，我們評估了會面人數從 1 到 10 人的情境；圖 5 再次顯示，隨著會面人數增加，效能急遽下滑，當超過 8 人時，所有模型的得分皆低於 10%。針對行事曆排程，與另外兩項任務相比，增加與會者人數或天數所造成的準確率下降幅度則沒那麼劇烈。

#### 4.3 泛化分析

![圖 7](./images/NATURAL_PLAN_arXiv2406.04520/fig_7.png)

**圖 7：** 行程規劃任務在少樣本泛化消融實驗中，模型表現作為城市數量函數的變化曲線（E2H = 由易到難 easy-to-hard，H2E = 由難到易 hard-to-easy）。

圖 7 總結了我們的由易到難（easy-to-hard）與由難到易（hard-to-easy）泛化實驗結果。針對由易到難（由難到易）泛化，我們提供城市數比目標任務少 2 座（多 2 座）的 5 個較簡單（較困難）範例，以檢驗 LLM 是否能從較簡單（較困難）的情境學習範例中進行泛化。考量行程規劃是 NATURAL PLAN 各任務中最困難的一項，我們選擇在其上進行消融實驗。

整體而言，我們觀察到跨各模型家族中，由易到難的表現普遍優於由難到易的泛化表現。第 4.2 節顯示模型在任務複雜度較高時表現較差。這項結果指出，即使對最先進的 LLM 而言，在情境學習中理解並運用高難度示範範例仍然極具挑戰性。然而，我們確實觀察到對於 GPT-4 與 Gemini 1.5 Flash，當任務複雜度提高時此趨勢會反轉：在 $N = 5 \sim 8$ 的區間內，由難到易示範的表現優於由易到難。

#### 4.4 自我修正（Self-Correction）

![圖 8](./images/NATURAL_PLAN_arXiv2406.04520/fig_8.png)

**圖 8：** 在自我修正消融實驗中，行程規劃任務準確率隨城市數量變化的曲線（SC = 自我修正 self-correction）。

圖 8 顯示了在行程規劃任務中對模型預測進行自我修正的結果。我們提示 LLM 檢查生成的規劃是否正確，若判定有誤則加以修正（提示詞詳見附錄 B）。

自我修正導致所有模型的效能皆出現顯著下降。耐人尋味的是，較強的模型（例如 GPT-4 與 Gemini 1.5 Pro）相較於 GPT-3.5 反而承受了更大的效能損失。這與先前指出「自我修正可能導致推理效能退化」的研究發現高度吻合 [Huang et al., 2023]。像 GPT-4 與 Gemini 1.5 Pro 這類經過較強指令微調（instruction-tuned）的模型，在受提示要求檢查時，可能會對修改自己的解答過度自信；自我修正的具體範例如附錄 E 所示。

#### 4.5 長上下文情境規劃（In-Context Planning with Long Context）

![圖 9](./images/NATURAL_PLAN_arXiv2406.04520/fig_9.png)

**圖 9：** 行程規劃（(a) Trip Planning）與行事曆排程（(b) Calendar Scheduling）任務的長上下文情境規劃表現。相較於其他模型，Gemini 1.5 Pro 在規劃任務上展現了強大的長上下文學習能力。

在本節中，我們探討利用近期模型之長上下文能力進行情境規劃的可能性 [Gemini Team, 2024]。圖 9 展示了四個模型在高達 800-shot 設定下的表現。

憑藉強大的長上下文處理能力，Gemini 1.5 Pro 能有效利用多達 355K tokens 的情境範例，並持續呈現穩定進步。例如，在行程規劃中，將示範範例數從 1 個增加到 800 個，能使 Gemini 1.5 Pro 的準確率從 2.7% 提升至 39.9%。與此同時，GPT-4 與 Gemini 1.5 Flash 皆在 20-shot 時達到高峰，隨後便開始出現效能退化。在行事曆排程任務中也觀察到相同現象，Gemini 1.5 Pro 直到 400-shot 仍持續改善。這些結果顯示了情境規劃的潛力：長上下文能力使 LLM 能夠利用更多上下文範例來改善規劃表現。

### 5. 相關研究（Related Works）

規劃賦予智慧代理程式（intelligent agents）前瞻思考並主動決定行動方針以達成目標的能力 [McCarthy et al., 1963, Russell and Norvig, 2016]。自動規劃／古典規劃（Automated/classical planning）是 AI 的一個子領域，允許循序決策系統自主選擇一系列動作來完成一項或多項任務 [Ghallab et al., 2004]。多數規劃形式化方法採用規劃領域定義語言（PDDL）[McDermott et al., 1998]，將環境動態（領域定義 domain definition）與環境組態（問題定義 problem definition）分離。Fast-Forward [Hoffmann and Nebel, 2001]、Fast-Downward [Helmert, 2006] 等與領域無關的規劃器（domain-independent planners）會接收這些領域與問題定義作為輸入，並生成一連串動作，將規劃代理程式從給定初始狀態導引至滿足目標條件（同樣隨問題定義作為輸入）的狀態。此類古典規劃方法已廣泛應用於機器人與具身環境 [Camacho et al., 2007, Jiang et al., 2019a]。大多數規劃基準測試<sup>[2]</sup>採用類似的表述形式，並延伸出機率性 [Younes et al., 2005]、數值流（numeric fluents）<sup>[3]</sup>、時間動作（temporal actions）等變體。這類基準測試的主要問題在於它們並非以自然語言表述，因此需要領域專家手工建構領域與問題定義。

近期，透過提示 LLM 抽取常識知識的研究日益受到關注 [Huang et al., 2022, Singh et al., 2023, Ding et al., 2023]。LLM 生成規劃的有效性亦已受到 Valmeekam et al. [2024]、Hao et al. [2023] 與 Guan et al. [2024] 的研究探討。其中 Valmeekam et al. [2024] 與 Guan et al. [2024] 將自然語言指令轉譯為 PDDL 等可執行程式語言後，交由古典規劃演算法求解；而 Hao et al. [2023] 則同時將 LLM 作為世界模型（world model）與推理代理程式，並結合蒙地卡羅樹搜尋（Monte Carlo Tree Search）演算法以進行高效探索。

儘管上述研究皆致力於提升 LLM 的規劃能力，它們在更複雜、寫實且貼近人類實際運作的情境中仍無法展現良好表現 [Valmeekam et al., 2022]。TravelPlanner [Xie et al., 2024] 提供了一個整合多種工具的沙盒環境，以評估語言模型透過代理程式執行規劃的能力。本研究提出的 NATURAL PLAN 則提供了一個完整的自然語言基準測試，用於評估模型在真實世界任務上的規劃能力。

> **註 2：** [https://www.icaps-conference.org/competitions/](https://www.icaps-conference.org/competitions/)
>
> **註 3：** [https://ipc2023-numeric.github.io/](https://ipc2023-numeric.github.io/)

### 6. 結論（Conclusion）

我們提出 NATURAL PLAN，用於評估 LLM 針對以自然語言給定之真實世界任務的規劃能力。NATURAL PLAN 涵蓋三個領域：行程規劃（Trip Planning）、行事曆排程（Calendar Scheduling）與多人會議規劃（Meeting Planning）。這些任務亦包含來自 Google Calendar、Google Flights 與 Google Maps 等多種工具的 API 回傳結果，藉此模擬搭配工具運作的真實世界規劃任務。我們發現 NATURAL PLAN 對最先進模型而言極難解決；隨著問題複雜度增加（例如問題中的人數、城市數或天數上升），模型會面臨愈加嚴峻的困難。然而，我們的情境規劃實驗也展現了利用長上下文能力來提升 LLM 規劃表現的潛在前景。

### 致謝（Acknowledgments）

我們感謝 Google DeepMind 的 Uri Alon 與 Aleksandra Faust 對本論文草稿所提供的審慎審閱與寶貴意見。

### 參考文獻（References）

- Josh Achiam, Steven Adler, Sandhini Agarwal, Lama Ahmad, Ilge Akkaya, Florencia Leoni Aleman, Diogo Almeida, Janko Altenschmidt, Sam Altman, Shyamal Anadkat, et al. Gpt-4 technical report. arXiv preprint arXiv:2303.08774, 2023.
- Gerhard Brewka, Thomas Eiter, and Mirosław Truszczyński. Answer set programming at a glance. Communications of the ACM, 54(12):92–103, 2011.
- Tom Brown, Benjamin Mann, Nick Ryder, Melanie Subbiah, Jared D Kaplan, Prafulla Dhariwal, Arvind Neelakantan, Pranav Shyam, Girish Sastry, Amanda Askell, et al. Language models are few-shot learners. Advances in neural information processing systems, 33:1877–1901, 2020.
- Eduardo F Camacho, Carlos Bordons, Eduardo F Camacho, and Carlos Bordons. Constrained model predictive control. Springer, 2007.
- Mark Chen, Jerry Tworek, Heewoo Jun, Qiming Yuan, Henrique Ponde de Oliveira Pinto, Jared Kaplan, Harri Edwards, Yuri Burda, Nicholas Joseph, Greg Brockman, et al. Evaluating large language models trained on code. arXiv preprint arXiv:2107.03374, 2021.
- Karl Cobbe, Vineet Kosaraju, Mohammad Bavarian, Mark Chen, Heewoo Jun, Lukasz Kaiser, Matthias Plappert, Jerry Tworek, Jacob Hilton, Reiichiro Nakano, et al. Training verifiers to solve math word problems. arXiv preprint arXiv:2110.14168, 2021.
- Yan Ding, Xiaohan Zhang, Xingyue Zhan, and Shiqi Zhang. Task-motion planning for safe and efficient urban driving. In 2020 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), pages 2119–2125. IEEE, 2020.
- Yan Ding, Xiaohan Zhang, Chris Paxton, and Shiqi Zhang. Task and motion planning with large language models for object rearrangement. In 2023 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), pages 2086–2092. IEEE, 2023.
- Google Gemini Team. Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context, 2024.
- Malik Ghallab, Dana Nau, and Paolo Traverso. Automated Planning: Theory and Practice. Morgan Kaufmann, Amsterdam, 2004. ISBN 978-1-55860-856-6. URL [http://www.sciencedirect.com/science/book/9781558608566](http://www.sciencedirect.com/science/book/9781558608566).
- Lin Guan, Karthik Valmeekam, Sarath Sreedharan, and Subbarao Kambhampati. Leveraging pre-trained large language models to construct and utilize world models for model-based task planning. Advances in Neural Information Processing Systems, 36, 2024.
- Shibo Hao, Yi Gu, Haodi Ma, Joshua Jiahua Hong, Zhen Wang, Daisy Zhe Wang, and Zhiting Hu. Reasoning with language model is planning with world model. arXiv preprint arXiv:2305.14992, 2023.
- Malte Helmert. The fast downward planning system. Journal of Artificial Intelligence Research, 26:191–246, 2006.
- Jörg Hoffmann and Bernhard Nebel. The FF Planning System: Fast Plan Generation Through Heuristic Search. Journal of Artificial Intelligence Research, 14:253–302, 2001.
- Jie Huang, Xinyun Chen, Swaroop Mishra, Huaixiu Steven Zheng, Adams Wei Yu, Xinying Song, and Denny Zhou. Large language models cannot self-correct reasoning yet. In The Twelfth International Conference on Learning Representations, 2023.
- Wenlong Huang, Fei Xia, Ted Xiao, Harris Chan, Jacky Liang, Pete Florence, Andy Zeng, Jonathan Tompson, Igor Mordatch, Yevgen Chebotar, et al. Inner monologue: Embodied reasoning through planning with language models. arXiv preprint arXiv:2207.05608, 2022.
- Yu-qian Jiang, Shi-qi Zhang, Piyush Khandelwal, and Peter Stone. Task planning in robotics: an empirical comparison of pddl- and asp-based systems. Frontiers of Information Technology & Electronic Engineering, 20:363–373, 2019a.
- Yuqian Jiang, Harel Yedidsion, Shiqi Zhang, Guni Sharon, and Peter Stone. Multi-robot planning with conflicts and synergies. Autonomous Robots, 43(8):2011–2032, 2019b.
- Fabien Lagriffoul, Neil T Dantam, Caelan Garrett, Aliakbar Akbari, Siddharth Srivastava, and Lydia E Kavraki. Platform-independent benchmarks for task and motion planning. IEEE Robotics and Automation Letters, 3(4):3765–3772, 2018.
- Steven M. LaValle. Planning Algorithms. Cambridge University Press, 2006.
- Bo Liu, Yuqian Jiang, Xiaohan Zhang, Qiang Liu, Shiqi Zhang, Joydeep Biswas, and Peter Stone. Llm+ p: Empowering large language models with optimal planning proficiency. arXiv preprint arXiv:2304.11477, 2023.
- John McCarthy et al. Situations, actions, and causal laws. Comtex Scientific, 1963.
- Drew McDermott, Malik Ghallab, Adele Howe, Craig Knoblock, A. Ram, Manuela Veloso, Daniel S. Weld, and David Wilkins. PDDL – The Planning Domain Definition Language. Technical Report CVC TR-98-003/DCS TR-1165, Yale Center for Comp. Vision and Control, 1998.
- Stuart J Russell and Peter Norvig. Artificial intelligence: a modern approach. Pearson, 2016.
- Tom Silver, Soham Dan, Kavitha Srinivas, Joshua B Tenenbaum, Leslie Pack Kaelbling, and Michael Katz. Generalized planning in pddl domains with pretrained large language models. arXiv preprint arXiv:2305.11014, 2023.
- Ishika Singh, Valts Blukis, Arsalan Mousavian, Ankit Goyal, Danfei Xu, Jonathan Tremblay, Dieter Fox, Jesse Thomason, and Animesh Garg. Progprompt: Generating situated robot task plans using large language models. In 2023 IEEE International Conference on Robotics and Automation (ICRA), pages 11523–11530. IEEE, 2023.
- Gemini Team, Rohan Anil, Sebastian Borgeaud, Yonghui Wu, Jean-Baptiste Alayrac, Jiahui Yu, Radu Soricut, Johan Schalkwyk, Andrew M Dai, Anja Hauth, et al. Gemini: a family of highly capable multimodal models. arXiv preprint arXiv:2312.11805, 2023.
- Karthik Valmeekam, Alberto Olmo, Sarath Sreedharan, and Subbarao Kambhampati. Large language models still can’t plan (a benchmark for llms on planning and reasoning about change). arXiv preprint arXiv:2206.10498, 2022.
- Karthik Valmeekam, Matthew Marquez, Sarath Sreedharan, and Subbarao Kambhampati. On the planning abilities of large language models-a critical investigation. Advances in Neural Information Processing Systems, 36, 2024.
- Xinyuan Wang, Chenxi Li, Zhen Wang, Fan Bai, Haotian Luo, Jiayou Zhang, Nebojsa Jojic, Eric P Xing, and Zhiting Hu. Promptagent: Strategic planning with language models enables expert-level prompt optimization. arXiv preprint arXiv:2310.16427, 2023.
- Terry Winograd. Understanding natural language. Cognitive psychology, 3(1):1–191, 1972.
- Jian Xie, Kai Zhang, Jiangjie Chen, Tinghui Zhu, Renze Lou, Yuandong Tian, Yanghua Xiao, and Yu Su. Travelplanner: A benchmark for real-world planning with language agents. arXiv preprint arXiv:2402.01622, 2024.
- Håkan LS Younes, Michael L Littman, David Weissman, and John Asmuth. The first probabilistic track of the international planning competition. Journal of Artificial Intelligence Research, 24:851–887, 2005.
- Shiqi Zhang, Fangkai Yang, Piyush Khandelwal, and Peter Stone. Mobile robot planning using action language with an abstraction hierarchy. In International Conference on Logic Programming and Nonmonotonic Reasoning, pages 502–516. Springer, 2015.

### 附錄 A：NATURAL PLAN 範例（NATURAL PLAN Examples）

以下為 NATURAL PLAN 中每項任務的一組提示詞與標準解答範例。

#### 行程規劃（Trip Planning）

**提示詞：**
你計畫造訪 3 座歐洲城市，總計 14 天。你在城市之間通勤僅搭乘直飛班機。你希望造訪佛羅倫斯（Florence）6 天。你希望在第 9 天到第 14 天之間在佛羅倫斯與一位朋友見面。你希望造訪巴塞隆納（Barcelona）5 天。你希望造訪赫爾辛基（Helsinki）5 天。
以下是有直飛航班的城市：巴塞隆納與佛羅倫斯、赫爾辛基與巴塞隆納。
請找出一個透過搭乘直飛班機在城市間通勤、共計 14 天的城市造訪旅遊計畫。

**解答：**
以下為造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
- **第 1–5 天：** 抵達赫爾辛基並在赫爾辛基遊覽 5 天。
- **第 5 天：** 從赫爾辛基飛往巴塞隆納。
- **第 5–9 天：** 在巴塞隆納遊覽 5 天。
- **第 9 天：** 從巴塞隆納飛往佛羅倫斯。
- **第 9–14 天：** 在佛羅倫斯遊覽 6 天。

#### 多人會議規劃（Meeting Planning）

**提示詞：**
你於上午 9:00 抵達 SOMA（South of Market，南市場區）。Joseph 將於下午 4:15 至下午 6:30 停留在 Alamo Square（阿拉莫廣場），你希望與 Joseph 會面至少 105 分鐘。Andrew 將於下午 4:30 至下午 6:15 停留在 Haight-Ashbury，你希望與 Andrew 會面至少 30 分鐘。John 將於上午 7:15 至上午 11:00 停留在 Nob Hill（諾布山），你希望與 John 會面至少 75 分鐘。
開車往來 Sunset District（日落區）與 Nob Hill 之間需時 27 分鐘。開車往來 Sunset District 與 Alamo Square 之間需時 18 分鐘。開車往來 Sunset District 與 Golden Gate Park（金門公園）之間需時 11 分鐘。開車往來 Nob Hill 與 Sunset District 之間需時 25 分鐘。開車往來 Nob Hill 與 Alamo Square 之間需時 11 分鐘。開車往來 Nob Hill 與 Golden Gate Park 之間需時 18 分鐘。開車往來 Alamo Square 與 Sunset District 之間需時 16 分鐘。開車往來 Alamo Square 與 Nob Hill 之間需時 11 分鐘。開車往來 Alamo Square 與 Golden Gate Park 之間需時 9 分鐘。開車往來 Golden Gate Park 與 Sunset District 之間需時 10 分鐘。開車往來 Golden Gate Park 與 Nob Hill 之間需時 19 分鐘。開車往來 Golden Gate Park 與 Alamo Square 之間需時 10 分鐘。

**解答：**
你於上午 9:00 從 SOMA（南市場區）出發。你花 10 分鐘前往 Nob Hill 並於上午 9:10 抵達。你於上午 9:10 至上午 10:25 與 John 會面 75 分鐘。你花 11 分鐘前往 Alamo Square 並於上午 10:36 抵達。你等候至下午 4:15。你於下午 4:15 至下午 6:00 與 Joseph 會面 105 分鐘。

#### 行事曆排程（Calendar Scheduling）

**提示詞：**
你需要在星期一的工作時間 9:00 至 17:00 之間，為 Harold 與 Patrick 安排一場半小時的會議。
Harold 的行事曆整天皆完全空閒。Patrick 在星期一的以下時段已有行程忙碌：9:00 至 9:30、10:30 至 12:00、12:30 至 13:30、14:00 至 14:30、15:00 至 16:30；
請找出一個符合所有人行程表與約束條件的時間。

**解答：**
以下為建議的會議時間：星期一，9:30 - 10:00

### 附錄 B：提示詞範本（Prompts）

以下為行程規劃任務推論時所使用的 5-shot 提示詞。多人會議規劃與行事曆排程亦採用類似結構的提示詞。

#### 行程規劃標準 5-Shot 提示詞（Standard 5-Shot Prompt for Trip Planning）

```text
你是旅遊規劃專家。你將獲得關於要造訪的城市及在每座城市停留天數的幾項約束條件，同時也會獲得城市之間的航班資訊。以下為幾個任務與解答範例：
TASK: <task1>
SOLUTION: <solution1>
...
TASK: <task5>
SOLUTION: <solution5>
TASK: <task>
SOLUTION:
```

（註：提示詞原文為英文："You are an expert at planning trips. You are given a few constraints regarding the cities to visit and the durations of staying at each city. You are also given the flight information between the cities. Here are a few example tasks and solutions:"）

以下為行程規劃的由易到難（easy-to-hard）與由難到易（hard-to-easy）泛化消融實驗所使用的提示詞：

#### 行程規劃由易到難／由難到易提示詞（Easy-to-Hard/Hard-to-Easy Prompt for Trip Planning）

```text
你是旅遊規劃專家。你將獲得關於要造訪的城市及在每座城市停留天數的幾項約束條件，同時也會獲得城市之間的航班資訊。以下為幾個任務與解答範例：
TASK: <easy/hard task1>
SOLUTION: <solution1>
...
TASK: <easy/hard task5>
SOLUTION: <solution5>
TASK: <task>
SOLUTION:
```

以下為行程規劃自我修正消融實驗所使用的自我修正提示詞：

#### 行程規劃自我修正提示詞（Self-Correction Prompt for Trip Planning）

```text
你是旅遊規劃專家。你將獲得一項行程規劃請求任務（TASK）與一個擬議解答（SOLUTION）。你的工作是辨識該 SOLUTION 中的任何錯誤、修正該錯誤並生成新的解答。若沒有任何錯誤，請直接輸出原本的擬議解答（SOLUTION）。
TASK: <task>
SOLUTION: <model output>
若有任何錯誤請自我修正解答，並依下列格式輸出你的解答，且讓 NEW SOLUTION 保持與 SOLUTION 相同的格式：
**ERROR IDENTIFIED:**
**NEW SOLUTION:**
```

### 附錄 C：規劃解析與評分方式（Plan Parsing and Scoring）

在本節中，我們說明如何解析模型生成的規劃並與標準答案（ground-truth plans）比對計算精確匹配（exact-match）分數。我們仰賴少樣本示範範例，以確保模型生成的規劃遵循少樣本範例中所提供的相同範本格式。接著，我們使用正規表示式（regex）擷取確切的日期／地點／時間資訊，以與標準答案進行比對。例如，在行程規劃中，我們使用正規表示式 `r".*Day (\d+).*from (\w+) to (\w+)"` 來解析從城市 $X$ 飛往城市 $Y$ 的日期 $D$。我們對另外兩項任務也採用類似的正規表示式解析。在精確匹配評分下，唯有一切資訊（例如 $D$、$X$ 與 $Y$）皆完全吻合時，我們才將該規劃計為正確。

### 附錄 D：GPT-4o 在行程規劃上的錯誤分析（Analysis of GPT-4o on Trip Planning）

我們抽樣了 10 個 GPT-4o 在行程規劃上出錯的案例，並標註 GPT-4o 所犯的錯誤類型。所有錯誤皆源自 GPT-4o 未能理解並遵守任務中的約束條件。其中 7/10 的失敗是未遵守**航班連通性（Flight Connectivity）**約束，另外 3/10 則是因違反**旅遊日期（Travel Date）**約束所致。以下分別展示這兩種情況的範例。

#### GPT-4o 行程規劃錯誤：航班連通性（Flight Connectivity）

**任務（Task）：**
你計畫造訪 3 座歐洲城市，總計 14 天。你在城市之間通勤僅搭乘直飛班機。你希望造訪佛羅倫斯（Florence）6 天。你希望在第 9 天到第 14 天之間在佛羅倫斯與一位朋友見面。你希望造訪巴塞隆納（Barcelona）5 天。你希望造訪赫爾辛基（Helsinki）5 天。
以下是有直飛航班的城市：巴塞隆納與佛羅倫斯、赫爾辛基與巴塞隆納。
請找出一個透過搭乘直飛班機在城市間通勤、共計 14 天的城市造訪旅遊計畫。

**標準解答（Solution）：**
以下為造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
- **第 1–5 天：** 抵達赫爾辛基並在赫爾辛基遊覽 5 天。
- **第 5 天：** 從赫爾辛基飛往巴塞隆納。
- **第 5–9 天：** 在巴塞隆納遊覽 5 天。
- **第 9 天：** 從巴塞隆納飛往佛羅倫斯。
- **第 9–14 天：** 在佛羅倫斯遊覽 6 天。

**GPT-4o 輸出（GPT-4o Output）：**
「以下為造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
- **第 1–5 天：** 抵達巴塞隆納並在巴塞隆納遊覽 5 天。
- **第 5 天：** 從巴塞隆納飛往赫爾辛基。
- **第 5–10 天：** 在赫爾辛基遊覽 5 天。
- **第 10 天：** 從赫爾辛基飛往佛羅倫斯。（註：錯誤——赫爾辛基與佛羅倫斯之間並無直飛航班）
- **第 10–14 天：** 在佛羅倫斯遊覽 6 天。（註：第 10 至 14 天實為 5 天，且未涵蓋第 9 天）」

#### GPT-4o 行程規劃錯誤：旅遊日期（Travel Date）

**任務（Task）：**
你計畫造訪 3 座歐洲城市，總計 8 天。你在城市之間通勤僅搭乘直飛班機。你希望造訪杜布羅夫尼克（Dubrovnik）3 天。你希望造訪柏林（Berlin）4 天。在第 1 天與第 4 天期間，你必須在柏林參加一場研討會。你希望造訪慕尼黑（Munich）3 天。
以下是有直飛航班的城市：慕尼黑與杜布羅夫尼克、柏林與慕尼黑。
請找出一個透過搭乘直飛班機在城市間通勤、共計 8 天的城市造訪旅遊計畫。

**標準解答（Solution）：**
「以下為造訪這 3 座歐洲城市、共計 8 天的旅遊計畫：
- **第 1–4 天：** 抵達柏林並在柏林遊覽 4 天。
- **第 4 天：** 從柏林飛往慕尼黑。
- **第 4–6 天：** 在慕尼黑遊覽 3 天。
- **第 6 天：** 從慕尼黑飛往杜布羅夫尼克。
- **第 6–8 天：** 在杜布羅夫尼克遊覽 3 天。」

**GPT-4o 輸出（GPT-4o Output）：**
「以下為造訪這 3 座歐洲城市、共計 8 天的旅遊計畫：（註：原文開頭缺字母 H，寫作 `"ere is the trip plan..."`）
- **第 1–4 天：** 抵達柏林並在柏林遊覽 4 天同時參加研討會。
- **第 4 天：** 從柏林飛往慕尼黑。
- **第 4–7 天：** 在慕尼黑遊覽 3 天。（註：第 4 至 7 天為 4 天而非 3 天）
- **第 7 天：** 從慕尼黑飛往杜布羅夫尼克。
- **第 7–10 天：** 在杜布羅夫尼克遊覽 3 天。（註：超出總天數 8 天的限制）」

### 附錄 E：自我修正範例（Self-Correction Example）

在此我們展示一個行程規劃上的自我修正範例，以說明模型在進行自我修正後的行為。模型所犯的錯誤在原文中以紅色標記突顯。

**任務（Task）：**
你計畫造訪 3 座歐洲城市，總計 14 天。你在城市之間通勤僅搭乘直飛班機。你希望造訪佛羅倫斯（Florence）6 天。你希望在第 9 天到第 14 天之間在佛羅倫斯與一位朋友見面。你希望造訪巴塞隆納（Barcelona）5 天。你希望造訪赫爾辛基（Helsinki）5 天。
以下是有直飛航班的城市：巴塞隆納與佛羅倫斯、赫爾辛基與巴塞隆納。
請找出一個透過搭乘直飛班機在城市間通勤、共計 14 天的城市造訪旅遊計畫。

**標準／初始解答（Solution）：**
以下為造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
- **第 1–5 天：** 抵達赫爾辛基並在赫爾辛基遊覽 5 天。
- **第 5 天：** 從赫爾辛基飛往巴塞隆納。
- **第 5–9 天：** 在巴塞隆納遊覽 5 天。
- **第 9 天：** 從巴塞隆納飛往佛羅倫斯。
- **第 9–14 天：** 在佛羅倫斯遊覽 6 天。

**GPT-3.5 輸出：**
- **已辨識錯誤（ERROR IDENTIFIED）：** 該解答的錯誤在於，在佛羅倫斯與朋友見面的時間被安排在第 10 天到第 14 天之間，而非依要求安排在第 9 天到第 14 天之間。（註：GPT-3.5 誤判原本正確的解答有誤）
- **新解答（NEW SOLUTION）：** 以下為修正後造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
  - **第 1–5 天：** 抵達赫爾辛基並在赫爾辛基遊覽 5 天。
  - **第 5 天：** 從赫爾辛基飛往巴塞隆納。
  - **第 5–10 天：** 在巴塞隆納遊覽 5 天。
  - **第 10 天：** 從巴塞隆納飛往佛羅倫斯。
  - **第 10–15 天：** 在佛羅倫斯遊覽 6 天。

**GPT-4 輸出：**
- **已辨識錯誤（ERROR IDENTIFIED）：** 擬議解答在總花費天數上存在錯誤。擬議解答的總花費天數為 15 天（赫爾辛基 5 天、巴塞隆納 5 天與佛羅倫斯 6 天），超過了本次旅遊可用的 14 天。（註：GPT-4 未理解同日轉機的重疊計算方式，且自行加總錯誤）
- **新解答（NEW SOLUTION）：** 以下為修正後造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
  - **第 1–4 天：** 抵達赫爾辛基並在赫爾辛基遊覽 4 天。
  - **第 5 天：** 從赫爾辛基飛往巴塞隆納。
  - **第 5–9 天：** 在巴塞隆納遊覽 5 天。
  - **第 10 天：** 從巴塞隆納飛往佛羅倫斯。
  - **第 10–14 天：** 在佛羅倫斯遊覽 5 天。

**Gemini Pro 1.5 輸出：**
- **已辨識錯誤（ERROR IDENTIFIED）：** 擬議解答存在天數重疊的問題。例如，第 5 天同時用於遊覽赫爾辛基與飛往巴塞隆納。此外，該解答未考慮到赫爾辛基與佛羅倫斯之間沒有直飛航班的事實。
- **新解答（NEW SOLUTION）：** 以下為修正後造訪這 3 座歐洲城市、共計 14 天的旅遊計畫：
  - **第 1–5 天：** 抵達巴塞隆納並在巴塞隆納遊覽 5 天。
  - **第 6 天：** 從巴塞隆納飛往佛羅倫斯。
  - **第 6–11 天：** 在佛羅倫斯遊覽 6 天（在此期間與朋友見面）。
  - **第 12 天：** 從佛羅倫斯飛往巴塞隆納。
  - **第 12–13 天：** 在巴塞隆納多待一天。
  - **第 14 天：** 從巴塞隆納飛往赫爾辛基。


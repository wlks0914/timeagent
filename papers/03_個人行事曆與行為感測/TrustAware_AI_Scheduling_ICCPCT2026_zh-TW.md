# 具備信心校準與失敗處理機制之信任感知 AI 排程系統

- **英文原題**：*Trust-Aware AI Scheduling with Confidence Calibration and Failure Handling*
- **作者**：Lotus, Meenu Gupta, Rakesh Kumar, Kuladeep Sandra（Chandigarh University / Texas, USA）
- **出處／年份**：*2026 9th International Conference on Circuit, Power and Computing Technologies (ICCPCT 2026)*（IEEE 2026）
- **DOI / 連結**：`10.1109/ICCPCT70290.2026.11654929`（NCUE Jumper 入藏號：`edseee.11654929`；IEEE 閉源會議論文，已由 Jumper 擷取完整書目與摘要）

---

## 一、完整摘要繁體中文翻譯

智慧排程系統的普及使得個人行事曆管理與會議排程得以高度自動化；然而，現有實務做法大多僅聚焦於「最佳化排程效率」，卻忽略了**使用者信任度（user trust）**、**決策過程的可見性／透明度（visibility of decision making）**以及**面對失敗時的韌性（resilience to failure）**。這種疏忽經常導致不可靠的自動化操作、**幻覺出的虛假約束（hallucinated constraints）**，並迫使使用者頻繁手動介入收拾殘局。

本文提出一套**信任感知 AI 排程系統（Trust-Aware AI Scheduling System）**，將「**信心校準（Confidence Calibration）**」與「**系統化失敗處理（Systematic Failure Management）**」深度整合進排程管線中。本系統將**約束滿足求解（Constraint Satisfaction）**與 AI 情境推理相結合，以產生可信且易於理解的排程決策。我們在涵蓋不同約束密度、優先級與語意模糊度（levels of ambiguity）的 100 組合成排程情境上對系統進行測試，並提出一套以信任為核心的量化評估指標體系：
1. **信心校準誤差（Confidence Calibration Error, CCE）**
2. **使用者干預率（Intervention Rate, IR）**
3. **解釋清晰度影響（Explanation Clarity Impact, ECI）**
4. **學習收斂速度（Learning Velocity, LV）**

實驗數據表明，本系統能達到 **87.8%** 的排程準確率、**0.075** 的極低信心校準誤差（CCE），以及 **21.4%** 的低人工干預率（IR），全面優於純規則式基線與純生成式 AI（GenAI-only）基線。這些結果凸顯了在 AI 排程系統中引入「信心門檻校準」與「顯式失敗恢復機制」對於提升決策穩健度與降低人工干預負擔的關鍵價值。

---

## 二、核心方法與信任工程設計

1. **語意解析信心校準與反問門檻（Confidence Calibration Gate）**：
   - 當自然語言輸入含有模糊時間（如「下週找時間」「大概下午」）或低信心抽取欄位時，系統不強行寫入排程，而是根據校準後的信心分數觸發確認卡片或主動釐清問題。
2. **系統化失敗管理（Systematic Failure Handling & Graceful Degradation）**：
   - 當約束滿足求解器遭遇無解（Infeasible）或外部資料異常時，禁止靜默覆蓋或丟失既有行程，必須進入明確的失敗保護狀態並附帶清楚的原因說明與回退選項。
3. **四維信任評估指標（CCE / IR / ECI / LV）**：
   - 量化「系統有多確定才敢自動排（CCE）」、「使用者還需要動手改幾次（IR）」、「衝突解釋有沒有效（ECI）」。

---

## 三、關鍵實驗結論

- **純 GenAI 排程最大的致命傷是「帶著高信心胡亂排（High-Confidence Hallucination）」**，導致使用者必須花更多時間檢查與復原。
- **結合「信心門檻把關 ＋ 約束滿足求解 ＋ 失敗安全回退」能將人工干預率壓低至 21.4%**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **完美對應 TimeAgent 的三大安全機制**：
  1. **信心門檻與反問閘門**：直接對應 TimeAgent [validate.py](file:///Users/wlk/timeagent/backend/app/ingest/validate.py) 的 `LOW_CONFIDENCE = 0.6` 標黃警示與缺漏欄位（缺日期／開始／結束時間）強制反問。
  2. **失敗優雅降級**：直接對應 [external.py](file:///Users/wlk/timeagent/backend/app/external.py)（外部 API 失效標記 `unknown`、加 0 分鐘緩衝不腦補）與 [guard.py](file:///Users/wlk/timeagent/backend/app/guard.py)＋[snapshot.py](file:///Users/wlk/timeagent/backend/app/snapshot.py)（求解失敗或違規即整筆回滾、隨時可由 `snapshot_restore` 一鍵恢復）。
  3. **論文評估指標借鏡**：在撰寫專題與碩論實驗章節時，可引用本文提出的 **CCE、IR（干預率）、ECI（解釋清晰度）** 作為人機信任度評估指標。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## 具備信心校準與失敗處理機制之信任感知 AI 排程系統

**英文原題：** Trust-Aware AI Scheduling with Confidence Calibration and Failure Handling

**作者與機構：**
1. **Lotus** — 印度旁遮普邦莫哈利 昌迪加爾大學資訊科學系（Department of Computer Science, Chandigarh University, Mohali, Punjab, India），`kaushallotus2@gmail.com`
2. **Meenu Gupta** — 印度旁遮普邦莫哈利 昌迪加爾大學資訊科學系（Department of Computer Science, Chandigarh University, Mohali, Punjab, India），`meenu.e9406@cumail.in`
3. **Rakesh Kumar** — 印度旁遮普邦莫哈利 昌迪加爾大學資訊科學系（Department of Computer Science, Chandigarh University, Mohali, Punjab, India），`rakesh77kumar@gmail.com`
4. **Kuladeep Sandra** — 美國德州 獨立研究員（Independent Researcher, Texas, USA），`Kuladeepsandra@ieee.org`

### 摘要（Abstract）

智慧排程系統的普及使行事曆管理與會議排程得以自動化；然而，現行實務多聚焦於最佳化排程效率，卻未將使用者信任度、決策過程的可見性以及面對失敗的韌性納入考量。這種疏漏經常導致不可靠的自動化操作、幻覺產生的虛假約束，以及大量的人工干預。本文提出一套信任感知 AI 排程系統，將信心校準（confidence calibration）與系統化失敗管理（systematic failure management）的概念深度整合至排程流程中。本系統結合約束滿足（constraint satisfaction）與運用 AI 進行的情境推理（contextual reasoning），以產生可信且易於理解的排程決策。系統在一個包含 100 組合成排程情境的資料集上進行測試，這些情境涵蓋不同程度的約束條件、優先順序與語意模糊度。本架構提出採用以信任為基礎的評估指標，包含信心校準誤差（Confidence Calibration Error, CCE）、干預率（Intervention Rate, IR）、解釋清晰度影響（Explanation Clarity Impact, ECI）與學習速度（Learning Velocity, LV），用以評估系統效能與使用者對齊程度。實驗數據顯示，本系統能達到 87.8% 的排程準確率、0.075 的 CCE 以及 21.4% 的干預率，表現優於純規則式（rule-based）與純生成式 AI（GenAI-only）基線模型。這些結果凸顯了在以 AI 為基礎的排程系統中，納入經過校準的信心機制與具備失敗意識之系統設計，對於提升決策健全度以及降低使用者干預必要性之重要性。

**索引詞（Index Terms）：** 人工智慧排程（Artificial Intelligence Scheduling）、信任感知系統（Trust-Aware Systems）、信心校準（Confidence Calibration）、失敗管理（Failure Management）、大型語言模型（Large Language Models）、約束滿足（Constraint Satisfaction）、人機互動（Human-AI Interaction）

---

### I. 緒論（INTRODUCTION）

在當代學術與職場環境中，安排會議與活動的過程是一套涉及多方參與者、各類限制條件與情境相依性的複雜協調系統。隨著複雜度提升，人工排程不僅沒有效率且容易出錯，因此亟需智慧化自動化系統的輔助。

傳統排程系統建立於規則式（rule-based）方法與預先設定的約束之上，這類系統僅在結構化環境中有效，無法針對使用者不斷變動的偏好做出調適。基於學習的方法透過模擬使用者行為並實現個人化排程來克服此一缺陷。透過回顧使用者偏好與行事曆脈絡來安排事件的研究顯示，歷史排程資料可用於推斷使用者的偏好與情境模式 [1]。

處理複雜互動與非結構化輸入的能力，使以 AI 為基礎的排程系統成為極受矚目的研究主題。另一類稱為多代理排程助理（multi-agent scheduling assistant）的系統，則透過協作式推理來協調智慧代理，進而自動化整個協調流程 [2]。大型語言模型（LLMs）增強了 AI 系統的泛化能力，使系統得以在具體脈絡下理解自然語言輸入。這類結構化模型能產生結構化輸出，因此相當適用於排程應用。

提示策略（prompting strategies）透過促進複雜議題中的中階推理來強化推理能力。思維鏈提示（Chain-of-Thought prompting）能提升語言模型的多步驟推理能力，並改善決策的一致性 [3]。

儘管已取得這些進展，可靠性依然是以 AI 為基礎之排程系統面臨的關鍵課題。信心估計（confidence estimates）校準不當會導致過度自信的預測與錯誤決策，同時削弱使用者信任。現代神經網路往往產生不準確的信心估計，使得預測結果並不可靠 [4]。語言模型中的幻覺（hallucination）是另一項重大挑戰：在此情況下，系統會產生看似合理但實際錯誤、甚至與約束條件相抵觸的輸出。關於大型語言模型幻覺的研究揭示了此類錯誤的存在，並指出必須採取有效緩解措施以減少其發生 [5]。

為克服上述問題，本文提出一套信任感知 AI 排程系統，將信心校準與結構化失敗管理整合至決策流程之中。該系統結合以 AI 為基礎的情境推理與約束滿足技術，同時兼顧彈性與一致性。系統的自動化程度由一套以信心為基礎的決策機制進行動態控制，該機制會依據預測的可靠性自我調適，以在系統自主性與使用者控制權之間取得平衡。

此外，本論文提出了以信任為基礎的評估指標，包括信心校準誤差（CCE）、干預率（IR）、解釋清晰度影響（ECI）與學習速度（LV）。同時也建立了一套失敗分類體系（failure taxonomy），用以偵測並解決諸如約束違反與幻覺決策等問題。

本研究的主要貢獻如下：首先，為提升排程可靠性，提出了一個具備信心校準機制的決策框架；其次，以有系統的方式提出失敗分類體系，以增強系統強健性；第三，建構了一套結合基於約束之最佳化與 AI 驅動推理的混合式架構；最後，提供了一套詳盡的評估框架，用以衡量信任度與人機互動表現。

本論文其餘章節架構如下：第 II 節回顧相關文獻；第 III 節說明所提出之方法論；第 IV 節呈現數學建模；第 V 節探討實驗設計與結果分析；最後於第 VI 節對本論文進行總結與未來展望。

---

### II. 文獻回顧（LITERATURE REVIEW）

智慧排程系統已從早期基於規則的排程系統，演進至資料驅動與 AI 排程系統。儘管早期系統側重於確定性約束管理，近期進展則運用機器學習與大型語言模型（LLMs），以實現具備調適性與情境感知能力的排程。

#### A. 傳統排程系統（Traditional Scheduling Systems）

早期的排程方法依賴基於規則與啟發式的演算法，在給定一組約束條件下尋找可用時段。這類技術在結構良好的環境中運作順暢，但缺乏處理動態使用者偏好的彈性。由 A. Vaswani 等人 [6] 提出的 Transformer 架構首次實現了大規模序列建模，並奠定了現代以 AI 為基礎之排程系統的技術基礎。

#### B. 基於機器學習之排程方法（Machine Learning-Based Scheduling Approaches）

基於機器學習的系統能根據觀察到的使用者過往排程偏好歷史來改善排程品質。這類方法在個人化方面表現良好，但往往缺乏可解釋性（interpretability）。正如 Y. Zhang 等人 [7] 所證實，具備解釋意識（explanation-conscious）的系統能大幅提升使用者對 AI 引導決策的信任感與理解度。

#### C. 基於大型語言模型之排程系統（LLM-Based Scheduling Systems）

超大型語言模型使排程系統能夠處理自然語言輸入並理解情境脈絡關係。然而，這類模型有產生錯誤輸出的傾向。S. Lin 等人 [8] 的研究指出，語言模型經常以高度自信的口吻給出錯誤回應，這對系統的可靠性構成了嚴峻質疑。

#### D. 推理與工具增強型 AI 系統（Reasoning and Tool-Augmented AI Systems）

最新研究致力於透過結構化提示與整合外部工具來強化 AI 系統的推理能力。由 S. Yao 等人 [9] 提出的「推理與行動（ReAct）」框架可用於改善決策品質。此外，T. Schick 等人 [10] 也證明了語言模型可透過訓練學會使用外部工具，進而提升推理能力與準確度。

#### E. AI 系統中的信心校準（Confidence Calibration in AI Systems）

為了在人工智慧系統中做出值得信賴的預測，進行信心校準實屬必要。不當的校準會導致過度自信的輸出與不可靠的決策。這凸顯了在以 AI 為基礎的決策系統中引入校準機制的重要性。

#### F. 幻覺與可靠性挑戰（Hallucination and Reliability Challenges）

基於大型語言模型之系統的一項主要弱點在於容易產生幻覺。C. George 與 A. Stuhlmuller [11] 提出了基於驗證的策略以降低幻覺發生的頻率。A. T. Kalai 與 S. S. Vempala [12] 更進一步證明，即使是經過校準的語言模型，依然不可避免地會產生一定程度的幻覺。

#### G. 信任與人機互動（Trust and Human-AI Interaction）

信任校準是影響 AI 系統能否獲得採用的關鍵因素。A. Ryser [13] 指出，將使用者的信任程度與模型的真實可靠性對齊至關重要，藉此避免使用者對 AI 系統產生過度依賴。

#### H. 高信心錯誤與綜述文獻（High-Confidence Errors and Surveys）

當自動化系統做出高信心卻錯誤的預測時，往往伴隨高度風險。A. Simhi 等人 [14] 指出，模型經常針對錯誤結果給出極高的信心水準。A. Alansari 與 H. Luqman [15] 對大型語言模型中的幻覺現象進行了全面性綜述，深入剖析了多樣化的成因與緩解策略。大規模語言模型的發展亦促成了跨任務的泛化能力；例如 T. B. Brown 等人 [16] 證明了大型語言模型具備高效的泛化能力，但在高風險決策情境下亦帶來潛在風險。

AI 系統的最新發展聚焦於擴展性、安全性與現實環境中的高效決策。M. Sharma 與 A. Jain [17] 提出了一種結合深度特徵萃取與最佳化方法的資料驅動模型，用以提升雲端系統的可靠性。同樣地，M. Singh 等人 [18] 探討了適用於可擴展即時 AI 系統的聯邦式與生成式架構，其中分散式智慧在複雜決策中扮演了核心角色。這些策略皆與本研究所提出架構在信任、彈性與系統強健性上的訴求相互呼應。

---

### III. 研究方法（PROPOSED METHODOLOGY）

本節將介紹所提出的信任感知 AI 排程系統，其目標在於產生可信、可解釋且具備調適性的排程決策。該系統將約束滿足、基於 AI 的情境推理、信心校準與有組織的失敗管理整合至單一管線（pipeline）之中，核心目標是使自動化排程決策符合使用者期望，並確保系統的可靠性與透明度。

#### A. 系統架構（System Architecture）

所提出的系統遵循多層次架構設計，包含輸入處理、約束建模、情境推理、最佳化、決策制定以及基於回饋的學習等模組，如圖 1 所示。

![圖 1](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_1.png)

**圖 1：** 所提出之信任感知 AI 排程系統架構。

進入規劃系統的初始輸入包括電子郵件、行事曆行程與任務描述，這些資料首先會被轉換為結構化表示，其中包含時間區間、參與者空檔、優先順序以及情境脈絡資訊。接著，這些結構化表示會依序經過多個架構層級的處理，以確保排程行為的可靠性與調適能力。約束建模層（constraint modeling layer）負責區分硬約束（hard constraints）與軟約束（soft constraints），其中硬約束是在排程時必須嚴格滿足的條件，而軟約束則代表使用者的偏好或最佳化目標。情境推理層（contextual reasoning layer）運用基於 AI 的語意解析來釐清語意模糊之處、推斷使用者意圖，並從未排程的使用者請求中萃取出情境關聯。隨後，最佳化層（optimization layer）依據加權約束滿足分數與情境對齊分數，提出並篩選候選排程狀態；而決策層（decision layer）則運用信心估計來動態控管排程的自動化程度。與將最佳化與信心估計分開執行的傳統排程系統不同，本框架將信心評估直接嵌入排程管線之內，涵蓋信心校準、約束驗證與具備失敗意識的恢復機制。排程結果會依據其可靠程度，動態分派至「自動執行（automatic execution）」、「輔助推薦（assisted recommendation）」、「使用者確認（user confirmation）」或「人工處理（manual）」四種路徑。此外，該架構還包含一個閉迴路回饋機制（closed loop feedback mechanism），能根據歷史修正與互動紀錄持續更新使用者偏好表示與校準參數。這套信任回饋機制有助於減少可能因幻覺產生的排程操作、提升不確定情境下的可靠性，並確保全天候排程效能維持一致。本框架的關鍵創新在於將調適性信任建模與結構化排程最佳化緊密結合。

#### B. 信心估計模型（Confidence Estimation Model）

總信心分數 $C(s)$ 定義為模型信心 $C_{\text{model}}$、約束一致性 $C_{\text{constraint}}$ 與歷史可靠性 $C_{\text{history}}$ 之線性組合，定義如下：

$$
C(s) = \alpha \cdot C_{\text{model}} + \beta \cdot C_{\text{constraint}} + \gamma \cdot C_{\text{history}} \qquad (1)
$$

受限於（Subject to）：$C_{\text{model}} + C_{\text{constraint}} + C_{\text{history}} = 1$

$$
\alpha + \beta + \gamma = 1 \qquad (2)
$$

本研究採用基於驗證集的網格搜尋（grid search），以最小化信心校準誤差（CCE）為目標來最佳化權重參數。實驗調校結果顯示，在語意模糊的情境下，提高對約束一致性權重的依賴能顯著增強排程可靠性；反之，過度依賴模型信心則會導致幻覺風險上升。

此外，信心分數亦透過 Sigmoid 函數進行映射，以提供機率形式的信任詮釋：

$$
P(T \mid s) = \sigma(\lambda_1 C_{\text{model}} + \lambda_2 C_{\text{constraint}} + \lambda_3 C_{\text{history}}) \qquad (3)
$$

其中 $P(T \mid s)$ 代表排程被正確執行的機率，而 $\sigma(\cdot)$ 為 Sigmoid 激活函數。

#### C. 基於 AI 的情境推理（AI-Based Contextual Reasoning）

情境推理模組運用基於 Transformer 的語意解析技術，將非結構化的排程請求轉換為結構化的意圖表示。自然語言輸入會經過處理，以辨識排程所需的時間表達式、參與者實體、優先順序以及情境相依性。

針對使用者請求中的模糊之處，系統可透過產生查詢的多種可能詮釋，並依據情境相似度及與歷史使用者偏好的對齊程度進行排序來加以釐清。舉例來說，「安排明天下午（schedule tomorrow afternoon）」這類輸入會被展開為多個可能的時間區間並進行最佳化。

在實際執行排程之前，推理輸出會送交約束建模層進行驗證以提升可靠性。此交互驗證（cross-verification）機制能夠識別互相衝突或出於幻覺的排程動作，並確保所生成排程的可行性與情境一致性。

#### D. 最佳化與決策引擎（Optimization and Decision Engine）

最佳化引擎會依據約束的滿足情況及其與當前情境的關聯性，生成多組候選排程。每組候選排程的效用分數（utility score）是根據加權約束滿足度與情境對齊度計算而得。

決策引擎藉由最大化此效用分數來挑選最佳排程。此外，系統亦透過信心估計機制，結合模型確定性、約束一致性與歷史表現來衡量每項決策的可靠性。此信心分數即構成後續調適性決策制定的基礎。

#### E. 基於信心之決策模型（Confidence-Based Decision Model）

本系統採用信心驅動的決策系統來動態管理自動化程度，如圖 2 所示。

![圖 2](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_2.png)

**圖 2：** 用於調適性排程自動化之基於信心的決策模型。

依據計算所得的信心分數 $C(s)$，系統使用預先定義的門檻將決策劃分為四個層級：
- 高信心水準的決策（$C(s) \ge \theta_1$）將由系統**自動執行**。
- 中等信心水準的決策（$\theta_2 \le C(s) < \theta_1$）允許**由使用者覆寫**（即輔助推薦模式）。
- 低信心水準的決策（$\theta_3 \le C(s) < \theta_2$）必須**經由使用者確認**。
- 極低信心水準的決策（$C(s) < \theta_3$）則**交由人工排程**。

此機制使系統能在自動化與使用者控制之間建立制衡關係，從而增進信任並將錯誤決策的風險降至最低。

#### F. 以信任為核心之評估指標（Trust-Centric Evaluation Metrics）

所提出的框架引入了超越傳統準確率的信任指標，以更全面地評估系統效能。**信心校準誤差（CCE）**衡量預測信心與實際正確性之間的一致性；**干預率（IR）**反映使用者繞過或覆寫系統決策的頻率，藉以表徵系統的可靠性；解釋內容對使用者信任程度的影響則以**解釋清晰度影響（ECI）**進行衡量；而效能隨時間推進的改善幅度則由**學習速度（LV）**加以量化。這些指標為系統效能及人機互動品質提供了清晰的評估依據。

#### G. 失敗分類體系與恢復機制（Failure Taxonomy and Recovery Mechanism）

為強化系統韌性，本文提出一套系統化的失敗分類體系，如圖 3 所示。

![圖 3](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_3.png)

**圖 3：** 所提出排程系統中的失敗分類體系與恢復機制。

失敗類型涵蓋約束違反（constraint violations）、情境誤判（context misinterpretation）、幻覺約束（hallucinated constraints）、連鎖失敗（cascading failures）以及效能退化（performance degradation）。針對每一類別皆對應設計了恢復策略，包括回滾（rollback）、約束驗證（constraint validation）、備援機制（fallback mechanisms）與回饋修正（feedback correction）。這種結構化方法使得失敗的偵測與緩解得以系統化執行，進而大幅提升系統的可靠性與韌性。

#### H. 學習與調適框架（Learning and Adaptation Framework）

本系統配備一套基於回饋的學習系統，能隨著使用者的互動不斷調整使用者偏好模型與校準參數。系統執行結果與使用者的修正行為將被用於精煉未來的預測表現。這項動態特性使系統得以隨時間持續進步，不僅提高決策準確率與降低干預率，也能緊密跟隨使用者行為的變化。

---

### IV. 數學建模（MATHEMATICAL FORMULATION）

本節針對所提出框架中的信任感知排程最佳化問題、信心估計流程以及以信任為核心的評估指標進行形式化數學定義。

#### A. 排程最佳化目標（Scheduling Optimization Objective）

假設 $S = \{s_1, s_2, \dots, s_n\}$ 為所有可行排程候選方案之集合，則最佳排程 $s^*$ 定義為：

$$
s^* = \arg\max_{s \in S} \sum_{i=1}^{m} w_i f_i(s) \qquad (4)
$$

其中 $f_i(s)$ 表示第 $i$ 項約束的滿足分數，而 $w_i$ 表示該約束的權重。隨後，最佳化程序會對候選排程執行連續迭代改進，直到達成收斂條件為止：

$$
|U_{t+1} - U_t| < \epsilon \qquad (5)
$$

其中 $U_t$ 為第 $t$ 次迭代時的排程效用值，而 $\epsilon$ 為收斂門檻。

#### B. 約束滿足建模（Constraint Satisfaction Modeling）

$$
f_i(s) = \begin{cases}
1, & \text{if constraint } i \text{ is satisfied（若滿足約束 } i \text{）} \\
0, & \text{otherwise（否則）}
\end{cases} \qquad (6)
$$

此外，部分軟約束亦可取 $[0, 1]$ 區間內的數值，用以表示該偏好的部分滿足程度。

#### C. 信心估計模型（Confidence Estimation Model）

對於任一候選排程 $s$，其信心分數計算如下：

$$
C(s) = \alpha \cdot C_{\text{model}} + \beta \cdot C_{\text{constraint}} + \gamma \cdot C_{\text{history}} \qquad (7)
$$

其中 $C_{\text{model}}$、$C_{\text{constraint}}$ 與 $C_{\text{history}}$ 分別代表模型自身的信心、與約束之間的一致性以及歷史可靠性。

$$
\alpha + \beta + \gamma = 1 \qquad (8)
$$

本模型利用網格搜尋對權重參數進行驗證與調整，目標在於最小化信心校準誤差（CCE）。實證結果表明，賦予約束一致性較高的權重有助於提升模糊情境下的排程可靠性；相對地，高度依賴模型信心則會提高產生幻覺的可能性。信心分數亦會經由 Sigmoid 函數進行映射，以提供機率層面的信任詮釋：上述三個信心分量分別對應模型信心、約束一致性與歷史可靠性，執行可信排程的機率記為 $P(T \mid s)$，而 Sigmoid 激活函數記為 $\sigma(\cdot)$。

#### D. 基於信心之決策策略（Confidence-Based Decision Policy）

$$
D(s) = \begin{cases}
\text{Auto（自動執行）}, & C(s) \ge \theta_1 \\
\text{Assist（輔助推薦）}, & \theta_2 \le C(s) < \theta_1 \\
\text{User（使用者確認）}, & \theta_3 \le C(s) < \theta_2 \\
\text{Manual（人工排程）}, & C(s) < \theta_3
\end{cases} \qquad (9)
$$

其中 $\theta_1 > \theta_2 > \theta_3$ 為具調適性的自動化決策門檻。

#### E. 信心校準誤差（Confidence Calibration Error）

$$
\text{CCE} = \frac{1}{N} \sum_{i=1}^{N} |C(s_i) - A(s_i)| \qquad (10)
$$

每一項排程決策 $s_i$ 皆對應一個二元變數 $A(s_i) \in \{0, 1\}$，用來指示排程決策 $s_i$ 是否正確（1 表示正確，0 表示錯誤）。

#### F. 干預率（Intervention Rate）

$$
\text{IR} = \frac{N_{\text{override}}}{N_{\text{total}}} \qquad (11)
$$

#### G. 解釋清晰度影響（Explanation Clarity Impact）

$$
\text{ECI} = T_{\text{with}} - T_{\text{without}} \qquad (12)
$$

#### H. 學習速度（Learning Velocity）

$$
\text{LV} = \frac{\Delta(1 - \text{CCE})}{\Delta t} \qquad (13)
$$

#### I. 失敗偵測準則（Failure Detection Criterion）

$$
F(s) = \begin{cases}
1, & \text{if } C(s) < \theta_3 \text{ or constraints are violated（若 } C(s) < \theta_3 \text{ 或違反約束）} \\
0, & \text{otherwise（否則）}
\end{cases} \qquad (14)
$$

---

### V. 實驗設計與結果分析（EXPERIMENT AND RESULT ANALYSIS）

本節介紹所提出之基於信任之 AI 排程演算法的實驗設計、評估指標與效能分析。分析範圍涵蓋排程準確率，以及能反映依賴程度、校準品質與使用者參與度的各項信任指標。

#### A. 實驗設置（Experimental Setup）

實驗建構方式為生成一個包含 100 組排程情境的合成資料集，藉以重現真實世界排程的複雜度。各項情境均涉及多位參與者、時間限制、優先順序與不同程度的語意模糊度，且資料集同時包含結構化約束條件與非結構化自然語言輸入。

資料集依 70% 訓練集與 30% 測試集的比例進行切分。納入比較的兩個基線系統分別為：
- **規則式系統（Rule-Based System）：** 採用預先定義的約束條件與確定性規則。
- **純生成式 AI 系統（GenAI-Only System）：** 直接使用 AI 生成排程，未搭配約束驗證或信心校準機制。

#### B. 評估指標（Evaluation Metrics）

本系統同時採用以信任為核心的指標與傳統指標進行衡量。其中「排程準確率（Scheduling Accuracy）」與「衝突偵測率（Conflict Detection rate）」用於衡量系統正確性；而「信心校準誤差（CCE）」、「干預率（IR）」、「解釋清晰度影響（ECI）」與「學習速度（LV）」則用於衡量系統可靠性與人機互動表現。

#### C. 基線效能（Baseline Performance）

規則式系統達到 71.3% 的排程準確率與 64.0% 的衝突偵測率。純生成式 AI 系統將準確率提升至 79.6%，但伴隨高達 0.18 的 CCE 以及 34.1% 的干預率，顯示其自動化過程並不够可靠。重複實驗試驗皆顯示，純生成式 AI 架構存在一致性的過度自信（overconfidence）行為，特別是在包含彼此衝突之軟約束與不完整情境資訊的情境下更為明顯。

#### D. 所提出模型之效能（Proposed Model Performance）

所提出之架構在所有評估指標上均顯著優於基線系統，達到 87.8% 的排程準確率以及 85.6% 的衝突偵測準確率。信心校準誤差（CCE）降低至 0.075，而干預率亦降至 21.4%，代表更高的可靠性以及更少的人工修正需求。本架構同時取得 +0.14 的解釋清晰度影響（ECI）與 0.024 的學習速度（LV），展現出隨時間推移在信任對齊與調適性排程上的正向趨勢。

針對重複實驗試驗所進行的統計評估顯示，所觀察到的效能提升具備統計一致性。所提出模型在排程準確率上的 95% 信賴區間為 $\pm 2.1\%$，在 CCE 上的信賴區間則為 $\pm 0.008$。第二組配對顯著性檢定亦證實，本模型與基線方法之間存在統計上顯著的差異（$p < 0.05$）。

#### E. 比較分析（Comparative Analysis）

**表 I：排程系統效能比較（PERFORMANCE COMPARISON OF SCHEDULING SYSTEMS）**

| 評估指標（Metric） | Rule-Based | GenAI-Only | Proposed |
| :--- | :---: | :---: | :---: |
| Accuracy (%) | 71.3 | 79.6 | 87.8 |
| Conflict Detection (%) | 64.0 | 73.2 | 85.6 |
| CCE | N/A | 0.18 | 0.075 |
| IR (%) | N/A | 34.1 | 21.4 |
| ECI | N/A | +0.07 | +0.14 |

為了更直觀地呈現效能差異，圖 4 展示了各項關鍵指標的比較結果。

![圖 4](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_4.png)

**圖 4：** 不同系統之間排程效能之比較。

所提出的系統在所有指標上均展現出穩定且一致的改進，特別是在維持高準確率的同時大幅降低了使用者干預率。

#### F. 信任指標分析（Trust Metrics Analysis）

與主要關注正確性的傳統排程指標不同，本文提出的以信任為核心之指標能夠量化系統的可靠性、校準品質、可解釋性影響以及調適性學習行為。CCE 數值越低，代表使用者的信心與系統所做決策的真實正確性之間對齊得越好；而干預次數越少，則代表使用者對自動化決策的信任度越高。此外，數據亦顯示學習速度有所提升，驗證了本架構能根據過去的回饋互動逐步改善排程行為的能力。

**表 II：以信任為核心之指標比較（TRUST-CENTRIC METRICS COMPARISON）**

| 評估指標（Metric） | GenAI-Only | Proposed |
| :--- | :---: | :---: |
| CCE | 0.18 | 0.075 |
| Intervention Rate (%) | 34.1 | 21.4 |
| ECI | +0.07 | +0.14 |
| Learning Velocity | 0.011 | 0.024 |

#### G. 信心校準分析（Confidence Calibration Analysis）

圖 5 展示了預測信心與實際正確性之間的對齊程度。

![圖 5](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_5.png)

**圖 5：** 比較預測信心與實際準確率之信心校準曲線。

相較於純生成式 AI 系統，本系統的曲線呈現出更佳的校準效果，顯示過度自信的現象已獲得有效抑制。

#### H. 消融實驗（Ablation Study）

**表 III：消融實驗結果（ABLATION STUDY RESULTS）**

| 系統配置（Configuration） | 準確率（Accuracy, %） |
| :--- | :---: |
| Full Model | 87.8 |
| Without Constraint Validation | 74.2 |
| Without Confidence Calibration | 79.1 |
| Without Learning Component | 83.5 |

消融實驗同時評估了個別元件對校準穩定性、干預行為以及排程準確率的影響。移除信心校準模組雖使推論時間略微減少，但卻導致信心校準誤差（CCE）上升以及使用者干預增加。同樣地，移除約束驗證雖提升了計算效率，卻大幅提高了可行性違反（feasibility violation）與排程輸出不一致的情況。敏感度分析亦顯示，即使信心門檻參數發生適度變動，所提出之架構仍能保持強健性。

![圖 6](./images/TrustAware_AI_Scheduling_ICCPCT2026/fig_6.png)

**圖 6：** 展示模型各元件對排程準確率影響之消融實驗。

上述結果證實，系統中的每一個元件均對整體效能有著顯著貢獻。

#### I. 失敗分析（Failure Analysis）

失敗分析顯示，透過系統化的恢復機制，本系統在處理約束違反、幻覺輸出以及連鎖錯誤方面均具有高度成效。剩餘的少數錯誤主要發生在存在彼此衝突之軟約束且語意高度模糊的情境中。

#### J. 結果討論（Discussion of Results）

這些研究發現表明，納入信心校準與失敗處理機制能顯著增強系統可靠性並減少不必要的使用者干預。新系統在自動化效率與使用者信任之間取得了良好平衡，使其具備應用於真實世界排程場景的實用潛力。

---

### VI. 結論與未來工作（CONCLUSION AND FUTURE WORK）

本論文提出了一套信任感知 AI 排程系統，透過引入信心校準與容錯切換控制（failover control），使自動化排程系統變得更加值得信賴且具實用性。本系統結合約束滿足與基於 AI 的情境推理，克服了現行系統的多項關鍵不足，例如缺乏信任對齊、校準不良以及容易產生幻覺決策等問題。為此，本研究亦引入了信心校準誤差（CCE）、干預率（IR）、解釋清晰度影響（ECI）與學習速度（LV）等以信任為基礎的評估指標，使系統效能與人機互動表現得以被整體性評估。實驗結果顯示，相較於傳統基線方法，所提出的系統在排程準確率、低干預率與校準表現上均更為優異，進一步驗證了其在平衡自動化與可靠性方面的有效性。

儘管已達成上述貢獻，本研究目前仍受限於採用合成資料以及對使用者互動的簡化建模，這些設定可能無法完全代表真實世界的複雜情況。下一階段的工作將在真實世界資料集與使用者研究（user studies）中測試本系統，以驗證其實務可行性。此外，未來亦可藉由導入調適性學習機制、強化情境理解能力以及採用更進階的可解釋性技術，來進一步提升系統效能。另一個深具潛力的未來研究方向，則是將本框架擴展並應用於多使用者協作環境與即時排程（real-time scheduling）場景之中。

---

### 參考文獻（REFERENCES）

- [1] D. Kim et al., "Learning User Preferences and Understanding Calendar Contexts for Event Scheduling," arXiv:1809.01316, 2018.
- [2] O. Wijerathne et al., "ScheduleMe: Multi-Agent Calendar Assistant," arXiv:2509.25693, 2025.
- [3] J. Wei et al., "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models," arXiv:2201.11903, 2022.
- [4] C. Guo et al., "On Calibration of Modern Neural Networks," ICML, 2017.
- [5] V. Rawte et al., "Hallucination in Large Language Models: A Survey," arXiv:2309.05922, 2023.
- [6] A. Vaswani et al., "Attention Is All You Need," NeurIPS, 2017.
- [7] Y. Zhang et al., "Effect of Confidence and Explanation on Accuracy and Trust Calibration in AI-Assisted Decision Making," arXiv:2001.02114, 2020.
- [8] S. Lin et al., "TruthfulQA: Measuring How Models Mimic Human Falsehoods," arXiv:2109.07958, 2021.
- [9] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," arXiv:2210.03629, 2023.
- [10] T. Schick et al., "Toolformer: Language Models Can Teach Themselves to Use Tools," arXiv:2302.04761, 2023.
- [11] C. George and A. Stuhlmuller, "Factored Verification: Detecting and Reducing Hallucination in Summaries of Academic Papers," arXiv:2310.10627, 2023.
- [12] A. T. Kalai and S. S. Vempala, "Calibrated Language Models Must Hallucinate," arXiv:2311.14648, 2023.
- [13] A. Ryser, "Calibrated Trust in Dealing with LLM Hallucinations," arXiv:2512.09088, 2025.
- [14] A. Simhi et al., "Trust Me, I’m Wrong: High-Certainty Hallucinations in LLMs," arXiv:2502.12964, 2025.
- [15] A. Alansari and H. Luqman, "Large Language Models Hallucination: A Comprehensive Survey," arXiv:2510.06265, 2026.
- [16] T. B. Brown et al., "Language Models are Few-Shot Learners," NeurIPS, 2020.
- [17] M. Sharma and A. Jain, "Securing Tomorrow’s Workforce: Data Analytics in Workday Cloud Ecosystems," *JICS*, vol. 1, no. 1, pp. 73–82, 2026.
- [18] M. Singh, M.-F. Horng, C.-C. Lo, and D. Vetrithangam, "Federated Paradigms and Generative Architectures for Scalable Real-Time Deep Learning," *Proc. IETACS*, 2025, pp. 208–214.


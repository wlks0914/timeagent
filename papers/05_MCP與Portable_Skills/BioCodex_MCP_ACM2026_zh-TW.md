# BioCodex：透過 MCP RunSpecs 與非同步 Slurm 排程執行之 HPC 原生代理工作流框架

- **英文原題**：*BioCodex: HPC-Native Agentic Genomics Workflows via MCP RunSpecs and Asynchronous Slurm Execution*
- **作者**：Carl Ehrett, Alex Feltus, Douglas Dawson, Zachary Gerstner, Tzu-Yu Chu（Clemson University）
- **出處／年份**：*ACM Conferences (PEARC / SC Workshop)*（ACM 2026，共 4 頁）
- **DOI / 連結**：`10.1145/3785462.3815873` ｜ 本地全文：[BioCodex_MCP_ACM2026.pdf](file:///Users/wlk/timeagent/papers/05_MCP%E8%88%87Portable_Skills/BioCodex_MCP_ACM2026.pdf)

---

## 一、完整摘要繁體中文翻譯

代理式 AI（Agentic AI）助理在加速科學探索與複雜任務處理上展現出高度潛力；然而，在正式生產級高效能運算（HPC）與關鍵排程環境中部署代理，必須額外滿足**佇列化排程執行（queued execution）**、**嚴格資源治理（resource governance）**與**可審計溯源（auditable provenance）**三大硬性要求。

本文提出 **BioCodex（palmetto-mcp）**——一個原生支援生產級排程器的 AI 工具框架，使 AI 助理能夠探索領域工具、**生成確定性的執行計畫（generate deterministic execution plans）**，並將重度運算任務非同步派發至 **Slurm 叢集排程器**。BioCodex 透過雙 **Model Context Protocol (MCP) 伺服器**將「**規劃（Planning）**」與「**排程執行（Execution）**」徹底解耦：
1. **規劃與驗證 MCP 伺服器**：負責嚴格驗證輸入參數，並簽發**帶有雜湊校驗碼的確定性執行規格產物（hash-verified RunSpec artifacts）**；
2. **排程執行 MCP 伺服器**：僅接受通過雜湊驗證的 RunSpecs，將其作為批次工作提交給底層確定性排程器（Slurm），並負責狀態輪詢、標準化結果回傳與審計日誌記錄。

在 Clemson 大學 Palmetto 生產叢集上的實際部署顯示，BioCodex 僅帶來極小的控制平面開銷，能在**進入排程器之前100% 攔截並拒絕任何被篡改或未經驗證的執行計畫（rejects tampered execution plans before scheduling）**，並穩定支援端到端複雜工作流。研究結果證明：「**確定性規劃產物（Deterministic Planning Artifacts）＋ 排程器原生 MCP 工具**」是將 AI 代理安全嵌入生產級排程環境的關鍵設計模式。

---

## 二、核心方法：Planning–Execution 解耦與 Hash-Verified 契約

1. **為什麼不能讓 LLM 直接呼叫底層排程器改狀態？**
   - LLM 在多輪對話中可能竄改先前已確認的參數，或傳入不合規的資源配置。
2. **Hash-Verified RunSpec（雜湊簽章之確定性規劃草稿）**：
   - **Step A（Draft & Validate）**：先由驗證工具檢查參數完整性與邊界約束，產生不可變的規劃草稿（RunSpec）並計算 SHA-256 雜湊／資料庫鎖定 ID。
   - **Step B（Execute & Audit）**：排程執行工具驗證該草稿狀態與簽章無誤後，才交由底層確定性排程器執行，並將輸入快照與輸出變更完整寫入可審計日誌。

---

## 三、關鍵實驗結論

- **MCP 控制平面延遲極低，且透過「草稿驗證** $\rightarrow$ **簽章產物** $\rightarrow$ **確定性排程器」兩段式契約，可達到 100% 防篡改與完整可重現溯源（Provenance）**。

---

## 四、對 TimeAgent 的借鏡與引用價值

- **與 TimeAgent 的「**`draft_event`**（草稿確認）** $\rightarrow$ **`solve_schedule_cpsat`**（CP-SAT 求解＋Guard 把關）** $\rightarrow$ **`snapshot`**（Git 式可審計快照）」工程模式完全一致**：
  - 引用這篇 ACM 2026 論文，可直接支撐 TimeAgent 在 MCP Server 層級將「**語意草稿建立（Drafting）**」與「**確定性求解寫入（CP-SAT Execution）**」分離的安全性設計。
  - 同時啟發我們在 v2 可為每次 `reschedule_run` 與 `snapshot` 加入 `payload_sha256` 雜湊校驗碼，進一步強化跨 Harness 審計溯源能力。

---

# 完整論文繁體中文全文翻譯

> 本節為論文全文逐段繁體中文翻譯（包含摘要、正文各章節、數學公式、表格、圖表說明與附錄；參考文獻保留英文原目）。

## BioCodex：透過 MCP RunSpecs 與非同步 Slurm 排程執行之 HPC 原生代理基因體學工作流程

**作者**：Carl Ehrett（CCIT – Research Computing and Data，克萊姆森大學 Clemson University，`cehrett@clemson.edu`）、Alex Feltus（Clemson University，`ffeltus@clemson.edu`）、Douglas Dawson（CCIT – Research Computing and Data，Clemson University，`dndawso@clemson.edu`）、Zachary Gerstner（Clemson University，`zigerst@clemson.edu`）、Tzu-Yu Chu（Clemson University，`tzuyuc@clemson.edu`）

**會議資訊**：*Practice and Experience in Advanced Research Computing (PEARC ’26)*，2026 年 7 月 26–30 日，美國明尼蘇達州明尼阿波利斯（Minneapolis, MN, USA），ACM，共 4 頁。DOI：`10.1145/3785462.3815873`（CC BY 4.0 授權）

### 摘要（Abstract）

代理式 AI（Agentic AI）助理在加速科學探索方面展現出高度潛力；然而，正式生產環境中的高效能運算（HPC）部署卻額外引入了諸如佇列化排程執行（queued execution）、資源治理（resource governance）與可審計溯源（auditable provenance）等硬性需求。本文提出 **BioCodex（`palmetto-mcp`）**——一個 HPC 原生的人工智慧工具框架，使助理得以探索科學工具、**生成確定性的執行計畫（generate deterministic execution plans）**，並將繁重運算非同步派發至 **Slurm 叢集**。BioCodex 透過兩個模型上下文協定（Model Context Protocol, MCP）伺服器將「規劃（planning）」與「執行（execution）」加以分離：一為 **bio 伺服器**，負責驗證參數並簽發**經過雜湊驗證的 RunSpec 產物（hash-verified RunSpec artifacts）**；二為 **Slurm 伺服器**，負責將 RunSpecs 作為批次工作提交、輪詢狀態，並擷取標準化結果與日誌。BioCodex 實際部署於克萊姆森大學（Clemson）的 Palmetto 叢集上，僅帶來微小的控制平面（control-plane）開銷，能在**進入排程之前攔截並拒絕任何遭篡改的執行計畫（rejects tampered execution plans before scheduling）**，並支援具代表性的端到端基因體學工作流程。這些結果顯示，「確定性規劃產物」搭配「排程器原生的非同步工具」，為將代理式助理嵌入正式生產級 HPC 環境提供了一項切實可行的設計模式。

- **CCS 計算分類概念（CCS Concepts）**：計算方法論（Computing methodologies）$\rightarrow$ 分散式計算方法、人工智慧；應用計算（Applied computing）$\rightarrow$ 生物資訊學；電腦系統組織（Computer systems organization）$\rightarrow$ 雲端計算。
- **關鍵字（Keywords）**：代理式 AI（agentic AI）、高效能運算（HPC）、Slurm、工作流程（workflows）、模型上下文協定（Model Context Protocol）、可重現性（reproducibility）、基因體學（genomics）。

---

### 1. 引言（Introduction）

進階研究計算（Advanced research computing）日益與 AI/ML 輔助的科學工作流程交會，涵蓋資料密集型生命科學領域 [13]。具備工具呼叫能力的大型語言模型（LLM）助理——即所謂「代理式（agentic）」系統——為科學計算提供了嶄新的介面層：研究人員可表達研究意圖，而助理則能組裝、參數化並執行計算步驟 [15]。然而，正式生產級 HPC 環境所施加的系統要求，並非一般常見的代理式工具呼叫模式所能直接滿足。共享叢集仰賴佇列化批次執行、受治理的資源請求以及可審計的溯源追蹤；反觀互動式助理工作流程則往往強調短時同步呼叫或臨時性的 shell 指令執行 [15]。

這項落差在基因體學（genomics）中尤為尖銳，因為其工作流程通常牽涉：（i）繁重的 CPU/GPU 運算、（ii）冗長的執行時間、（iii）複雜的軟體相依環境，以及（iv）受益於互動式引導的迭代實驗探索 [6, 7, 12]。在實務上，一個有效的助理必須能夠撰寫批次工作、將其提交至排程器、監控工作狀態並擷取輸出，同時整個過程必須以對多租戶（multi-tenant）基礎設施而言可審計且安全的方式進行 [2, 9]。

我們提出 **BioCodex（`palmetto-mcp`）**——一個用於 HPC 上計算生物學的 MCP 基礎 AI 工具框架。BioCodex 圍繞著一項簡明的核心主張設計而成：**為了成為 HPC 原生（HPC-native）系統，代理必須以非同步方式運作，並產出可被驗證、提交與檢視的確定性執行產物**。BioCodex 透過將規劃／驗證與執行分離來落實此項主張：將每一次執行表徵為具備基於雜湊之完整性驗證的確定性 `RunSpec` 產物。一個專責的 Slurm 控制平面伺服器負責將通過驗證的 RunSpecs 作為批次工作提交、輪詢工作狀態，並擷取結構化結果與日誌。

**主要貢獻（Contributions）**：這篇短篇論文（short paper）做出了三項貢獻：（1）我們描述了一套 HPC 原生代理式執行架構，透過雙 MCP 伺服器與確定性 RunSpecs 將規劃與執行分離；（2）我們報告了在克萊姆森大學 Palmetto 叢集上部署並為共享 HPC 實作操作護欄（operational guardrails）的實務經驗；（3）我們透過控制平面開銷量測、完整性檢驗與代表性工作流程驗證，對該設計進行系統性評估。

---

### 2. 背景與相關研究（Background and Related Work）

HPC 使用者通常仰賴 Nextflow、Snakemake 與 CWL 等工作流程系統來執行可重現的管線，並透過 Open OnDemand 等科學閘道器更便捷地存取共享基礎設施 [2, 5, 6, 12]。近期的代理式 AI 研究顯示基於 LLM 的助理能夠呼叫外部工具，但多數文獻假設的是短時同步呼叫，而非受佇列排程與資源治理約束的批次執行 [15]。BioCodex 以 MCP 作為工具探索與呼叫的互通層 [11]，同時將典型的工具呼叫模式擴充為結合確定性規劃產物與排程器原生之非同步執行，以契合基於 Slurm 的 HPC 環境 [9]。

---

### 3. BioCodex 架構（BioCodex Architecture）

BioCodex 受四大部署導向目標所指引：
1. **非同步、排程器原生的執行**：使繁重運算在 Slurm 批次工作中運行，而非阻塞在互動式助理進程中；
2. **確定性、可審計的執行產物**：使每項規劃好的執行皆能獨立於代理之外接受驗證與檢視；
3. **共享 HPC 上的操作安全性**：透過符合協定規範的通訊、完整的日誌擷取與受上限約束的資源請求實現；
4. **領域相關性與可遷移模式**：在支援基因體學工作流程的同時，架構設計對其他計算領域亦保持通用性。

#### 3.1 雙伺服器關注點分離（Two-server separation of concerns）

BioCodex 由兩個 MCP 伺服器加上一個工作執行時期（worker runtime）組成。**bio 伺服器（`palmetto-bio`）**暴露工具探索介面與領域工具（例如 `genomics.*`），負責驗證引數並簽發描述預期執行的確定性 `RunSpec`；其中數項基因體學介面與實作改編自 Biomni [8]。**Slurm 伺服器（`palmetto-slurm`）**透過三個 MCP 工具提供非同步控制平面：`hpc.submit_runspec` 將通過驗證的 `RunSpec` 提交為 Slurm 工作、`hpc.poll_status` 檢查排程器狀態，而 `hpc.fetch_result` 則取回標準化輸出與日誌。Slurm 隨後啟動一個工作進程，載入已驗證的酬載（payload）、執行選定的工具，並寫入包含 `result.json`、日誌及任何輸出檔案在內的執行產物。

#### 3.2 RunSpec 與 ExecutionResult（RunSpec and ExecutionResult）

BioCodex 中最核心的可重現性原語即為 **`RunSpec`**，其記錄了結構綱要版本（schema version）、工具識別碼、正規化引數（canonicalized arguments），以及一個計算為酬載 SHA-256 雜湊值的 `runspec_id`。Slurm 伺服器在提交前會先驗證該雜湊值，在不仰賴代理記憶或對話逐字稿的情況下，提供穩定的執行身分識別與篡改偵測能力 [5]。

已完成的執行會產出結構化的 **`ExecutionResult`**並持久化至 `result.json`，內容包含成功狀態、人類可讀摘要、結構化指標、警告訊息，以及可選的錯誤或資料欄位。RunSpec 與 ExecutionResult 共同定義了一份精簡契約，確保可審計的執行過程與機器可讀的結果擷取。每次執行都會在 `RUN_ROOT` 下建立一個標準化目錄，依序存放輸入、輸出、日誌、元資料、`result.json` 與 Slurm 提交產物。操作層面的防護措施包含：保護 MCP `stdio` 通訊通道的 `stdout` 輸出防護（stdout channel guarding）、對被呼叫工具進行穩健的子進程擷取（subprocess capture），以及透過組態設定套用對執行時間、CPU、記憶體與 GPU 請求的預設值與上限（caps）。

---

### 4. Palmetto 叢集實作與部署（Implementation and Deployment on Palmetto）

BioCodex 打包為 `palmetto-mcp`，並具備獨立的 bio、Slurm 與 worker 進入點（entrypoints）。一項關鍵的部署決策在於透過由 `PALMETTO_TOOL_PYTHON` 組態的外部工具直譯器，將輕量化的 MCP 控制平面與繁重的科學相依套件彻底解耦；這使得 MCP 伺服器能在極簡環境中運行，而實際工具執行則發生於預先佈建好基因體學相依套件的 conda、module 或容器環境棧之中 [10]。我們在克萊姆森大學的 Palmetto HPC 叢集上部署並評估了 BioCodex；該叢集採用 Slurm 排程器，並提供適用於基因體學與機器學習工作負載的異質 CPU/GPU 資源 [4, 9]。數項基因體學工具實作係改編自 Biomni [8]。

---

### 5. 評估（Evaluation）

我們沿著兩個主要主軸評估 BioCodex——**控制平面開銷（control-plane overhead）**與 **RunSpec 完整性（RunSpec integrity）**——並隨後在 Palmetto 上簡要驗證端到端工作流程執行。作為基線比較，我們採用標準手動路徑：由使用者透過 `sbatch` 提交 Slurm 腳本、透過 `squeue`/`sacct` 監控狀態，並直接從檔案系統輸出與日誌收集結果。

#### 5.1 編排開銷（Orchestration overhead）

本實驗測試 BioCodex 的驗證與擷取層是否維持在輕量級控制平面成本，而非成為執行時期瓶頸。因此我們使用極簡的 echo 類工作負載，將控制平面開銷與實際科學運算執行時間隔離開來。我們量測：（1）bio 伺服器端從工具呼叫至簽發已驗證 `RunSpec` 的 **RunSpec 生成時間**；（2）從呼叫 `hpc.submit_runspec` 至 Slurm 接受工作並回傳 job ID 的**提交延遲（submission latency）**；以及（3）`hpc.fetch_result` 取回已完成 `result.json` 的**結果擷取延遲（result-fetch latency）**。

在每條路徑各 100 次試驗中，BioCodex 呈現的中位數（四分位距 IQR）延遲分別為：RunSpec 生成 **5.21 ms (0.43)**、提交 **141.56 ms (35.57)**、結果擷取 **6.98 ms (1.32)**。直接呼叫排程器基線則較低，分別為 **0.025 ms (0.002)**、**101.49 ms (22.03)** 與 **3.64 ms (2.03)**。因此，BioCodex 僅以毫秒級別的尺度增添了確定性規劃、驗證與標準化擷取能力，同時將佇列化執行交還給 Slurm；上述計時視窗皆已排除佇列等待與實際工作執行時間。

未配備類似 BioCodex 系統的一般現成編碼代理（stock coding agent）仍可在 HPC 環境中運作；舉例而言，它可以為使用者草擬一份 Slurm 腳本以供檢視與提交。然而在缺乏如 BioCodex 的系統框架時，使用者必須明確指出相關輸入、軟體、環境與預期輸出，這需要耗費使用者可能並不具備的時間與專業知識。我們針對一項 DNABERT-2 任務進行了 50 次獨立 Codex 試驗以量測此「僅草擬（drafting-only）」基線——其中 DNABERT-2 是一種將 DNA 字串嵌入為數值向量以供下游分析的 Transformer 模型。在此案例中，手動上下文已事先提供本地端模型／快取、推論腳本、相容的 Python 環境以及一份 DNA 資料來源檔。試驗中並未實際提交 Slurm 工作；評估框架將草擬出的腳本文字實體化並對該產物進行評分。

> **圖 1 架構流程說明（BioCodex 控制平面與執行層分離架構）：**
> - **互動式控制平面（Interactive control plane）**：`LLM / MCP client` 呼叫 `palmetto-bio`（探索＋規劃）以產出已驗證的 `RunSpec`，隨後呼叫 `palmetto-slurm`（提交 submit / 輪詢 poll / 擷取 fetch）。
> - **排程器執行層（Scheduler execution）**：`palmetto-slurm` 透過 `sbatch` 提交 `RunSpec` 並啟動 `Slurm job + worker runtime`，並支援 `status` 查詢。
> - **確定性產物（Deterministic artifacts）**：工作執行時期寫入 `result.json` 與 `logs + outputs` 產物，再由 `palmetto-slurm` 的 `fetch` 介面取回標準化結果。

![圖 1](./images/BioCodex_MCP_ACM2026/fig_1.png)

**圖 1：** BioCodex 透過兩個 MCP 伺服器與提交至 Slurm 的確定性 RunSpecs，將規劃／驗證與執行加以分離。

由代理手動生成 Slurm 腳本準備流程所耗費的掛鐘時間（wall-clock time）中位數為 **48.597 秒**（IQR 44.411–58.043 秒）。在 50 個案例中有 **45 個案例**，代理在未獲明確指示前並未使用所提供的本地端 Python 環境。BioCodex 以確定性 RunSpec 生成取代了這種開放式的草擬與環境配置負擔——其量測中位數僅 **5.21 毫秒**——同時由 MCP 伺服器接管工具專屬的環境路徑、日誌記錄慣例、資源約束與有效性檢查。

#### 5.2 RunSpec 完整性（RunSpec integrity）

完整性實驗評估的是 RunSpec 生成與提交的契約，而非執行時期效能。因此我們聚焦於三項性質：**正規化穩定性（canonicalization stability）**、**對酬載修改的敏感度（sensitivity to payload modification）**，以及**在 Slurm 控制平面邊界上的強制執行（enforcement）**。我們利用一個輕量級本地測試框架，對確定性的 `fs.echo_text` 酬載（`text="integrity check", repeat=2`）進行測試，確認語意相同但編碼格式不同的酬載皆會映射至單一相同的 `runspec_id`。接著我們竄改工具名稱、引數或 schema 版本，並將產生的 RunSpecs 送入 `hpc.submit_runspec` 進行驗證。

在所有驗證測試案例中，**所有遭竄改的 RunSpecs 均在進入排程前即遭拒絕**。對工具名稱與引數的竄改會觸發「RunSpec ID 不符（RunSpec ID mismatch）」錯誤，而對 schema 版本的竄改則會無法通過 RunSpec schema 驗證。我們將此解讀為確鑿證據，證明 BioCodex 強制執行基於內容推導的穩定執行識別碼，並在提交當下即攔截遭篡改的執行計畫。

#### 5.3 工作流程驗證（Workflow validation）

我們亦在三項具代表性的癌症生物學工作流程上實際驗證了 BioCodex，以確認其控制平面能支撐非平凡（nontrivial）的科學運算執行：

1. **從頭建構基因集分析工作流程**：BioCodex 從一份乳癌基因清單出發，從頭建構了一套基因集分析工作流程 [1]。此類工作流程可協助生物學家探究與特定性狀（如腫瘤形成）相關的基因集合中，哪些分子功能呈現過度表現。BioCodex 生成程式碼以正規化冗餘基因名稱、查詢 ToppFun API 進行分子功能富集分析（enrichment analysis）[3]，並為全部五個轉移群組篩選與格式化富集結果。BioCodex 生成的工作流程與獨立手動執行的工作流程結果完全一致。
2. **防火牆內本地文獻假說生成**：BioCodex 支援對存放於克萊姆森大學防火牆後的本地文獻庫進行假說生成。從第一個工作流程所得的 16 篇乳癌相關文章起步，BioCodex 將 PDF 轉為純文字，並結合三層證據：基因清單、富集路徑（enriched pathways），以及自本地文章語料庫萃取出的機制主題（mechanistic themes）。所得假說將免疫活性、細胞程式死亡與腫瘤形成期間的微環境重塑連結起來，並在不到一小時內產出候選治療介入策略。
3. **協調 DNABERT2 基因體基礎模型工作流程**：BioCodex 協調了一項使用 DNABERT2 的工作流程，該模型為基於 DNA 序列（而非自然語言）訓練的基礎模型 [16]。其生物學問題在於短 DNA 區域是否包含可能開啟或關閉鄰近基因的調控「開關（switch）」模式。以 MCF10A 細胞中的 E2F 轉錄因子結合資料為例 [14]，經生物資訊學家審查確認後的 BioCodex 生成程式碼抽取了 DNA 序列、以本地 DNABERT2 模型進行向量嵌入、訓練出保留測試集（holdout）準確率達 **0.80** 的邏輯迴歸分類器，隨後並掃描全基因體以尋找更多潛在含開關區域。整個訓練與全基因體推論透過 Slurm 在**不到一分鐘**內完成，使用資源為 8 顆 CPU、1 張 A100 GPU 與 64 GB 記憶體。

綜合上述，這些工作流程證明了 BioCodex 能將互動式引導與叢集本地資料存取、API 驅動資料處理、大型結果檔案管理，以及圍繞 DNA 基礎模型嵌入的可重現 CPU/GPU 執行完美結合。

---

### 6. 討論（Discussion）

部署實踐中浮現出三項實務經驗教訓。第一，將規劃與執行分離能改善信任邊界，因為專責規劃伺服器能夠強制執行結構綱要並生成確定性產物，而執行伺服器則將自身權限嚴格限制於對排程器安全的操作。第二，非同步性必須成為一等公民：HPC 原生助理需要明確的提交（submit）、輪詢（poll）與擷取（fetch）原語，而非冗長的同步工具呼叫。第三，協定與日誌衛生至關重要，因為當 AI 用戶端期待嚴格的協定合規性時，`stdout` 通道防護與結構化執行產物能大幅降低操作失敗並簡化除錯流程。

當前的限制同樣明確。部分基因體學工具仍處於原型階段，或仰賴並非所有環境皆具備的外部工具鏈，而真實工作流程則帶有龐大的科學相依套件足跡，需要預先佈建軟體堆疊。現有的評估亦側重於編排與控制平面正確性，而非全面驗證所有工具與資料集上的生物學正確性。儘管本研究以基因體學為出發點，此更宏觀的架構模式應可遷移至其他需要可審計、長時間批次執行的領域，包括材料科學、氣候模擬、工程設計以及大規模機器學習工作流程 [13]。

---

### 7. 結論（Conclusion）

我們提出了 BioCodex，一個透過將規劃與執行分離，並採用非同步提交至 Slurm 的確定性、經雜湊驗證之 RunSpecs，使代理式助理更契合正式生產級 HPC 環境的 MCP 基礎框架。在克萊姆森大學的 Palmetto 叢集上，BioCodex 僅帶來微小的排程器端開銷，能在進入排程之前攔截並拒絕遭篡改的執行計畫，並以標準化的結果與日誌支援具代表性的端到端基因體學工作流程。我們相信此控制平面模式提供了一條務實途徑，能在保留安全性、可審計性與可重現性的同時，將代理式 AI 嵌入共享的 HPC 環境之中。

---

### 誌謝（Acknowledgments）

本研究部分使用了克萊姆森大學（Clemson University）Palmetto 叢集上的運算資源，該叢集受美國國家科學基金會（National Science Foundation）補助案 MRI 1228312、II NEW 1405767、MRI 1725573 與 MRI 2018069 支持。本文所表達之觀點未必代表美國國家科學基金會或美國政府之立場。

---

### 參考文獻（References）

[1] Xusheng Ai, Melissa C Smith, and F Alex Feltus. 2025. GEMDiff: a diffusion workflow bridges between normal and tumor gene expression states: a breast cancer case study. Briefings in bioinformatics 26, 2 (2025), bbaf093.

[2] Alan Chalker, Jeff Ohrstrom, Travis Ravert, Hazel Randquist, Matt Walton, Emily Moffat Sadeghi, Doug Johnson, David Hudak, Julie Ma, Joseph P. White, Robert L. Deleon, and Lee Liming. 2024. Open OnDemand: Connecting Computing Power With Powerful Minds. In Practice and Experience in Advanced Research Computing (PEARC ’24). ACM, New York, NY, USA, 1–8. doi:10.1145/3626203.3670538

[3] Jing Chen, Erin E. Bardes, Bruce J. Aronow, and Anil G. Jegga. 2009. ToppGene Suite for Gene List Enrichment Analysis and Candidate Gene Prioritization. Nucleic Acids Research 37 (2009), W305–W311. doi:10.1093/nar/gkp427

[4] Clemson University, Research Computing and Data. 2025. Palmetto Cluster User Resources. [https://docs.rcd.clemson.edu/palmetto/](https://docs.rcd.clemson.edu/palmetto/). Accessed 2026-03-27.

[5] Michael R. Crusoe, Sven Abeln, Alexandru Iosup, Peter Amstutz, John Chilton, Nebojša Tijanić, Brad Chapman, Brad Chilton, Hadrien Ménager, Stian Soiland-Reyes, et al. 2022. Methods Included: Standardizing Computational Reuse and Portability with the Common Workflow Language. Commun. ACM 65, 6 (2022), 54–63. doi:10.1145/3486897

[6] Paolo Di Tommaso, Maria Chatzou, Evan W. Floden, Pablo Prieto Barja, Emilio Palumbo, and Cedric Notredame. 2017. Nextflow Enables Reproducible Computational Workflows. Nature Biotechnology 35, 4 (2017), 316–319. doi:10.1038/nbt.3820

[7] Laleh Haghverdi, Maren Büttner, F. Alexander Wolf, Florian Buettner, and Fabian J. Theis. 2016. Diffusion Pseudotime Robustly Reconstructs Lineage Branching. Nature Methods 13, 10 (2016), 845–848. doi:10.1038/nmeth.3971

[8] Kexin Huang, Serena Zhang, Hanchen Wang, Yuanhao Qu, Yingzhou Lu, Yusuf Roohani, Ryan Li, Lin Qiu, Junze Zhang, Yin Di, et al. 2025. Biomni: A General-Purpose Biomedical AI Agent. bioRxiv (2025), 2025.05.30.656670.

[9] M Jette, C Dunlap, J Garlick, and M Grondona. 2002. SLURM: Simple Linux Utility for Resource Management. OSTI Software Manual (2002). [https://www.osti.gov/biblio/15002766](https://www.osti.gov/biblio/15002766)

[10] Gregory M. Kurtzer, Vanessa Sochat, and Michael W. Bauer. 2017. Singularity: Scientific Containers for Mobility of Compute. PLOS ONE 12, 5 (2017), e0177459. doi:10.1371/journal.pone.0177459

[11] Model Context Protocol. 2025. Model Context Protocol Specification. [https://modelcontextprotocol.io/specification/2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18). Version 2025-06-18.

[12] Felix Mölder, Kim Philipp Jablonski, Brice Letcher, Michael B. Hall, Christopher H. Tomkins-Tinch, Vanessa Sochat, Jan Forster, Soohyun Lee, Sven O. Twardziok, Alexander Kanitz, Andreas Wilm, Manuel Holtgrewe, Sven Rahmann, Sven Nahnsen, and Johannes Köster. 2021. Sustainable Data Analysis with Snakemake. F1000Research 10 (2021), 33. doi:10.12688/f1000research.29032.2

[13] National Academies of Sciences, Engineering, and Medicine. 2024. AI for Scientific Discovery: Proceedings of a Workshop. The National Academies Press, Washington, DC. doi:10.17226/27457

[14] Xiaoqin Xu, Mark Bieda, Victor X. Jin, Alina Rabinovich, Mathew J. Oberley, Roland Green, and Peggy J. Farnham. 2007. A Comprehensive ChIP-chip Analysis of E2F1, E2F4, and E2F6 in Normal and Tumor Cells Reveals Interchangeable Roles of E2F Family Members. Genome Research 17, 11 (2007), 1550–1561. doi:10.1101/gr.6783507

[15] Shunyu Yao, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, and Yuan Cao. 2023. ReAct: Synergizing Reasoning and Acting in Language Models. arXiv arXiv:2210.03629 (2023). doi:10.48550/arXiv.2210.03629

[16] Zhihan Zhou, Yanrong Ji, Weijian Li, Pratik Dutta, Ramana V. Davuluri, and Han Liu. 2024. DNABERT-2: Efficient Foundation Model and Benchmark for Multi-Species Genomes. In The Twelfth International Conference on Learning Representations. OpenReview.net, Vienna, Austria. [https://proceedings.iclr.cc/paper_files/paper/2024/file/b633e7052970b8f5aa1a69164d99e9e8-Paper-Conference.pdf](https://proceedings.iclr.cc/paper_files/paper/2024/file/b633e7052970b8f5aa1a69164d99e9e8-Paper-Conference.pdf)


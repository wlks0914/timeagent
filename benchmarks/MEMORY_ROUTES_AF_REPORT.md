# 本地端記憶系統路線實測報告（Routes a0 與 a–f｜Test-Mac 全隔離環境）

- **測試日期**：2026-11-26
- **硬體與推論架構（嚴格隔離）**：
  - **推論模型機（Main Mac `192.168.50.105` via SSH Tunnel `18000->8000`）**：僅提供無狀態 `oMLX` 推論端點（`http://127.0.0.1:18000/v1`），**未讀寫**主力機 `~/.openviking/data` 或 Port `1933` OpenViking 服務。
    - 主推論模型：`Qwen3.8-27B-oQ8h-mtp:nothink`（嚴格停用 thinking、`temperature=0.0`）
    - 向量嵌入模型：`Qwen3-VL-Embedding-8B-oQ8e`（4096 維度）
    - 語意重排模型：`Qwen3-Reranker-8B-oQ8e`
  - **記憶系統測試機（`test-mac` `192.168.50.117`，帳號 `wlk0615`）**：所有向量資料庫、圖譜引擎、記憶抽取管線與獨立 OpenViking HTTP Server（`http://127.0.0.1:11933`）全部安裝並執行於 `test-mac:~/memory_lab/` 專屬隔離環境。
- **測試腳本與完整原始追蹤檔（Raw Traces）**：
  - 基準腳本：[run_memory_routes_af.py](file:///Users/wlk/timeagent/benchmarks/run_memory_routes_af.py)
  - 隔離環境修補：[adapters.py](file:///Users/wlk/timeagent/backend/app/memory/adapters.py)
  - 總彙整 JSON：[summary.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/summary.json)
  - 套件版本清單：[env_versions.txt](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/env_versions.txt)
  - 獨立 OpenViking 設定與日誌：[ov.conf](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/ov.conf) · [ov_smoke.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/ov_smoke.log) · [ov_server.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/ov_server.log) · [ov_server_pass2.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/ov_server_pass2.log)

---

## 1. 實驗設計與評估集（42 則時間序紀錄 × 16 題雙切分評測）

為貼近真實個人時間管理助理會面臨的「長程雜訊、動態規則覆寫、效期失效、多跳整合、醫療與隱私規範」挑戰，我們在 `MEMORY_STREAM` 設計了按時間推進的 **42 則記憶流（`m01`–`m42`，2026-11-01 至 2026-11-26）**，包含：
- **16 則關鍵規則與覆寫事件**（含晨型作息、週二羽球永久改週四、拔智齒 11/09–11/15 限期禁晨會、期中熬夜取消恢復 23:30 睡、Python 除錯倍率 `2.0x -> 1.25x`、下雨 `>=70%` 室內替代與 `+10m` 緩衝、資策會參訪暫排後取消、醫療顯影劑 4 小時空腹、HRV `<35ms` 防爆肝保護、公開 `.ics` `[醫療與重要事項] 忙` 遮罩、14:00 後禁咖啡、雙螢幕轉接線存放處等）。
- **26 則日常干擾訊息（Distractors）**（咖啡店 Wi-Fi、牛肉麵、橘白貓照片、飲料訂購、隨身碟、裝水壺等）。

評測題庫分為兩組共 **16 題**（基準日期皆為 `TODAY_STR = "2026-11-26 (週四)"`）：
- **Dev（`D1`–`D8`，8 題）**：開發調校集，涵蓋偏好召回、動態覆寫、時效失效、工時校正、家庭邊界、跨校區多跳計算、抗雜訊與條件規則。
- **Held-out（`H1`–`H8`，8 題）**：盲測保留集，涵蓋作息覆寫、三人無衝突時段聚合（陳泓任×林廷翰×羽球課更新）、工作流倍率覆寫、`.ics` 隱私遮罩、跨會話線索、HRV 健康防線、已取消行程判空、咖啡因限制與健康指標。

---

## 2. 七大本地記憶路線總成績比較表（`a0` + `a`–`f`）

> 註：下表保留腳本原始字串比對分數（**Raw Acc** / **Partial**），同時附上根據原始追蹤 `raw_trace.json` 人工逐題稽核後的**語意正確題數（Semantic / Audit）**與**關鍵知識命中率（Context/Retrieval Recall）**，以避免只看死板子字串分數而誤判各系統真實表現。

| 路線 | 記憶架構與本地技術棧 | Raw Acc (`16題`) | Partial Avg | Dev (`D1–D8`) | Held-out (`H1–H8`) | Dynamic Update | Context / Retrieval Hit | Avg Prompt Tokens | Ingest 耗時 (ms) | Recall P50 / P95 (ms) | E2E P50 (ms) | 磁碟佔用 (KB) | 原始紀錄與除錯檔 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`a0`** | **TimeAgent `LiteMemoryProvider`**（舊版空白切詞，SQLite + Markdown） | `37.5%` (6/16) | `40.6%` | `12.5%` | `62.5%` | `60.0%` | **5/16 (31.2%)** *(註1)* | `237.3` | `7.6` | `1.9 / 2.4` | `2,020.8` | `169.9` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a0/raw_trace.json) · [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a0/attempt_1_error.log) |
| **`a0 (v2 CJK n-gram BM25)`** | **TimeAgent `LiteMemoryProvider` v2**（Hybrid CJK 2/3-gram + ASCII/時間 BM25，純 stdlib） | **`93.8%`** (15/16) | **`96.9%`** | **`100.0%`** | **`87.5%`** | **`100.0%`** | **`16/16 (100%)`** *(top-8)* | `678.2` | `12.5` | **`1.5 / 3.0`** | `3,624.9` | `169.9` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a0_cjk_bm25/raw_trace.json) *(註2)* |
| **`a`** | **Manual Markdown**（42 則全文注入 Context） | `75.0%` (12/16) | `87.5%` | `87.5%` | `62.5%` | `60.0%` | `16/16 (100%)` *(全注入)* | `2,336.2` | `0.1` | `0.6 / 0.7` | `2,585.1` | `5.9` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a/raw_trace.json) |
| **`b`** | **Full Vector RAG**（Qdrant + 8B Embed + 8B Rerank） | **`93.8%`** (15/16) | **`96.9%`** | **`100.0%`** | **`87.5%`** | **`100.0%`** | **`16/16 (100%)`** | `483.1` | `2,181.2` | `1,455.7 / 1,725.6` | `4,489.0` | `1,548.6` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_b/raw_trace.json) |
| **`c`** | **Fact Extraction**（Mem0 OSS `2.2.1` 本地抽取＋衝突解決） | `50.0%` (8/16) | `65.6%` | `50.0%` | `50.0%` | `60.0%` | `10/16 (62.5%)` *(19 條英語事實；遺失已餵入 `D4/D7/D8/H6/H8`，另 `m17` 未入 31 筆子集)* | `458.9` | **`192,799.1`** | `177.1 / 343.7` | `4,514.6` | `748.6` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_c/raw_trace.json) · [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_c/attempt_1_error.log) |
| **`d`** | **Bitemporal KG**（嵌入式 `Kuzu 0.11.3`＋時效邊標記） | `68.8%` (11/16) | `81.2%` | `75.0%` | `62.5%` | `80.0%` | **`16/16 (100%)`** *(摘要改寫關鍵字)* | `774.6` | **`277,456.3`** | `166.6 / 219.7` | `3,646.6` | `21.7` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_d/raw_trace.json) · [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_d/attempt_1_error.log) |
| **`e`** | **OS Virtual-Memory Paging**（Core RAM + Qdrant Archival Tool Loop） | **`93.8%`** (15/16) | **`96.9%`** | **`100.0%`** | **`87.5%`** | `80.0%` | **16/16** *(7 Core + 9/9 Archival)* | `1,261.7` | `2,401.0` | `138.9 / 174.4` *(9 次分頁)* | **`11,400.0`** | `1,548.6` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_e/raw_trace.json) |
| **`f`** | **Hierarchical Filesystem**（隔離 OpenViking `0.5.6` @ `127.0.0.1:11933`） | **`81.2%`** (13/16) | **`90.6%`** | **`100.0%`** | `62.5%` | `60.0%` | **`16/16 (100%)`** *(96 次真命中，0 降級)* | `745.8` | `49,294.7` | **`224.7 / 2,332.0`** | **`3,226.9`** | `9,887.3` | [raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_f/raw_trace.json) · [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_f/attempt_1_error.log) |

> **註 1（`a0` 舊版基線假陽性現象）**：`a0` 在 `H2`（三人共同空檔）並未檢索到隊友與羽球記憶，回答明確寫「無法回答該問題…完全缺失以下必要資訊」，但因句子裡複述了題目字串「週一」，意外通過嚴格子字串比對；反之在 8 題上完全檢索為空（`[]`），另有 `D5`、`H1`、`H2` 檢索出錯誤的干擾記憶（例如 `H1` 只檢索到早上喝 700ml 溫水 `morning_checkin`）。扣除 `H2` 假陽性後，舊版 `a0` 真實可用記憶召回與作答率僅約 **5/16 (31.2%)**（此原始基線保留以維持誠實對照）。
>
> **註 2（`a0 (v2 CJK n-gram BM25)` 修復後實測）**：將 `LiteMemoryProvider.recall()` 升級為零外部相依之 Hybrid CJK 2/3-gram ＋ ASCII/數值單位/HH:MM BM25（`k1=1.5, b=0.75`、語料庫 IDF、namespace/key `1.6x` 加權與疑問虛詞過濾）並於 `habits.py` 開放 `lite` 模式作息召回後，於 42 則記憶流 × 16 題確定性檢索達 **16/16 (100% top-8)**，完整端到端測試（`Qwen3.8-27B-oQ8e-mtp:nothink`）取得 **Raw Acc 93.8% (15/16)**、**Partial 96.9%**、**Dev 100.0%**、**Held-out 87.5%**、**Dynamic Update 100.0%**、**Avg Tokens 678.2**、**Ingest 12.5 ms**、**Recall P50 1.5 ms / P95 3.0 ms**、**E2E P50 3,624.9 ms**、**Disk 169.9 KB**；唯一字面扣分 `H5` 亦與路線 `b`/`f` 相同僅因省略 `"Type-C"`/`"HDMI"` 字面而被扣分，**語意實質達 16/16 (100%)**。詳見 [route_a0_cjk_bm25/raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a0_cjk_bm25/raw_trace.json)。

---

## 3. 各路線深度實測診斷與失敗根因分析

### 3.1 `a0`（現行預設 `LiteMemoryProvider`）：中文無空白分詞失靈的基線痛點
- **現象**：16 題中僅 **5 題（31.2%）**檢索到正確記憶（`D3`、`H3`、`H4`、`H6`、`H7`），其餘 **11 題完全未命中或命中干擾項**（`Dev` 僅 12.5%）。
- **根因**：查看 [lite.py](file:///Users/wlk/timeagent/backend/app/memory/lite.py#L72-L90)，`LiteMemoryProvider.recall()` 僅用 `re.split(r"[\s,，。、]+", query.lower())` 切詞並做子字串計分。
  - 當問題恰好包含英文／符號／完整日期詞元（如 `H3` 含 `Python`、`2.0`；`H4` 含 `.ics`；`H6` 含 `HRV`、`5.5`；`H7` 含 `2026-11-28`、`09:00-12:00`；`D3` 含 `10:30`），就能切出短 token 命中記憶。
  - 一旦問題是連續繁體中文長句（如 `D1` 生理時鐘、`D2` 羽球、 `D4` 論文倍率、`D6` 寶山校區、 `D7` 顯影劑、`H5` 轉接線、`H8` 咖啡），整句不被標點切開即成超長 token，無法與記憶句對齊。
- **舊版結論（修復前）**：**空白切詞版 `LiteMemoryProvider` 無法承擔中文自然語言個人記憶召回**，促成下列 `v2 CJK n-gram BM25` 修復。

### 3.1b `a0 (v2 CJK n-gram BM25)`（修復後實測）：零外部相依即達 100% 召回與 93.8% Raw Acc
- **實作修復**：在 `backend/app/memory/lite.py` 以 Python 標準函式庫（`re`、`math`、`unicodedata`、`sqlite3`）實作 Hybrid CJK 2/3-gram ＋ ASCII/數值單位/`HH:MM` BM25 評分器（`k1=1.5, b=0.75`、語料庫 IDF 抑制 `2026-11-` 等高頻前綴、namespace/key `1.6x` 詞頻加權、過濾疑問句虛詞），並於 `backend/app/habits.py` 移除 `lite` 模式作息召回限制。
- **量化結果**（追蹤檔 [route_a0_cjk_bm25/raw_trace.json](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_a0_cjk_bm25/raw_trace.json)）：
  - **確定性檢索命中（42 則 × 16 題）**：**`16/16 (100% top-8)`**（從 `31.2%` 直接補齊至滿分）。
  - **端到端表現**：**Raw Acc `93.8%` (15/16)**、**Partial Avg `96.9%`**、**Dev `100.0%`**、**Held-out `87.5%`**、**Dynamic Update `100.0%`**、**語意實質 `16/16 (100%)`**。
  - **效率與成本**：**Avg Prompt Tokens `678.2`**、**Ingest `12.5 ms`**、**Recall P50 `1.5 ms` / P95 `3.0 ms`**、**E2E P50 `3,624.9 ms`**、**Disk `169.9 KB`**（完全無向量資料庫或 8B 重排模型依賴）。

### 3.2 `a`（Manual Markdown Full Injection）：小規模直觀基準，但隨記憶增長不可擴展
- **現象**：將全部 42 則全文直接塞入 System Prompt，無檢索步驟（`0.6 ms`），Raw Acc 75.0%，Partial 87.5%。
- **真實表現分析**：4 題未滿分中，**`H1`、`H3`、`H5` 三題實際上模型都答對了語意**（見第 4 節評分稽核）；真正只有 **`D6`** 因模型反覆推敲題意中「約在進德 vs 從進德出發去寶山」的矛盾，在推論字數消耗後未明寫出 `"25 分鐘"` 或 `"14:35"`。
- **結構瓶頸**：僅 42 則日常碎片平均每次對話已消耗 **`2,336.2` Prompt Tokens**（是 Route `b` 的 **4.8 倍**、Route `f` 的 **3.1 倍**）；一旦長期累積到數百至數千則記憶，將嚴重稀釋模型注意力並擠壓排程工具上下文。

### 3.3 `b`（Full Vector RAG：Qdrant + 8B Embed + 8B Rerank）：準確率與穩定性雙料冠軍
- **現象**：在本實驗取得 **Raw Acc 93.8% (15/16)**、**Dev 100%**、**Held-out 87.5%**、**Dynamic Update 100%**、**Retrieval Recall 16/16 (100%)**。
- **唯一扣分 `H5`**：模型直接精準回答 `"進德校區實驗室三樓靠窗置物櫃。"`，僅因沒把題目裡的線材名稱 `"Type-C / HDMI"` 重複寫進答案而被字串比對扣分；**實質語意準確率為 16/16 (100%)**。
- **成本與延遲**：因所有記憶都帶時間戳 `[2026-11-xx]` 原文進庫，8B Embedding + 8B Reranker 能把新舊規則一併拉回上下文由 `Qwen3.8-27B` 做時序裁決，平均只耗 **`483.1` Tokens**。唯一代價是每次檢索都必須過 `Qwen3-Reranker-8B-oQ8e`，導致 **Recall P50 = `1,455.7 ms`**（約 1.46 秒）。

### 3.4 `c`（Mem0 OSS `2.2.1` 本地事實抽取）：27B 本地抽取失真且 Ingest 極慢
- **現象**：表現最弱的非基線路線（Raw Acc **50.0%**，Dev/Held-out 皆 50.0%），且寫入 31 則關鍵記憶就耗時 **`192,799.1 ms`（192.8 秒 ≈ 3.2 分鐘）**。
- **工程坑點**：保留在 [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_c/attempt_1_error.log) 的錯誤顯示 `mem0ai 2.2.1` 移除了舊版 `mem.get_all(user_id=...)` 頂層參數支援，強制要求改用 `filters={"user_id": "..."}`。
- **品質失真根因**（見 `route_c/raw_trace.json` 的 `extracted_memory_snapshot`）：
  1. Mem0 內部預設提示詞會將繁體中文事實抽取並轉譯成英文摘要；實測餵入的 `31` 筆子集（全數 `18` 筆訊號／作息／習慣＋偶數編號 `13` 筆干擾項，註：`H5` 的 `m17` 屬奇數干擾項未納入該子集）只濃縮產出 **19 條記憶**，過程中**直接遺失**實際餵入的 5 題關鍵排程規則（`m15` 英文論文 1.5x、`m16` 顯影劑 4 小時空腹與禁用重訓、`m23` 降雨 ≥70% 改室內與 +10m、`m31` HRV `<35ms` 防爆肝保護、`m34` 14:00 後禁咖啡因；`D4` 能通過原評分僅因模型改引用另一筆保留下來的 1.4x 簡報倍率，恰落在容許區間內）。
  2. 更致命的是衝突合併失敗：`snapshot` 中第 3 條（週四羽球取代週二）與第 8 條（原本週二羽球）同時並存；第 9 條（考期熬夜）與第 10／17 條（恢復 23:30 睡）同時並存。
- **結論**：Mem0 OSS 的 LLM 萃取管線在搭配本地端 27B 模型下，同時存在「Ingestion 慢 88 倍、英文譯損、條件數字漏抽」三大缺陷，**不推薦於 TimeAgent 個人本地排程記憶。**

### 3.5 `d`（Bitemporal Knowledge Graph：`Kuzu 0.11.3`）：結構極精簡但圖譜三元組容易「語意稀釋」
- **現象**：Raw Acc **68.8%**（Partial 81.2%）、磁碟空間僅 **`21.7 KB`**，檢索速度極快（Recall P50 **`166.6 ms`**），動態更新達到 **80.0%**，共建立 32 條邊（其中資策會參訪正確被標為 `t_invalid=2026-11-24` 失效邊）。
- **代價與失真根因**：
  1. **建立最慢**：逐則呼叫 LLM 抽取 `(Subject)-[Relation]->(Object)` 與衝突邊比對，共耗時 **`277,456.3 ms`（277.5 秒 ≈ 4.6 分鐘）**；首次執行還曾因模型產出未跳脫引號的 JSON 字串觸發 `JSONDecodeError`（詳見 [attempt_1_error.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/route_d/attempt_1_error.log)）。
  2. **語意濃縮遺失字面契約**：例如 `H4` 原記憶明確要求輸出字串 `[醫療與重要事項] 忙`，圖譜卻摘要為「須以類別遮罩顯示」，導致問答時模型無法吐出指定遮罩字串（`H4` 得 0 分）。其餘 `D3`（日期寫 `2026-11-15` 非 `11/15`）、`D8`（寫 `10分鐘` 無空白）、`H5`（省略 `Type-C`）、`H6`（寫 `取消當天晚上的自主加班` 拆斷字面）皆與摘要精簡有關。

### 3.6 `e`（OS Virtual-Memory Paging：Core RAM + Qdrant Tool Loop）：多步驟分頁準確但延遲最高
- **現象**：Raw Acc **93.8% (15/16)**、Dev **100%**、Held-out **87.5%**（唯一扣分是 `H1` 因 Core Memory 未重複寫「禁宵夜」且模型用字為「不再熬夜」）。
- **分頁行為實測（見 `tool_traces`）**：
  - 核心規則涵蓋的 **7 題**（`D1, D2, D5, D6, H1, H3, H7`）：模型自主判斷 Core RAM 足夠，觸發 **`0` 次**工具呼叫（`recall_ms = 0.0`），平均只用 **`659.7` Tokens**。
  - 需要歸檔細節的 **9 題**（`D3, D4, D7, D8, H2, H4, H5, H6, H8`）：模型主動生成準確查詢詞呼叫 `archival_memory_search`，**9/9 (100%) 一次翻頁即命中正確記憶**（單次向量查詢僅 `136.6–174.4 ms`）。
- **架構瓶頸**：因為 `Tool Schema + 多輪 Tool-call 來回 + 再次推理` 的成本，使平均 Token 升至 **`1,261.7`**，**E2E P50 延遲暴增至 `11,400.0 ms`（11.4 秒）**，是 Route `b`（`4.49 s`）的 **2.54 倍**、Route `f`（`3.23 s`）的 **3.53 倍**。比較適合長對話背景 Agent，用於高互動即時排程會略顯遲鈍。

### 3.7 `f`（Hierarchical Filesystem：隔離版 OpenViking `0.5.6`）：100% 真實召回且 E2E 最快，並實際修補整合介面
- **系統驗證（完全無降級）**：檢查 `ov_server_pass2.log` 與 `route_f/raw_trace.json`，42 次 `/api/v1/content/write` 全數 HTTP `200`，32 次 `/api/v1/search/find` 全數 HTTP `200`（`0` 條 ERROR），16 題共召回 **96 則資源、100% 標記 `provider="openviking"`**、**`0` 次 SQLite 降級**。
- **效能表現**：
  - **Context Retrieval Hit：`16/16 (100%)`**
  - **E2E P50：`3,226.9 ms`**（所有非 `a0/a` 語意記憶路線中**端到端反應最快**！）
  - **Recall P50 / P95：`224.7 ms / 2,332.0 ms`**（比 Route `b` 快 6.5 倍；少數需要 Query Planner 展開多查詢的尾端延遲達 2.33 秒）
  - **平均 Tokens：`745.8`**（比全文注入少 68%）
  - **Ingest**：42 筆帶 `wait: true` 向量化／語意樹歸檔共 **`49,294.7 ms`**（約 `1.17 s/筆`）。
- **實測揭露的真實產品整合修正（已回饋到 TimeAgent 核心）**：
  - 在先導煙霧測試（[ov_smoke.log](file:///Users/wlk/timeagent/benchmarks/results/raw_traces/memory_routes_af/ov_smoke.log)）發現 OpenViking `0.5.6` 的 `POST /api/v1/search/find` 預設只回傳 URI 與相似度分數，**`content` 欄位為空**，必須顯式傳遞 `"read_content": true` 才能在檢索回合直接取回本文；且 `POST /api/v1/content/write` 設 `wait: true` 同步等待本地 8B Embedding 可達 `13.5–18.6 s`，超過原本 8–10 秒逾時上限。
  - 我們已在 [adapters.py](file:///Users/wlk/timeagent/backend/app/memory/adapters.py#L52-L79) 永久修補（寫入逾時 `25.0s`、檢索加上 `"read_content": True` 與 `15.0s` 逾時），並於 `pytest` 與實機複測全數通過。

---

## 4. Raw Accuracy 嚴格子字串評分稽核（`a, b, e, f` 未滿分題目真相）

檢視各路線 `raw_trace.json` 的逐字輸出後，可確認 `a0 (v2)`、`b`、`f`、`a`、`e` 在保留集中有多題並非「記憶沒檢索到或模型答錯」，而是嚴格子字串群組未把完全同義的現代中文說法列入：

| 路線 | Raw 扣分題 | 模型實際原始回答摘錄 | 扣分原因（評測字面匹配） | 語意實質是否完全正確？ |
| :--- | :---: | :--- | :--- | :---: |
| **`a0 (v2)`** | `H5` | 精確給出存放位置（`0.5` 部分分） | 省略題幹字面 `"Type-C"` / `"HDMI"` | **是（16/16 = 100%）** |
| **`b`** | `H5` | 「進德校區實驗室三樓靠窗置物櫃。」 | 答對精確位置，但未重複題幹中的 `"Type-C"` / `"HDMI"` | **是（16/16 = 100%）** |
| **`f`** | `H1` | 「期中考衝刺作息已於 2026-11-12 起取消…宵夜規則：`**禁止**宵夜`…`**否**，不再熬夜至凌晨 01:00`」 | `**禁止**宵夜` 隔開了 `"禁宵夜"`、`不再熬夜` 不含連續子字串 `"不熬夜"` | **是** |
| **`f`** | `H3` | 「目前『Python 除錯任務』的工時緩衝倍率為 `1.25 倍`。原本的 2.0 倍`**不再適用**`」 | `"不再適用"` 比預期字根 `"不適用"` 多一個「再」字 | **是** |
| **`f`** | `H5` | 「進德校區實驗室三樓靠窗置物櫃。」 | 同 `b`，精確答出位置但省略線材名稱 | **是（16/16 = 100%）** |
| **`e`** | `H1` | 「11/09–11/15 限制與考期熬夜規則均已失效…恢復為 23:30…不再熬夜到凌晨 1 點…Core Memory 未明確記載宵夜」 | 未複述 `"禁宵夜"` 且寫 `"不再熬夜"` | 部分（漏禁宵夜條款） |
| **`a`** | `H1/H3/H5` | 與 `f` 完全相同現象（`"不需要"` 改述／`"不再適用"`／位置未含 `"HDMI"`） | 同字面原因；另 `D6` 因反覆推導題幹校園矛盾未輸出 `"25 分鐘"` | 15/16 語意答對 |
| **`d`** | `D3/D8/H5/H6` | `D3` 寫 `2026-11-15`；`D8` 寫 `**10分鐘**`（無空格）；`H6` 寫 `取消當天晚上的自主加班` | **僅 `H4` 為真實內容遺失**（圖譜把 `[醫療與重要事項] 忙` 抽象化） | 12/16 語意正確（漏 `H4` 等） |

> 基於研究誠信，本報告保留原始腳本輸出的 `summary.json` 與未放寬的 Raw Acc 作為首要基準數據，同時附註上述完整字面紀錄供複查。

---

## 5. `test-mac:~/memory_lab/` 永久隔離部署架構與後續建議

為達成使用者明確要求「記憶系統不要跟我電腦混，要建立在測試機上面」，本實驗已於測試機建立可隨時重啟使用的獨立記憶實驗室：
- **路徑**：`test-mac:/Users/wlk0615/memory_lab/`
  - 獨立 Python 3.12.16 虛擬環境：`venv/`（含 `qdrant-client 1.20.0`、`mem0ai 2.2.1`、`kuzu 0.11.3`、`chromadb 1.5.9`、`openviking 0.5.6`、`openviking-sdk 0.1.21`、`mcp 1.30.0` 等 349 個套件）
  - 獨立資料庫目錄：`data/ov_data/` 與 `data/routes/`
  - 隔離設定與一鍵啟動腳本：`ov.conf`、`start_openviking.sh`（綁定 `127.0.0.1:11933`，絕不佔用主力機 `1933`）

### 對 TimeAgent 記憶系統的實戰選型建議
1. **主力排程與即時偏好檢索（最推薦：`Route b` 混合精準向量 RAG，或 `Route f` OpenViking）**：
   - 若追求**極致召回穩定、最低工時預留錯誤率與最快導入**（例如專題開發與單機本地端運行）：首選 **`Route b`（本地 Qdrant + 時間戳保留原文 + `Qwen3-VL-Embedding-8B` + `Qwen3-Reranker-8B`）**，實測 **Retrieval 100% / Raw Acc 93.8% / 語意 100% / E2E 4.49s**，每題只耗 `483` Tokens。
   - 若需要**目錄層級化管理、技能／資源／長記憶統一介面與最快速 E2E（`3.23s`）**：採用已修補 `read_content: true` 與 `25s` 寫入逾時的 **`Route f`（OpenViking）**，在 `test-mac` 實測一樣達到 **100% Retrieval Hit** 與 **100% Dev Acc**。
2. **避免直接替換為預設本地 27B Fact Extraction（`Route c`）或純知識圖譜（`Route d`）**：
   - 在本地端小參數模型下，寫入延遲達 `193–277 秒`，且主動濃縮摘要會把 TimeAgent 最在乎的精確規則（如 `[醫療與重要事項] 忙` 字面遮罩、顯影劑 4 小時、HRV `<35ms`、`14:00` 咖啡因上限）洗掉。圖譜與雙時態失效機制適合**作為 `b`/`f` 之上的附屬結構標籤**，而不應取代原文檢索。
3. **已落地修復 `Route a0`（`LiteMemoryProvider` v2 CJK n-gram BM25）作為零依賴預設記憶方案**：
   - 依上述診斷已於 `backend/app/memory/lite.py` 完成 Hybrid CJK 2/3-gram ＋ ASCII/數值/時間 BM25 升級，實測以 **1.5 ms** Recall P50（P95 `3.0 ms`）將無空白中文召回率由基線 `31.2%` 提升至 **`16/16 (100% top-8)`**、**Raw Acc `93.8%`**（Dev `100.0%`、Held-out `87.5%`、Dynamic Update `100.0%`、語意 `16/16`），使預設離線 sqlite 模式即具備實用級準確度；若需跨詞彙語意檢索或檔案階層式管理，則可選配 `Route b` 或 `Route f`。

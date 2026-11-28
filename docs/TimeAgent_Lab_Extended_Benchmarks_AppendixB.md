# TimeAgent（時間代理人）：個人測試機實驗室延伸基準實測報告（Appendix B）

**真實外部服務稽核、五大 AI Agent Harness 相容實測與七大本地端記憶架構對比（獨立延伸附錄）**

- **作者**：王俍錕、陳泓任、林廷翰 ｜ **指導教授**：盧建余 教授
- **單位**：國立彰化師範大學 電機與機械科技學系 ｜ **獨立測試環境**：`test-mac`
- **編撰日期**：2026-11-28

---

## Appendix B. 個人測試機實驗室延伸驗證紀錄（真實服務／5 Harness／記憶路線 a0–f）

> 【⚠️ 個人測試機實驗室延伸紀錄聲明（獨立附錄報告｜非競賽說明書提報內容）】
> 本獨立文件為 [IEEE_TimeAgent_Study_and_Defense_Guide.md](./IEEE_TimeAgent_Study_and_Defense_Guide.md) 之延伸實驗附錄，完整記錄團隊於主機隔離環境下，針對『無商業金鑰實景服務可行性』、『多平台本地 AI Harness 相容性』與『七大本機記憶架構路線（a0 ＋ a–f）效能實證』所執行之科學對照實驗。
> 全部推論模型由本機無狀態端點（透過 SSH 通道 `127.0.0.1:18000`）供應，所有記憶資料庫（Qdrant、Mem0 OSS、Kuzu、Chroma 與 Port `11933` 獨立 OpenViking）與 CLI 沙盒皆嚴格隔離安裝並運行於獨立測試機 `test-mac`（`192.168.50.117`，`~/memory_lab/`），徹底避免與主力機私人記憶混雜。

### B.1 全系統真實服務取代降級與端到端稽核實測（`benchmarks/REAL_SERVICES_AUDIT.md`）

為確保每個宣稱支援真實外部感測、語音、視覺與模型推論的功能並非寫死的模擬回應，我們盤點全程式庫後將原先僅支援金鑰服務或規則樣板的模組進行實質升級，並於 `test-mac` 以無狀態 `oMLX`（文字／VLM 採用 `Qwen3.8-27B-oQ8h-mtp:nothink`、語音採用 `Qwen3-ASR-1.7B`）搭配公開真實感測 API 跑完完整 8 步驟端到端追蹤（[raw_traces/real_services/](../benchmarks/results/raw_traces/real_services/)）；並於 v2.3 另以公開 HTTPS OpenAI 相容端點 `https://mm.ncut.edu.tw/api/v1`（`up/mistral-small-4` + `up/whisper-1`）重跑 `real_services_v2/` 驗證 v2 快照與安全攔截（Step 0 Ping `226 / 573 ms`、Step 2 海報 VLM `287 ms` `conf=0.98` 且因海報無結束時間 `end_at=null` 正確觸發 `needs_info` 反問閘門、Step 4 WBS 自我相依安全回退 + CP-SAT `24 ms` 建立 v2 快照 #1、Step 5/6 Open-Meteo + OSRM + Watch 64/100 + 圖卡 `73,075 B` + `.ics` 去重均通過，僅 Step 3 ASR 端點遇上游 HTTP `429` 並回傳 `status_code=400`、未產出逐字稿而如實留存）：

**Table B-I. 真實外部服務與端側推論全鏈路稽核實測表**

| 實測功能模組 | 升級後之真實服務實作 | 實測關鍵量化結果與佐證 |
| --- | --- | --- |
| 文字語意與結構 Schema 擷取 | `oMLX /v1/chat/completions` (`Qwen3.8-27B:nothink`) ＋嚴格 `response_format` | Ping `6,137 ms`；完整句準確抽成 14:30–16:00 論文進度會議 (`conf=0.98`, 12.1 s)；缺結束時間句觸發反問閘門 (`6.9 s`) |
| 活動海報圖片 VLM 解析 | 多模態影像 base64 直送 `27B:nothink` VLM | 成功讀取 PNG 海報圖（`2026-12-03 13:30-15:30`，彰師大教學大樓 302 室，`conf=1.0`，13.1 s） |
| 中文人聲語音轉文字＋抽取 | macOS `say -v Meijia` 轉 16kHz WAV (`142,928 B`) → `oMLX Qwen3-ASR-1.7B` | ASR Ping `9.1 s`；端到端辨識並抽取為 10:00–12:00 專題會議 (`conf=0.95`，10.15 s)；註：`TTS` 端點未傳 `voice` 會回 HTTP 500 |
| AI 專案目標分解 WBS | `pm_planner._decompose_goal_with_ai()` 透過模型動態產生 3–8 項 DAG | `33.72 s` 生成 6 項具明確前後相依與 `high`/`medium`/`low` 精力標籤的 WBS，再由 CP-SAT 於 `388 ms` 排入並建快照 #1 |
| 免金鑰即時氣象與真實路網 | 預設免金鑰切換 `Open-Meteo` ＋ `OSRM`（有 `CWA`/`Google` 金鑰自動優先切換） | 實時取回 `彰化縣 陰天 / 降雨機率 7% / 22.3°C` 與 `彰師大→台中車站 16.94 km / 23 min`（總同步 `1,394.4 ms`） |
| 真實 HTTPS `.ics` ＋ RRULE 冪等 | 抓 `calendars.icloud.com/holidays/tw_zh.ics` (`gzip 57.3 KB`) ＋ 週期課表 | `190.7 ms` 自動解壓、略過 67 筆全天節日；`RRULE:FREQ=WEEKLY;COUNT=3` 展開 3 筆並驗證重複寫入不重複（`7→10→10`） |
| Watch HealthKit ＋ 視覺圖卡修復 | 重疊深淺睡眠去重 ＋ `visual_cards.py` 動態標籤與文字防溢框修正 | 重疊 5h+3h 睡眠正確聯集為 `6.0 h`（HRV `31.5`, 精力 `64/100`）；修復圖卡標籤為 `Open-Meteo`/`OSRM`（`73,193 B`），保留 `v1` 修復前圖檔對照 |

### B.2 五大 AI Agent Harness 跨平台同源相容實測（`benchmarks/MULTI_HARNESS_OMLX_REPORT.md`）

在不更動任何 MCP 後端工具邏輯前提下，透過擴充 `timeagent install --target <platform>`（支援 `codex`、`pi`、`claude-code`、`hermes`、`dsh`），我們在 `test-mac` 完全隔離之沙盒目錄以統一本地模型 `Qwen3.8-27B-oQ8h-mtp:nothink` 完成四大情境標準 E2E 檢驗，並保留所有嘗試過程紀錄於 `raw_traces/multi_harness/`：

**Table B-II. 五大 AI Agent Harness 跨平台 E2E 實測結果（v2.2 oMLX 27B ＋ v2.3 NCUT Relay）**

| AI Harness 平台 | 接入方式與 API 協定 | 4+ 輪 E2E 總耗時 | 實測分數與真實摩擦診斷 |
| --- | --- | --- | --- |
| **Codex CLI** (`0.172.0`) | `config.toml` stdio MCP ＋ OpenAI `/v1/responses` | **88.95 s**（5 次呼叫含 Turn 2b） | **9/9 PASS**（`attempt_2` 速度最快）。保留 `attempt_0` 因 Python pipe 開啟 stdin 致阻塞（改 `stdin=DEVNULL` 解），及 `attempt_1` 因嚴格執行確認卡先停下等確認而計 `6/9` 之珍貴紀錄。 |
| **Pi Agent** (`0.73.1`) | 自動產製 `timeagent-mcp.ts` TypeBox 橋接 ＋ `/v1/chat/completions` | **205.24 s**（4 輪） | **9/9 PASS（首輪一次通過）**！展現主動先以 `read` 檢閱三個 `SKILL.md` 再精確調用 MCP 工具的穩定特性。 |
| **Claude Code** (`2.1.332`) | `--mcp-config` 載入 stdio ＋ `CLAUDE.md` ＋ Anthropic `/v1/messages` | **369.65 s**（4 輪） | **9/9 PASS**（`attempt_2` 將單輪逾時由 180s 調高至 360s）。保留 `attempt_1`（`8/9`）因系統提示龐大與 `ToolSearch` 延遲工具探索在 Turn 3 剛好超時之紀錄。 |
| **Hermes** (`v0.23.2`) / **DSH** (`0.2.2-rc.5`) | YAML `mcp_servers` ＋歷史 v2.2 套件 `@deepseek-ai/dsh-mcp-client`（現行已改為 `@cordis-mcp/dsh-mcp-client`）Cordis 補丁 | Iteration 4 基準（3 輪） | 兩者皆獲 **10/10 PASS**，已完整驗證缺結束時間閘門、WBS 4 子任務 DAG 與零刪除守門通過率。 |
| **v2.3 5-Harness 同步實測** (`v23_run1`) | 對接 `https://mm.ncut.edu.tw/api/v1` (`up/mistral-small-4`) | 4+ 輪（`multi_harness_v2/`） | **DSH 7/9 PASS**（確認卡兩步閘門 + v2 快照驗證）、**Hermes 3/9**（v2 快照驗證）、**Codex 2/9**（端點缺 `/responses` 404）、**Claude 2/9**（端點缺 `/messages` 404）、**Pi** Turn 1 因模型傳 `end_time=null` 逾時 360s。 |

### B.3 七大本地端記憶系統架構實測（Routes `a0` 與 `a–f`｜`test-mac:~/memory_lab/`）

針對個人記憶系統哪條技術路線最適合本地部署，我們於 `test-mac:~/memory_lab/` 建置包含 `qdrant-client 1.20.0`、`mem0ai 2.2.1`、`kuzu 0.11.3`、`chromadb 1.5.9` 與 Port `11933` 獨立 `OpenViking 0.5.6`（嵌入模型 `Qwen3-VL-Embedding-8B-oQ8e` 4096 維＋重排模型 `Qwen3-Reranker-8B-oQ8e`）的純本地隔離實驗室。設計按時間推進的 **42 則日常與規則異動流**（含羽球改期、拔智齒效期過期、Python 倍率由 `2.0x -> 1.25x`、資策會取消、HRV 保護與 `.ics` 遮罩規則＋26 則雜訊），在 **8 題 Dev ＋ 8 題 Held-out（共 16 題）**上取得下列實測對比（原報告與完整 Traces 詳見 [MEMORY_ROUTES_AF_REPORT.md](../benchmarks/MEMORY_ROUTES_AF_REPORT.md)）：

**Table B-III. 七大本地端記憶路線（a0 ＋ a–f）在 test-mac 隔離環境之量化比較總表**

| 路線 | 記憶後端架構 | Raw Acc (16題) | Partial / Dev / Held | Retrieval Recall | Avg Tokens | Ingest / Recall P50 / E2E P50 | 核心實測診斷與工程結論 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `a0` | TimeAgent `LiteMemoryProvider`（舊版空白切詞） | 37.5% (6/16) | 40.6% / 12.5% / 62.5% | 5/16 (31.2%)* | 237.3 | 7.6 / 1.9 / 2,020.8 ms | 基線版僅用空白＋標點斷詞，無空白繁體中文長句全數漏檢；`H2` 更出現拒答複述「週一」而誤過字面測試的假陽性。 |
| `a0 (v2)` | **`LiteMemoryProvider` v2（CJK n-gram BM25）** | **93.8% (15/16)** | **96.9% / 100.0% / 87.5%** | **16/16 (100%)** | 678.2 | 12.5 / **1.5** / 3,624.9 ms | **零外部相依大翻身！**以純 stdlib Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25 取代空白切詞，召回升至 **16/16 (100% top-8)**、動態覆寫 **100%**；僅 `H5` 缺字面 `Type-C`/`HDMI`（語意 16/16），詳見 `route_a0_cjk_bm25/raw_trace.json`。 |
| `a` | Manual Markdown（42 則全文直接塞入） | 75.0% (12/16) | 87.5% / 87.5% / 62.5% | 16/16 (全注入) | **2,336.2** | 0.1 / 0.6 / 2,585.1 ms | 語意 15/16 答對（`H1/H3/H5` 僅被字面扣分）；但 42 則記憶已暴吃 `2,336` Tokens，長期無法擴展。 |
| `b` | **Full Vector RAG**（Qdrant+8B Embed+8B Rerank） | **93.8% (15/16)** | **96.9% / 100% / 87.5%** | **16/16 (100%)** | **483.1** | 2.18 s / 1,455.7 ms / 4,489.0 ms | **綜合品質冠軍！**僅 `H5` 因沒複述 `"Type-C/HDMI"` 而扣字面分，語意實質 **16/16 (100%)**，省下 79% Token，動態覆寫 100%。 |
| `c` | Fact Extraction（Mem0 OSS `2.2.1` 本地抽取） | 50.0% (8/16) | 65.6% / 50.0% / 50.0% | 10/16 (62.5%) | 458.9 | **192.8 s** / 177.1 ms / 4,514.6 ms | 本地 27B 抽取 31 筆費時 3.2 分且翻成英文僅剩 19 條，直接遺失 5 條高精度規則（4h 空腹、70% 雨備、HRV、14:00 咖啡因等）且新舊衝突並存，**不推薦**。 |
| `d` | Bitemporal KG（嵌入式 Kuzu `0.11.3`） | 68.8% (11/16) | 81.2% / 75.0% / 62.5% | 16/16 (100%) | 774.6 | **277.5 s** / 166.6 ms / 3,646.6 ms | 磁碟僅 `21.7 KB` 且正確標記無效邊；但寫入耗 4.6 分且三元組摘要容易把精確字串契約（如 `[醫療與重要事項] 忙`）洗掉。 |
| `e` | OS Virtual-Memory Paging（Core+Qdrant 工具翻頁） | **93.8% (15/16)** | **96.9% / 100% / 87.5%** | 16/16 (7 Core + 9/9 工具) | 1,261.7 | 2.40 s / 138.9 ms / **11,400.0 ms** | 自主分頁命中率 9/9 (100%)，但多輪 Tool-calling 導致 E2E P50 達 11.4 秒（`b` 的 2.5 倍、`f` 的 3.5 倍），不利即時排程互動。 |
| `f` | **Hierarchical Filesystem**（隔離 OpenViking `0.5.6`） | **81.2% (13/16)** | **90.6% / 100% / 62.5%** | **16/16 (100%)** (96 真命中) | 745.8 | 49.3 s / **224.7 ms / 3,226.9 ms** | **全語意路線 E2E 最快（3.23 s）且 100% 無降級命中**（`H1/H3/H5` 全屬「不再適用／不再熬夜」字面扣分，實質語意近滿分）。另藉此實測永久修補 `adapters.py`（補傳 `"read_content": True` 與 `25.0 s` 寫入逾時）。 |

*舊版僅含空白切詞導致長句漏檢

**本機記憶系統總結建議**：保留原始 `a0`（`37.5% / 31.2%`）對照可見無空白中文切詞曾是預設方案最大瓶頸；經升級為零外部相依 Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25 後，**`a0 (v2 CJK n-gram BM25)`** 僅以 `1.5 ms` Recall P50（P95 `3.0 ms`、`678.2` Tokens、E2E P50 `3,624.9 ms`）即達成 **16/16 (100%) 召回**、**93.8% Raw Acc（Dev 100.0% / Held-out 87.5% / 語意 16/16）**（見 `benchmarks/results/raw_traces/memory_routes_af/route_a0_cjk_bm25/raw_trace.json`），正式勝任離線預設記憶。若需跨語意隱喻檢索或階層檔案管理，可選配 **Route `b`（Qdrant＋8B Embed/Rerank，483.1 Tokens）** 或 **Route `f`（OpenViking，E2E 3.23 秒最快）**，並保留雙時態無效邊中繼資料以結合各路線之長。

### B.4 Live LLM 端到端自然語言 → TimeAgent MCP/CP-SAT 公開基準對照（`public_llm_e2e_27b.json`）

為驗證「真實 LLM 語意抽取（零正規式解析）＋ TimeAgent MCP/CP-SAT」相較「純 LLM 直接輸出排程」之端到端差距，本實驗原擬採用本地 `oMLX Qwen3.8-27B-oQ8e-mtp:nothink`（因主機並發請求呈現 HTTP 409 忙碌，為不干擾主機背景服務改採 NCUT A100 Relay `https://mm.ncut.edu.tw/api/v1` 之 `up/mistral-small-4`，`temperature=0.0`，加入 2s 間隔與重試後 **HTTP 429 = 0**，總耗時 `834.59 s`）：

**Table B-IV. Live LLM 端到端自然語言 → TimeAgent MCP/CP-SAT 與純 LLM 直排對照**

| 端到端評測套件 | 純 LLM 直排 (`pure_direct`) | TimeAgent (`LLM Schema → MCP/CP-SAT`) | 實測診斷與工程結論 |
| --- | --- | --- | --- |
| **NATURAL PLAN**<br>(`n=60`, `2..7` 人分層) | Parse `0.9833` (`59/60`)<br>Hard Feas **`0.4833`** (`29/60`)<br>Pref `0.3833` (`23/60`)<br>Exact **`0.3333`** (`20/60`)<br>（`pred_5shot_pro`: `0.600 / 0.533`） | JSON 合法 `1.0000` (`60/60`)<br>Guard 通過 `0.9667` (`58/60`)<br>Hard Feas **`0.8333`** (`50/60`)<br>Pref `0.7833` (`47/60`)<br>Exact **`0.7333`** (`44/60`) | **可行率暴增 +35.0%、Exact +40.0%！**共 `10` 題未拿 Hard Feas 滿分：`2` 題 Guard／抽取邊界（`example_800`、`example_950`）＋ `1` 題滿班無空檔（`example_250`）＋ `7` 題 LLM 漏抽避免時段（`2 + 1 + 7 = 10` 題失敗），證明將算數交回 CP-SAT 遠勝純 LLM 直排。 |
| **SCHEDBench j30**<br>(`n=24`, 24 種模板) | JSON 合法 `24/24`<br>全排入 `0.4583` (`11/24`)<br>**前驅合法 `0.0000` (`0/24`)**<br>**零重疊 `0.0000` (`0/24`)** | JSON 合法 `24/24`<br>DAG 邊精確 `0/24`<br>全排入 `0/24`<br>Guard 通過 `0/24` | 純 LLM 直排 100% 違反前驅與重疊；而無 few-shot/確定性解析下 LLM 自長文一次抽 30 節點 DAG 仍極困難，後端安全拒絕對照驗證「結構化前處理」之必要。 |

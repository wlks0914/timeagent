# TimeAgent × Hermes Agent 真人模擬全功能端對端測試報告

- **測試日期**：2026-11-28
- **測試主機**：`test-mac`（`wlk0615deMBP`，macOS 27.2 arm64）
- **測試對象**：TimeAgent（commit `d317c7d`，含 `sync_to_apple` 修復）× Hermes Agent v0.23.5（`openai-api` / `gpt-6-luna`）
- **實測 Hermes 會話 ID**：
  - 第二輪（從零安裝完整 12 輪全數通過，已保留於測試機 Hermes Desktop 側邊欄「`TimeAgent 從零安裝與全功能實測`」）：`local-2cbe42ebd74fcede8e97636387cc20cf38205f55bc397ce3c1414e311fc70a3b`（153 則訊息、72 次工具呼叫）
  - 第一輪（抓出 `sync_to_apple` 邊界問題之基線會話）：`local-3f4b87f113b9fa5f79806872f39a9d12cdfedac4fe0fd7f11703e2fa0816b74f`
- **測試方式**：從清空 `~/.timeagent` 開始，完全比照真人從零初始化、安裝整合、多輪自然語言對話操作 Hermes，並在每個階段直接查核底層 SQLite（`~/.timeagent/timeagent.db`）與 macOS 原生「行事曆」App（`Calendar.app`）狀態。

---

## 一、總覽矩陣（9 大測試階段）

| 階段 | 測試項目 | 涵蓋工具 / 功能 | 結果 | 關鍵實證 |
|---|---|---|---|---|
| **Stage 1** | 從零初始化、環境健檢、安裝掛載 | `timeagent init` / `doctor` / `install --target hermes` / `apple-calendars` / `hermes mcp test` | **PASS** | 5 預設類別、SQLite + `.ics` 建立、3 Skills 同步、Apple 5 日曆列出、MCP 發現 **22/22** 工具（1,299ms） |
| **Stage 2** | Apple 行事曆原生連線與雙向同步 | `list_apple_calendars`、`sync_apple_calendar(set_as_default=True)` | **PASS** | 全程走原生 MCP（未繞路跑 `osascript`），成功拉入 `TimeAgent 測試行程` 並寫入 `apple_default_calendar=行事曆` |
| **Stage 3** | 鑽石閘門（缺結束時間反問）＋確認卡＋寫回 Apple | `stage_event_draft` → `confirm_event_draft` | **PASS** | Turn 1 缺結束時間正確反問且 DB=1；Turn 2 出確認卡仍 DB=1；Turn 3 同意後同步寫入 DB 與 Apple「行事曆」 |
| **Stage 4A/4B** | 設預設 Apple 日曆後，單筆覆寫「僅存本地」 | `stage_event_draft(sync_to_apple=False)` / `confirm_event_draft` | **PASS（第二輪複測通過）** | 第一輪抓出 `apple_calendar=null` 落回預設日曆；修復後第二輪 `整理實驗筆記`（11/29 16:00–17:00）僅存 TimeAgent DB（`source_id=NULL`），未寫入 Apple「行事曆」 |
| **Stage 4C** | 修改既有行程自動同步 Apple ＋ 釘選鎖定 | `update_event`、`pin_event` | **PASS** | 改為 14:30–16:00 並釘選（`pinned=1`），macOS Apple「行事曆」自動即時更新為 `06:30–08:00Z` |
| **Stage 5** | 隱私空忙查詢 ＋ 不佔時段待辦 | `free_busy`、`manage_todos` | **PASS** | 空忙表僅顯示時段與空／忙（零標題、零地點外洩）；待辦「買實驗室咖啡豆」成功寫入 `todo` 表 |
| **Stage 6** | 習慣記憶儲存 ＋ 口頭睡眠精力回報 | `memory_recall_and_save`、`context_sync` | **PASS** | 寫入 `preferences/chronotype`（晨型人 09:00–12:00）；寫入 `sleep_hours=5.5, subjective_energy=3`，精算精力指數 `58/100` |
| **Stage 7** | PM 專案 WBS（DAG 相依）＋ CP-SAT 確定性求解 | `create_project_wbs`、`solve_schedule_cpsat` | **PASS** | 先反問確認硬性截止日；建立 3 個相依子任務，CP-SAT 避開既有行程依序排程，`guard_passed=true`、0 衝突、自動建立快照 #1 |
| **Stage 8** | Git 式排程快照查詢與一鍵回復 | `list_snapshots`、`snapshot_restore` | **PASS** | 成功回復至快照 #1：清除 3 筆求解器專案事件、保留專案與既有行程，自動產生可撤銷快照 #2 與回復紀錄 #3 |
| **Stage 9** | 明確刪除測試行程並同步清除 Apple 副本 | `delete_event(sync_apple=True)` | **PASS** | 兩筆測試行程自 TimeAgent DB 與 Apple「行事曆」雙邊同步刪除，測試機恢復乾淨狀態 |

---

## 二、各階段實測明細

### Stage 1｜從零初始化與安裝掛載（CLI）
- **操作指令**：
  ```bash
  rm -rf ~/.timeagent
  cd ~/timeagent/backend
  uv run timeagent init
  uv run timeagent doctor
  uv run timeagent install --target hermes
  uv run timeagent apple-calendars
  ~/.hermes/hermes-agent/.hermes/bin/hermes mcp test timeagent
  ```
- **驗證結果**：
  - `init` 建立 `~/.timeagent/timeagent.db`（5 預設類別）與 `calendar.ics`。
  - `doctor` 全項 `[OK]`（Python 3.12.16、`ortools`/`mcp`/`icalendar`、`TP_MEMORY_PROVIDER=lite`、`uv` 路徑正常；CWA／Google Routes／Telegram 選配未設時安全降級）。
  - `install --target hermes` 冪等同步 3 份 Skills 至 `~/.hermes/skills/` 與常駐規範至 `~/.hermes/AGENTS.md`。
  - `apple-calendars` 列出 5 個本機日曆：`行事曆（可寫入）`、`已排程的提醒事項（可寫入）`、`生日（唯讀）`、`台灣節日（唯讀）`、`Siri建議（唯讀）`。
  - `hermes mcp test timeagent` 在 1,299ms 內連線成功並發現 **22 個工具**。

### Stage 2｜Apple 行事曆原生連線與雙向同步
- **真人輸入**：「你現在可以連到我的 Apple 行事曆了嗎？幫我列出這台 Mac 有哪些日曆，並把『行事曆』同步進 TimeAgent，順便設成預設寫回日曆。」
- **Hermes 行為與回覆**：直接呼叫 `list_apple_calendars()` 與 `sync_apple_calendar(calendar_name="行事曆", set_as_default=True)`，回報 5 個日曆並匯入 1 筆既有行程。
- **DB 實證**：
  - `calendar_source`：`1 | apple | 行事曆 | ok`
  - `app_setting`：`apple_default_calendar = 行事曆`
  - `event`：`1 | TimeAgent 測試行程 | 2026-11-29T02:00:00+00:00 ~ 02:30:00+00:00 | source_id=1 | external_uid=B60753F4-...`

### Stage 3｜鑽石閘門（反問缺結束時間 → 確認卡 → 雙邊寫入）
- **Turn 1（故意不說結束時間）**：「明天下午兩點幫我記一個『與教授討論碩士論文』，地點在實驗室」
  - Hermes 回覆：`「與教授討論碩士論文」幾點結束？`
  - DB 實證：`SELECT count(*) FROM event` 維持 `1`（**絕不自行腦補 +1 小時、絕不偷寫**）。
- **Turn 2（補上結束時間）**：「三點半結束」
  - Hermes 回覆：呈現完整確認卡（標題、11/29 14:00–15:30、實驗室、學習與專案、寫入日曆：行事曆），詢問「同意新增嗎？」。
  - DB 實證：`count(*)` 仍為 `1`（**未獲同意前絕不寫入**）。
- **Turn 3（明確同意）**：「確認，幫我建立」
  - Hermes 呼叫 `confirm_event_draft`，回報已建立並同步至 Apple「行事曆」。
  - DB + Apple Calendar 實證：兩邊皆出現 `與教授討論碩士論文`（`06:00–07:30Z` = 台北 14:00–15:30），`external_uid = 9A95A724-D9CD-49E1-9339-7979E7812F3A` 完全一致。

### Stage 4｜僅存本地覆寫、行程改期自動同步 Apple、釘選鎖定
- **4A/4B（僅存本地覆寫 — 抓到真實問題）**：
  - 真人輸入：「明天下午四點到五點加一個『整理實驗筆記』，只存在 TimeAgent 本地就好，不要寫回 Apple 行事曆」→「確認新增，只存本地」。
  - **實測發現**：Hermes 呼叫 `confirm_event_draft` 時傳了 `apple_calendar=null`，原實作將 `None` 視為「未指定 → 套用預設 Apple 日曆」，導致該行程仍被寫回 Apple 行事曆（Hermes 亦有誠實自檢並主動向使用者道歉）。
  - **立即修復**：在 [mcp_server.py](file:///Users/wlk/timeagent/backend/app/mcp_server.py) 的 `stage_event_draft` 與 `confirm_event_draft` 新增明確的 `sync_to_apple: bool | None = None` 參數，並讓 `stage_event_draft(..., sync_to_apple=False)` 或 `apple_calendar="local"` 持久化於草稿中，即使 `confirm_event_draft(job_id)` 未重複傳參也保證只存本地；已補單元測試於 [test_apple_calendar.py](file:///Users/wlk/timeagent/backend/tests/test_apple_calendar.py)（全套 108 tests passed）。
- **4C（改期＋釘選）**：
  - 真人輸入：「把『與教授討論碩士論文』改成明天下午 2:30 到 4:00，並且幫我釘選鎖定」。
  - 實證：DB 更新為 `06:30–08:00Z`、`pinned=1`，且 macOS Apple「行事曆」同筆 UID 自動更新為 `06:30–08:00Z`。

### Stage 5｜隱私空忙查詢與待辦事項
- **真人輸入**：「朋友問我明天什麼時候有空，給我一份不含任何行程名稱或地點的空忙表；另外幫我加一個不佔時段的待辦『買實驗室咖啡豆』」
- **實證**：
  - Hermes 回覆乾淨空忙表（`00:00–10:00 空`、`10:00–10:30 忙`、`10:30–14:30 空`、`14:30–17:00 忙`、`17:00–24:00 空`），**零標題、零地點外洩**。
  - DB `todo` 表新增 `1 | 買實驗室咖啡豆 | done=0`。

### Stage 6｜習慣記憶與健康精力回報
- **真人輸入**：「記住我是晨型人，早上 9 點到 12 點專注力最高；另外我昨晚只睡 5.5 小時，今天精神大概 3 分，幫我更新精力狀態」
- **實證**：
  - `memory_entry` 寫入：`preferences | chronotype | 晨型人；早上 09:00–12:00 專注力最高。`
  - `external_status` 寫入：`health | ok | {"sleep_hours": 5.5, "subjective_energy": 3, "source_device": "agent_checkin"}`，回報精力指數 `58/100`、疲勞度中等與建議恢復緩衝 10 分鐘。

### Stage 7｜PM 專案 WBS（DAG）與 CP-SAT 確定性求解
- **Turn 1**：提出建立「AI 競賽簡報準備」3 階段相依 WBS → Hermes 依 `pm-partner-wbs` 規範先反問確認硬性截止日（2026-12-01 23:59），不擅自假設。
- **Turn 2**：確認截止日後，Hermes 呼叫 `create_project_wbs` + `solve_schedule_cpsat`：
  - `guard_passed=true`、0 衝突、自動建立快照 `#1` 並更新 `calendar.ics`。
  - 3 個子任務嚴格依 DAG 順序排定且避開 11/29 10:00–10:30 既有行程：
    1. `[專案] 整理實驗數據`（60m 高精力）：11/29 08:00–09:00
    2. `[專案] 製作投影片`（90m 高精力）：11/29 10:30–12:00
    3. `[專案] 團隊預演`（45m 中精力）：11/30 08:00–08:45

### Stage 8｜Git 式排程快照查詢與一鍵回復
- **真人輸入**：「幫我列出最近的排程快照，並測試回復到重排前那一版快照。」
- **實證**：呼叫 `list_snapshots` + `snapshot_restore(1)`，成功清除 3 筆求解器專案事件、保留專案與 WBS 任務（回復為未排程）及既有用戶行程，並產生可雙向撤銷的快照 `#2`（回復前自動存檔）與 `#3`（恢復到 #1）。

### Stage 9｜同步刪除與環境清理
- **真人輸入**：「請幫我把剛剛測試建立的『與教授討論碩士論文』和『整理實驗筆記』都刪除，而且都要同步從 Apple 行事曆刪掉，最後幫我確認目前 Apple 行事曆和 TimeAgent 各自剩什麼行程。」
- **實證**：兩筆測試行程自 TimeAgent DB 與 macOS Apple「行事曆」同步清除；最終雙邊皆僅剩原本的 `TimeAgent 測試行程`（11/29 10:00–10:30）。

---

## 三、本次實測發現的 2 個實務重點

1. **Hermes Desktop 背景 Gateway 需重啟才會載入新版 MCP 工具**：
   - 更新 TimeAgent 程式碼後，若 Hermes Desktop 的背景 Gateway 未重啟，新開對話仍會連到舊的 `timeagent-mcp` 子程序（看不到新工具）。更新後需執行 `hermes gateway restart` 或於對話輸入 `/reload-mcp`（或 `Cmd+Q` 重開 Hermes App）。
2. **「預設寫回 Apple 日曆」與「單筆只存本地」的參數語意已加固**：
   - 原本只靠 `apple_calendar="local"` 容易被 LLM 誤傳為 `null`；新增明確布林參數 `sync_to_apple=false` 並在 `stage_event_draft` 階段持久化後，可杜絕此誤同步問題。

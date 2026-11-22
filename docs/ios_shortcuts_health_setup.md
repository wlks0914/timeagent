# iPhone ＋ Apple Watch 健康資料與快捷輸入設定指南

本系統透過 **Apple 內建「捷徑（Shortcuts）」＋ 專屬 Webhook（`POST /api/webhooks/health`）** 取得真實穿戴裝置健康狀態，**免寫 iOS 原生 App、免開發者付費帳號，且資料直接進入個人容器，不經過任何第三方健康雲端**。

---

## 一、後端準備

在 `.env` 設定好專屬金鑰：
```env
TP_WEBHOOK_TOKEN=換成一串隨機長字串
```
Webhook 接收端點：
- URL：`https://<你的網域或本機區網IP:8000>/api/webhooks/health`
- Method：`POST`
- Headers：
  - `Content-Type: application/json`
  - `X-Webhook-Token: <你的 TP_WEBHOOK_TOKEN>`

---

## 二、在 iPhone 建立「同步健康精力到 TimeAgent」捷徑（5 分鐘設定）

1. 開啟 iPhone **「捷徑」App** → 新增捷徑，命名為「同步時間代理人健康」。
2. 加入以下動作：
   - **步驟 1｜取得睡眠**：加入動作 **「尋找健康樣本」** → 類型選「睡眠」→ 開始日期為「過去 1 天」→ 排序方式「最新優先」。
   - **步驟 2｜取得 HRV 與靜息心率**：加入「尋找健康樣本」分別抓取最近一筆「心率變異度（HRV）」與「靜息心率」。
   - **步驟 3｜取得今日步數**：加入「尋找健康樣本」→ 類型選「步數」→ 開始日期為「今天」→ 以「總計」彙整。
   - **步驟 4｜組成 JSON 並呼叫 Webhook**：加入 **「取得 URL 的內容」**：
     - 方法選 `POST`
     - 標頭加入 `X-Webhook-Token`
     - 要求主體選 `JSON`，對應欄位如下：

```json
{
  "sleep_samples": [
    {
      "start": "2026-11-22T23:40:00+08:00",
      "end": "2026-11-23T06:50:00+08:00",
      "state": "asleepCore"
    }
  ],
  "hrv_ms": 48.5,
  "resting_hr": 61,
  "steps_today": 4200,
  "subjective_energy": 4,
  "source_device": "iphone_apple_watch"
}
```

> **為什麼直接傳 `sleep_samples` 這麼方便？**  
> Apple Watch 與 iPhone 常會寫入時間重疊的多筆睡眠階段紀錄。TimeAgent 後端 `app/health.py` 會自動過濾 `awake` / `inBed` 並合併重疊區間，避免重複計算睡眠分鐘數；如果單純傳 `{ "sleep_hours": 6.5 }` 也同樣支援！

---

## 三、設定自動觸發（避開 iOS 鎖屏 HealthKit 限制）

iOS 在螢幕完全鎖定時會禁止背景讀取 HealthKit 敏感樣本，建議將「自動化」觸發條件設為：
1. **起床鬧鐘「停止」時**（剛解鎖手機時立刻執行）
2. **「睡眠」專注模式關閉時**
3. **主畫面放一顆捷徑按鈕**（現場 Demo 或隨時想更新精力指數時點一下即刻同步）

---

## 四、Apple Watch 語音快速記行程（選用）

1. 在 iPhone 建立另一個捷徑「告訴時間代理人」：
   - 動作 1：**聽寫文字**（或 **要求輸入**）
   - 動作 2：**取得 URL 的內容** `POST https://<你的網域>/api/ingest/text`（帶 `Authorization: Bearer <TP_OWNER_TOKEN>`，JSON `{"text": 聽寫文字}`）
   - 動作 3：**顯示通知**（顯示系統建立的草稿或反問問題）
2. 開啟捷徑細節中的 **「在 Apple Watch 上顯示」**，即可直接從手錶表面或動作按鈕一句話建立行程草稿！

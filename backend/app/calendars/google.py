"""Google 日曆匯入：用 OAuth 拿到的 access token 直接打 Calendar API v3。

OAuth 授權流程（取得 / 更新 token）建議用 google-auth-oauthlib，token 加密後存 calendar_source.config_enc。
singleEvents=true 讓 Google 幫你把重複行程展開。
"""
from datetime import datetime

import httpx

API = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


def fetch(access_token: str, start: datetime, end: datetime) -> list[dict]:
    items, page = [], None
    with httpx.Client(timeout=20) as client:
        while True:
            params = {"timeMin": start.isoformat(), "timeMax": end.isoformat(),
                      "singleEvents": "true", "orderBy": "startTime", "maxResults": 250}
            if page:
                params["pageToken"] = page
            resp = client.get(API, params=params, headers={"Authorization": f"Bearer {access_token}"})
            resp.raise_for_status()
            body = resp.json()
            for ev in body.get("items", []):
                if "dateTime" not in ev.get("start", {}):  # 全天行程先略過
                    continue
                items.append({
                    "uid": ev["id"],
                    "title": ev.get("summary", "（未命名）"),
                    "location": ev.get("location"),
                    "start_at": datetime.fromisoformat(ev["start"]["dateTime"]),
                    "end_at": datetime.fromisoformat(ev["end"]["dateTime"]),
                })
            page = body.get("nextPageToken")
            if not page:
                return items

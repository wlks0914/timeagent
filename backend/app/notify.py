"""通知管道：Web Push、Telegram、Hermes。使用者在設定頁自選要開哪些。"""
import json

import httpx


def send_telegram(bot_token: str, chat_id: str, text: str) -> None:
    resp = httpx.post(f"https://api.telegram.org/bot{bot_token}/sendMessage",
                      json={"chat_id": chat_id, "text": text}, timeout=10)
    resp.raise_for_status()


def send_webpush(subscription: dict, title: str, body: str, vapid_private_key: str, contact: str) -> None:
    """subscription 是 PWA 用 PushManager.subscribe() 拿到的 JSON。iPhone 需先「加入主畫面」。"""
    from pywebpush import webpush

    webpush(subscription_info=subscription, data=json.dumps({"title": title, "body": body}),
            vapid_private_key=vapid_private_key, vapid_claims={"sub": f"mailto:{contact}"})


def send_hermes(webhook_url: str, text: str) -> None:
    resp = httpx.post(webhook_url, json={"text": text}, timeout=10)
    resp.raise_for_status()

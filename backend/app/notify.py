"""通知管道：Telegram（含圖片與 Inline Buttons）、Hermes。"""
from __future__ import annotations

import json
from typing import Any

import httpx


def send_telegram(
    bot_token: str,
    chat_id: str,
    text: str,
    reply_markup: dict[str, Any] | None = None,
) -> None:
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    resp = httpx.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()


def send_telegram_photo(
    bot_token: str,
    chat_id: str,
    png_bytes: bytes,
    caption: str = "",
    reply_markup: dict[str, Any] | None = None,
) -> None:
    data: dict[str, str] = {"chat_id": chat_id}
    if caption:
        data["caption"] = caption[:1024]
    if reply_markup is not None:
        data["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
    resp = httpx.post(
        f"https://api.telegram.org/bot{bot_token}/sendPhoto",
        data=data,
        files={"photo": ("card.png", png_bytes, "image/png")},
        timeout=15,
    )
    resp.raise_for_status()


def answer_callback_query(bot_token: str, callback_query_id: str, text: str = "") -> None:
    payload: dict[str, Any] = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text[:200]
    resp = httpx.post(
        f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()


def send_hermes(webhook_url: str, text: str) -> None:
    resp = httpx.post(webhook_url, json={"text": text}, timeout=10)
    resp.raise_for_status()

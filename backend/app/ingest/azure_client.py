"""呼叫 Azure OpenAI 擷取行程、轉錄語音。

模型依 ai_model 表的「順序」與「用途」挑選；失敗或把握度太低就換下一個。
行程內容只送 allow_personal_data = 1 的模型（例如自己的 Azure 資源）。

這裡用 Azure OpenAI 的 v1 API（base_url = <endpoint>/openai/v1/）。
若你的資源只支援舊版，改用 openai.AzureOpenAI(azure_endpoint=..., api_version=...)。
"""
import base64
import io
import json
import sqlite3
import time
import wave
from collections.abc import Callable
from datetime import date

from openai import OpenAI

from .schema import build_messages, draft_schema
from .validate import LOW_CONFIDENCE


def pick_models(conn: sqlite3.Connection, usage: str) -> list[sqlite3.Row]:
    """文字、截圖、語音都含行程內容，所以一律只挑 allow_personal_data = 1 的模型。"""
    return conn.execute(
        """SELECT * FROM ai_model
           WHERE enabled = 1 AND allow_personal_data = 1
             AND provider IN ('azure_openai', 'gemini_openai', 'openai_compatible')
             AND usage IN ('all', ?)
           ORDER BY priority""",
        (usage,),
    ).fetchall()


def _openai(endpoint: str, api_key: str, provider: str = "azure_openai", **kwargs) -> OpenAI:
    base = endpoint.rstrip("/")
    if provider == "azure_openai":
        base = f"{base}/openai/v1/"
    return OpenAI(base_url=base, api_key=api_key, **kwargs)


def _client(model: sqlite3.Row, decrypt: Callable[[bytes], str]) -> OpenAI:
    return _openai(model["endpoint"], decrypt(model["api_key_enc"]), provider=model["provider"])


PING_SCHEMA = {
    "name": "ping", "strict": True,
    "schema": {"type": "object", "properties": {"ok": {"type": "boolean"}},
               "required": ["ok"], "additionalProperties": False},
}


def _silence(seconds: float = 0.5, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\0\0" * int(rate * seconds))
    return buf.getvalue()


def ping(endpoint: str, api_key: str, deployment: str, usage: str, provider: str = "azure_openai") -> int:
    """設定頁的「測試連線」：用跟正式解析一樣的呼叫送最小的請求，回傳延遲毫秒；失敗就丟出原本的例外。

    文字／圖片模型順便確認支援 Structured Outputs（解析一定會用到）；語音模型送 0.5 秒靜音。"""
    client = _openai(endpoint, api_key, provider=provider, timeout=20, max_retries=0)
    t0 = time.perf_counter()
    if usage == "speech":
        client.audio.transcriptions.create(model=deployment, file=("ping.wav", _silence()), language="zh")
    else:
        client.chat.completions.create(
            model=deployment,
            messages=[{"role": "user", "content": "請回傳 ok = true"}],
            response_format={"type": "json_schema", "json_schema": PING_SCHEMA},
        )
    return int((time.perf_counter() - t0) * 1000)


def extract(conn: sqlite3.Connection, decrypt: Callable[[bytes], str], *, today: date, tz_name: str,
            categories: list[str], text: str | None = None, image: bytes | None = None,
            mime: str = "image/png") -> tuple[list[dict], int, int]:
    """回傳 (草稿清單, 用到的 model_id, 延遲毫秒)。"""
    usage = "image" if image else "text"
    messages = build_messages(
        today=today, tz_name=tz_name, categories=categories, text=text,
        image_b64=base64.b64encode(image).decode() if image else None, mime=mime,
    )
    best, last_error = None, None
    for model in pick_models(conn, usage):
        t0 = time.perf_counter()
        try:
            resp = _client(model, decrypt).chat.completions.create(
                model=model["deployment"],
                messages=messages,
                response_format={"type": "json_schema", "json_schema": draft_schema(categories)},
            )
            drafts = json.loads(resp.choices[0].message.content)["events"]
        except Exception as exc:  # 網路、額度、格式錯誤都換下一個模型
            last_error = exc
            continue
        result = (drafts, model["id"], int((time.perf_counter() - t0) * 1000))
        if drafts and min(d["confidence"] for d in drafts) < LOW_CONFIDENCE:
            best = result  # 把握度不夠：先記著，換下一個（通常是更強的）模型再試
            continue
        return result
    if best:
        return best  # 都不夠有把握，就用最後的結果，由確認卡片標黃讓使用者改
    raise RuntimeError(f"沒有可用的模型或全部失敗：{last_error}")


def transcribe(conn: sqlite3.Connection, decrypt: Callable[[bytes], str], audio: bytes,
               filename: str = "voice.webm") -> str:
    """語音轉文字（zh-TW），之後走跟文字一樣的流程。也可以改用 Azure AI Speech。"""
    for model in pick_models(conn, "speech"):
        try:
            result = _client(model, decrypt).audio.transcriptions.create(
                model=model["deployment"], file=(filename, audio), language="zh",
            )
            return result.text
        except Exception:
            continue
    raise RuntimeError("沒有可用的語音模型")

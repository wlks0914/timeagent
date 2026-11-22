"""給 Azure OpenAI 的 Structured Outputs 格式與提示詞。

日期、時間分開給（YYYY-MM-DD、HH:MM），由程式組成含時區的 datetime，
不讓模型自己算時區。
"""
from datetime import date

WEEKDAYS = "一二三四五六日"
UNCATEGORIZED = "未分類"


def draft_schema(categories: list[str]) -> dict:
    nullable = {"type": ["string", "null"]}
    return {
        "name": "event_drafts",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["events"],
            "properties": {
                "events": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["title", "date", "start_time", "end_time",
                                     "location", "category_guess", "confidence"],
                        "properties": {
                            "title": {"type": "string"},
                            "date": {**nullable, "description": "YYYY-MM-DD"},
                            "start_time": {**nullable, "description": "HH:MM，24 小時制"},
                            "end_time": {**nullable, "description": "HH:MM；原文沒寫就填 null"},
                            "location": nullable,
                            "category_guess": {"type": "string", "enum": [*categories, UNCATEGORIZED]},
                            "confidence": {"type": "number"},
                        },
                    },
                }
            },
        },
    }


def system_prompt(today: date, tz_name: str, categories: list[str]) -> str:
    return "\n".join([
        "你是行程擷取器。只從使用者提供的文字或圖片擷取行程，不要自行補資料。",
        f"今天是 {today.isoformat()}（星期{WEEKDAYS[today.weekday()]}），時區 {tz_name}。",
        "相對日期（明天、下週三）請換算成 YYYY-MM-DD；「週三」指今天之後最近的週三。",
        "原文沒寫結束時間，end_time 一律填 null，不要猜長度。",
        f"category_guess 只能從這些類型挑：{'、'.join(categories)}；都不像就填「{UNCATEGORIZED}」。",
        "confidence 是你對這一筆擷取的把握度，0 到 1。圖片模糊或被裁切時要降低。",
        "圖片裡若沒有任何行程，回傳空的 events。",
    ])


def build_messages(*, today: date, tz_name: str, categories: list[str], text: str | None = None,
                   image_b64: str | None = None, mime: str = "image/png") -> list[dict]:
    content: list[dict] = []
    if text:
        content.append({"type": "text", "text": text})
    if image_b64:
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}})
    return [
        {"role": "system", "content": system_prompt(today, tz_name, categories)},
        {"role": "user", "content": content},
    ]

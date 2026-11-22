"""模型清單（設定頁）：Azure 端點與金鑰。金鑰加密後才存，API 回應裡永遠沒有金鑰本身。"""
import sqlite3
from collections.abc import Callable
from urllib.parse import urlsplit

import openai
from cryptography.fernet import InvalidToken

FLAGS = ("enabled", "allow_personal_data", "is_default")


LOCAL_HOSTS = {"localhost", "127.0.0.1", "host.docker.internal", "::1"}
SUPPORTED_PROVIDERS = ("azure_openai", "gemini_openai", "openai_compatible")


def normalize_endpoint(url: str, provider: str = "azure_openai") -> str:
    """正規化各模型供應商端點網址。

    - azure_openai：保留到 /openai 或 /api/projects 之前，必須為 https://
    - gemini_openai：必須為 https://
    - openai_compatible：允許 https://，或本機服務（localhost / 127.0.0.1 / host.docker.internal）的 http://
    """
    raw = url.strip()
    parts = urlsplit(raw)
    if not parts.hostname:
        raise ValueError("端點要是 https:// 開頭的完整網址")
    if parts.scheme != "https":
        if not (provider == "openai_compatible" and parts.scheme == "http" and parts.hostname in LOCAL_HOSTS):
            raise ValueError("端點要是 https:// 開頭的完整網址")
    path = parts.path
    if provider == "azure_openai":
        for marker in ("/openai", "/api/projects"):
            if marker in path:
                path = path[: path.index(marker)]
    return f"{parts.scheme}://{parts.netloc}{path.rstrip('/')}"


def _key_hint(blob: bytes, decrypt: Callable[[bytes], str]) -> str | None:
    """只回金鑰最後 4 碼讓使用者認得是哪一把；解不開（TP_SECRET_KEY 換過）就回 None。"""
    try:
        return "…" + decrypt(blob)[-4:]
    except (InvalidToken, RuntimeError):
        return None


def _public(row: sqlite3.Row, decrypt: Callable[[bytes], str]) -> dict:
    out = {k: row[k] for k in ("id", "priority", "display_name", "provider", "deployment", "usage", "endpoint")}
    out |= {k: bool(row[k]) for k in FLAGS}
    out["key_hint"] = _key_hint(row["api_key_enc"], decrypt)
    return out


def list_models(conn: sqlite3.Connection, decrypt: Callable[[bytes], str]) -> list[dict]:
    rows = conn.execute("SELECT * FROM ai_model ORDER BY priority, id").fetchall()
    return [_public(r, decrypt) for r in rows]


def get_row(conn: sqlite3.Connection, model_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM ai_model WHERE id = ?", (model_id,)).fetchone()
    if row is None:
        raise KeyError(model_id)
    return row


def get(conn: sqlite3.Connection, decrypt: Callable[[bytes], str], model_id: int) -> dict:
    return _public(get_row(conn, model_id), decrypt)


def save(conn: sqlite3.Connection, encrypt: Callable[[str], bytes], data: dict,
         api_key: str, model_id: int | None = None) -> int:
    """新增（model_id 為 None）或修改。修改時 api_key 留空＝沿用原本的金鑰。

    預設模型同時只有一個；清單裡沒有預設時，存的這一個自動變成預設。"""
    provider = data.get("provider") or "azure_openai"
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"不支援的供應商：{provider}")
    data = data | {"provider": provider, "endpoint": normalize_endpoint(data["endpoint"], provider=provider)}
    if model_id is None and not api_key:
        raise ValueError("新增模型一定要填 API 金鑰")
    if model_id is not None:
        get_row(conn, model_id)
    with conn:
        others_default = conn.execute(
            "SELECT 1 FROM ai_model WHERE is_default = 1 AND id IS NOT ?", (model_id,)).fetchone()
        if not others_default:
            data["is_default"] = True
        if data["is_default"]:
            conn.execute("UPDATE ai_model SET is_default = 0")
        values = (data["display_name"].strip(), data["deployment"].strip(), data["usage"], data["endpoint"],
                  *(int(data[k]) for k in FLAGS), provider)
        if model_id is None:
            priority = conn.execute("SELECT COALESCE(MAX(priority), 0) + 1 FROM ai_model").fetchone()[0]
            model_id = conn.execute(
                """INSERT INTO ai_model (display_name, deployment, usage, endpoint, enabled,
                                         allow_personal_data, is_default, provider, priority, api_key_enc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (*values, priority, encrypt(api_key)),
            ).lastrowid
        else:
            conn.execute(
                """UPDATE ai_model SET display_name = ?, deployment = ?, usage = ?, endpoint = ?, enabled = ?,
                                       allow_personal_data = ?, is_default = ?, provider = ?
                   WHERE id = ?""",
                (*values, model_id),
            )
            if api_key:
                conn.execute("UPDATE ai_model SET api_key_enc = ? WHERE id = ?", (encrypt(api_key), model_id))
    return model_id


def delete(conn: sqlite3.Connection, model_id: int) -> None:
    """刪掉預設模型時，順序最前面的那個接手當預設。"""
    was_default = get_row(conn, model_id)["is_default"]
    with conn:
        conn.execute("DELETE FROM ai_model WHERE id = ?", (model_id,))
        if was_default:
            conn.execute("""UPDATE ai_model SET is_default = 1
                            WHERE id = (SELECT id FROM ai_model ORDER BY priority, id LIMIT 1)""")


def reorder(conn: sqlite3.Connection, ids: list[int]) -> None:
    """ids 是畫面上由上到下的順序，必須剛好是全部的模型。"""
    current = {r[0] for r in conn.execute("SELECT id FROM ai_model")}
    if len(ids) != len(set(ids)) or set(ids) != current:
        raise ValueError("順序清單要剛好包含每個模型一次，請重新整理頁面再試")
    with conn:
        conn.executemany("UPDATE ai_model SET priority = ? WHERE id = ?",
                         [(i, model_id) for i, model_id in enumerate(ids, start=1)])


def explain(exc: Exception) -> str:
    """把 Azure 的錯誤翻成設定頁看得懂的話；原文由呼叫端寫進伺服器紀錄。"""
    if isinstance(exc, (InvalidToken, RuntimeError)):
        return "已存的金鑰解不開（TP_SECRET_KEY 可能換過），請按「編輯」重新貼上金鑰"
    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, openai.AuthenticationError):
        return "金鑰不對（401）：請到 Foundry 重新複製金鑰，並確認跟端點是同一個資源"
    if isinstance(exc, openai.PermissionDeniedError):
        return "沒有權限（403）：資源可能限制了網路存取，或這把金鑰不能用這個部署"
    if isinstance(exc, openai.NotFoundError):
        return "找不到部署（404）：確認端點正確，「部署名稱」要填部署時取的名字，不是模型名稱"
    if isinstance(exc, openai.RateLimitError):
        return "超過配額（429）：稍後再試，或到 Foundry 調高這個部署的 TPM"
    if isinstance(exc, openai.BadRequestError):
        return "請求被拒（400）：這個部署可能不支援結構化輸出（Structured Outputs），請換一個模型"
    if isinstance(exc, openai.APITimeoutError):
        return "連線逾時：Azure 太久沒回應，稍後再試"
    if isinstance(exc, openai.APIConnectionError):
        return "連不到端點：檢查網址有沒有打錯，或這台主機能不能上網"
    if isinstance(exc, openai.APIStatusError):
        return f"Azure 回傳錯誤（{exc.status_code}），請稍後再試"
    return "測試失敗，詳細原因請看伺服器紀錄"

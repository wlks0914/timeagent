"""執行設定：全部從環境變數與本地 .env 讀，金鑰不寫進程式碼。"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


def _load_env_files() -> None:
    """自動載入 ~/.timeagent/.env 與專案根目錄 .env，絕不覆蓋已存在環境變數。"""
    user_env = Path.home() / ".timeagent" / ".env"
    repo_env = Path(__file__).resolve().parent.parent.parent / ".env"
    load_dotenv(user_env, override=False)
    load_dotenv(repo_env, override=False)


_load_env_files()


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _default_data_dir() -> Path:
    raw = os.getenv("TP_DATA_DIR") or str(Path.home() / ".timeagent")
    return Path(raw).expanduser()


@dataclass(frozen=True)
class Settings:
    db_path: str = field(default_factory=lambda: _env("TP_DB_PATH", str(_default_data_dir() / "timeagent.db")))
    timezone: str = field(default_factory=lambda: _env("TP_TIMEZONE", "Asia/Taipei"))
    owner_token: str = field(default_factory=lambda: _env("TP_OWNER_TOKEN", ""))
    secret_key: str = field(default_factory=lambda: _env("TP_SECRET_KEY", ""))  # 加密金鑰欄位用
    webhook_token: str = field(default_factory=lambda: _env("TP_WEBHOOK_TOKEN", ""))
    reschedule_hour: int = field(default_factory=lambda: int(_env("TP_RESCHEDULE_HOUR", "2")))
    slot_minutes: int = field(default_factory=lambda: int(_env("TP_SLOT_MINUTES", "30")))
    snapshot_keep_days: int = field(default_factory=lambda: int(_env("TP_SNAPSHOT_KEEP_DAYS", "30")))
    proxy_confirm_minutes: int = field(default_factory=lambda: int(_env("TP_PROXY_CONFIRM_MINUTES", "5")))
    run_scheduler: bool = field(default_factory=lambda: _env("TP_RUN_SCHEDULER", "1") == "1")
    auto_export_ics: bool = field(default_factory=lambda: _env("TP_AUTO_EXPORT_ICS", "1") == "1")

    # 記憶系統可插拔設定（預設 lite：100% 本地合規且不依賴外部服務）
    memory_provider: str = field(default_factory=lambda: _env("TP_MEMORY_PROVIDER", "lite"))
    memory_dir: str = field(default_factory=lambda: _env("TP_MEMORY_DIR", str(_default_data_dir() / "memory")))
    openviking_url: str = field(default_factory=lambda: _env("TP_OPENVIKING_URL", "http://127.0.0.1:1933"))
    openviking_namespace_prefix: str = field(default_factory=lambda: _env("TP_OPENVIKING_PREFIX", "timeagent"))
    mem0_url: str = field(default_factory=lambda: _env("TP_MEM0_URL", ""))

    # 外部真實感測 API（天氣：cwa | open_meteo；路況：google_routes | osrm）
    weather_provider: str = field(default_factory=lambda: _env("TP_WEATHER_PROVIDER", "cwa"))
    traffic_provider: str = field(default_factory=lambda: _env("TP_TRAFFIC_PROVIDER", "google_routes"))
    cwa_api_key: str = field(default_factory=lambda: _env("CWA_API_KEY", ""))
    cwa_location: str = field(default_factory=lambda: _env("CWA_LOCATION", "彰化縣"))
    weather_lat: float = field(default_factory=lambda: float(_env("TP_WEATHER_LAT", "24.0818")))
    weather_lon: float = field(default_factory=lambda: float(_env("TP_WEATHER_LON", "120.5584")))
    google_routes_api_key: str = field(default_factory=lambda: _env("GOOGLE_ROUTES_API_KEY", ""))
    default_origin: str = field(default_factory=lambda: _env("TP_DEFAULT_ORIGIN", "國立彰化師範大學"))
    default_destination: str = field(default_factory=lambda: _env("TP_DEFAULT_DESTINATION", "台中車站"))

    # Telegram Gateway 通知設定
    telegram_bot_token: str = field(default_factory=lambda: _env("TELEGRAM_BOT_TOKEN", ""))
    telegram_chat_id: str = field(default_factory=lambda: _env("TELEGRAM_CHAT_ID", ""))

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


settings = Settings()

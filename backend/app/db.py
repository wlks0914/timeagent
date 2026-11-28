"""SQLite 資料庫：一個使用者一個檔案。

時間一律存成 UTC 的 ISO 8601 字串（例如 2026-11-05T06:00:00+00:00），
這樣字串比大小就等於時間比大小，CHECK (end_at > start_at) 才會正確。
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_CATEGORIES: tuple[dict[str, Any], ...] = (
    {"name": "工作", "color": "#2E6DB4", "pinned": 0, "allow_reschedule": 1},
    {"name": "學習與專案", "color": "#6B4E9B", "pinned": 0, "allow_reschedule": 1},
    {"name": "個人與生活", "color": "#1D7F6E", "pinned": 0, "allow_reschedule": 1},
    {"name": "固定課表與會議", "color": "#C44536", "pinned": 1, "allow_reschedule": 0},
    {"name": "醫療與重要事項", "color": "#B85D19", "pinned": 1, "allow_reschedule": 0},
)

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS app_setting (
  key           TEXT PRIMARY KEY,
  value         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS category (
  id               INTEGER PRIMARY KEY,
  name             TEXT NOT NULL UNIQUE,          -- 工作／上課／休閒
  color            TEXT NOT NULL DEFAULT '#4C78A8',
  pinned           INTEGER NOT NULL DEFAULT 0,    -- 整類釘選：重排絕不動
  allow_reschedule INTEGER NOT NULL DEFAULT 0,    -- 未經同意不改：預設不允許
  created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calendar_source (
  id                  INTEGER PRIMARY KEY,
  kind                TEXT NOT NULL CHECK (kind IN ('google','caldav','ics_url','ics_file','apple')),
  name                TEXT NOT NULL,
  config_enc          BLOB,                       -- OAuth token／App 專用密碼（加密）
  default_category_id INTEGER REFERENCES category(id),
  sync_token          TEXT,
  last_sync_at        TEXT,
  last_status         TEXT NOT NULL DEFAULT 'never' CHECK (last_status IN ('never','ok','error'))
);

CREATE TABLE IF NOT EXISTS ai_model (
  id                  INTEGER PRIMARY KEY,
  priority            INTEGER NOT NULL,           -- 數字小的先用
  is_default          INTEGER NOT NULL DEFAULT 0,
  enabled             INTEGER NOT NULL DEFAULT 1,
  display_name        TEXT NOT NULL,
  provider            TEXT NOT NULL,              -- azure_openai / azure_speech / azure_docintel
  deployment          TEXT NOT NULL,              -- Azure 部署名稱
  usage               TEXT NOT NULL DEFAULT 'all' CHECK (usage IN ('all','text','image','speech')),
  endpoint            TEXT NOT NULL,
  api_key_enc         BLOB NOT NULL,
  allow_personal_data INTEGER NOT NULL DEFAULT 1  -- 0＝不可處理含個資的截圖
);

CREATE TABLE IF NOT EXISTS ingest_job (
  id           INTEGER PRIMARY KEY,
  input_kind   TEXT NOT NULL CHECK (input_kind IN ('text','image','voice')),
  model_id     INTEGER REFERENCES ai_model(id) ON DELETE SET NULL,
  status       TEXT NOT NULL CHECK (status IN ('draft','needs_info','confirmed','rejected','failed')),
  result_json  TEXT,                              -- 模型回傳的草稿
  question     TEXT,                              -- 缺結束時間時要問使用者的話
  latency_ms   INTEGER,
  created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event (
  id            INTEGER PRIMARY KEY,
  category_id   INTEGER NOT NULL REFERENCES category(id),
  source_id     INTEGER REFERENCES calendar_source(id) ON DELETE SET NULL,
  ingest_job_id INTEGER REFERENCES ingest_job(id) ON DELETE SET NULL,
  external_uid  TEXT,                             -- 外部行事曆 UID，重複匯入不會重複建立
  title         TEXT NOT NULL,
  location      TEXT,
  start_at      TEXT NOT NULL,
  end_at        TEXT NOT NULL,
  pinned        INTEGER NOT NULL DEFAULT 0,
  status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','conflict')),
  updated_at    TEXT NOT NULL,
  CHECK (end_at > start_at),
  UNIQUE (source_id, external_uid)
);
CREATE INDEX IF NOT EXISTS ix_event_start ON event(start_at);

CREATE TABLE IF NOT EXISTS todo (
  id           INTEGER PRIMARY KEY,
  category_id  INTEGER NOT NULL REFERENCES category(id),
  title        TEXT NOT NULL,
  remind_at    TEXT,                              -- 只有提示時間，刻意沒有 end_at
  repeat_rule  TEXT,                              -- 例如 'daily'
  done         INTEGER NOT NULL DEFAULT 0,
  created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshot (
  id            INTEGER PRIMARY KEY,
  parent_id     INTEGER REFERENCES snapshot(id) ON DELETE SET NULL,
  kind          TEXT NOT NULL CHECK (kind IN ('reschedule','restore','import','manual')),
  message       TEXT NOT NULL,
  restored_from INTEGER REFERENCES snapshot(id) ON DELETE SET NULL,
  payload       TEXT NOT NULL,                    -- 當下全部 event 的 JSON
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reschedule_run (
  id             INTEGER PRIMARY KEY,
  snapshot_id    INTEGER REFERENCES snapshot(id) ON DELETE SET NULL,
  ran_at         TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('applied','no_change','rejected_by_guard','failed')),
  context_json   TEXT,                            -- 天氣／公車狀態（含 unknown）
  moved_count    INTEGER NOT NULL DEFAULT 0,
  conflict_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS reschedule_change (
  id         INTEGER PRIMARY KEY,
  run_id     INTEGER NOT NULL REFERENCES reschedule_run(id) ON DELETE CASCADE,
  event_id   INTEGER NOT NULL REFERENCES event(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('move','conflict')),
  old_start  TEXT,
  old_end    TEXT,
  new_start  TEXT,
  new_end    TEXT,
  reason     TEXT
);

CREATE TABLE IF NOT EXISTS friend (
  id                 INTEGER PRIMARY KEY,
  display_name       TEXT NOT NULL,
  tier               TEXT NOT NULL CHECK (tier IN ('family','friend','temporary')),
  instance_url       TEXT NOT NULL,               -- 對方實例的網址
  inbound_token_hash TEXT NOT NULL UNIQUE,        -- 對方來查我時帶的 token（只存雜湊）
  outbound_token_enc BLOB NOT NULL,               -- 我去查對方時用的 token（加密）
  expires_at         TEXT,                        -- 限時好友才有
  expiry_reminded_at TEXT,                        -- 到期前 24 小時已提醒
  created_at         TEXT NOT NULL,
  CHECK (tier <> 'temporary' OR expires_at IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS share_rule (
  friend_id    INTEGER NOT NULL REFERENCES friend(id) ON DELETE CASCADE,
  category_id  INTEGER NOT NULL REFERENCES category(id) ON DELETE CASCADE,
  show_detail  INTEGER NOT NULL DEFAULT 0,        -- 只有家人可以是 1（程式檢查）
  PRIMARY KEY (friend_id, category_id)
);

CREATE TABLE IF NOT EXISTS shared_event (
  id                  INTEGER PRIMARY KEY,
  title               TEXT NOT NULL,
  start_at            TEXT NOT NULL,
  end_at              TEXT NOT NULL,
  organizer_friend_id INTEGER REFERENCES friend(id) ON DELETE SET NULL,  -- NULL＝我發起
  local_event_id      INTEGER REFERENCES event(id) ON DELETE SET NULL,
  version             INTEGER NOT NULL DEFAULT 1, -- 版本不同就標衝突，不覆蓋
  status              TEXT NOT NULL CHECK (status IN ('proposed','confirmed','conflict')),
  CHECK (end_at > start_at)
);

CREATE TABLE IF NOT EXISTS shared_event_participant (
  shared_event_id INTEGER NOT NULL REFERENCES shared_event(id) ON DELETE CASCADE,
  friend_id       INTEGER NOT NULL REFERENCES friend(id) ON DELETE CASCADE,
  availability    TEXT NOT NULL DEFAULT 'unknown' CHECK (availability IN ('free','busy','unknown')),
  checked_at      TEXT,
  PRIMARY KEY (shared_event_id, friend_id)
);

CREATE TABLE IF NOT EXISTS notification_channel (
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('telegram','hermes')),
  config_enc  BLOB NOT NULL,                      -- bot chat id / webhook（加密）
  enabled     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS notification (
  id          INTEGER PRIMARY KEY,
  channel_id  INTEGER NOT NULL REFERENCES notification_channel(id) ON DELETE CASCADE,
  todo_id     INTEGER REFERENCES todo(id) ON DELETE CASCADE,
  event_id    INTEGER REFERENCES event(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('todo_remind','conflict','suggestion','friend_expiry','proxy_confirm')),
  body        TEXT NOT NULL,
  send_at     TEXT NOT NULL,
  sent_at     TEXT,
  status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed'))
);

CREATE TABLE IF NOT EXISTS external_status (
  id            INTEGER PRIMARY KEY,
  source        TEXT NOT NULL CHECK (source IN ('weather','bus','traffic','health')),
  status        TEXT NOT NULL CHECK (status IN ('ok','unknown')),
  payload_json  TEXT,
  fetched_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS suggestion (
  id             INTEGER PRIMARY KEY,
  body           TEXT NOT NULL,
  evidence_json  TEXT,
  status         TEXT NOT NULL DEFAULT 'notified' CHECK (status IN ('notified','accepted','dismissed')),
  created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proxy_action (
  id            INTEGER PRIMARY KEY,
  kind          TEXT NOT NULL,                    -- 例如 hospital_booking
  target        TEXT NOT NULL,
  payload_json  TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','confirmed','expired','executed','failed')),
  expires_at    TEXT NOT NULL,
  confirmed_at  TEXT,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_meta (
  event_id        INTEGER PRIMARY KEY REFERENCES event(id) ON DELETE CASCADE,
  energy_level    TEXT NOT NULL DEFAULT 'medium' CHECK (energy_level IN ('high','medium','low')),
  is_outdoor      INTEGER NOT NULL DEFAULT 0,
  project_task_id INTEGER
);

CREATE TABLE IF NOT EXISTS project (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  description TEXT,
  deadline_at TEXT,
  status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','completed','archived')),
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_task (
  id                 INTEGER PRIMARY KEY,
  project_id         INTEGER NOT NULL REFERENCES project(id) ON DELETE CASCADE,
  title              TEXT NOT NULL,
  estimated_minutes  INTEGER NOT NULL CHECK (estimated_minutes > 0),
  actual_minutes     INTEGER,
  energy_level       TEXT NOT NULL DEFAULT 'medium' CHECK (energy_level IN ('high','medium','low')),
  priority           INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  depends_on_task_id INTEGER REFERENCES project_task(id) ON DELETE SET NULL,
  deadline_at        TEXT,
  status             TEXT NOT NULL DEFAULT 'todo'
                     CHECK (status IN ('todo','scheduled','in_progress','done','at_risk')),
  scheduled_event_id INTEGER REFERENCES event(id) ON DELETE SET NULL,
  created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_task_dep (
  task_id            INTEGER NOT NULL REFERENCES project_task(id) ON DELETE CASCADE,
  depends_on_task_id INTEGER NOT NULL REFERENCES project_task(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, depends_on_task_id)
);

CREATE TABLE IF NOT EXISTS memory_entry (
  id            INTEGER PRIMARY KEY,
  namespace     TEXT NOT NULL,
  key           TEXT NOT NULL,
  content       TEXT NOT NULL,
  metadata_json TEXT,
  updated_at    TEXT NOT NULL,
  UNIQUE (namespace, key)
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), check_same_thread=False)  # FastAPI 會在執行緒池裡用
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _migrate_calendar_source_apple(conn: sqlite3.Connection) -> None:
    """既有資料庫升級：將 calendar_source.kind CHECK 條件補入 'apple'（保留既有資料）。"""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'calendar_source'"
    ).fetchone()
    if not row or not row["sql"] or "'apple'" in row["sql"]:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        with conn:
            conn.execute("ALTER TABLE calendar_source RENAME TO calendar_source_old")
            conn.execute(
                """CREATE TABLE calendar_source (
                  id                  INTEGER PRIMARY KEY,
                  kind                TEXT NOT NULL CHECK (kind IN ('google','caldav','ics_url','ics_file','apple')),
                  name                TEXT NOT NULL,
                  config_enc          BLOB,
                  default_category_id INTEGER REFERENCES category(id),
                  sync_token          TEXT,
                  last_sync_at        TEXT,
                  last_status         TEXT NOT NULL DEFAULT 'never' CHECK (last_status IN ('never','ok','error'))
                )"""
            )
            conn.execute(
                """INSERT INTO calendar_source
                   (id, kind, name, config_enc, default_category_id, sync_token, last_sync_at, last_status)
                   SELECT id, kind, name, config_enc, default_category_id, sync_token, last_sync_at, last_status
                   FROM calendar_source_old"""
            )
            conn.execute("DROP TABLE calendar_source_old")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    _migrate_calendar_source_apple(conn)
    conn.commit()


def ensure_default_categories(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """當分類表為空時寫入預設 5 個常用行程分類，並回傳目前所有分類。"""
    count = conn.execute("SELECT COUNT(*) FROM category").fetchone()[0]
    if count == 0:
        now_str = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with conn:
            for cat in DEFAULT_CATEGORIES:
                conn.execute(
                    """INSERT OR IGNORE INTO category (name, color, pinned, allow_reschedule, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (cat["name"], cat["color"], int(cat["pinned"]), int(cat["allow_reschedule"]), now_str),
                )
    rows = conn.execute(
        "SELECT id, name, color, pinned, allow_reschedule FROM category ORDER BY id"
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "name": str(r["name"]),
            "color": str(r["color"]),
            "pinned": bool(r["pinned"]),
            "allow_reschedule": bool(r["allow_reschedule"]),
        }
        for r in rows
    ]

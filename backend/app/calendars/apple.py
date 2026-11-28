"""macOS Apple 行事曆原生連接器（透過 JXA `osascript -l JavaScript` 直接與 Calendar.app 雙向互動）。

設計原則：
- 零設定、零 OAuth、零額外相依套件：直接呼叫 macOS 內建 `osascript -l JavaScript`。
- 參數一律以 JSON 透過 argv 傳入，回傳以 JSON 輸出，避免 AppleScript 引號跳脫與語系日期解析錯誤。
- 時間一律以 ISO 8601 UTC（`.toISOString()` / `new Date(iso)`）雙向傳遞，不受 macOS 系統語系影響。
- 非 macOS 環境安全降級（明確回報不支援，不影響核心排程功能）。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

from . import ics

DEFAULT_TIMEOUT_SEC = 20.0


class AppleCalendarError(RuntimeError):
    """Apple 行事曆操作失敗時拋出的錯誤。"""


def is_supported() -> bool:
    """檢查目前執行環境是否為 macOS 且具備 osascript。"""
    return sys.platform == "darwin" and shutil.which("osascript") is not None


def _require_supported() -> None:
    if not is_supported():
        raise AppleCalendarError("Apple 行事曆原生整合僅支援 macOS（需要內建 osascript）。")


def _run_jxa(script: str, payload: dict[str, Any] | None = None, *, timeout: float = DEFAULT_TIMEOUT_SEC) -> Any:
    _require_supported()
    cmd = ["osascript", "-l", "JavaScript", "-e", script]
    if payload is not None:
        cmd.extend(["--", json.dumps(payload, ensure_ascii=False)])
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AppleCalendarError(
            "呼叫 Apple「行事曆」逾時。若 macOS 首次跳出「自動化 / 行事曆存取權限」視窗，請按「允許」後再試一次。"
        ) from exc
    except OSError as exc:
        raise AppleCalendarError(f"無法執行 osascript：{exc}") from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        if "-1743" in err or "Not authorized" in err or "未獲授權" in err:
            raise AppleCalendarError(
                "尚未取得 macOS 行事曆自動化權限（錯誤 -1743）。"
                "請到「系統設定 → 隱私權與安全性 → 自動化 / 行事曆」允許終端機或 AI 助手存取「行事曆」。"
            )
        raise AppleCalendarError(f"Apple 行事曆操作失敗：{err or f'exit code {proc.returncode}'}")

    raw = (proc.stdout or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppleCalendarError(f"Apple 行事曆回傳非預期格式：{raw[:200]}") from exc


def _parse_iso_utc(value: str) -> datetime:
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_LIST_CALENDARS_JXA = r"""
function run(argv) {
  const app = Application("Calendar");
  const cals = app.calendars();
  const out = [];
  for (let i = 0; i < cals.length; i++) {
    const c = cals[i];
    out.push({
      name: String(c.name()),
      writable: Boolean(c.writable()),
      description: String(c.description() || "")
    });
  }
  return JSON.stringify(out);
}
"""

_FETCH_EVENTS_JXA = r"""
function run(argv) {
  const payload = JSON.parse(argv[0]);
  const app = Application("Calendar");
  const matches = app.calendars.whose({ name: payload.calendar })();
  if (!matches.length) {
    throw new Error("找不到 Apple 行事曆：" + payload.calendar);
  }
  const cal = matches[0];
  const start = new Date(payload.start_iso);
  const end = new Date(payload.end_iso);
  const evs = cal.events.whose({
    _and: [
      { endDate: { _greaterThan: start } },
      { startDate: { _lessThan: end } }
    ]
  })();
  const out = [];
  for (let i = 0; i < evs.length; i++) {
    const e = evs[i];
    const sd = e.startDate();
    const ed = e.endDate();
    out.push({
      uid: String(e.uid()),
      title: String(e.summary() || "（未命名）"),
      location: e.location() ? String(e.location()) : null,
      start_iso: sd ? sd.toISOString() : null,
      end_iso: ed ? ed.toISOString() : null,
      allday: Boolean(e.alldayEvent())
    });
  }
  return JSON.stringify({
    calendar: String(cal.name()),
    writable: Boolean(cal.writable()),
    events: out
  });
}
"""

_CREATE_EVENT_JXA = r"""
function run(argv) {
  const payload = JSON.parse(argv[0]);
  const app = Application("Calendar");
  const matches = app.calendars.whose({ name: payload.calendar })();
  if (!matches.length) {
    throw new Error("找不到 Apple 行事曆：" + payload.calendar);
  }
  const cal = matches[0];
  if (!cal.writable()) {
    throw new Error("Apple 行事曆「" + payload.calendar + "」為唯讀，無法寫入行程");
  }
  const props = {
    summary: payload.title,
    startDate: new Date(payload.start_iso),
    endDate: new Date(payload.end_iso)
  };
  if (payload.location) {
    props.location = payload.location;
  }
  if (payload.description) {
    props.description = payload.description;
  }
  const ev = app.Event(props);
  cal.events.push(ev);
  let uid = null;
  try {
    uid = String(ev.uid());
  } catch (err) {
    uid = null;
  }
  if (!uid) {
    const found = cal.events.whose({
      _and: [
        { summary: payload.title },
        { startDate: new Date(payload.start_iso) }
      ]
    })();
    if (found.length) {
      uid = String(found[found.length - 1].uid());
    }
  }
  return JSON.stringify({
    calendar: String(cal.name()),
    uid: uid,
    title: payload.title,
    start_iso: payload.start_iso,
    end_iso: payload.end_iso,
    location: payload.location || null
  });
}
"""

_UPDATE_EVENT_JXA = r"""
function run(argv) {
  const payload = JSON.parse(argv[0]);
  const app = Application("Calendar");
  const matches = app.calendars.whose({ name: payload.calendar })();
  if (!matches.length) {
    throw new Error("找不到 Apple 行事曆：" + payload.calendar);
  }
  const cal = matches[0];
  if (!cal.writable()) {
    throw new Error("Apple 行事曆「" + payload.calendar + "」為唯讀，無法修改行程");
  }
  const evs = cal.events.whose({ uid: payload.uid })();
  if (!evs.length) {
    return JSON.stringify({ updated: false, reason: "not_found", uid: payload.uid });
  }
  const ev = evs[0];
  if (payload.title !== null && payload.title !== undefined) {
    ev.summary = payload.title;
  }
  if (payload.start_iso !== null && payload.start_iso !== undefined) {
    ev.startDate = new Date(payload.start_iso);
  }
  if (payload.end_iso !== null && payload.end_iso !== undefined) {
    ev.endDate = new Date(payload.end_iso);
  }
  if (payload.location !== undefined) {
    ev.location = payload.location || "";
  }
  return JSON.stringify({
    updated: true,
    calendar: String(cal.name()),
    uid: String(ev.uid()),
    title: String(ev.summary() || ""),
    start_iso: ev.startDate().toISOString(),
    end_iso: ev.endDate().toISOString(),
    location: ev.location() ? String(ev.location()) : null
  });
}
"""

_DELETE_EVENT_JXA = r"""
function run(argv) {
  const payload = JSON.parse(argv[0]);
  const app = Application("Calendar");
  const matches = app.calendars.whose({ name: payload.calendar })();
  if (!matches.length) {
    throw new Error("找不到 Apple 行事曆：" + payload.calendar);
  }
  const cal = matches[0];
  if (!cal.writable()) {
    throw new Error("Apple 行事曆「" + payload.calendar + "」為唯讀，無法刪除行程");
  }
  const evs = cal.events.whose({ uid: payload.uid })();
  if (!evs.length) {
    return JSON.stringify({ deleted: false, reason: "not_found", uid: payload.uid });
  }
  app.delete(evs[0]);
  return JSON.stringify({ deleted: true, calendar: String(cal.name()), uid: payload.uid });
}
"""


def list_calendars() -> list[dict[str, Any]]:
    """列出 macOS「行事曆」App 中所有本機／已登入日曆。"""
    result = _run_jxa(_LIST_CALENDARS_JXA)
    return list(result or [])


def fetch_events(
    calendar_name: str,
    start: datetime,
    end: datetime,
) -> tuple[list[dict[str, Any]], int, bool]:
    """從指定 Apple 行事曆拉取區間內行程。

    回傳 ``(items, skipped_all_day, writable)``，其中 ``items`` 格式與 ``ics.upsert`` 完全相容。
    """
    raw = _run_jxa(
        _FETCH_EVENTS_JXA,
        {
            "calendar": calendar_name,
            "start_iso": _to_iso_z(start),
            "end_iso": _to_iso_z(end),
        },
    )
    if not isinstance(raw, dict):
        raise AppleCalendarError("無法讀取 Apple 行事曆行程清單")

    items: list[dict[str, Any]] = []
    skipped_all_day = 0
    for ev in raw.get("events") or []:
        if ev.get("allday"):
            skipped_all_day += 1
            continue
        s_iso = ev.get("start_iso")
        e_iso = ev.get("end_iso")
        if not s_iso or not e_iso:
            continue
        start_dt = _parse_iso_utc(s_iso)
        end_dt = _parse_iso_utc(e_iso)
        if end_dt <= start_dt:
            continue
        items.append(
            {
                "uid": str(ev["uid"]),
                "title": str(ev.get("title") or "（未命名）"),
                "location": ev.get("location") or None,
                "start_at": start_dt,
                "end_at": end_dt,
            }
        )
    return items, skipped_all_day, bool(raw.get("writable", False))


def create_event(
    calendar_name: str,
    *,
    title: str,
    start_at: datetime,
    end_at: datetime,
    location: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """在指定可寫入的 Apple 行事曆建立新行程並回傳其 UID 與基本資料。"""
    if end_at <= start_at:
        raise ValueError("結束時間必須晚於開始時間")
    res = _run_jxa(
        _CREATE_EVENT_JXA,
        {
            "calendar": calendar_name,
            "title": title,
            "start_iso": _to_iso_z(start_at),
            "end_iso": _to_iso_z(end_at),
            "location": location,
            "description": description,
        },
    )
    if not isinstance(res, dict) or not res.get("uid"):
        raise AppleCalendarError(f"建立 Apple 行事曆行程失敗（未取得 UID）：{res}")
    return res


def update_event(
    calendar_name: str,
    uid: str,
    *,
    title: str | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    location: str | None = None,
    update_location: bool = False,
) -> dict[str, Any]:
    """依 UID 更新指定 Apple 行事曆的既有行程。"""
    payload: dict[str, Any] = {
        "calendar": calendar_name,
        "uid": uid,
        "title": title,
        "start_iso": _to_iso_z(start_at) if start_at is not None else None,
        "end_iso": _to_iso_z(end_at) if end_at is not None else None,
    }
    if update_location:
        payload["location"] = location
    res = _run_jxa(_UPDATE_EVENT_JXA, payload)
    return dict(res or {"updated": False, "uid": uid})


def delete_event(calendar_name: str, uid: str) -> dict[str, Any]:
    """依 UID 刪除指定 Apple 行事曆中的行程（僅限使用者明確刪除時呼叫）。"""
    res = _run_jxa(
        _DELETE_EVENT_JXA,
        {
            "calendar": calendar_name,
            "uid": uid,
        },
    )
    return dict(res or {"deleted": False, "uid": uid})


def ensure_source(
    conn: sqlite3.Connection,
    calendar_name: str,
    default_category_id: int,
) -> int:
    """確保 calendar_source 存在 (kind='apple', name=calendar_name) 並回傳 source_id。"""
    existing = conn.execute(
        "SELECT id FROM calendar_source WHERE kind = 'apple' AND name = ?",
        (calendar_name,),
    ).fetchone()
    with conn:
        if existing:
            source_id = int(existing["id"])
            conn.execute(
                "UPDATE calendar_source SET default_category_id = ? WHERE id = ?",
                (default_category_id, source_id),
            )
            return source_id
        return int(
            conn.execute(
                """INSERT INTO calendar_source (kind, name, default_category_id, last_status)
                   VALUES ('apple', ?, ?, 'never')""",
                (calendar_name, default_category_id),
            ).lastrowid
        )


def upsert_events(
    conn: sqlite3.Connection,
    source_id: int,
    category_id: int,
    items: list[dict[str, Any]],
) -> int:
    """將 Apple 行事曆拉回的行程以 (source_id, external_uid) 去重寫入／更新至 event 表。"""
    return ics.upsert(conn, source_id, category_id, items)

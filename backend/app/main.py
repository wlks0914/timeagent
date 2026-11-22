"""FastAPI 入口。/api/* 只給本人；/share/* 給好友的實例（帶 token）；/api/webhooks/health 支援捷徑金鑰。"""
import hmac
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import (
    ai_models,
    context_providers,
    crypto,
    external,
    habits,
    health,
    jobs,
    pm_planner,
    privacy,
    proxy_action,
    repo,
    rescheduler,
    share,
    snapshot,
    telegram_bot,
)
from .config import settings
from .db import connect, init_db
from .ingest import azure_client, service
from .memory.adapters import get_memory_provider


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(settings.db_path)
    init_db(conn)
    conn.close()
    scheduler = jobs.start() if settings.run_scheduler else None
    yield
    if scheduler:
        scheduler.shutdown()


app = FastAPI(title="時間管理入口 TimeAgent", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
log = logging.getLogger(__name__)


def get_conn():
    conn = connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def require_owner(authorization: str = Header(default="")) -> None:
    expected = f"Bearer {settings.owner_token}"
    if not settings.owner_token or not hmac.compare_digest(authorization, expected):
        raise HTTPException(401, "需要本人登入")


def require_webhook_or_owner(
    x_webhook_token: str = Header(default=""),
    authorization: str = Header(default=""),
) -> None:
    if settings.webhook_token and hmac.compare_digest(x_webhook_token, settings.webhook_token):
        return
    if settings.owner_token and hmac.compare_digest(authorization, f"Bearer {settings.owner_token}"):
        return
    raise HTTPException(401, "Webhook 或 Owner Token 無效")


owner = [Depends(require_owner)]


def _today_start() -> datetime:
    return datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=settings.tz)


# ---------- 儀表板與空／忙：只回時間＋類型 ----------

@app.get("/api/dashboard", dependencies=owner)
def dashboard(days: int = 7, conn=Depends(get_conn)):
    start = _today_start()
    events = repo.load_events(conn, start, start + timedelta(days=days))
    blocks = privacy.dashboard_blocks(events, repo.load_categories(conn))
    return [{"start": b.start, "end": b.end, "category": b.category, "color": b.color} for b in blocks]


@app.get("/api/freebusy", dependencies=owner)
def freebusy(days: int = 7, text: bool = False, conn=Depends(get_conn)):
    start = _today_start()
    events = repo.load_events(conn, start, start + timedelta(days=days))
    slots = privacy.free_busy(((e.start_at, e.end_at) for e in events), start, days, settings.slot_minutes)
    if text:
        return {"text": privacy.format_free_busy(slots, settings.tz)}
    return [{"start": s.start, "end": s.end, "busy": s.busy} for s in slots]


# ---------- 本人行事曆 CRUD（類型／行程／待辦） ----------

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    color: str = "#4C78A8"
    pinned: bool = False
    allow_reschedule: bool = False


class EventIn(BaseModel):
    category_id: int
    title: str = Field(min_length=1, max_length=120)
    start_at: datetime
    end_at: datetime
    location: str | None = None
    pinned: bool = False
    energy_level: Literal["high", "medium", "low"] = "medium"
    is_outdoor: bool = False


class TodoIn(BaseModel):
    category_id: int
    title: str = Field(min_length=1, max_length=120)
    remind_at: datetime | None = None
    repeat_rule: str | None = None


class TodoPatchIn(BaseModel):
    done: bool | None = None
    title: str | None = None
    remind_at: datetime | None = None


@app.get("/api/categories", dependencies=owner)
def list_categories(conn=Depends(get_conn)):
    rows = conn.execute("SELECT * FROM category ORDER BY id").fetchall()
    return [
        dict(r) | {"pinned": bool(r["pinned"]), "allow_reschedule": bool(r["allow_reschedule"])}
        for r in rows
    ]


@app.post("/api/categories", dependencies=owner, status_code=201)
def create_category(body: CategoryIn, conn=Depends(get_conn)):
    with conn:
        cid = repo.insert_category(
            conn, body.name.strip(), color=body.color, pinned=body.pinned, allow_reschedule=body.allow_reschedule
        )
    return {"id": cid, **body.model_dump()}


@app.get("/api/events", dependencies=owner)
def list_events(days: int = 7, conn=Depends(get_conn)):
    start = _today_start()
    events = repo.load_events(conn, start, start + timedelta(days=days))
    cats = repo.load_categories(conn)
    meta = {
        int(r["event_id"]): dict(r)
        for r in conn.execute("SELECT event_id, energy_level, is_outdoor, project_task_id FROM event_meta")
    }
    return [
        {
            "id": e.id,
            "category_id": e.category_id,
            "category_name": cats[e.category_id].name if e.category_id in cats else "",
            "category_color": cats[e.category_id].color if e.category_id in cats else "#4C78A8",
            "allow_reschedule": cats[e.category_id].allow_reschedule if e.category_id in cats else False,
            "title": e.title,
            "location": e.location,
            "start_at": e.start_at.isoformat(),
            "end_at": e.end_at.isoformat(),
            "pinned": e.pinned,
            "status": e.status,
            "energy_level": meta.get(e.id, {}).get("energy_level", "medium"),
            "is_outdoor": bool(meta.get(e.id, {}).get("is_outdoor", 0)),
            "project_task_id": meta.get(e.id, {}).get("project_task_id"),
        }
        for e in events
    ]


@app.post("/api/events", dependencies=owner, status_code=201)
def create_event(body: EventIn, conn=Depends(get_conn)):
    st, en = _aware(body.start_at), _aware(body.end_at)
    if en <= st:
        raise HTTPException(422, "結束時間必須晚於開始時間")
    with conn:
        eid = repo.insert_event(
            conn,
            category_id=body.category_id,
            title=body.title.strip(),
            start_at=st,
            end_at=en,
            location=body.location,
            pinned=body.pinned,
        )
        conn.execute(
            "INSERT INTO event_meta (event_id, energy_level, is_outdoor) VALUES (?, ?, ?)",
            (eid, body.energy_level, int(body.is_outdoor)),
        )
    return {"id": eid}


@app.put("/api/events/{event_id}", dependencies=owner)
def update_event(event_id: int, body: EventIn, conn=Depends(get_conn)):
    st, en = _aware(body.start_at), _aware(body.end_at)
    if en <= st:
        raise HTTPException(422, "結束時間必須晚於開始時間")
    with conn:
        cur = conn.execute(
            """UPDATE event SET category_id=?, title=?, location=?, start_at=?, end_at=?, pinned=?, updated_at=?
               WHERE id=?""",
            (body.category_id, body.title.strip(), body.location, repo.to_db(st), repo.to_db(en), int(body.pinned), repo.to_db(repo.now_utc()), event_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "找不到此行程")
        conn.execute(
            """INSERT INTO event_meta (event_id, energy_level, is_outdoor) VALUES (?, ?, ?)
               ON CONFLICT(event_id) DO UPDATE SET energy_level=excluded.energy_level, is_outdoor=excluded.is_outdoor""",
            (event_id, body.energy_level, int(body.is_outdoor)),
        )
    return {"id": event_id, "updated": True}


@app.delete("/api/events/{event_id}", dependencies=owner)
def delete_event(event_id: int, conn=Depends(get_conn)):
    """只有本人手動刪除才允許刪除行程（系統重排絕對不刪）。"""
    with conn:
        cur = conn.execute("DELETE FROM event WHERE id = ?", (event_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "找不到此行程")
    return {"deleted": event_id}


@app.get("/api/categories/{category_id}/calendar", dependencies=owner)
def category_calendar(category_id: int, conn=Depends(get_conn)):
    start = _today_start()
    events = [e for e in repo.load_events(conn, start, start + timedelta(days=7)) if e.category_id == category_id]
    return {"events": events, "todos": repo.load_todos(conn, category_id)}


@app.post("/api/events/{event_id}/pin", dependencies=owner)
def pin_event(event_id: int, pinned: bool = True, conn=Depends(get_conn)):
    with conn:
        conn.execute("UPDATE event SET pinned = ? WHERE id = ?", (int(pinned), event_id))
    return {"event_id": event_id, "pinned": pinned}


@app.get("/api/todos", dependencies=owner)
def list_todos(conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT t.*, c.name AS category_name FROM todo t JOIN category c ON t.category_id=c.id ORDER BY t.done, t.id DESC"
    ).fetchall()
    return [dict(r) | {"done": bool(r["done"])} for r in rows]


@app.post("/api/todos", dependencies=owner, status_code=201)
def create_todo(body: TodoIn, conn=Depends(get_conn)):
    with conn:
        tid = repo.insert_todo(
            conn,
            category_id=body.category_id,
            title=body.title.strip(),
            remind_at=_aware(body.remind_at) if body.remind_at else None,
        )
    return {"id": tid}


@app.patch("/api/todos/{todo_id}", dependencies=owner)
def patch_todo(todo_id: int, body: TodoPatchIn, conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM todo WHERE id = ?", (todo_id,)).fetchone()
    if not row:
        raise HTTPException(404, "找不到待辦")
    with conn:
        conn.execute(
            "UPDATE todo SET done = ?, title = ?, remind_at = ? WHERE id = ?",
            (
                int(body.done) if body.done is not None else row["done"],
                body.title.strip() if body.title else row["title"],
                repo.to_db(_aware(body.remind_at)) if body.remind_at else row["remind_at"],
                todo_id,
            ),
        )
    return {"id": todo_id, "updated": True}


@app.delete("/api/todos/{todo_id}", dependencies=owner)
def delete_todo(todo_id: int, conn=Depends(get_conn)):
    with conn:
        conn.execute("DELETE FROM todo WHERE id = ?", (todo_id,))
    return {"deleted": todo_id}


# ---------- 多模態輸入：先出草稿，確認後才寫入 ----------

class TextIn(BaseModel):
    text: str


class ConfirmIn(BaseModel):
    title: str
    category_id: int
    start_at: datetime
    end_at: datetime
    location: str | None = None


@app.post("/api/ingest/text", dependencies=owner)
def ingest_text(body: TextIn, conn=Depends(get_conn)):
    try:
        return service.create_job(conn, "text", text=body.text)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/ingest/image", dependencies=owner)
def ingest_image(file: UploadFile = File(...), conn=Depends(get_conn)):
    try:
        return service.create_job(conn, "image", image=file.file.read(), mime=file.content_type or "image/png")
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/ingest/voice", dependencies=owner)
def ingest_voice(file: UploadFile = File(...), conn=Depends(get_conn)):
    try:
        transcript = azure_client.transcribe(conn, crypto.decrypt, file.file.read(), file.filename or "voice.webm")
        return {"transcript": transcript, **service.create_job(conn, "voice", text=transcript)}
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/ingest/{job_id}/confirm", dependencies=owner)
def confirm_ingest(job_id: int, items: list[ConfirmIn], conn=Depends(get_conn)):
    """使用者在確認卡片按「建立」後才寫入（驗收 2）。"""
    for item in items:
        if _aware(item.end_at) <= _aware(item.start_at):
            raise HTTPException(422, f"「{item.title}」的結束時間必須晚於開始時間")
    with conn:
        ids = [
            repo.insert_event(conn, ingest_job_id=job_id, category_id=i.category_id, title=i.title,
                              start_at=_aware(i.start_at), end_at=_aware(i.end_at), location=i.location)
            for i in items
        ]
        conn.execute("UPDATE ingest_job SET status = 'confirmed' WHERE id = ?", (job_id,))
    return {"event_ids": ids}


# ---------- 模型清單（設定頁）：金鑰加密後才存，回應裡永遠沒有金鑰 ----------

Usage = Literal["all", "text", "image", "speech"]
Provider = Literal["azure_openai", "gemini_openai", "openai_compatible"]


class ModelIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=60)
    deployment: str = Field(min_length=1, max_length=100)
    endpoint: str
    provider: Provider = "azure_openai"
    api_key: str | None = None  # 修改時留空＝沿用原本的金鑰
    usage: Usage = "all"
    enabled: bool = True
    allow_personal_data: bool = True
    is_default: bool = False


class ModelTestIn(BaseModel):
    endpoint: str
    deployment: str = Field(min_length=1)
    provider: Provider = "azure_openai"
    usage: Usage = "all"
    api_key: str | None = None
    model_id: int | None = None  # 金鑰留空時，用這個模型已經存的金鑰


@app.get("/api/models", dependencies=owner)
def list_models(conn=Depends(get_conn)):
    return ai_models.list_models(conn, crypto.decrypt)


def _save_model(conn, body: ModelIn, model_id: int | None) -> dict:
    try:
        saved = ai_models.save(conn, crypto.encrypt, body.model_dump(exclude={"api_key"}),
                               (body.api_key or "").strip(), model_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(404, "找不到這個模型") from exc
    return ai_models.get(conn, crypto.decrypt, saved)


@app.post("/api/models", dependencies=owner, status_code=201)
def add_model(body: ModelIn, conn=Depends(get_conn)):
    return _save_model(conn, body, None)


@app.put("/api/models/{model_id}", dependencies=owner)
def edit_model(model_id: int, body: ModelIn, conn=Depends(get_conn)):
    return _save_model(conn, body, model_id)


@app.delete("/api/models/{model_id}", dependencies=owner)
def delete_model(model_id: int, conn=Depends(get_conn)):
    try:
        ai_models.delete(conn, model_id)
    except KeyError as exc:
        raise HTTPException(404, "找不到這個模型") from exc
    return {"deleted": model_id}


@app.post("/api/models/order", dependencies=owner)
def reorder_models(ids: list[int], conn=Depends(get_conn)):
    try:
        ai_models.reorder(conn, ids)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return ai_models.list_models(conn, crypto.decrypt)


def _ping(endpoint: str, api_key: str, deployment: str, usage: str, provider: str = "azure_openai") -> dict:
    """測試結果一律回 200，ok 表示遠端通不通；原始錯誤只寫伺服器紀錄。"""
    try:
        norm = ai_models.normalize_endpoint(endpoint, provider=provider)
        if provider == "azure_openai":
            latency = azure_client.ping(norm, api_key, deployment, usage)
        else:
            latency = azure_client.ping(norm, api_key, deployment, usage, provider=provider)
    except Exception as exc:
        log.warning("模型測試失敗：%s %s", deployment, exc)
        return {"ok": False, "message": ai_models.explain(exc)}
    return {"ok": True, "latency_ms": latency, "message": f"連線成功（{latency} ms）"}


@app.post("/api/models/test", dependencies=owner)
def test_model_settings(body: ModelTestIn, conn=Depends(get_conn)):
    """新增／編輯視窗裡的「測試連線」：還沒存也能測。"""
    key = (body.api_key or "").strip()
    if not key and body.model_id is not None:
        try:
            key = crypto.decrypt(ai_models.get_row(conn, body.model_id)["api_key_enc"])
        except KeyError as exc:
            raise HTTPException(404, "找不到這個模型") from exc
        except Exception as exc:
            return {"ok": False, "message": ai_models.explain(exc)}
    if not key:
        raise HTTPException(422, "請先填 API 金鑰")
    return _ping(body.endpoint, key, body.deployment.strip(), body.usage, provider=body.provider)


@app.post("/api/models/{model_id}/test", dependencies=owner)
def test_saved_model(model_id: int, conn=Depends(get_conn)):
    try:
        row = ai_models.get_row(conn, model_id)
    except KeyError as exc:
        raise HTTPException(404, "找不到這個模型") from exc
    try:
        key = crypto.decrypt(row["api_key_enc"])
    except Exception as exc:
        return {"ok": False, "message": ai_models.explain(exc)}
    return _ping(row["endpoint"], key, row["deployment"], row["usage"], provider=row["provider"])


# ---------- 外部感知、健康精力 Webhook 與模擬面板 ----------

class HealthWebhookIn(BaseModel):
    sleep_hours: float | None = None
    sleep_samples: list[dict[str, Any]] | None = None
    hrv_ms: float | None = None
    resting_hr: float | None = None
    steps_today: int | None = None
    active_kcal: int | None = None
    subjective_energy: int | None = Field(default=None, ge=1, le=5)
    recorded_at: str | None = None
    source_device: str = "iphone_apple_watch"


class ContextSimulateIn(BaseModel):
    scenario: Literal["storm_low_sleep", "sunny_well_rested", "unknown_sources"] | None = None
    weather: dict[str, Any] | None = None
    traffic: dict[str, Any] | None = None
    health: dict[str, Any] | None = None


@app.get("/api/context", dependencies=owner)
def get_context(conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    ctx = external.latest_context(conn, now)
    habit = habits.compute_habit_profile(conn)
    ec = health.compile_energy_curve(ctx.get("health"), chronotype=habit["chronotype"])
    return {"context": ctx, "energy_curve": ec, "habit_profile": habit, "memory_provider": settings.memory_provider}


@app.post("/api/context/sync", dependencies=owner)
def sync_context(conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    synced = context_providers.sync_external_sources(conn, settings, now)
    ctx = external.latest_context(conn, now)
    return {"synced": synced, "context": ctx}


@app.post("/api/context/simulate", dependencies=owner)
def simulate_context(body: ContextSimulateIn, conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    if body.scenario == "storm_low_sleep":
        external.record_payload(conn, "weather", {"location": settings.cwa_location, "condition": "大雨", "rain_prob": 90, "min_temp_c": 18, "max_temp_c": 22, "provider": "cwa"}, now)
        external.record_payload(conn, "traffic", {"origin": settings.default_origin, "destination": settings.default_destination, "duration_minutes": 48, "static_duration_minutes": 23, "delay_minutes": 25, "provider": "google_routes"}, now)
        external.record_payload(conn, "health", {"sleep_hours": 4.5, "hrv_ms": 24.0, "resting_hr": 79.0, "steps_today": 2800, "subjective_energy": 2, "source_device": "iphone_apple_watch"}, now)
    elif body.scenario == "sunny_well_rested":
        external.record_payload(conn, "weather", {"location": settings.cwa_location, "condition": "晴時多雲", "rain_prob": 10, "min_temp_c": 21, "max_temp_c": 27, "provider": "cwa"}, now)
        external.record_payload(conn, "traffic", {"origin": settings.default_origin, "destination": settings.default_destination, "duration_minutes": 23, "static_duration_minutes": 23, "delay_minutes": 0, "provider": "google_routes"}, now)
        external.record_payload(conn, "health", {"sleep_hours": 8.0, "hrv_ms": 62.0, "resting_hr": 58.0, "steps_today": 6400, "subjective_energy": 5, "source_device": "iphone_apple_watch"}, now)
    elif body.scenario == "unknown_sources":
        for src in ("weather", "traffic", "health"):
            external.record_payload(conn, src, {"reason": "simulated_offline"}, now, status="unknown")
    else:
        if body.weather is not None:
            external.record_payload(conn, "weather", body.weather, now, status=str(body.weather.get("status", "ok")))
        if body.traffic is not None:
            external.record_payload(conn, "traffic", body.traffic, now, status=str(body.traffic.get("status", "ok")))
        if body.health is not None:
            norm = health.normalize_health_payload(body.health)
            external.record_payload(conn, "health", norm, now, status=str(body.health.get("status", "ok")))
    return get_context(conn)


@app.post("/api/webhooks/health", dependencies=[Depends(require_webhook_or_owner)])
def health_webhook(body: HealthWebhookIn, conn=Depends(get_conn)):
    """接收 iPhone iOS 捷徑定時同步之 Apple Watch 健康數據並編譯當日精力曲線。"""
    now = datetime.now(settings.tz)
    normalized = health.normalize_health_payload(body.model_dump())
    external.record_payload(conn, "health", normalized, now, status="ok")
    habit = habits.compute_habit_profile(conn)
    ec = health.compile_energy_curve({"status": "ok", **normalized}, chronotype=habit["chronotype"])
    return {"status": "ok", "health": normalized, "energy_curve": ec}


# ---------- PM 工作夥伴（專案 / WBS 拆解 / 統一 CP-SAT 求解） ----------

class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = ""
    deadline_at: datetime | None = None


class ProjectTaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    estimated_minutes: int = Field(default=60, ge=5, le=480)
    energy_level: Literal["high", "medium", "low"] = "medium"
    priority: int = Field(default=3, ge=1, le=5)
    depends_on_task_id: int | None = None
    deadline_at: datetime | None = None


class DecomposeIn(BaseModel):
    goal_text: str = Field(min_length=1, max_length=200)


class ProjectTaskPatchIn(BaseModel):
    status: Literal["todo", "scheduled", "in_progress", "done", "at_risk"] | None = None
    actual_minutes: int | None = Field(default=None, ge=1, le=960)


class SolveIn(BaseModel):
    horizon_days: int = Field(default=3, ge=1, le=7)
    apply: bool = True


@app.get("/api/projects", dependencies=owner)
def list_projects(conn=Depends(get_conn)):
    return pm_planner.list_projects_with_tasks(conn)


@app.post("/api/projects", dependencies=owner, status_code=201)
def create_project(body: ProjectIn, conn=Depends(get_conn)):
    pid = pm_planner.create_project(
        conn,
        body.name,
        description=body.description,
        deadline_at=_aware(body.deadline_at) if body.deadline_at else None,
    )
    return {"id": pid}


@app.post("/api/projects/{project_id}/tasks", dependencies=owner, status_code=201)
def add_task(project_id: int, body: ProjectTaskIn, conn=Depends(get_conn)):
    tid = pm_planner.add_project_task(
        conn,
        project_id,
        body.title,
        estimated_minutes=body.estimated_minutes,
        energy_level=body.energy_level,
        priority=body.priority,
        depends_on_task_id=body.depends_on_task_id,
        deadline_at=_aware(body.deadline_at) if body.deadline_at else None,
    )
    return {"id": tid}


@app.post("/api/projects/{project_id}/decompose", dependencies=owner, status_code=201)
def decompose_project(project_id: int, body: DecomposeIn, conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    try:
        tids = pm_planner.decompose_goal_to_wbs(conn, project_id, body.goal_text, settings.tz, now)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"task_ids": tids, "projects": pm_planner.list_projects_with_tasks(conn)}


@app.patch("/api/projects/tasks/{task_id}", dependencies=owner)
def patch_project_task(task_id: int, body: ProjectTaskPatchIn, conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM project_task WHERE id = ?", (task_id,)).fetchone()
    if not row:
        raise HTTPException(404, "找不到專案任務")
    new_status = body.status or row["status"]
    new_actual = body.actual_minutes if body.actual_minutes is not None else row["actual_minutes"]
    with conn:
        conn.execute(
            "UPDATE project_task SET status = ?, actual_minutes = ? WHERE id = ?",
            (new_status, new_actual, task_id),
        )
    habit_res = None
    if new_status == "done" and new_actual:
        habit_res = habits.distill_habits_to_memory(conn, create_suggestion=True)
    return {"id": task_id, "status": new_status, "actual_minutes": new_actual, "habit_distilled": habit_res}


@app.post("/api/schedule/solve", dependencies=owner)
def solve_unified(body: SolveIn = SolveIn(), conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    return pm_planner.solve_unified_schedule(
        conn,
        settings.tz,
        now,
        external.latest_context(conn, now),
        horizon_days=body.horizon_days,
        apply=body.apply,
    )


# ---------- 記憶系統與習慣統計 ----------

class MemoryIn(BaseModel):
    namespace: str = "preferences"
    key: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


@app.get("/api/memory", dependencies=owner)
def query_memory(query: str = "", namespace: str | None = None, conn=Depends(get_conn)):
    provider = get_memory_provider(conn)
    items = provider.recall(query, namespace=namespace) if query else provider.list_all(namespace=namespace)
    return {
        "provider": provider.name,
        "items": [
            {
                "namespace": i.namespace,
                "key": i.key,
                "content": i.content,
                "metadata": i.metadata,
                "updated_at": i.updated_at,
            }
            for i in items
        ],
    }


@app.post("/api/memory", dependencies=owner, status_code=201)
def save_memory(body: MemoryIn, conn=Depends(get_conn)):
    provider = get_memory_provider(conn)
    item = provider.remember(body.namespace, body.key, body.content, body.metadata)
    return {"provider": provider.name, "key": item.key, "updated_at": item.updated_at}


@app.get("/api/habits/summary", dependencies=owner)
def get_habits_summary(conn=Depends(get_conn)):
    return habits.compute_habit_profile(conn)


@app.post("/api/habits/distill", dependencies=owner)
def distill_habits(conn=Depends(get_conn)):
    return habits.distill_habits_to_memory(conn, create_suggestion=True)


@app.get("/api/suggestions", dependencies=owner)
def list_suggestions(conn=Depends(get_conn)):
    rows = conn.execute("SELECT * FROM suggestion ORDER BY id DESC LIMIT 20").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/suggestions/{suggestion_id}/respond", dependencies=owner)
def respond_suggestion(suggestion_id: int, status: Literal["accepted", "dismissed"], conn=Depends(get_conn)):
    with conn:
        conn.execute("UPDATE suggestion SET status = ? WHERE id = ?", (status, suggestion_id))
    return {"id": suggestion_id, "status": status}


# ---------- 一鍵競賽示範資料（Demo Seed） ----------

@app.post("/api/demo/seed", dependencies=owner)
def seed_demo_data(conn=Depends(get_conn)):
    """重設並載入適合現場 Demo 的個人行程＋PM 專案 WBS＋習慣校準＋外部情境。"""
    now = datetime.now(settings.tz)
    base_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    # 若已過下午兩點，將主要示範行程放在「明天」，確保所有行程都在未來可用視窗內
    demo_day = base_day if now.hour < 13 else base_day + timedelta(days=1)

    with conn:
        for tbl in ("reschedule_change", "reschedule_run", "project_task", "project", "event_meta", "event", "todo", "snapshot", "external_status", "suggestion", "memory_entry"):
            conn.execute(f"DELETE FROM {tbl}")

        def _get_or_cat(name: str, color: str, pinned: bool, allow_reschedule: bool) -> int:
            r = conn.execute("SELECT id FROM category WHERE name = ?", (name,)).fetchone()
            if r:
                return int(r["id"])
            return repo.insert_category(conn, name, color=color, pinned=pinned, allow_reschedule=allow_reschedule)

        c_class = _get_or_cat("上課", "#4C78A8", True, False)
        c_work = _get_or_cat("工作", "#E45756", False, True)
        c_med = _get_or_cat("醫療", "#54A24B", False, False)
        c_life = _get_or_cat("休閒", "#F58518", False, True)
        _get_or_cat("專案工作", "#1E4E86", False, True)

        e1 = repo.insert_event(conn, category_id=c_class, title="人工智慧實務專題課", start_at=demo_day + timedelta(hours=9), end_at=demo_day + timedelta(hours=11), location="彰化師大寶山校區", pinned=True)
        e2 = repo.insert_event(conn, category_id=c_work, title="歐德卡產學對齊會議", start_at=demo_day + timedelta(hours=10, minutes=30), end_at=demo_day + timedelta(hours=11, minutes=30), location="台中軟體園區", pinned=False)
        e3 = repo.insert_event(conn, category_id=c_med, title="牙科回診（未授權移動）", start_at=demo_day + timedelta(hours=14), end_at=demo_day + timedelta(hours=15), location="彰化市牙醫診所", pinned=False)
        e4 = repo.insert_event(conn, category_id=c_life, title="健身房重訓", start_at=demo_day + timedelta(hours=17, minutes=30), end_at=demo_day + timedelta(hours=18, minutes=30), location="國民運動中心", pinned=False)
        for eid, eng, out in [(e1, "high", 1), (e2, "high", 1), (e3, "low", 1), (e4, "medium", 1)]:
            conn.execute("INSERT INTO event_meta (event_id, energy_level, is_outdoor) VALUES (?, ?, ?)", (eid, eng, out))
        repo.insert_todo(conn, category_id=c_work, title="上傳全國賽切結書 PDF（< 1MB）", remind_at=demo_day + timedelta(hours=20))

    pid = pm_planner.create_project(conn, "2026 全國 AI 專題創意競賽衝刺", description="資電領域組初賽作品與影片準備", deadline_at=demo_day + timedelta(hours=21))
    # 寫入兩筆歷史實測工時，讓習慣系統學到 1.25x 工時校準係數
    hist_id = pm_planner.create_project(conn, "歷史專題紀錄", description="用於習慣校準樣本")
    with conn:
        now_str = repo.to_db(repo.now_utc())
        conn.execute(
            "INSERT INTO project_task (project_id, title, estimated_minutes, actual_minutes, energy_level, priority, status, created_at) VALUES (?, '前測模組建置', 60, 75, 'high', 3, 'done', ?)",
            (hist_id, now_str),
        )
        conn.execute(
            "INSERT INTO project_task (project_id, title, estimated_minutes, actual_minutes, energy_level, priority, status, created_at) VALUES (?, 'API 介面測試', 40, 50, 'medium', 3, 'done', ?)",
            (hist_id, now_str),
        )

    t1 = pm_planner.add_project_task(conn, pid, "外部感知與 CP-SAT 參數調優", estimated_minutes=60, energy_level="high", priority=5, deadline_at=demo_day + timedelta(hours=17))
    t2 = pm_planner.add_project_task(conn, pid, "系統量化基準實測與截圖", estimated_minutes=60, energy_level="high", priority=5, depends_on_task_id=t1, deadline_at=demo_day + timedelta(hours=19))
    t3 = pm_planner.add_project_task(conn, pid, "錄製 2 分鐘 Demo 影片與上傳", estimated_minutes=45, energy_level="medium", priority=4, depends_on_task_id=t2, deadline_at=demo_day + timedelta(hours=21))

    provider = get_memory_provider(conn)
    provider.remember("preferences", "chronotype", "上午 09:00–12:00 為深度專注高峰，高耗能專案任務優先安排於此時段。", {"chronotype": "morning"})
    habits.distill_habits_to_memory(conn, create_suggestion=True)
    external.record_payload(conn, "weather", {"location": settings.cwa_location, "condition": "晴時多雲", "rain_prob": 10, "min_temp_c": 21, "max_temp_c": 27, "provider": "cwa"}, now)
    external.record_payload(conn, "traffic", {"origin": settings.default_origin, "destination": settings.default_destination, "duration_minutes": 23, "static_duration_minutes": 23, "delay_minutes": 0, "provider": "google_routes"}, now)
    external.record_payload(conn, "health", {"sleep_hours": 7.8, "hrv_ms": 60.0, "resting_hr": 58.0, "steps_today": 5800, "subjective_energy": 5, "source_device": "iphone_apple_watch"}, now)

    return {"seeded": True, "demo_day": demo_day.date().isoformat(), "project_id": pid, "task_ids": [t1, t2, t3]}


# ---------- Telegram Webhook Gateway ----------

@app.post("/api/telegram/webhook")
def telegram_webhook(payload: dict[str, Any], conn=Depends(get_conn)):
    message = payload.get("message") or {}
    text = str(message.get("text") or payload.get("text") or "")
    chat_id = str(message.get("chat", {}).get("id") or "")
    reply = telegram_bot.handle_telegram_message(conn, text)
    if chat_id and settings.telegram_bot_token:
        try:
            import httpx
            httpx.post(
                f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": reply},
                timeout=10,
            )
        except Exception as exc:
            log.warning("Telegram 回覆發送失敗：%s", exc)
    return {"reply": reply}


# ---------- 重排與快照 ----------

@app.post("/api/reschedule/run", dependencies=owner)
def run_reschedule(conn=Depends(get_conn)):
    now = datetime.now(settings.tz)
    return rescheduler.run_daily(conn, settings.tz, now, external.latest_context(conn, now))


@app.get("/api/snapshots", dependencies=owner)
def list_snapshots(conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT id, parent_id, kind, message, restored_from, created_at FROM snapshot ORDER BY id DESC LIMIT 100"
    )
    return [dict(r) for r in rows]


@app.post("/api/snapshots/{snapshot_id}/restore", dependencies=owner)
def restore_snapshot(snapshot_id: int, conn=Depends(get_conn)):
    try:
        return snapshot.restore(conn, snapshot_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


# ---------- 代操作：一定要本人確認 ----------

@app.post("/api/proxy-actions/{action_id}/confirm", dependencies=owner)
def confirm_proxy(action_id: int, conn=Depends(get_conn)):
    return {"status": proxy_action.confirm(conn, action_id, repo.now_utc())}


# ---------- 給好友實例呼叫的 API ----------

def friend_from_token(authorization: str = Header(default=""), conn=Depends(get_conn)):
    token = authorization.removeprefix("Bearer ").strip()
    row = share.find_friend(conn, token, repo.now_utc()) if token else None
    if row is None:
        raise HTTPException(401, "token 無效或已到期")
    return row


class InviteIn(BaseModel):
    title: str
    start_at: datetime
    end_at: datetime
    version: int = 1


@app.get("/share/v1/view")
def share_view(friend=Depends(friend_from_token), conn=Depends(get_conn)):
    start = _today_start()
    events = repo.load_events(conn, start, start + timedelta(days=14))
    return share.build_view(friend["tier"], share.load_rules(conn, friend["id"]), events,
                            repo.load_categories(conn))


@app.post("/share/v1/invite")
def receive_invite(body: InviteIn, friend=Depends(friend_from_token), conn=Depends(get_conn)):
    """好友邀我參加共享行程：只回 free／busy；先記成待確認，不自動加進我的行程（驗收 19）。"""
    start, end = _aware(body.start_at), _aware(body.end_at)
    if end <= start:
        raise HTTPException(422, "結束時間必須晚於開始時間")
    busy = bool(repo.load_events(conn, start, end))
    with conn:
        conn.execute(
            """INSERT INTO shared_event (title, start_at, end_at, organizer_friend_id, version, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (body.title, repo.to_db(start), repo.to_db(end), friend["id"], body.version,
             "conflict" if busy else "proposed"),
        )
    return {"availability": "busy" if busy else "free"}


# ---------- 設定頁：不靠前端建置，後端自己帶一份（頁面本身不含機密，資料走 /api） ----------

SETTINGS_PAGE = Path(__file__).resolve().parent / "pages" / "settings.html"


@app.get("/settings", include_in_schema=False)
def settings_page():
    return FileResponse(SETTINGS_PAGE)


# ---------- React PWA 靜態檔（放在 API 路由之後，避免蓋掉 /api） ----------

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

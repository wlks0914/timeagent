"""驗收 13、20：快照可以恢復，恢復本身可以再撤銷；快照後新增的行程不會被刪。"""
import json

from app import external, pm_planner, repo, snapshot
from conftest import TZ, at


def test_restore_and_undo(conn, cats):
    ev = repo.insert_event(conn, category_id=cats["工作"], title="寫報告", start_at=at(11, 10), end_at=at(11, 11))
    with conn:
        snap = snapshot.take(conn, "manual", "原始狀態")
        repo.move_event(conn, ev, at(11, 15), at(11, 16))
        newer = repo.insert_event(conn, category_id=cats["休閒"], title="看電影", start_at=at(11, 19), end_at=at(11, 21))

    result = snapshot.restore(conn, snap)
    restored = {e.id: e for e in repo.load_events(conn)}
    assert restored[ev].start_at == at(11, 10)
    assert newer in restored and result["kept_newer_event_ids"] == [newer]

    snapshot.restore(conn, result["undo_to"])  # 撤銷剛剛的恢復
    assert {e.id: e for e in repo.load_events(conn)}[ev].start_at == at(11, 15)
    kinds = [r[0] for r in conn.execute("SELECT kind FROM snapshot ORDER BY id")]
    assert kinds == ["manual", "manual", "restore", "manual", "restore"]


def test_legacy_list_payload_compatibility(conn, cats):
    with conn:
        ev = repo.insert_event(conn, category_id=cats["工作"], title="週會簡報", start_at=at(11, 9), end_at=at(11, 10))
        rows = conn.execute(f"SELECT {', '.join(snapshot.EVENT_COLUMNS)} FROM event ORDER BY id").fetchall()
        legacy_payload = json.dumps([dict(r) for r in rows], ensure_ascii=False)
        legacy_snap = conn.execute(
            """INSERT INTO snapshot (parent_id, kind, message, restored_from, payload, created_at)
               VALUES (NULL, 'manual', 'legacy v1 list', NULL, ?, ?)""",
            (legacy_payload, repo.to_db(repo.now_utc())),
        ).lastrowid
        repo.move_event(conn, ev, at(11, 14), at(11, 15))
        newer = repo.insert_event(conn, category_id=cats["休閒"], title="晚餐約會", start_at=at(11, 18), end_at=at(11, 19))

    result = snapshot.restore(conn, legacy_snap)
    restored = {e.id: e for e in repo.load_events(conn)}
    assert restored[ev].start_at == at(11, 9)
    assert restored[ev].end_at == at(11, 10)
    assert newer in restored and result["kept_newer_event_ids"] == [newer]

    # Subsequent snapshots written by restore() use v2 payload format and support undo.
    undo_payload = json.loads(
        conn.execute("SELECT payload FROM snapshot WHERE id = ?", (result["undo_to"],)).fetchone()["payload"]
    )
    assert isinstance(undo_payload, dict) and undo_payload["version"] == 2

    snapshot.restore(conn, result["undo_to"])
    assert {e.id: e for e in repo.load_events(conn)}[ev].start_at == at(11, 14)


def test_restore_solver_project_tasks_and_prevent_duplicates(conn, cats):
    now = at(11, 8)
    with conn:
        personal_ev = repo.insert_event(
            conn, category_id=cats["工作"], title="團隊站會", start_at=at(11, 9), end_at=at(11, 10)
        )
        # Personal event with event_meta (project_task_id=None) must also be preserved.
        conn.execute(
            "INSERT INTO event_meta (event_id, energy_level, is_outdoor, project_task_id) VALUES (?, 'medium', 0, NULL)",
            (personal_ev,),
        )

    pid = pm_planner.create_project(conn, "專題衝刺", deadline_at=at(12, 22))
    t1 = pm_planner.add_project_task(
        conn, pid, "系統設計", estimated_minutes=60, energy_level="high", priority=5, deadline_at=at(12, 18)
    )
    t2 = pm_planner.add_project_task(
        conn, pid, "整合驗證", estimated_minutes=60, energy_level="medium", priority=4,
        depends_on_task_id=t1, deadline_at=at(12, 22)
    )

    with conn:
        pre_solve_snap = snapshot.take(conn, "manual", "排程前基準")

    ctx = external.latest_context(conn, now)
    solve1 = pm_planner.solve_unified_schedule(conn, TZ, now, ctx, horizon_days=2, apply=True)
    assert solve1["solved"] and solve1["guard_passed"]

    # Record solver-created [專案] events, event_meta, and project_task state.
    proj_events_1 = conn.execute(
        """SELECT e.id, e.title, e.start_at, e.end_at, m.energy_level, m.is_outdoor, m.project_task_id
           FROM event e
           JOIN event_meta m ON m.event_id = e.id
           WHERE m.project_task_id IS NOT NULL
           ORDER BY e.id"""
    ).fetchall()
    assert len(proj_events_1) == 2
    proj_eids_1 = [r["id"] for r in proj_events_1]

    task_rows_after_solve = {
        r["id"]: (r["status"], r["scheduled_event_id"])
        for r in conn.execute("SELECT id, status, scheduled_event_id FROM project_task WHERE id IN (?, ?)", (t1, t2))
    }
    assert task_rows_after_solve[t1][0] == "scheduled" and task_rows_after_solve[t1][1] in proj_eids_1
    assert task_rows_after_solve[t2][0] == "scheduled" and task_rows_after_solve[t2][1] in proj_eids_1

    # User adds a newer personal event after solve (plus personal event_meta with NULL project_task_id).
    with conn:
        newer_personal = repo.insert_event(
            conn, category_id=cats["休閒"], title="晚餐聚會", start_at=at(12, 19), end_at=at(12, 20)
        )
        conn.execute(
            "INSERT INTO event_meta (event_id, energy_level, is_outdoor, project_task_id) VALUES (?, 'low', 1, NULL)",
            (newer_personal,),
        )

    # Restore pre-solve snapshot: rolls back project_task, deletes unpinned solver [專案] events,
    # and keeps the user's newer personal event.
    rest = snapshot.restore(conn, pre_solve_snap)
    assert rest["kept_newer_event_ids"] == [newer_personal]

    events_after_restore = {e.id: e for e in repo.load_events(conn)}
    assert personal_ev in events_after_restore
    assert newer_personal in events_after_restore
    for peid in proj_eids_1:
        assert peid not in events_after_restore

    tasks_after_restore = conn.execute(
        "SELECT id, status, scheduled_event_id FROM project_task WHERE id IN (?, ?) ORDER BY id", (t1, t2)
    ).fetchall()
    assert [(r["id"], r["status"], r["scheduled_event_id"]) for r in tasks_after_restore] == [
        (t1, "todo", None),
        (t2, "todo", None),
    ]

    # Undo the restore via undo_to: restores all [專案] events + event_meta + project_task states cleanly.
    snapshot.restore(conn, rest["undo_to"])
    events_after_undo = {e.id: e for e in repo.load_events(conn)}
    assert newer_personal in events_after_undo
    for row in proj_events_1:
        assert row["id"] in events_after_undo
        meta = conn.execute(
            "SELECT energy_level, is_outdoor, project_task_id FROM event_meta WHERE event_id = ?",
            (row["id"],),
        ).fetchone()
        assert meta is not None
        assert (meta["energy_level"], meta["is_outdoor"], meta["project_task_id"]) == (
            row["energy_level"],
            row["is_outdoor"],
            row["project_task_id"],
        )
    tasks_after_undo = {
        r["id"]: (r["status"], r["scheduled_event_id"])
        for r in conn.execute("SELECT id, status, scheduled_event_id FROM project_task WHERE id IN (?, ?)", (t1, t2))
    }
    assert tasks_after_undo == task_rows_after_solve

    # Restore back to pre-solve snapshot and re-run solve_unified_schedule: zero duplicate [專案] events.
    snapshot.restore(conn, pre_solve_snap)
    solve2 = pm_planner.solve_unified_schedule(conn, TZ, now, ctx, horizon_days=2, apply=True)
    assert solve2["solved"] and solve2["guard_passed"]

    proj_events_2 = conn.execute(
        "SELECT id, title FROM event WHERE title LIKE '[專案] %' ORDER BY id"
    ).fetchall()
    assert len(proj_events_2) == 2
    assert {r["title"] for r in proj_events_2} == {"[專案] 系統設計", "[專案] 整合驗證"}

    tasks_after_resolve = {
        r["id"]: (r["status"], r["scheduled_event_id"])
        for r in conn.execute("SELECT id, status, scheduled_event_id FROM project_task WHERE id IN (?, ?)", (t1, t2))
    }
    assert tasks_after_resolve[t1][0] == "scheduled"
    assert tasks_after_resolve[t2][0] == "scheduled"
    assert {tasks_after_resolve[t1][1], tasks_after_resolve[t2][1]} == {r["id"] for r in proj_events_2}


def test_restore_clears_stale_scheduled_event_id_when_event_missing(conn, cats):
    with conn:
        ev = repo.insert_event(conn, category_id=cats["工作"], title="[專案] 任務A", start_at=at(11, 10), end_at=at(11, 11))
        pid = pm_planner.create_project(conn, "測試專案")
        tid = pm_planner.add_project_task(conn, pid, "任務A", estimated_minutes=60)
        conn.execute("UPDATE project_task SET status = 'scheduled', scheduled_event_id = ? WHERE id = ?", (ev, tid))
        snap_payload = json.dumps(
            {
                "version": 2,
                "events": [],
                "event_meta": [],
                "project_tasks": [{"id": tid, "status": "scheduled", "scheduled_event_id": 99999}],
            },
            ensure_ascii=False,
        )
        snap_id = conn.execute(
            """INSERT INTO snapshot (parent_id, kind, message, restored_from, payload, created_at)
               VALUES (NULL, 'manual', 'missing event ref', NULL, ?, ?)""",
            (snap_payload, repo.to_db(repo.now_utc())),
        ).lastrowid

    snapshot.restore(conn, snap_id)
    row = conn.execute("SELECT status, scheduled_event_id FROM project_task WHERE id = ?", (tid,)).fetchone()
    assert row["status"] == "scheduled"
    assert row["scheduled_event_id"] is None

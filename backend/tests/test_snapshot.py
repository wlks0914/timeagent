"""驗收 13、20：快照可以恢復，恢復本身可以再撤銷；快照後新增的行程不會被刪。"""
from app import repo, snapshot
from conftest import at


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

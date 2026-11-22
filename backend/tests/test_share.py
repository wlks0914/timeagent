"""驗收 15、16：家人只看分享的類型＋允許的細項；todo 永不分享；限時好友到期整筆移除。"""
from datetime import timedelta

import pytest

from app import repo, share
from conftest import at


def add(conn, tier, now, expires_at=None):
    return share.add_friend(conn, display_name=tier, tier=tier, instance_url="https://friend.example",
                            outbound_token_enc=b"x", now=now, expires_at=expires_at)


def test_family_sees_detail_only_where_allowed(conn, cats):
    repo.insert_event(conn, category_id=cats["工作"], title="開會", start_at=at(11, 14), end_at=at(11, 16))
    repo.insert_event(conn, category_id=cats["休閒"], title="釣魚", start_at=at(11, 18), end_at=at(11, 20))
    repo.insert_event(conn, category_id=cats["醫療"], title="看牙醫", start_at=at(12, 10), end_at=at(12, 11))
    repo.insert_todo(conn, category_id=cats["工作"], title="帶筆電", remind_at=at(11, 7))
    fid, _ = add(conn, "family", at(10, 0))
    share.set_rule(conn, fid, cats["工作"], show_detail=False)
    share.set_rule(conn, fid, cats["休閒"], show_detail=True)

    view = share.build_view("family", share.load_rules(conn, fid), repo.load_events(conn), repo.load_categories(conn))
    assert view == [  # 時間一律回 UTC，好友在別的時區也不會錯
        {"start": repo.to_db(at(11, 14)), "end": repo.to_db(at(11, 16)), "category": "工作"},
        {"start": repo.to_db(at(11, 18)), "end": repo.to_db(at(11, 20)), "category": "休閒", "title": "釣魚"},
    ]
    assert "帶筆電" not in str(view) and "看牙醫" not in str(view)


def test_only_family_can_see_detail(conn, cats):
    fid, _ = add(conn, "friend", at(10, 0))
    with pytest.raises(ValueError):
        share.set_rule(conn, fid, cats["休閒"], show_detail=True)


def test_temporary_friend_is_removed_on_expiry(conn, cats):
    now = at(10, 0)
    fid, token = add(conn, "temporary", now, expires_at=now + timedelta(hours=2))
    share.set_rule(conn, fid, cats["休閒"])
    assert share.find_friend(conn, token, now)["id"] == fid
    assert [f["id"] for f in share.expiring_soon(conn, now)] == [fid]

    later = now + timedelta(hours=2)
    assert share.find_friend(conn, token, later) is None  # 到期當下 token 就失效
    assert share.expire_friends(conn, later) == ["temporary"]
    assert conn.execute("SELECT COUNT(*) FROM friend").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM share_rule").fetchone()[0] == 0

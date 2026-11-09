from datetime import datetime, timedelta, timezone

import pytest

from tests.helpers import API, DETAIL_KEYS, MINSK_BBOX, SHORT_KEYS


def patch_status(client, poi_id, headers, **body):
    return client.patch(f"{API}/admin/pois/{poi_id}/status", json=body, headers=headers)


def test_pending_list_access_control(client, make_user):
    assert client.get(f"{API}/admin/pois/pending").status_code == 401
    assert client.get(f"{API}/admin/pois/pending", headers=make_user().headers).status_code == 403
    assert client.get(f"{API}/admin/pois/pending", headers=make_user("admin").headers).status_code == 200


def test_pending_list_contains_only_pending_oldest_first(client, db, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    first = create_poi(user, name="Первый по списку")
    second = create_poi(user, name="Второй по списку")
    create_poi(admin, name="Опубликованный админом")       # approved — не должен попасть в список
    from bson import ObjectId
    db.pois.update_one({"_id": ObjectId(second["id"])}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(hours=1)}})

    r = client.get(f"{API}/admin/pois/pending", headers=admin.headers)
    assert r.status_code == 200
    items = r.json()
    assert [i["id"] for i in items] == [second["id"], first["id"]]
    assert all(i["status"] == "pending" for i in items)
    assert set(items[0].keys()) == SHORT_KEYS


def test_pending_list_pagination(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    for i in range(3):
        create_poi(user, name=f"Объект {i}")
    h = admin.headers
    assert len(client.get(f"{API}/admin/pois/pending", params={"limit": 2}, headers=h).json()) == 2
    assert len(client.get(f"{API}/admin/pois/pending", params={"skip": 2}, headers=h).json()) == 1
    assert client.get(f"{API}/admin/pois/pending", params={"limit": 101}, headers=h).status_code == 422
    assert client.get(f"{API}/admin/pois/pending", params={"skip": -1}, headers=h).status_code == 422


def test_approve_publishes_poi(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    poi_id = create_poi(user)["id"]
    assert client.get(f"{API}/pois", params={"bbox": MINSK_BBOX}).json() == []

    r = patch_status(client, poi_id, admin.headers, status="approved", moderator_comment="Объект проверен и опубликован.")
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == DETAIL_KEYS
    assert body["status"] == "approved"
    assert body["moderator_comment"] == "Объект проверен и опубликован."

    listed = client.get(f"{API}/pois", params={"bbox": MINSK_BBOX}).json()
    assert [i["id"] for i in listed] == [poi_id]
    assert client.get(f"{API}/admin/pois/pending", headers=admin.headers).json() == []


def test_approve_without_comment_is_allowed(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    r = patch_status(client, create_poi(user)["id"], admin.headers, status="approved")
    assert r.status_code == 200 and r.json()["moderator_comment"] is None


def test_reject_requires_comment(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    poi_id = create_poi(user)["id"]
    assert patch_status(client, poi_id, admin.headers, status="rejected").status_code == 422
    assert patch_status(client, poi_id, admin.headers, status="rejected", moderator_comment="   ").status_code == 422
    r = patch_status(client, poi_id, admin.headers, status="rejected", moderator_comment="Дубликат объекта")
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert client.get(f"{API}/pois", params={"bbox": MINSK_BBOX}).json() == []


def test_decision_can_be_changed(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    poi_id = create_poi(user)["id"]
    assert patch_status(client, poi_id, admin.headers, status="approved").status_code == 200
    r = patch_status(client, poi_id, admin.headers, status="rejected", moderator_comment="Передумали")
    assert r.status_code == 200 and r.json()["status"] == "rejected"


@pytest.mark.parametrize("body", [{"status": "pending"}, {"status": "weird"}, {}])
def test_invalid_status_values(client, make_user, create_poi, body):
    user, admin = make_user(), make_user("admin")
    assert patch_status(client, create_poi(user)["id"], admin.headers, **body).status_code == 422


def test_patch_access_control_and_missing(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    poi_id = create_poi(user)["id"]
    url = f"{API}/admin/pois/{poi_id}/status"
    assert client.patch(url, json={"status": "approved"}).status_code == 401
    assert client.patch(url, json={"status": "approved"}, headers=user.headers).status_code == 403
    assert patch_status(client, "0" * 24, admin.headers, status="approved").status_code == 404
    assert patch_status(client, "abc", admin.headers, status="approved").status_code == 422

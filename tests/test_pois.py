import pytest

from tests.helpers import (
    API, BELARUS_BBOX, BREST, DETAIL_KEYS, MINSK, MINSK_BBOX, SHORT_KEYS, point, poi_payload,
)


# ---------- создание ----------

def test_user_creates_pending_poi(client, make_user):
    u = make_user()
    r = client.post(f"{API}/pois", json=poi_payload(), headers=u.headers)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending"
    assert len(body["id"]) == 24
    assert body["message"]


def test_admin_poi_is_published_immediately(client, make_user):
    admin = make_user("admin")
    r = client.post(f"{API}/pois", json=poi_payload(), headers=admin.headers)
    assert r.status_code == 201
    assert r.json()["status"] == "approved"


@pytest.mark.parametrize("override", [
    {"location": point([MINSK[1], MINSK[0]])},          # перепутан порядок lon/lat
    {"location": point([2.35, 48.85])},                 # Париж, вне Беларуси
    {"location": point([27.5])},                        # одна координата
    {"location": {"type": "LineString", "coordinates": MINSK}},
    {"category": "unknown"},
    {"name": "ab"},
    {"description": "коротко"},
])
def test_create_poi_validation(client, make_user, override):
    u = make_user()
    r = client.post(f"{API}/pois", json=poi_payload(**override), headers=u.headers)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)


def test_create_poi_missing_location(client, make_user):
    u = make_user()
    payload = poi_payload()
    del payload["location"]
    assert client.post(f"{API}/pois", json=payload, headers=u.headers).status_code == 422


# ---------- список по bbox ----------

def test_list_returns_only_approved(client, make_user, create_poi):
    user, admin = make_user(), make_user("admin")
    create_poi(user, name="Ожидает проверки")
    create_poi(admin, name="Опубликован")
    r = client.get(f"{API}/pois", params={"bbox": MINSK_BBOX})
    assert r.status_code == 200
    items = r.json()
    assert [i["name"] for i in items] == ["Опубликован"]
    assert set(items[0].keys()) == SHORT_KEYS
    assert items[0]["status"] == "approved"
    assert items[0]["location"] == {"type": "Point", "coordinates": MINSK}
    assert items[0]["created_at"].endswith("Z")


def test_list_respects_bbox(client, make_user, create_poi):
    admin = make_user("admin")
    create_poi(admin, name="Минск")
    create_poi(admin, name="Брест", location=point(BREST))
    assert [i["name"] for i in client.get(f"{API}/pois", params={"bbox": MINSK_BBOX}).json()] == ["Минск"]
    assert len(client.get(f"{API}/pois", params={"bbox": BELARUS_BBOX}).json()) == 2


def test_list_bbox_outside_belarus_is_empty(client, make_user, create_poi):
    create_poi(make_user("admin"))
    r = client.get(f"{API}/pois", params={"bbox": "0,0,10,10"})
    assert r.status_code == 200 and r.json() == []


def test_list_filter_by_category(client, make_user, create_poi):
    admin = make_user("admin")
    create_poi(admin, name="Музей", category="museum")
    create_poi(admin, name="Парк", category="nature")
    r = client.get(f"{API}/pois", params={"bbox": MINSK_BBOX, "category": "nature"})
    assert [i["name"] for i in r.json()] == ["Парк"]
    assert client.get(f"{API}/pois", params={"bbox": MINSK_BBOX, "category": "nope"}).status_code == 422


@pytest.mark.parametrize("bbox", ["", "1,2,3", "a,b,c,d", "28,53,27,54", "27,54,28,53", "27,53,28,200"])
def test_list_invalid_bbox(client, bbox):
    r = client.get(f"{API}/pois", params={"bbox": bbox})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)


def test_list_requires_bbox(client):
    assert client.get(f"{API}/pois").status_code == 422


def test_list_limit(client, make_user, create_poi):
    admin = make_user("admin")
    for i in range(3):
        create_poi(admin, name=f"Объект {i}")
    assert len(client.get(f"{API}/pois", params={"bbox": MINSK_BBOX, "limit": 2}).json()) == 2
    assert client.get(f"{API}/pois", params={"bbox": MINSK_BBOX, "limit": 0}).status_code == 422
    assert client.get(f"{API}/pois", params={"bbox": MINSK_BBOX, "limit": 501}).status_code == 422


# ---------- детали и видимость ----------

def test_detail_of_approved_is_public(client, make_user, create_poi):
    admin = make_user("admin")
    poi = create_poi(admin)
    r = client.get(f"{API}/pois/{poi['id']}")
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == DETAIL_KEYS
    assert body["media"] == [] and body["rating_avg"] is None and body["reviews_count"] == 0
    assert body["created_by"] == admin.id
    assert body["updated_at"].endswith("Z")


def test_pending_visible_only_to_author_and_admin(client, make_user, create_poi):
    author, other, admin = make_user(), make_user(), make_user("admin")
    url = f"{API}/pois/{create_poi(author)['id']}"
    assert client.get(url).status_code == 404
    assert client.get(url, headers=other.headers).status_code == 404
    assert client.get(url, headers=author.headers).status_code == 200
    assert client.get(url, headers=admin.headers).status_code == 200


def test_moderator_comment_visible_only_to_author_and_admin(client, make_user, create_poi):
    author, other, admin = make_user(), make_user(), make_user("admin")
    poi_id = create_poi(author)["id"]
    r = client.patch(f"{API}/admin/pois/{poi_id}/status", json={"status": "approved", "moderator_comment": "Проверено"}, headers=admin.headers)
    assert r.status_code == 200
    url = f"{API}/pois/{poi_id}"
    assert client.get(url).json()["moderator_comment"] is None
    assert client.get(url, headers=other.headers).json()["moderator_comment"] is None
    assert client.get(url, headers=author.headers).json()["moderator_comment"] == "Проверено"
    assert client.get(url, headers=admin.headers).json()["moderator_comment"] == "Проверено"


def test_detail_invalid_and_missing_id(client):
    assert client.get(f"{API}/pois/abc").status_code == 422
    assert client.get(f"{API}/pois/{'0' * 24}").status_code == 404

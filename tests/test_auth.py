import pytest

from tests.helpers import API, PASSWORD, poi_payload


def test_health(client):
    r = client.get(f"{API}/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


def test_register_success(client):
    r = client.post(f"{API}/auth/register", json={"username": "ivan_tourist", "email": "Ivan@Example.com", "password": PASSWORD})
    assert r.status_code == 201
    body = r.json()
    assert body["role"] == "user"
    assert body["email"] == "ivan@example.com"  # email хранится в нижнем регистре
    assert len(body["id"]) == 24
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_email(client, make_user):
    u = make_user()
    r = client.post(f"{API}/auth/register", json={"username": "other_name", "email": u.email.upper(), "password": PASSWORD})
    assert r.status_code == 409
    assert "email" in r.json()["detail"]


def test_register_duplicate_username_case_insensitive(client, make_user):
    u = make_user()
    r = client.post(f"{API}/auth/register", json={"username": u.username.upper(), "email": "new@example.com", "password": PASSWORD})
    assert r.status_code == 409
    assert isinstance(r.json()["detail"], str)


@pytest.mark.parametrize("payload", [
    {"username": "ok_name", "email": "a@example.com", "password": "short"},
    {"username": "bad name!", "email": "a@example.com", "password": PASSWORD},
    {"username": "ab", "email": "a@example.com", "password": PASSWORD},
    {"username": "ok_name", "email": "not-an-email", "password": PASSWORD},
    {"username": "ok_name", "email": "a@example.com"},
])
def test_register_validation(client, payload):
    r = client.post(f"{API}/auth/register", json=payload)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)


def test_register_cannot_choose_role(client, db):
    r = client.post(f"{API}/auth/register", json={"username": "sneaky", "email": "s@example.com", "password": PASSWORD, "role": "admin"})
    assert r.status_code == 201
    assert r.json()["role"] == "user"


def test_login_success(client, make_user):
    u = make_user()
    r = client.post(f"{API}/auth/login", data={"username": u.email, "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["role"] == "user"
    assert body["access_token"]


def test_login_wrong_password_and_unknown_email_look_the_same(client, make_user):
    u = make_user()
    r1 = client.post(f"{API}/auth/login", data={"username": u.email, "password": "WrongPassword1"})
    r2 = client.post(f"{API}/auth/login", data={"username": "nobody@example.com", "password": PASSWORD})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"] == "Неверный email или пароль"


def test_login_missing_fields(client):
    assert client.post(f"{API}/auth/login", data={}).status_code == 422


def test_protected_endpoint_requires_token(client):
    assert client.post(f"{API}/pois", json=poi_payload()).status_code == 401


def test_invalid_token_rejected(client):
    r = client.post(f"{API}/pois", json=poi_payload(), headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


def test_token_of_deleted_user_rejected(client, db, make_user):
    u = make_user()
    db.users.delete_many({})
    assert client.post(f"{API}/pois", json=poi_payload(), headers=u.headers).status_code == 401


def test_role_is_taken_from_database_not_token(client, db, make_user):
    u = make_user()
    assert client.get(f"{API}/admin/pois/pending", headers=u.headers).status_code == 403
    db.users.update_one({"email": u.email}, {"$set": {"role": "admin"}})
    assert client.get(f"{API}/admin/pois/pending", headers=u.headers).status_code == 200

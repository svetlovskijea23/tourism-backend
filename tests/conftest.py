"""Тесты работают с ОТДЕЛЬНОЙ базой tourism_test и не трогают рабочую базу.
Нужна запущенная MongoDB (по умолчанию mongodb://localhost:27017, можно задать TEST_MONGO_URL).
Запуск из корня проекта: pytest -v
"""
import itertools
import os
import tempfile
from dataclasses import dataclass

# Окружение задаётся ДО импорта приложения (настройки читаются при импорте).
TEST_MONGO_URL = os.environ.get("TEST_MONGO_URL", "mongodb://localhost:27017")
TEST_DB = "tourism_test"
os.environ["MONGO_URL"] = TEST_MONGO_URL
os.environ["MONGO_DB"] = TEST_DB
os.environ["DNS_SERVERS"] = ""
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-tests-only-0123456789"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="tourism_uploads_")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from tests.helpers import API, PASSWORD, poi_payload  # noqa: E402


@dataclass
class Account:
    id: str
    email: str
    username: str
    headers: dict


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as c:  # внутри запускается lifespan (подключение к БД, индексы)
        yield c


@pytest.fixture(scope="session")
def db():
    c = MongoClient(TEST_MONGO_URL, tz_aware=True, serverSelectionTimeoutMS=5000)
    yield c[TEST_DB]
    c.drop_database(TEST_DB)
    c.close()


@pytest.fixture(autouse=True)
def clean_db(db):
    assert db.name == TEST_DB, "Тесты должны работать только с тестовой базой"
    db.users.delete_many({})
    db.pois.delete_many({})
    yield


@pytest.fixture
def make_user(client, db):
    counter = itertools.count(1)

    def _make(role: str = "user") -> Account:
        n = next(counter)
        email, username = f"user{n}@example.com", f"user{n}"
        r = client.post(f"{API}/auth/register", json={"username": username, "email": email, "password": PASSWORD})
        assert r.status_code == 201, r.text
        if role == "admin":
            db.users.update_one({"email": email}, {"$set": {"role": "admin"}})
        r = client.post(f"{API}/auth/login", data={"username": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return Account(
            id=str(db.users.find_one({"email": email})["_id"]),
            email=email,
            username=username,
            headers={"Authorization": f"Bearer {r.json()['access_token']}"},
        )

    return _make


@pytest.fixture
def create_poi(client):
    def _create(account: Account, **overrides) -> dict:
        r = client.post(f"{API}/pois", json=poi_payload(**overrides), headers=account.headers)
        assert r.status_code == 201, r.text
        return r.json()

    return _create

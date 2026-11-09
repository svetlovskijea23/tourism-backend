"""Создание (или повышение до admin) администратора.

Запуск из корня проекта:
    python -m scripts.seed_admin --email admin@example.com --username admin
Пароль будет запрошен в консоли (или передайте --password).
"""
import argparse
import asyncio
import getpass
from datetime import datetime, timezone

from app.core.security import hash_password
from app.db import mongo
from app.models.user import USERNAME_RE


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password")
    args = parser.parse_args()

    email = args.email.strip().lower()
    username = args.username.strip()
    if not USERNAME_RE.match(username):
        raise SystemExit("username: 3–30 символов, только латиница, цифры и _")

    await mongo.connect()
    await mongo.create_indexes()
    db = mongo.get_db()
    try:
        existing = await db.users.find_one({"email": email})
        if existing:
            await db.users.update_one({"_id": existing["_id"]}, {"$set": {"role": "admin"}})
            print(f"Пользователь {email} уже существовал — роль изменена на admin.")
            return

        password = args.password or getpass.getpass("Пароль (мин. 8 символов): ")
        if not 8 <= len(password) <= 128:
            raise SystemExit("Пароль должен быть от 8 до 128 символов")

        await db.users.insert_one({
            "username": username,
            "username_lower": username.lower(),
            "email": email,
            "password_hash": hash_password(password),
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
        })
        print(f"Администратор {email} создан.")
    finally:
        await mongo.close()


if __name__ == "__main__":
    asyncio.run(main())

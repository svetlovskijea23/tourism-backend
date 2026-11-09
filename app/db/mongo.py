from pymongo import ASCENDING, GEOSPHERE, AsyncMongoClient
from pymongo.errors import PyMongoError
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings

_client: AsyncMongoClient | None = None


def _configure_dns() -> None:
    servers = [x.strip() for x in settings.dns_servers.split(",") if x.strip()]
    if not servers:
        return
    import dns.asyncresolver

    resolver = dns.asyncresolver.Resolver(configure=False)
    resolver.nameservers = servers
    resolver.lifetime = 10
    dns.asyncresolver.default_resolver = resolver


async def connect() -> None:
    """Открывает подключение и проверяет, что MongoDB отвечает."""
    global _client
    _configure_dns()
    _client = AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=5000, tz_aware=True)
    try:
        await _client.admin.command("ping")
    except PyMongoError as e:
        raise RuntimeError(
            "Не удалось подключиться к MongoDB. Проверьте MONGO_URL в .env (логин, пароль, адрес кластера), "
            "что ваш IP добавлен в Network Access в Atlas, и (при ошибках DNS) задайте DNS_SERVERS в .env. "
            f"Причина: {type(e).__name__}: {str(e)[:300]}"
        ) from e


async def close() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None


def get_db() -> AsyncDatabase:
    """Используется и напрямую, и как FastAPI-зависимость: Depends(get_db)."""
    if _client is None:
        raise RuntimeError("MongoDB не подключена")
    return _client[settings.mongo_db]


async def create_indexes() -> None:
    """Индексы создаются при старте; повторный вызов безопасен."""
    db = get_db()

    # users: уникальность email и username (без учёта регистра)
    await db.users.create_index("email", unique=True)
    await db.users.create_index("username_lower", unique=True)

    # pois: геопоиск по bbox и частые фильтры
    await db.pois.create_index([("location", GEOSPHERE)])
    await db.pois.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db.pois.create_index("category")
    await db.pois.create_index("created_by")

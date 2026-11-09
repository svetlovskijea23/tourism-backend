from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.mongo import get_db

# auto_error=False: сами формируем ответ 401 в формате спецификации.
# tokenUrl нужен, чтобы в Swagger (/docs) работала кнопка Authorize.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login", auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncDatabase = Depends(get_db),
) -> dict | None:
    """Токена нет -> None (гость). Токен есть, но невалиден -> 401.
    Роль всегда берётся из базы, а не из токена."""
    if not token:
        return None
    payload = decode_access_token(token)
    if payload is None:
        raise _unauthorized("Недействительный или просроченный токен")
    try:
        user_id = ObjectId(payload.get("sub"))
    except (InvalidId, TypeError):
        raise _unauthorized("Недействительный токен")
    user = await db.users.find_one({"_id": user_id})
    if user is None:
        raise _unauthorized("Пользователь не найден")
    return user


async def get_current_user(user: dict | None = Depends(get_current_user_optional)) -> dict:
    if user is None:
        raise _unauthorized("Требуется авторизация")
    return user


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав")
    return user

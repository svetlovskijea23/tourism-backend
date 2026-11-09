from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi.exceptions import RequestValidationError


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def validation_error(loc: list[str], msg: str) -> RequestValidationError:
    """Ошибка 422 в стандартном формате FastAPI (detail — массив)."""
    return RequestValidationError([{"loc": loc, "msg": msg, "type": "value_error"}])


def parse_object_id(value: str, loc: list[str]) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise validation_error(loc, "Некорректный идентификатор (ожидается ObjectId, 24 hex-символа)")

API = "/api/v1"
PASSWORD = "StrongPass123"

# [lon, lat]
MINSK = [27.5615, 53.9045]
BREST = [23.6558, 52.0833]
MINSK_BBOX = "27.40,53.85,27.70,53.95"
BELARUS_BBOX = "23.1,51.2,32.8,56.2"

# Для проверки типа файла достаточно сигнатуры (первых байт)
PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-body"
JPG = b"\xff\xd8\xff\xe0" + b"fake-jpeg-body"

DETAIL_KEYS = {
    "id", "name", "description", "category", "status", "location", "created_by",
    "created_at", "updated_at", "moderator_comment", "media", "rating_avg", "reviews_count",
}
SHORT_KEYS = {"id", "name", "description", "category", "status", "location", "created_by", "created_at"}


def poi_payload(**overrides) -> dict:
    payload = {
        "name": "Старая мельница",
        "description": "Исторический объект начала XX века.",
        "category": "heritage",
        "location": {"type": "Point", "coordinates": MINSK},
    }
    payload.update(overrides)
    return payload


def point(coords) -> dict:
    return {"type": "Point", "coordinates": coords}

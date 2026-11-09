from datetime import datetime
from enum import Enum
from math import isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.core.geo import in_belarus


class Category(str, Enum):
    heritage = "heritage"
    architecture = "architecture"
    museum = "museum"
    religious = "religious"
    nature = "nature"
    eco_tourism = "eco_tourism"
    entertainment = "entertainment"
    food = "food"
    accommodation = "accommodation"
    other = "other"


class POIStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]


class Location(BaseModel):
    """Входная геометрия: строгая проверка (только точка внутри Беларуси)."""
    type: Literal["Point"]
    coordinates: Annotated[list[float], Field(min_length=2, max_length=2)]

    @field_validator("coordinates")
    @classmethod
    def check_coordinates(cls, v: list[float]) -> list[float]:
        lon, lat = v
        if not (isfinite(lon) and isfinite(lat)):
            raise ValueError("Координаты должны быть конечными числами")
        if not in_belarus(lon, lat):
            raise ValueError("Координаты вне территории Беларуси (порядок: [lon, lat])")
        return v


class LocationOut(BaseModel):
    type: str
    coordinates: list[float]


class POICreate(BaseModel):
    name: Name
    description: Description
    category: Category
    location: Location


class POICreateOut(BaseModel):
    id: str
    status: POIStatus
    message: str


class MediaItem(BaseModel):
    url: str


class POIStatusUpdate(BaseModel):
    """Решение модератора: только approved или rejected."""
    status: Literal["approved", "rejected"]
    moderator_comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @model_validator(mode="after")
    def check_comment(self):
        if not self.moderator_comment:
            self.moderator_comment = None
        if self.status == "rejected" and self.moderator_comment is None:
            raise ValueError("При отклонении (rejected) поле moderator_comment обязательно")
        return self


class POIShort(BaseModel):
    id: str
    name: str
    description: str
    category: Category
    status: POIStatus
    location: LocationOut
    created_by: str
    created_at: datetime


class POIDetail(POIShort):
    updated_at: datetime
    moderator_comment: str | None = None
    media: list[MediaItem] = []
    rating_avg: float | None = None  # зарезервировано под отзывы
    reviews_count: int = 0           # зарезервировано под отзывы


def _base(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "description": doc["description"],
        "category": doc["category"],
        "status": doc["status"],
        "location": {"type": doc["location"]["type"], "coordinates": doc["location"]["coordinates"]},
        "created_by": str(doc["created_by"]),
        "created_at": doc["created_at"],
    }


def poi_to_short(doc: dict) -> POIShort:
    return POIShort(**_base(doc))


def poi_to_detail(doc: dict, show_comment: bool) -> POIDetail:
    """show_comment=True только для автора объекта и администратора."""
    return POIDetail(
        **_base(doc),
        updated_at=doc["updated_at"],
        moderator_comment=doc.get("moderator_comment") if show_comment else None,
        media=[{"url": m["url"]} for m in doc.get("media", [])],
    )

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.asynchronous.database import AsyncDatabase
from math import isfinite

from app.core.geo import bbox_polygon, clamp_bbox
from app.core.utils import parse_object_id, utcnow, validation_error
from app.db.mongo import get_db
from app.deps import get_current_user, get_current_user_optional
from app.models.poi import (
    Category,
    POICreate,
    POICreateOut,
    POIDetail,
    POIShort,
    POIStatus,
    poi_to_detail,
    poi_to_short,
)

router = APIRouter(prefix="/pois", tags=["pois"])


def get_bbox(
    bbox: str = Query(..., description="min_lon,min_lat,max_lon,max_lat (порядок lon, lat), например 27.40,53.85,27.70,53.95"),
) -> tuple[float, float, float, float]:
    loc = ["query", "bbox"]
    try:
        parts = [float(x) for x in bbox.split(",")]
    except ValueError:
        raise validation_error(loc, "bbox должен состоять из четырёх чисел через запятую")
    if len(parts) != 4 or not all(isfinite(x) for x in parts):
        raise validation_error(loc, "bbox должен состоять из четырёх чисел: min_lon,min_lat,max_lon,max_lat")
    min_lon, min_lat, max_lon, max_lat = parts
    if not (-180 <= min_lon <= 180 and -180 <= max_lon <= 180 and -90 <= min_lat <= 90 and -90 <= max_lat <= 90):
        raise validation_error(loc, "Координаты bbox вне допустимых диапазонов (lon: -180..180, lat: -90..90)")
    if min_lon >= max_lon or min_lat >= max_lat:
        raise validation_error(loc, "В bbox минимальные значения должны быть меньше максимальных")
    return min_lon, min_lat, max_lon, max_lat


@router.get("", response_model=list[POIShort])
async def list_pois(
    bbox: tuple[float, float, float, float] = Depends(get_bbox),
    category: Category | None = Query(None, description="Фильтр по категории"),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncDatabase = Depends(get_db),
):
    """Одобренные объекты в видимой области карты (для всех ролей — только approved)."""
    box = clamp_bbox(*bbox)
    if box is None:  # область целиком вне Беларуси
        return []
    query: dict = {
        "status": POIStatus.approved.value,
        "location": {"$geoWithin": {"$geometry": {"type": "Polygon", "coordinates": [bbox_polygon(*box)]}}},
    }
    if category is not None:
        query["category"] = category.value
    docs = await db.pois.find(query).sort("created_at", -1).limit(limit).to_list(length=limit)
    return [poi_to_short(d) for d in docs]


@router.post("", response_model=POICreateOut, status_code=status.HTTP_201_CREATED)
async def create_poi(
    data: POICreate,
    user: dict = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    is_admin = user["role"] == "admin"
    poi_status = POIStatus.approved if is_admin else POIStatus.pending
    now = utcnow()
    doc = {
        "name": data.name,
        "description": data.description,
        "category": data.category.value,
        "status": poi_status.value,
        "location": {"type": "Point", "coordinates": data.location.coordinates},
        "created_by": user["_id"],
        "created_at": now,
        "updated_at": now,
        "moderator_comment": None,
        "media": [],
    }
    result = await db.pois.insert_one(doc)
    return POICreateOut(
        id=str(result.inserted_id),
        status=poi_status,
        message="Объект опубликован." if is_admin else "Объект отправлен на модерацию.",
    )


@router.get("/{poi_id}", response_model=POIDetail)
async def get_poi(
    poi_id: str,
    user: dict | None = Depends(get_current_user_optional),
    db: AsyncDatabase = Depends(get_db),
):
    oid = parse_object_id(poi_id, ["path", "poi_id"])
    doc = await db.pois.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(status_code=404, detail="Объект не найден")

    is_privileged = user is not None and (user["role"] == "admin" or doc["created_by"] == user["_id"])
    # pending/rejected видны только автору и администратору; остальным — 404
    if doc["status"] != POIStatus.approved.value and not is_privileged:
        raise HTTPException(status_code=404, detail="Объект не найден")

    return poi_to_detail(doc, show_comment=is_privileged)

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.core.utils import parse_object_id, utcnow
from app.db.mongo import get_db
from app.deps import require_admin
from app.models.poi import POIDetail, POIShort, POIStatus, POIStatusUpdate, poi_to_detail, poi_to_short

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/pois/pending", response_model=list[POIShort])
async def list_pending(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
):
    """Объекты, ожидающие модерации: сначала те, что ждут дольше всех."""
    docs = await (
        db.pois.find({"status": POIStatus.pending.value})
        .sort("created_at", 1)
        .skip(skip)
        .limit(limit)
        .to_list(length=limit)
    )
    return [poi_to_short(d) for d in docs]


@router.patch("/pois/{poi_id}/status", response_model=POIDetail)
async def set_status(poi_id: str, data: POIStatusUpdate, db: AsyncDatabase = Depends(get_db)):
    oid = parse_object_id(poi_id, ["path", "poi_id"])
    doc = await db.pois.find_one_and_update(
        {"_id": oid},
        {"$set": {"status": data.status, "moderator_comment": data.moderator_comment, "updated_at": utcnow()}},
        return_document=ReturnDocument.AFTER,
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Объект не найден")
    return poi_to_detail(doc, show_comment=True)

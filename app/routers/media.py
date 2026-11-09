import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.utils import parse_object_id, utcnow
from app.db.mongo import get_db
from app.deps import get_current_user
from app.models.poi import MediaItem

router = APIRouter(prefix="/pois", tags=["media"])


def _detect_extension(data: bytes) -> str | None:
    """Тип определяется по содержимому файла, а не по заголовку от клиента."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    return None


@router.post("/{poi_id}/media", response_model=MediaItem, status_code=status.HTTP_201_CREATED)
async def upload_media(
    poi_id: str,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    oid = parse_object_id(poi_id, ["path", "poi_id"])
    poi = await db.pois.find_one({"_id": oid}, {"created_by": 1})
    if poi is None:
        raise HTTPException(status_code=404, detail="Объект не найден")
    if user["role"] != "admin" and poi["created_by"] != user["_id"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав для загрузки фото к этому объекту")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Файл больше {settings.max_upload_size_mb} МБ")
    ext = _detect_extension(data)
    if ext is None:
        raise HTTPException(status_code=415, detail="Допустимы только изображения JPEG и PNG")

    filename = f"poi_{poi_id}_{uuid.uuid4().hex[:8]}{ext}"
    path = Path(settings.upload_dir) / filename
    await run_in_threadpool(path.write_bytes, data)

    url = f"/static/uploads/{filename}"
    # Атомарно: добавляем фото, только если лимит ещё не достигнут
    result = await db.pois.update_one(
        {"_id": oid, f"media.{settings.max_photos_per_poi - 1}": {"$exists": False}},
        {"$push": {"media": {"url": url}}, "$set": {"updated_at": utcnow()}},
    )
    if result.modified_count == 0:
        try:
            os.remove(path)
        except OSError:
            pass
        raise HTTPException(status_code=400, detail=f"Достигнут лимит фото на объект ({settings.max_photos_per_poi})")
    return MediaItem(url=url)

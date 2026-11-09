from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.db.mongo import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: AsyncDatabase = Depends(get_db)):
    """Проверка, что сервер и MongoDB живы."""
    await db.command("ping")
    return {"status": "ok", "database": "ok"}

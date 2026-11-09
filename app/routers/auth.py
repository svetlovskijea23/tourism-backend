from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import create_access_token, hash_password, verify_password
from app.db.mongo import get_db
from app.models.user import TokenOut, UserCreate, UserOut, user_to_out

router = APIRouter(prefix="/auth", tags=["auth"])

# Хеш-заглушка: проверяем пароль даже для несуществующего email,
# чтобы время ответа не выдавало, зарегистрирован ли пользователь.
_DUMMY_HASH = hash_password("dummy-password")


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: AsyncDatabase = Depends(get_db)):
    doc = {
        "username": data.username,
        "username_lower": data.username.lower(),
        "email": data.email,
        "password_hash": await run_in_threadpool(hash_password, data.password),
        "role": "user",  # админом через публичный API стать нельзя
        "created_at": datetime.now(timezone.utc),
    }
    try:
        result = await db.users.insert_one(doc)
    except DuplicateKeyError as e:
        key = (e.details or {}).get("keyPattern", {})
        if "email" in key:
            detail = "Пользователь с таким email уже существует"
        elif "username_lower" in key:
            detail = "Имя пользователя уже занято"
        else:
            detail = "Пользователь уже существует"
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    doc["_id"] = result.inserted_id
    return user_to_out(doc)


@router.post("/login", response_model=TokenOut)
async def login(form: OAuth2PasswordRequestForm = Depends(), db: AsyncDatabase = Depends(get_db)):
    # Поле называется username (стандарт OAuth2), но содержит email
    email = form.username.strip().lower()
    user = await db.users.find_one({"email": email})
    password_hash = user["password_hash"] if user else _DUMMY_HASH
    ok = await run_in_threadpool(verify_password, form.password, password_hash)
    if user is None or not ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(str(user["_id"]), user["role"])
    return TokenOut(access_token=token, role=user["role"])

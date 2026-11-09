import re

from pydantic import BaseModel, EmailStr, Field, field_validator

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        v = v.strip()
        if not USERNAME_RE.match(v):
            raise ValueError("username: 3–30 символов, только латиница, цифры и _")
        return v

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return str(v).lower()


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


def user_to_out(doc: dict) -> UserOut:
    return UserOut(id=str(doc["_id"]), username=doc["username"], email=doc["email"], role=doc["role"])

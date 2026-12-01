from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

RoleName = Annotated[str, Field(min_length=1, max_length=32)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Users ---
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: RoleName = "viewer"


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: RoleName | None = None
    is_active: bool | None = None


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    permissions: list[str]
    is_active: bool
    created_at: datetime

    @classmethod
    def from_user(cls, user) -> "UserRead":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.name,
            permissions=user.permissions,
            is_active=user.is_active,
            created_at=user.created_at,
        )


# --- Roles & permissions ---
class PermissionRead(ORMModel):
    code: str
    description: str | None


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=255)
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=32, pattern=r"^[a-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=255)
    permissions: list[str] | None = None


class RoleRead(BaseModel):
    id: int
    name: str
    description: str | None
    is_system: bool
    permissions: list[str]
    user_count: int


# --- Documents ---
class UploaderRead(ORMModel):
    id: int
    full_name: str


class DocumentRead(ORMModel):
    id: int
    title: str
    filename: str
    mime_type: str
    size_bytes: int
    uploader: UploaderRead | None
    created_at: datetime
    updated_at: datetime


class DocumentUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int

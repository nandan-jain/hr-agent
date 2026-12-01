from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)


# --- Reusable field types ---
def _unique_sorted(values: list[str]) -> list[str]:
    return sorted(set(values))


def _blank_to_none(v):
    return None if isinstance(v, str) and not v.strip() else v


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
RoleName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=32, pattern=r"^[a-z0-9_-]+$"),
]
PermissionCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
RoleNames = Annotated[list[RoleName], Field(min_length=1), AfterValidator(_unique_sorted)]
PermissionCodes = Annotated[list[PermissionCode], AfterValidator(_unique_sorted)]
# Optional search text: blank becomes None, length rule applies only to real text
SearchText = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None,
    BeforeValidator(_blank_to_none),
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class QueryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Pagination ---
class PageParams(QueryModel):
    page: int = Field(1, ge=1)
    size: int = Field(20, ge=1, le=100)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int


# --- Auth ---
class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Users ---
class UserListParams(PageParams):
    q: SearchText = None


class UserCreate(BaseModel):
    email: Email
    full_name: Name
    password: Password
    role: RoleName = "viewer"


class UserUpdate(BaseModel):
    full_name: Name | None = None
    password: Password | None = None
    role: RoleName | None = None
    is_active: bool | None = None


class UserRead(ORMModel):
    id: UUID
    email: EmailStr
    full_name: str
    role: str
    permissions: list[str]
    is_active: bool
    created_at: datetime

    @field_validator("role", mode="before")
    @classmethod
    def role_name(cls, v):
        return v if isinstance(v, str) else v.name


# --- Roles & permissions ---
class PermissionRead(ORMModel):
    code: str
    description: str | None


class RoleCreate(BaseModel):
    name: RoleName
    description: Description | None = None
    permissions: PermissionCodes = []


class RoleUpdate(BaseModel):
    name: RoleName | None = None
    description: Description | None = None
    permissions: PermissionCodes | None = None


class RoleRead(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_system: bool
    permissions: list[str]
    user_count: int


# --- Documents ---
class DocumentListParams(PageParams):
    q: SearchText = None
    role: Annotated[RoleName | None, BeforeValidator(_blank_to_none)] = Field(
        None, description="Only documents shared with this role"
    )


class DocumentUploadForm(BaseModel):
    roles: RoleNames = Field(description="Role names allowed to see this document")
    title: Annotated[Name | None, BeforeValidator(_blank_to_none)] = None


class DocumentUpdate(BaseModel):
    title: Name | None = None
    roles: RoleNames | None = None


class UploaderRead(ORMModel):
    id: UUID
    full_name: str


class DocumentRead(ORMModel):
    id: UUID
    title: str
    filename: str
    mime_type: str
    size_bytes: int
    uploader: UploaderRead | None
    roles: list[str]
    created_at: datetime
    updated_at: datetime

    @field_validator("roles", mode="before")
    @classmethod
    def role_names(cls, v):
        return sorted(r if isinstance(r, str) else r.name for r in v)


class DocumentText(BaseModel):
    id: UUID
    title: str
    text: str


class DownloadFile(BaseModel):
    path: str
    filename: str
    media_type: str



class SyncResult(BaseModel):
    documents: int
    chunks: int


# --- Chat ---
class ChatRequest(BaseModel):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class ChatRead(ORMModel):
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class SourcePassage(BaseModel):
    start: int = Field(description="Character offset of the passage in the document text")
    text: str


class ChatSource(BaseModel):
    document_id: UUID
    title: str
    passages: list[SourcePassage]


class ChatMessageRead(ORMModel):
    id: UUID
    role: str
    content: str
    sources: list[ChatSource] | None
    created_at: datetime


class ChatDetail(ChatRead):
    messages: list[ChatMessageRead]

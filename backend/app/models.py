import uuid

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    String,
    Table,
    Text,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.orm import mapped_column, relationship

from app.db import Base


class UUIDModel(Base):
    """Base for all tables: UUIDv7 primary key (time-ordered, index-friendly)."""

    __abstract__ = True

    id = mapped_column(Uuid, primary_key=True, default=uuid.uuid7, sort_order=-1)


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


document_roles = Table(
    "document_roles",
    Base.metadata,
    Column("document_id", ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Permission(UUIDModel):
    __tablename__ = "permissions"

    code = mapped_column(String(64), nullable=False, unique=True)
    description = mapped_column(String(255), nullable=True)


class Role(UUIDModel):
    __tablename__ = "roles"

    name = mapped_column(String(32), nullable=False, unique=True)
    description = mapped_column(String(255), nullable=True)
    # Built-in roles can't be renamed or deleted; "admin" keeps all permissions
    is_system = mapped_column(Boolean, nullable=False, default=False, server_default=false())

    permissions = relationship("Permission", secondary=role_permissions, lazy="selectin")


class User(UUIDModel):
    __tablename__ = "users"

    email = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash = mapped_column(String(255), nullable=False)
    full_name = mapped_column(String(255), nullable=False)
    role_id = mapped_column(Uuid, ForeignKey("roles.id"), nullable=False)
    is_active = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    role = relationship("Role", lazy="joined")

    @property
    def permissions(self) -> list[str]:
        return [p.code for p in self.role.permissions]


class Document(UUIDModel):
    __tablename__ = "documents"

    title = mapped_column(String(255), nullable=False)
    filename = mapped_column(String(255), nullable=False)
    file_path = mapped_column(String(512), nullable=False)
    mime_type = mapped_column(String(127), nullable=False)
    size_bytes = mapped_column(BigInteger, nullable=False)
    uploaded_by = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    deleted_at = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    uploader = relationship("User", lazy="joined")
    # Roles allowed to see this document
    roles = relationship("Role", secondary=document_roles, lazy="selectin")


class Chat(UUIDModel):
    __tablename__ = "chats"

    user_id = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = mapped_column(String(255), nullable=False)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ChatMessage(UUIDModel):
    __tablename__ = "chat_messages"

    chat_id = mapped_column(
        Uuid, ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = mapped_column(String(16), nullable=False)  # "user" or "assistant"
    content = mapped_column(Text, nullable=False)
    # Assistant answers: [{document_id, title, passages: [{start, text}]}]
    sources = mapped_column(JSON, nullable=True)
    # Assistant answers: tools called before answering, [{id, name, args, output}],
    # replayed to the LLM with the history so later turns know what was looked up
    tool_calls = mapped_column(JSON, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class LeaveRequest(UUIDModel):
    __tablename__ = "leave_requests"

    user_id = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type = mapped_column(String(32), nullable=False)
    start_date = mapped_column(Date, nullable=False)
    end_date = mapped_column(Date, nullable=False)
    reason = mapped_column(Text, nullable=True)
    # pending, approved, rejected or cancelled
    status = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user = relationship("User", lazy="joined")

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days + 1


class Ticket(UUIDModel):
    __tablename__ = "tickets"

    title = mapped_column(String(255), nullable=False)
    description = mapped_column(Text, nullable=False)
    created_by = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_to = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # open, in_progress, resolved or cancelled
    status = mapped_column(String(16), nullable=False, default="open", server_default="open")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    creator = relationship("User", foreign_keys=[created_by], lazy="joined")
    assignee = relationship("User", foreign_keys=[assigned_to], lazy="joined")

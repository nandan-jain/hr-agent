from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from app.config import settings
from app.constants import (
    DOCUMENTS_READ,
    DOCUMENTS_WRITE,
    LEAVES_APPLY,
    LEAVES_MANAGE,
    ROLES_MANAGE,
    TICKETS_MANAGE,
    TICKETS_RAISE,
    USERS_MANAGE,
)
from app.db import get_db
from app.models import User

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/token")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: UUID) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    payload = {"sub": str(user_id), "exp": expires}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], _db=Depends(get_db)
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id = UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized
    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None:
        raise unauthorized
    return user


def require_permission(permission: str):
    """Dependency: the current user, if their role has `permission` (403 otherwise)."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if permission not in user.permissions:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing permission: {permission}")
        return user

    return checker


# Reusable endpoint dependencies: `user: User = can_read_documents`
authenticated = Depends(get_current_user)
can_read_documents = Depends(require_permission(DOCUMENTS_READ))
can_write_documents = Depends(require_permission(DOCUMENTS_WRITE))
can_manage_roles = Depends(require_permission(ROLES_MANAGE))
can_manage_users = Depends(require_permission(USERS_MANAGE))
can_apply_leave = Depends(require_permission(LEAVES_APPLY))
can_manage_leaves = Depends(require_permission(LEAVES_MANAGE))
can_raise_tickets = Depends(require_permission(TICKETS_RAISE))
can_manage_tickets = Depends(require_permission(TICKETS_MANAGE))

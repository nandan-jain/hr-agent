from uuid import UUID

from fastapi import HTTPException, status

from app.models import Role, User
from app.orm import Q
from app.schemas import Page, UserCreate, UserListParams, UserRead, UserUpdate
from app.security import hash_password


def _get_role_by_name(name: str) -> Role:
    role = Role.objects.filter(name=name).first()
    if role is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown role: {name}")
    return role


def _get_user_or_404(user_id: UUID) -> User:
    user = User.objects.filter(id=user_id).first()
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def list_users(params: UserListParams) -> Page[UserRead]:
    qs = User.objects.order_by("id")
    if params.q:
        qs = qs.filter(Q(email__icontains=params.q) | Q(full_name__icontains=params.q))
    start = (params.page - 1) * params.size
    return Page(
        items=[UserRead.model_validate(u) for u in qs[start : start + params.size]],
        total=qs.count(),
        page=params.page,
        size=params.size,
    )


def get_user(user_id: UUID) -> UserRead:
    return UserRead.model_validate(_get_user_or_404(user_id))


def create_user(body: UserCreate) -> UserRead:
    if User.objects.filter(email=body.email).exists():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User.objects.create(
        email=body.email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=_get_role_by_name(body.role),
    )
    return UserRead.model_validate(user)


def update_user(user_id: UUID, body: UserUpdate, current: User) -> UserRead:
    user = _get_user_or_404(user_id)
    if user.id == current.id and (
        body.role not in (None, user.role.name) or body.is_active is False
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't demote or disable yourself")
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if body.role is not None:
        user.role = _get_role_by_name(body.role)
    if body.is_active is not None:
        user.is_active = body.is_active
    return UserRead.model_validate(user.save())


def delete_user(user_id: UUID, current: User) -> None:
    user = _get_user_or_404(user_id)
    if user.id == current.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't delete yourself")
    user.delete()

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select

from app.models import Role, User
from app.schemas import Page, UserCreate, UserRead, UserUpdate
from app.security import DbSession, hash_password, require

router = APIRouter(prefix="/users", tags=["users"])
admin_only = require("users:manage")


def get_role(db: DbSession, name: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown role: {name}")
    return role


def get_user_or_404(db: DbSession, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


@router.get("", response_model=Page[UserRead])
def list_users(
    db: DbSession,
    _=admin_only,
    q: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.full_name.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    users = db.scalars(stmt.order_by(User.id).offset((page - 1) * size).limit(size)).all()
    return Page(items=[UserRead.from_user(u) for u in users], total=total, page=page, size=size)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: DbSession, _=admin_only):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=get_role(db, body.role),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserRead.from_user(user)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: DbSession, _=admin_only):
    return UserRead.from_user(get_user_or_404(db, user_id))


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: int, body: UserUpdate, db: DbSession, current: User = admin_only):
    user = get_user_or_404(db, user_id)
    if user.id == current.id and (
        body.role not in (None, user.role.name) or body.is_active is False
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't demote or disable yourself")
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if body.role is not None:
        user.role = get_role(db, body.role)
    if body.is_active is not None:
        user.is_active = body.is_active
    db.commit()
    db.refresh(user)
    return UserRead.from_user(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: DbSession, current: User = admin_only):
    user = get_user_or_404(db, user_id)
    if user.id == current.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't delete yourself")
    db.delete(user)
    db.commit()

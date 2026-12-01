from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.models import User
from app.schemas import Page, UserCreate, UserListParams, UserRead, UserUpdate
from app.security import require
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])
admin_only = require("users:manage")


@router.get("", response_model=Page[UserRead])
def list_users(params: Annotated[UserListParams, Query()], _=admin_only):
    return user_service.list_users(params)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, _=admin_only):
    return user_service.create_user(body)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: UUID, _=admin_only):
    return user_service.get_user(user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: UUID, body: UserUpdate, current: User = admin_only):
    return user_service.update_user(user_id, body, current)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, current: User = admin_only):
    user_service.delete_user(user_id, current)

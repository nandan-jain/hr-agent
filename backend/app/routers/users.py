from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.models import User
from app.schemas import Page, UserCreate, UserListParams, UserRead, UserUpdate
from app.security import can_manage_users
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserRead])
def list_users(params: Annotated[UserListParams, Query()], _: User = can_manage_users):
    return user_service.list_users(params)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, _: User = can_manage_users):
    return user_service.create_user(body)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: UUID, _: User = can_manage_users):
    return user_service.get_user(user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: UUID, body: UserUpdate, current: User = can_manage_users):
    return user_service.update_user(user_id, body, current)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, current: User = can_manage_users):
    user_service.delete_user(user_id, current)

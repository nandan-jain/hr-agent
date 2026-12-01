from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.models import User
from app.schemas import LoginRequest, Token, UserRead
from app.security import authenticated
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(body: LoginRequest):
    return auth_service.login(body.email, body.password)


@router.post("/token", response_model=Token, include_in_schema=False)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """Form-based login used by the Swagger UI 'Authorize' button."""
    return auth_service.login(form.username, form.password)


@router.get("/me", response_model=UserRead)
def me(user: User = authenticated):
    return UserRead.model_validate(user)

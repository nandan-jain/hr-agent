from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.models import User
from app.schemas import LoginRequest, Token, UserRead
from app.security import CurrentUser, DbSession, create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def authenticate(db: DbSession, email: str, password: str) -> Token:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User is disabled")
    return Token(access_token=create_access_token(user.id))


@router.post("/login", response_model=Token)
def login(body: LoginRequest, db: DbSession):
    return authenticate(db, body.email, body.password)


@router.post("/token", response_model=Token, include_in_schema=False)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Form-based login used by the Swagger UI 'Authorize' button."""
    return authenticate(db, form.username, form.password)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return UserRead.from_user(user)

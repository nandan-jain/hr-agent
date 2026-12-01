from fastapi import HTTPException, status

from app.models import User
from app.schemas import Token
from app.security import create_access_token, verify_password


def login(email: str, password: str) -> Token:
    user = User.objects.filter(email=email.lower()).first()
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User is disabled")
    return Token(access_token=create_access_token(user.id))

"""Хеширование паролей, выпуск JWT и защита эндпоинтов."""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from core.database import get_db
from models.admin import Admin, AdminCRUD

logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me")
TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "12"))

if SECRET_KEY == "dev-only-secret-change-me":
    logger.warning(
        "SECRET_KEY is not set. Using an insecure development value; "
        "generate one with `openssl rand -hex 32`."
    )

password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Возвращает bcrypt-хеш пароля."""
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Проверяет пароль по сохранённому хешу."""
    try:
        return password_context.verify(password, password_hash)
    except ValueError:
        return False


def create_access_token(admin: Admin) -> tuple[str, int]:
    """Выпускает JWT для администратора и возвращает срок жизни в секундах."""
    expires_in = TOKEN_TTL_HOURS * 3600
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(admin.id),
        "username": admin.username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=TOKEN_TTL_HOURS)).timestamp()),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Проверяет подпись и срок действия JWT."""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Срок действия токена истёк. Войдите заново.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Недействительный токен авторизации.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Admin:
    """FastAPI-зависимость: возвращает администратора по Bearer-токену."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация. Передайте Bearer-токен.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    admin_id = payload.get("sub")
    if admin_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="В токене отсутствует идентификатор администратора.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        admin = AdminCRUD.get(db, int(admin_id))
    except (TypeError, ValueError):
        admin = None

    if admin is None or admin.username != payload.get("username"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Администратор не найден. Войдите заново.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return admin

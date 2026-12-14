"""Роутер авторизации администраторов."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import (
    create_access_token,
    get_current_admin,
    hash_password,
    verify_password,
)
from models.admin import Admin, AdminCRUD
from schemas.auth import (
    AdminLogin,
    AdminRead,
    AdminRegister,
    AuthStatus,
    TokenResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Авторизация"])


def _token_response(admin: Admin) -> TokenResponse:
    token, expires_in = create_access_token(admin)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        admin=AdminRead.model_validate(admin),
    )


@router.get(
    "/check",
    response_model=AuthStatus,
    summary="Проверить наличие администратора",
)
def auth_check(db: Session = Depends(get_db)) -> AuthStatus:
    """Публичный статус: можно ли ещё зарегистрировать первого админа."""
    has_admin = AdminCRUD.count(db) > 0
    return AuthStatus(
        has_admin=has_admin,
        registration_open=not has_admin,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Зарегистрировать первого администратора",
)
def register(payload: AdminRegister, db: Session = Depends(get_db)) -> TokenResponse:
    """Создаёт администратора. Доступно только пока таблица admins пуста."""
    if AdminCRUD.count(db) > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Администратор уже зарегистрирован. "
                "Новые администраторы создаются только владельцем системы."
            ),
        )

    try:
        admin = AdminCRUD.create(
            db,
            username=payload.username,
            password_hash=hash_password(payload.password),
        )
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Admin registration conflict: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Администратор с таким логином уже существует.",
        ) from exc

    logger.info("First admin registered: id=%s username=%s", admin.id, admin.username)
    return _token_response(admin)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Войти в админ-панель",
)
def login(payload: AdminLogin, db: Session = Depends(get_db)) -> TokenResponse:
    """Проверяет логин и пароль и возвращает JWT."""
    admin = AdminCRUD.get_by_username(db, payload.username)
    if admin is None or not verify_password(payload.password, admin.password_hash):
        logger.warning("Failed admin login for username=%s", payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.info("Admin logged in: id=%s username=%s", admin.id, admin.username)
    return _token_response(admin)


@router.get(
    "/me",
    response_model=AdminRead,
    summary="Текущий администратор",
)
def me(admin: Admin = Depends(get_current_admin)) -> AdminRead:
    """Возвращает администратора, которому принадлежит токен."""
    return AdminRead.model_validate(admin)

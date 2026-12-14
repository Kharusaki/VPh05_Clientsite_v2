"""Схемы авторизации администраторов."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

USERNAME_PATTERN = r"^[a-z0-9_.-]{3,64}$"
_username_re = re.compile(USERNAME_PATTERN)


class AdminRegister(BaseModel):
    """Данные для регистрации первого администратора."""

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(min_length=3, max_length=64, pattern=USERNAME_PATTERN)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not _username_re.fullmatch(normalized):
            raise ValueError(
                "Логин может содержать только латинские буквы, цифры, точку, "
                "дефис и подчёркивание (3–64 символа)."
            )
        return normalized


class AdminLogin(BaseModel):
    """Данные для входа в админ-панель."""

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class AdminRead(BaseModel):
    """Администратор в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT и данные администратора после входа или регистрации."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    admin: AdminRead


class AuthStatus(BaseModel):
    """Состояние системы авторизации для страницы входа."""

    has_admin: bool
    registration_open: bool
    app_name: str = "Aurelia Advisory"

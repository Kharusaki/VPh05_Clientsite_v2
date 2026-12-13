"""Схемы для заявок на услуги."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ApplicationBase(BaseModel):
    """Минимальный набор данных для заявки на услугу."""

    model_config = ConfigDict(str_strip_whitespace=True)

    client_name: str = Field(min_length=2, max_length=150)
    contact: str = Field(min_length=2, max_length=255)
    budget: str = Field(min_length=1, max_length=100)
    comment: str | None = Field(default=None, max_length=2000)

    service_id: int = Field(ge=1)


class ApplicationCreate(ApplicationBase):
    """Данные для создания заявки на услугу."""


class ApplicationRead(ApplicationBase):
    """Заявка на услугу в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime

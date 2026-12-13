"""Схемы для клиентских заявок."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ApplicationBase(BaseModel):
    """Анкетные данные заявки."""

    model_config = ConfigDict(str_strip_whitespace=True)

    last_name: str = Field(min_length=2, max_length=100)
    first_name: str = Field(min_length=2, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)

    niche: str = Field(min_length=2, max_length=255)
    company_size: str = Field(min_length=1, max_length=100)
    task_volume: str = Field(min_length=1, max_length=100)
    client_role: str = Field(min_length=1, max_length=100)
    business_size: str = Field(min_length=1, max_length=100)
    need_volume: str = Field(min_length=1, max_length=100)
    deadline: str = Field(min_length=1, max_length=100)
    task_type: str = Field(min_length=1, max_length=100)
    product_interest: str = Field(min_length=2, max_length=255)

    budget: str = Field(min_length=1, max_length=100)
    preferred_contact_method: str = Field(min_length=2, max_length=255)
    preferred_contact_time: str = Field(min_length=1, max_length=100)
    comments: str | None = Field(default=None, max_length=4000)

    service_id: int = Field(ge=1)


class ApplicationCreate(ApplicationBase):
    """Данные для создания заявки."""


class ApplicationRead(ApplicationBase):
    """Заявка в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime

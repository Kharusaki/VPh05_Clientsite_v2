"""Схемы для заявок на услуги."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from schemas.behavior_metric import BehaviorMetricRead

Urgency = Literal["high", "normal", "low"]
LeadTemperature = Literal["hot", "warm", "cold"]


class ApplicationBase(BaseModel):
    """Минимальный набор данных для заявки на услугу."""

    model_config = ConfigDict(str_strip_whitespace=True)

    client_name: str = Field(min_length=2, max_length=150)
    contact: str = Field(min_length=2, max_length=255)
    budget: str = Field(min_length=1, max_length=100)
    comment: str | None = Field(default=None, max_length=2000)
    urgency: Urgency = Field(
        default="normal",
        description="Срочность: high, normal или low. Влияет на температуру лида.",
    )
    service_id: int = Field(ge=1)


class ApplicationCreate(ApplicationBase):
    """Данные для создания заявки на услугу."""


class ApplicationRead(ApplicationBase):
    """Заявка на услугу в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class ApplicationAdminRead(ApplicationRead):
    """Заявка с рассчитанной температурой лида и метриками."""

    service_name: str
    lead_score: int
    lead_temperature: LeadTemperature
    lead_reasons: list[str]
    behavior_metric: BehaviorMetricRead | None = None

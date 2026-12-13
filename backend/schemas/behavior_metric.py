"""Схемы поведенческих метрик."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BehaviorMetricCreate(BaseModel):
    """Метрики поведения клиента, привязанные к заявке."""

    application_id: int = Field(ge=1)
    time_on_page: float = Field(ge=0)
    button_clicks: int = Field(default=0, ge=0)
    cursor_positions: list[dict[str, float | int]] = Field(
        default_factory=list,
        max_length=500,
    )
    return_count: int = Field(default=0, ge=0)


class BehaviorMetricRead(BehaviorMetricCreate):
    """Поведенческие метрики в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime

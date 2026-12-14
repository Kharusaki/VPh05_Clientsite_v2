"""Схемы поведенческих метрик."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CursorPoint(BaseModel):
    """Одна точка курсора в координатах окна браузера."""

    x: float = Field(ge=0, le=20000)
    y: float = Field(ge=0, le=20000)
    t: float | None = Field(default=None, ge=0)


class BehaviorMetricCreate(BaseModel):
    """Метрики одной сессии посетителя.

    session_id позволяет обновлять одну и ту же запись при периодической
    отправке. application_id появляется после отправки заявки и связывает
    метрики с заявкой (1:1), не мешая хранить сессии без заявки.
    """

    session_id: str = Field(
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    application_id: int | None = Field(default=None, ge=1)
    time_on_page: float = Field(ge=0, le=86400)
    button_clicks: int = Field(default=0, ge=0, le=10000)
    click_targets: list[str] = Field(default_factory=list, max_length=100)
    cursor_positions: list[CursorPoint] = Field(
        default_factory=list,
        max_length=500,
    )
    return_count: int = Field(default=0, ge=0, le=1000)


class BehaviorMetricRead(BehaviorMetricCreate):
    """Поведенческие метрики в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime

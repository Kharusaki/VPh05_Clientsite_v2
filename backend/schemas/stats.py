"""Схемы статистики для админ-панели."""

from datetime import datetime

from pydantic import BaseModel, Field


class PeriodMetrics(BaseModel):
    """Агрегированные метрики за период."""

    label: str
    average_time_seconds: float
    sessions: int
    button_clicks: int
    returns: int


class DailyMetric(BaseModel):
    """Среднее время на странице за конкретный день."""

    date: str
    average_time_seconds: float
    sessions: int


class HeatmapPoint(BaseModel):
    """Точка курсора для построения heatmap."""

    x: int
    y: int


class HeatmapResponse(BaseModel):
    """Набор координат курсора за выбранный период."""

    days: int
    total_points: int
    points: list[HeatmapPoint]


class RequestBreakdown(BaseModel):
    """Количество заявок по температуре лида."""

    hot: int = 0
    warm: int = 0
    cold: int = 0
    total: int = 0


class StatsOverview(BaseModel):
    """Полная сводка для страницы статистики."""

    periods: dict[str, PeriodMetrics]
    daily: list[DailyMetric] = Field(default_factory=list)
    heatmap: list[HeatmapPoint] = Field(default_factory=list)
    requests: RequestBreakdown
    services: int
    generated_at: datetime

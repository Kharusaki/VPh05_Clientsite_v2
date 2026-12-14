"""Роутер статистики: агрегаты метрик, heatmap и сводка по заявкам."""

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.database import get_db
from core.lead_score import score_application
from core.security import get_current_admin
from models.admin import Admin
from models.admin_setting import AdminSettingCRUD
from models.application import ApplicationCRUD
from models.behavior_metric import BehaviorMetric
from schemas.stats import (
    DailyMetric,
    HeatmapPoint,
    HeatmapResponse,
    PeriodMetrics,
    RequestBreakdown,
    StatsOverview,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/stats",
    tags=["Статистика"],
    dependencies=[Depends(get_current_admin)],
)

PERIODS = (
    ("day", "За день", 1),
    ("week", "За неделю", 7),
    ("month", "За месяц", 30),
)

MAX_HEATMAP_POINTS = 2000


def _period_metrics(db: Session, since: datetime, label: str) -> PeriodMetrics:
    statement = select(
        func.coalesce(func.avg(BehaviorMetric.time_on_page), 0.0),
        func.count(BehaviorMetric.id),
        func.coalesce(func.sum(BehaviorMetric.button_clicks), 0),
        func.coalesce(func.sum(BehaviorMetric.return_count), 0),
    ).where(BehaviorMetric.created_at >= since)
    average, sessions, clicks, returns = db.execute(statement).one()
    return PeriodMetrics(
        label=label,
        average_time_seconds=round(float(average or 0), 2),
        sessions=int(sessions or 0),
        button_clicks=int(clicks or 0),
        returns=int(returns or 0),
    )


def _daily_metrics(db: Session, days: int = 14) -> list[DailyMetric]:
    now = datetime.now(timezone.utc)
    first_day = (now - timedelta(days=days - 1)).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    day_column = func.date(BehaviorMetric.created_at).label("day")
    statement = (
        select(
            day_column,
            func.coalesce(func.avg(BehaviorMetric.time_on_page), 0.0),
            func.count(BehaviorMetric.id),
        )
        .where(BehaviorMetric.created_at >= first_day)
        .group_by(day_column)
        .order_by(day_column)
    )
    rows = db.execute(statement).all()
    by_day = {
        str(day): (round(float(average or 0), 2), int(sessions or 0))
        for day, average, sessions in rows
    }

    result: list[DailyMetric] = []
    for offset in range(days):
        current = (first_day + timedelta(days=offset)).date()
        average, sessions = by_day.get(str(current), (0.0, 0))
        result.append(
            DailyMetric(
                date=current.isoformat(),
                average_time_seconds=average,
                sessions=sessions,
            )
        )
    return result


def _heatmap_points(db: Session, days: int) -> tuple[list[HeatmapPoint], int]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    statement = (
        select(BehaviorMetric.cursor_positions)
        .where(
            BehaviorMetric.created_at >= since,
            BehaviorMetric.cursor_positions.is_not(None),
        )
        .order_by(BehaviorMetric.created_at.desc())
        .limit(400)
    )
    rows = db.execute(statement).scalars().all()

    raw: list[tuple[int, int]] = []
    for positions in rows:
        if not isinstance(positions, list):
            continue
        for point in positions:
            if not isinstance(point, dict):
                continue
            try:
                x = int(float(point.get("x", 0)))
                y = int(float(point.get("y", 0)))
            except (TypeError, ValueError):
                continue
            if 0 <= x <= 20000 and 0 <= y <= 20000:
                raw.append((x, y))

    total = len(raw)
    if total > MAX_HEATMAP_POINTS:
        stride = total / MAX_HEATMAP_POINTS
        raw = [raw[int(index * stride)] for index in range(MAX_HEATMAP_POINTS)]

    return [HeatmapPoint(x=x, y=y) for x, y in raw], total


@router.get(
    "/overview",
    response_model=StatsOverview,
    summary="Сводка статистики (JWT)",
)
def stats_overview(db: Session = Depends(get_db)) -> StatsOverview:
    """Среднее время за день/неделю/месяц, график и heatmap."""
    now = datetime.now(timezone.utc)
    periods: dict[str, PeriodMetrics] = {}
    for key, label, days in PERIODS:
        periods[key] = _period_metrics(db, now - timedelta(days=days), label)

    applications = ApplicationCRUD.get_all(db)
    breakdown = RequestBreakdown(total=len(applications))
    for application in applications:
        temperature = score_application(application).temperature
        if temperature == "hot":
            breakdown.hot += 1
        elif temperature == "warm":
            breakdown.warm += 1
        else:
            breakdown.cold += 1

    heatmap, _ = _heatmap_points(db, 30)

    return StatsOverview(
        periods=periods,
        daily=_daily_metrics(db),
        heatmap=heatmap,
        requests=breakdown,
        services=len(AdminSettingCRUD.get_all(db)),
        generated_at=now,
    )


@router.get(
    "/heatmap",
    response_model=HeatmapResponse,
    summary="Координаты курсора для heatmap (JWT)",
)
def stats_heatmap(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> HeatmapResponse:
    """Возвращает точки курсора за период (не более 2000 штук)."""
    if days < 1 or days > 365:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Параметр days должен быть от 1 до 365.",
        )
    points, total = _heatmap_points(db, days)
    logger.info("Heatmap requested: days=%s total=%s returned=%s", days, total, len(points))
    return HeatmapResponse(days=days, total_points=total, points=points)

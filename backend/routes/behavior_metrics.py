"""Роутер поведенческих метрик: список, создание и удаление."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from models.application import ApplicationCRUD
from models.behavior_metric import BehaviorMetricCRUD
from schemas.behavior_metric import BehaviorMetricCreate, BehaviorMetricRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/behavior-metrics", tags=["Поведенческие метрики"])


@router.get(
    "",
    response_model=list[BehaviorMetricRead],
    include_in_schema=False,
)
@router.get(
    "/",
    response_model=list[BehaviorMetricRead],
    summary="Список поведенческих метрик",
)
def list_behavior_metrics(db: Session = Depends(get_db)) -> list[BehaviorMetricRead]:
    """Возвращает поведенческие метрики по всем заявкам."""
    metrics = BehaviorMetricCRUD.get_all(db)
    return [BehaviorMetricRead.model_validate(item) for item in metrics]


@router.post(
    "",
    response_model=BehaviorMetricRead,
    include_in_schema=False,
)
@router.post(
    "/",
    response_model=BehaviorMetricRead,
    summary="Создать поведенческие метрики",
)
def create_behavior_metric(
    payload: BehaviorMetricCreate,
    db: Session = Depends(get_db),
) -> BehaviorMetricRead:
    """Сохраняет метрики поведения для конкретной заявки (связь 1:1)."""
    application = ApplicationCRUD.get(db, payload.application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена",
        )

    existing = BehaviorMetricCRUD.get_by_application(db, payload.application_id)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Метрики для этой заявки уже сохранены",
        )

    try:
        metric = BehaviorMetricCRUD.create(db, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not create behavior metric: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Метрики для этой заявки уже сохранены",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while creating behavior metric")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось сохранить поведенческие метрики",
        ) from exc

    logger.info(
        "Behavior metric created: id=%s application_id=%s",
        metric.id,
        metric.application_id,
    )
    return BehaviorMetricRead.model_validate(metric)


@router.delete(
    "/{metric_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить поведенческие метрики",
)
def delete_behavior_metric(
    metric_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Удаляет запись метрик, не затрагивая саму заявку."""
    metric = BehaviorMetricCRUD.get(db, metric_id)
    if metric is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Поведенческие метрики не найдены",
        )

    try:
        BehaviorMetricCRUD.delete(db, metric)
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while deleting behavior metric")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось удалить поведенческие метрики",
        ) from exc

    logger.info("Behavior metric deleted: id=%s", metric_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

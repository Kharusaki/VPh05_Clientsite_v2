"""Роутер поведенческих метрик: публичная запись и защищённое чтение."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_admin
from models.admin import Admin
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
    summary="Список поведенческих метрик (JWT)",
)
def list_behavior_metrics(
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[BehaviorMetricRead]:
    """Возвращает метрики всех сессий и заявок."""
    metrics = BehaviorMetricCRUD.get_all(db)
    logger.info("Admin %s listed %s behavior metrics", admin.username, len(metrics))
    return [BehaviorMetricRead.model_validate(item) for item in metrics]


@router.post(
    "",
    response_model=BehaviorMetricRead,
    include_in_schema=False,
)
@router.post(
    "/",
    response_model=BehaviorMetricRead,
    summary="Сохранить метрики сессии",
)
def save_behavior_metric(
    payload: BehaviorMetricCreate,
    db: Session = Depends(get_db),
) -> BehaviorMetricRead:
    """Создаёт или обновляет метрики сессии.

    Фронтенд отправляет данные периодически и при уходе со страницы.
    Повторная отправка с тем же session_id обновляет запись. После отправки
    заявки тот же вызов передаёт application_id и связывает метрики 1:1.
    """
    application = None
    if payload.application_id is not None:
        application = ApplicationCRUD.get(db, payload.application_id)
        if application is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Заявка не найдена",
            )

    existing = BehaviorMetricCRUD.get_by_session(db, payload.session_id)

    if application is not None:
        linked = BehaviorMetricCRUD.get_by_application(db, application.id)
        if linked is not None and (existing is None or linked.id != existing.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Метрики для этой заявки уже сохранены другой сессией",
            )

    if existing is not None:
        if (
            payload.application_id is not None
            and existing.application_id not in (None, payload.application_id)
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Сессия уже связана с другой заявкой",
            )

    try:
        if existing is None:
            metric = BehaviorMetricCRUD.create(db, payload)
        else:
            metric = BehaviorMetricCRUD.update(db, existing, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not save behavior metric: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось сохранить метрики: конфликт session_id",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while saving behavior metric")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось сохранить поведенческие метрики",
        ) from exc

    logger.info(
        "Behavior metric saved: id=%s session=%s application_id=%s",
        metric.id,
        metric.session_id,
        metric.application_id,
    )
    return BehaviorMetricRead.model_validate(metric)


@router.delete(
    "/{metric_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить поведенческие метрики (JWT)",
)
def delete_behavior_metric(
    metric_id: int,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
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

    logger.info("Behavior metric deleted: id=%s admin=%s", metric_id, admin.username)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

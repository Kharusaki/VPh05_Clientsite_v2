"""Роутер заявок на услуги: публичное создание и защищённый просмотр."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from core.lead_score import score_application
from core.security import get_current_admin
from core.test_data import clear_test_data, seed_test_data
from models.admin import Admin
from models.admin_setting import AdminSettingCRUD
from models.application import Application, ApplicationCRUD
from schemas.application import (
    ApplicationAdminRead,
    ApplicationCreate,
    ApplicationRead,
)
from schemas.behavior_metric import BehaviorMetricRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/service-requests", tags=["Заявки на услуги"])


def _to_admin_read(application: Application) -> ApplicationAdminRead:
    """Дополняет заявку названием услуги, баллом и метриками."""
    lead = score_application(application)
    metric = application.behavior_metric
    base = ApplicationRead.model_validate(application)
    return ApplicationAdminRead(
        **base.model_dump(),
        service_name=application.service.service_name,
        lead_score=lead.score,
        lead_temperature=lead.temperature,
        lead_reasons=lead.reasons,
        behavior_metric=(
            BehaviorMetricRead.model_validate(metric) if metric is not None else None
        ),
    )


@router.get(
    "",
    response_model=list[ApplicationAdminRead],
    include_in_schema=False,
)
@router.get(
    "/",
    response_model=list[ApplicationAdminRead],
    summary="Список заявок с температурой лида (JWT)",
)
def list_service_requests(
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[ApplicationAdminRead]:
    """Возвращает заявки, отсортированные по убыванию приоритета."""
    applications = ApplicationCRUD.get_all(db)
    enriched = [_to_admin_read(item) for item in applications]
    enriched.sort(key=lambda item: (item.lead_score, item.created_at), reverse=True)
    logger.info("Admin %s listed %s service requests", admin.username, len(enriched))
    return enriched


@router.post(
    "",
    response_model=ApplicationRead,
    include_in_schema=False,
)
@router.post(
    "/",
    response_model=ApplicationRead,
    summary="Создать заявку на услугу",
)
def create_service_request(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
) -> ApplicationRead:
    """Публично сохраняет заявку клиента и возвращает её с присвоенным id."""
    service = AdminSettingCRUD.get(db, payload.service_id)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Тип услуги не найден. Сначала создайте тип услуги "
                "через POST /service-types/."
            ),
        )

    try:
        application = ApplicationCRUD.create(db, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not create service request: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось сохранить заявку: проверьте выбранный тип услуги",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while creating service request")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось сохранить заявку",
        ) from exc

    logger.info(
        "Service request created: id=%s service_id=%s client=%s",
        application.id,
        application.service_id,
        application.client_name,
    )
    return ApplicationRead.model_validate(application)


@router.post(
    "/test-data",
    summary="Создать тестовые заявки (JWT)",
)
def seed_test_requests(
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict:
    """Создаёт 10 тестовых заявок (4 горячих, 3 тёплых, 3 холодных)."""
    try:
        result = seed_test_data(db)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while seeding test data")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось создать тестовые данные",
        ) from exc

    logger.info("Admin %s seeded test data: %s", admin.username, result)
    return {"status": "ok", **result}


@router.delete(
    "/test-data",
    summary="Удалить тестовые заявки (JWT)",
)
def clear_test_requests(
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict:
    """Удаляет только заявки, помеченные как тестовые."""
    try:
        result = clear_test_data(db)
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while clearing test data")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось удалить тестовые данные",
        ) from exc

    logger.info("Admin %s cleared test data: %s", admin.username, result)
    return {"status": "ok", **result}


@router.get(
    "/{request_id}",
    response_model=ApplicationAdminRead,
    summary="Заявка с метриками (JWT)",
)
def get_service_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> ApplicationAdminRead:
    """Возвращает детальную карточку одной заявки."""
    application = ApplicationCRUD.get(db, request_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена",
        )
    logger.info("Admin %s viewed request id=%s", admin.username, request_id)
    return _to_admin_read(application)


@router.delete(
    "/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить заявку на услугу (JWT)",
)
def delete_service_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> Response:
    """Удаляет заявку вместе со связанными поведенческими метриками (1:1)."""
    application = ApplicationCRUD.get(db, request_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена",
        )

    try:
        ApplicationCRUD.delete(db, application)
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while deleting service request")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось удалить заявку",
        ) from exc

    logger.info(
        "Service request deleted: id=%s admin=%s",
        request_id,
        admin.username,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def build_legacy_router() -> APIRouter:
    """Скрытые старые адреса /applications для обратной совместимости."""
    legacy = APIRouter(prefix="/applications", include_in_schema=False)
    for path in ("", "/"):
        legacy.add_api_route(
            path,
            list_service_requests,
            methods=["GET"],
            response_model=list[ApplicationAdminRead],
            include_in_schema=False,
        )
        legacy.add_api_route(
            path,
            create_service_request,
            methods=["POST"],
            response_model=ApplicationRead,
            include_in_schema=False,
        )
    legacy.add_api_route(
        "/{request_id}",
        get_service_request,
        methods=["GET"],
        response_model=ApplicationAdminRead,
        include_in_schema=False,
    )
    legacy.add_api_route(
        "/{request_id}",
        delete_service_request,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        include_in_schema=False,
    )
    return legacy


legacy_router = build_legacy_router()

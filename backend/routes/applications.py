"""Роутер заявок на услуги: список, создание и удаление."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from models.admin_setting import AdminSettingCRUD
from models.application import ApplicationCRUD
from schemas.application import ApplicationCreate, ApplicationRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/service-requests", tags=["Заявки на услуги"])


@router.get(
    "",
    response_model=list[ApplicationRead],
    include_in_schema=False,
)
@router.get(
    "/",
    response_model=list[ApplicationRead],
    summary="Список заявок на услуги",
)
def list_service_requests(db: Session = Depends(get_db)) -> list[ApplicationRead]:
    """Возвращает заявки на услуги, новые — первыми."""
    applications = ApplicationCRUD.get_all(db)
    return [ApplicationRead.model_validate(item) for item in applications]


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
    """Сохраняет заявку клиента и возвращает её с присвоенным id."""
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


@router.delete(
    "/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить заявку на услугу",
)
def delete_service_request(
    request_id: int,
    db: Session = Depends(get_db),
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

    logger.info("Service request deleted: id=%s", request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def build_legacy_router() -> APIRouter:
    """Скрытые старые адреса /applications для обратной совместимости."""
    legacy = APIRouter(prefix="/applications", include_in_schema=False)
    for path in ("", "/"):
        legacy.add_api_route(
            path,
            list_service_requests,
            methods=["GET"],
            response_model=list[ApplicationRead],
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
        delete_service_request,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        include_in_schema=False,
    )
    return legacy


legacy_router = build_legacy_router()

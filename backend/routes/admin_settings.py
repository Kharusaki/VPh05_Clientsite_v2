"""Роутер типов услуг: список, создание и удаление."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from models.admin_setting import AdminSettingCRUD
from models.application import ApplicationCRUD
from schemas.admin_setting import AdminSettingCreate, AdminSettingRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/service-types", tags=["Типы услуг"])


@router.get(
    "",
    response_model=list[AdminSettingRead],
    include_in_schema=False,
)
@router.get(
    "/",
    response_model=list[AdminSettingRead],
    summary="Список типов услуг",
)
def list_service_types(db: Session = Depends(get_db)) -> list[AdminSettingRead]:
    """Возвращает все типы услуг для выпадающего списка на сайте."""
    settings = AdminSettingCRUD.get_all(db)
    return [AdminSettingRead.model_validate(item) for item in settings]


@router.post(
    "",
    response_model=AdminSettingRead,
    include_in_schema=False,
)
@router.post(
    "/",
    response_model=AdminSettingRead,
    summary="Создать тип услуги",
)
def create_service_type(
    payload: AdminSettingCreate,
    db: Session = Depends(get_db),
) -> AdminSettingRead:
    """Создаёт тип услуги. Используется при первичном наполнении каталога."""
    try:
        setting = AdminSettingCRUD.create(db, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not create service type: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Тип услуги с таким названием уже существует",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while creating service type")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось создать тип услуги",
        ) from exc

    logger.info("Service type created: id=%s name=%s", setting.id, setting.service_name)
    return AdminSettingRead.model_validate(setting)


@router.delete(
    "/{service_type_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить тип услуги",
)
def delete_service_type(
    service_type_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Удаляет тип услуги, если по нему ещё нет заявок."""
    setting = AdminSettingCRUD.get(db, service_type_id)
    if setting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Тип услуги не найден",
        )

    if ApplicationCRUD.count_by_service(db, service_type_id) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Нельзя удалить тип услуги: по нему уже есть заявки. "
                "Удалите заявки или оставьте тип услуги в каталоге."
            ),
        )

    try:
        AdminSettingCRUD.delete(db, setting)
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while deleting service type")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось удалить тип услуги",
        ) from exc

    logger.info("Service type deleted: id=%s", service_type_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def build_legacy_router() -> APIRouter:
    """Скрытые старые адреса /admin-settings для обратной совместимости."""
    legacy = APIRouter(prefix="/admin-settings", include_in_schema=False)
    for path in ("", "/"):
        legacy.add_api_route(
            path,
            list_service_types,
            methods=["GET"],
            response_model=list[AdminSettingRead],
            include_in_schema=False,
        )
        legacy.add_api_route(
            path,
            create_service_type,
            methods=["POST"],
            response_model=AdminSettingRead,
            include_in_schema=False,
        )
    legacy.add_api_route(
        "/{service_type_id}",
        delete_service_type,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        include_in_schema=False,
    )
    return legacy


legacy_router = build_legacy_router()

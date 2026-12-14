"""Роутер типов услуг: публичный список и защищённый CRUD."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_admin
from models.admin import Admin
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
    """Публичный список типов услуг для выпадающего списка на сайте."""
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
    summary="Создать тип услуги (JWT)",
)
def create_service_type(
    payload: AdminSettingCreate,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> AdminSettingRead:
    """Создаёт тип услуги. Требует Bearer-токен администратора."""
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

    logger.info(
        "Service type created: id=%s name=%s admin=%s",
        setting.id,
        setting.service_name,
        admin.username,
    )
    return AdminSettingRead.model_validate(setting)


@router.put(
    "/{service_type_id}",
    response_model=AdminSettingRead,
    summary="Обновить тип услуги (JWT)",
)
def update_service_type(
    service_type_id: int,
    payload: AdminSettingCreate,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> AdminSettingRead:
    """Меняет название и бюджетный диапазон типа услуги."""
    setting = AdminSettingCRUD.get(db, service_type_id)
    if setting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Тип услуги не найден",
        )

    try:
        setting = AdminSettingCRUD.update(db, setting, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not update service type: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Тип услуги с таким названием уже существует",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while updating service type")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось обновить тип услуги",
        ) from exc

    logger.info(
        "Service type updated: id=%s admin=%s",
        service_type_id,
        admin.username,
    )
    return AdminSettingRead.model_validate(setting)


@router.delete(
    "/{service_type_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить тип услуги (JWT)",
)
def delete_service_type(
    service_type_id: int,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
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

    logger.info("Service type deleted: id=%s admin=%s", service_type_id, admin.username)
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
        update_service_type,
        methods=["PUT"],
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

"""Роутер админ-настроек: список услуг и создание новой услуги."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from models.admin_setting import AdminSettingCRUD
from schemas.admin_setting import AdminSettingCreate, AdminSettingRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin-settings", tags=["admin-settings"])


@router.get("", response_model=list[AdminSettingRead], include_in_schema=False)
@router.get("/", response_model=list[AdminSettingRead])
def list_admin_settings(db: Session = Depends(get_db)) -> list[AdminSettingRead]:
    """Возвращает полный список услуг для выпадающего списка на сайте."""
    settings = AdminSettingCRUD.get_all(db)
    return [AdminSettingRead.model_validate(item) for item in settings]


@router.post("", response_model=AdminSettingRead, include_in_schema=False)
@router.post("/", response_model=AdminSettingRead)
def create_admin_setting(
    payload: AdminSettingCreate,
    db: Session = Depends(get_db),
) -> AdminSettingRead:
    """Создаёт услугу. Используется в Swagger при первичном наполнении."""
    try:
        setting = AdminSettingCRUD.create(db, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not create admin setting: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Услуга с таким названием уже существует",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while creating admin setting")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось создать услугу",
        ) from exc

    logger.info("Admin setting created: id=%s name=%s", setting.id, setting.service_name)
    return AdminSettingRead.model_validate(setting)

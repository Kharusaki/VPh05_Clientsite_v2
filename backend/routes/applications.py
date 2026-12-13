"""Роутер клиентских заявок."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.database import get_db
from models.admin_setting import AdminSettingCRUD
from models.application import ApplicationCRUD
from schemas.application import ApplicationCreate, ApplicationRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationRead], include_in_schema=False)
@router.get("/", response_model=list[ApplicationRead])
def list_applications(db: Session = Depends(get_db)) -> list[ApplicationRead]:
    """Возвращает список заявок, новые — первыми."""
    applications = ApplicationCRUD.get_all(db)
    return [ApplicationRead.model_validate(item) for item in applications]


@router.post("", response_model=ApplicationRead, include_in_schema=False)
@router.post("/", response_model=ApplicationRead)
def create_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
) -> ApplicationRead:
    """Сохраняет заявку клиента и возвращает её с присвоенным id."""
    service = AdminSettingCRUD.get(db, payload.service_id)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Выбранная услуга не найдена",
        )

    try:
        application = ApplicationCRUD.create(db, payload)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Could not create application: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось сохранить заявку: проверьте выбранную услугу",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error while creating application")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось сохранить заявку",
        ) from exc

    logger.info(
        "Application created: id=%s service_id=%s name=%s %s",
        application.id,
        application.service_id,
        application.first_name,
        application.last_name,
    )
    return ApplicationRead.model_validate(application)

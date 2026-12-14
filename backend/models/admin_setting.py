"""Модель и CRUD для услуг и админ-настроек.

SQL для создания таблицы:

CREATE TABLE admin_settings (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(255) NOT NULL UNIQUE,
    budget_min INTEGER NOT NULL CHECK (budget_min >= 0),
    budget_max INTEGER NOT NULL CHECK (budget_max >= budget_min),
    budget_range VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from core.database import Base
from schemas.admin_setting import AdminSettingCreate


def format_budget_range(budget_min: int, budget_max: int) -> str:
    """Формирует читаемую подпись диапазона бюджета."""
    return (
        f"{budget_min:,}".replace(",", " ")
        + " – "
        + f"{budget_max:,}".replace(",", " ")
        + " ₽"
    )


class AdminSetting(Base):
    """Услуга и связанный с ней диапазон бюджета."""

    __tablename__ = "admin_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    budget_min: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_max: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_range: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="service",
    )


class AdminSettingCRUD:
    """Операции чтения и создания админ-настроек."""

    @staticmethod
    def get_all(db: Session) -> Sequence[AdminSetting]:
        statement = select(AdminSetting).order_by(AdminSetting.service_name.asc())
        return db.execute(statement).scalars().all()

    @staticmethod
    def get(db: Session, setting_id: int) -> AdminSetting | None:
        return db.get(AdminSetting, setting_id)

    @staticmethod
    def create(db: Session, payload: AdminSettingCreate) -> AdminSetting:
        values = payload.model_dump()
        values["budget_range"] = (
            values["budget_range"]
            or format_budget_range(payload.budget_min, payload.budget_max)
        )
        setting = AdminSetting(**values)
        db.add(setting)
        db.commit()
        db.refresh(setting)
        return setting

    @staticmethod
    def update(
        db: Session,
        setting: AdminSetting,
        payload: AdminSettingCreate,
    ) -> AdminSetting:
        values = payload.model_dump()
        values["budget_range"] = (
            values["budget_range"]
            or format_budget_range(payload.budget_min, payload.budget_max)
        )
        for field, value in values.items():
            setattr(setting, field, value)
        db.add(setting)
        db.commit()
        db.refresh(setting)
        return setting

    @staticmethod
    def delete(db: Session, setting: AdminSetting) -> None:
        db.delete(setting)
        db.commit()

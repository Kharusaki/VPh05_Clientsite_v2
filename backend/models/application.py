"""Модель и CRUD для заявок на услуги.

SQL для создания таблицы:

CREATE TABLE applications (
    id SERIAL PRIMARY KEY,
    client_name VARCHAR(150) NOT NULL,
    contact VARCHAR(255) NOT NULL,
    budget VARCHAR(100) NOT NULL,
    comment TEXT,
    urgency VARCHAR(20) NOT NULL DEFAULT 'normal'
        CHECK (urgency IN ('high', 'normal', 'low')),
    service_id INTEGER NOT NULL REFERENCES admin_settings(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from core.database import Base
from schemas.application import ApplicationCreate


class Application(Base):
    """Заявка клиента на выбранный тип услуги."""

    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "urgency IN ('high', 'normal', 'low')",
            name="ck_applications_urgency",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact: Mapped[str] = mapped_column(String(255), nullable=False)
    budget: Mapped[str] = mapped_column(String(100), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    urgency: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="normal",
        server_default="normal",
    )

    service_id: Mapped[int] = mapped_column(
        ForeignKey("admin_settings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    service: Mapped["AdminSetting"] = relationship(back_populates="applications")
    behavior_metric: Mapped["BehaviorMetric | None"] = relationship(
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ApplicationCRUD:
    """Операции чтения, создания и удаления заявок."""

    @staticmethod
    def get_all(db: Session) -> Sequence[Application]:
        statement = select(Application).order_by(Application.created_at.desc())
        return db.execute(statement).scalars().all()

    @staticmethod
    def get(db: Session, application_id: int) -> Application | None:
        return db.get(Application, application_id)

    @staticmethod
    def count_by_service(db: Session, service_id: int) -> int:
        statement = select(func.count()).select_from(Application).where(
            Application.service_id == service_id
        )
        return int(db.execute(statement).scalar_one())

    @staticmethod
    def create(db: Session, payload: ApplicationCreate) -> Application:
        application = Application(**payload.model_dump())
        db.add(application)
        db.commit()
        db.refresh(application)
        return application

    @staticmethod
    def delete(db: Session, application: Application) -> None:
        db.delete(application)
        db.commit()

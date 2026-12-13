"""Модель и CRUD для клиентских заявок.

SQL для создания таблицы:

CREATE TABLE applications (
    id SERIAL PRIMARY KEY,
    last_name VARCHAR(100) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    middle_name VARCHAR(100),
    niche VARCHAR(255) NOT NULL,
    company_size VARCHAR(100) NOT NULL,
    task_volume VARCHAR(100) NOT NULL,
    client_role VARCHAR(100) NOT NULL,
    business_size VARCHAR(100) NOT NULL,
    need_volume VARCHAR(100) NOT NULL,
    deadline VARCHAR(100) NOT NULL,
    task_type VARCHAR(100) NOT NULL,
    product_interest VARCHAR(255) NOT NULL,
    budget VARCHAR(100) NOT NULL,
    preferred_contact_method VARCHAR(255) NOT NULL,
    preferred_contact_time VARCHAR(100) NOT NULL,
    comments TEXT,
    service_id INTEGER NOT NULL REFERENCES admin_settings(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from core.database import Base
from schemas.application import ApplicationCreate


class Application(Base):
    """Заявка клиента, связанная с выбранной услугой."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(100), nullable=True)

    niche: Mapped[str] = mapped_column(String(255), nullable=False)
    company_size: Mapped[str] = mapped_column(String(100), nullable=False)
    task_volume: Mapped[str] = mapped_column(String(100), nullable=False)
    client_role: Mapped[str] = mapped_column(String(100), nullable=False)
    business_size: Mapped[str] = mapped_column(String(100), nullable=False)
    need_volume: Mapped[str] = mapped_column(String(100), nullable=False)
    deadline: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(100), nullable=False)
    product_interest: Mapped[str] = mapped_column(String(255), nullable=False)

    budget: Mapped[str] = mapped_column(String(100), nullable=False)
    preferred_contact_method: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_contact_time: Mapped[str] = mapped_column(String(100), nullable=False)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)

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
    """Операции чтения и создания заявок."""

    @staticmethod
    def get_all(db: Session) -> Sequence[Application]:
        statement = select(Application).order_by(Application.created_at.desc())
        return db.execute(statement).scalars().all()

    @staticmethod
    def get(db: Session, application_id: int) -> Application | None:
        return db.get(Application, application_id)

    @staticmethod
    def create(db: Session, payload: ApplicationCreate) -> Application:
        application = Application(**payload.model_dump())
        db.add(application)
        db.commit()
        db.refresh(application)
        return application

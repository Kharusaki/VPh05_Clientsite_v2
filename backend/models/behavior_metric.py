"""Модель и CRUD поведенческих метрик.

SQL для создания таблицы:

CREATE TABLE behavior_metrics (
    id SERIAL PRIMARY KEY,
    application_id INTEGER NOT NULL UNIQUE
        REFERENCES applications(id) ON DELETE CASCADE,
    time_on_page DOUBLE PRECISION NOT NULL DEFAULT 0,
    button_clicks INTEGER NOT NULL DEFAULT 0,
    cursor_positions JSONB,
    return_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from core.database import Base
from schemas.behavior_metric import BehaviorMetricCreate


class BehaviorMetric(Base):
    """Поведение клиента на странице, связанное 1:1 с заявкой."""

    __tablename__ = "behavior_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    time_on_page: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    button_clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cursor_positions: Mapped[list[dict]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=list,
    )
    return_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    application: Mapped["Application"] = relationship(
        back_populates="behavior_metric",
    )


class BehaviorMetricCRUD:
    """Операции чтения и создания поведенческих метрик."""

    @staticmethod
    def get_all(db: Session) -> Sequence[BehaviorMetric]:
        statement = select(BehaviorMetric).order_by(BehaviorMetric.created_at.desc())
        return db.execute(statement).scalars().all()

    @staticmethod
    def get(db: Session, metric_id: int) -> BehaviorMetric | None:
        return db.get(BehaviorMetric, metric_id)

    @staticmethod
    def get_by_application(
        db: Session,
        application_id: int,
    ) -> BehaviorMetric | None:
        statement = select(BehaviorMetric).where(
            BehaviorMetric.application_id == application_id
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def create(db: Session, payload: BehaviorMetricCreate) -> BehaviorMetric:
        metric = BehaviorMetric(**payload.model_dump())
        db.add(metric)
        db.commit()
        db.refresh(metric)
        return metric

    @staticmethod
    def delete(db: Session, metric: BehaviorMetric) -> None:
        db.delete(metric)
        db.commit()

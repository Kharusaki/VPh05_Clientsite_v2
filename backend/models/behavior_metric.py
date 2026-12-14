"""Модель и CRUD поведенческих метрик.

SQL для создания таблицы:

CREATE TABLE behavior_metrics (
    id SERIAL PRIMARY KEY,
    application_id INTEGER UNIQUE
        REFERENCES applications(id) ON DELETE CASCADE,
    session_id VARCHAR(64) UNIQUE,
    time_on_page DOUBLE PRECISION NOT NULL DEFAULT 0,
    button_clicks INTEGER NOT NULL DEFAULT 0,
    click_targets JSONB NOT NULL DEFAULT '[]'::jsonb,
    cursor_positions JSONB NOT NULL DEFAULT '[]'::jsonb,
    return_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

Связь с заявкой остаётся 1:1, когда application_id заполнен. Записи без
заявки описывают обычные сессии посетителей и нужны для статистики/heatmap.
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from core.database import Base
from schemas.behavior_metric import BehaviorMetricCreate


class BehaviorMetric(Base):
    """Поведение клиента на странице: метрики сессии или заявки."""

    __tablename__ = "behavior_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
        index=True,
    )
    session_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        unique=True,
        index=True,
    )
    time_on_page: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    button_clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    click_targets: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=list,
    )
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    application: Mapped["Application | None"] = relationship(
        back_populates="behavior_metric",
    )


class BehaviorMetricCRUD:
    """Операции чтения, создания и обновления поведенческих метрик."""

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
    def get_by_session(db: Session, session_id: str) -> BehaviorMetric | None:
        statement = select(BehaviorMetric).where(
            BehaviorMetric.session_id == session_id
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
    def update(
        db: Session,
        metric: BehaviorMetric,
        payload: BehaviorMetricCreate,
    ) -> BehaviorMetric:
        values = payload.model_dump()
        metric.time_on_page = values["time_on_page"]
        metric.button_clicks = values["button_clicks"]
        metric.click_targets = values["click_targets"]
        metric.cursor_positions = values["cursor_positions"]
        metric.return_count = values["return_count"]
        if values["application_id"] is not None:
            metric.application_id = values["application_id"]
        db.add(metric)
        db.commit()
        db.refresh(metric)
        return metric

    @staticmethod
    def delete(db: Session, metric: BehaviorMetric) -> None:
        db.delete(metric)
        db.commit()

"""Подключение к PostgreSQL и управление сессиями SQLAlchemy."""

import logging
import os
import time
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://app_user:app_password@localhost:5432/applications_db",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей проекта."""


def get_db() -> Generator[Session, None, None]:
    """Выдаёт сессию БД на время HTTP-запроса и закрывает её после ответа."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Создаёт таблицы, если их ещё нет, и ждёт готовности PostgreSQL."""
    # Импорт регистрирует модели в metadata до вызова create_all.
    from models import AdminSetting, Application, BehaviorMetric  # noqa: F401

    attempts = int(os.getenv("DB_INIT_ATTEMPTS", "15"))
    delay = float(os.getenv("DB_INIT_DELAY", "2"))
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            logger.info("Database schema is ready")
            return
        except Exception as error:  # noqa: BLE001
            last_error = error
            logger.warning(
                "Database is not ready (attempt %s/%s): %s",
                attempt,
                attempts,
                error,
            )
            time.sleep(delay)

    raise RuntimeError(
        f"Database is unavailable after {attempts} attempts"
    ) from last_error

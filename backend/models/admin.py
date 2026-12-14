"""Модель и CRUD администраторов.

SQL для создания таблицы:

CREATE TABLE admins (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.database import Base


class Admin(Base):
    """Администратор панели управления с хешем пароля."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class AdminCRUD:
    """Операции чтения и создания администраторов."""

    @staticmethod
    def count(db: Session) -> int:
        statement = select(func.count()).select_from(Admin)
        return int(db.execute(statement).scalar_one())

    @staticmethod
    def get(db: Session, admin_id: int) -> Admin | None:
        return db.get(Admin, admin_id)

    @staticmethod
    def get_by_username(db: Session, username: str) -> Admin | None:
        statement = select(Admin).where(Admin.username == username)
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_all(db: Session) -> Sequence[Admin]:
        statement = select(Admin).order_by(Admin.created_at.asc())
        return db.execute(statement).scalars().all()

    @staticmethod
    def create(db: Session, username: str, password_hash: str) -> Admin:
        admin = Admin(username=username, password_hash=password_hash)
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return admin

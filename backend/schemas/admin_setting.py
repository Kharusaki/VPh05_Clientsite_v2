"""Схемы для админ-настроек и услуг."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AdminSettingBase(BaseModel):
    """Общие поля услуги, доступной в форме заявки."""

    model_config = ConfigDict(str_strip_whitespace=True)

    service_name: str = Field(min_length=2, max_length=255)
    budget_min: int = Field(ge=0, le=1_000_000_000)
    budget_max: int = Field(ge=0, le=1_000_000_000)
    budget_range: str | None = Field(default=None, max_length=100)


class AdminSettingCreate(AdminSettingBase):
    """Данные для создания услуги через Swagger или админ-панель."""

    @model_validator(mode="after")
    def validate_budget_order(self) -> "AdminSettingCreate":
        if self.budget_max < self.budget_min:
            raise ValueError("budget_max не может быть меньше budget_min")
        return self


class AdminSettingRead(AdminSettingBase):
    """Услуга в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    budget_range: str
    created_at: datetime

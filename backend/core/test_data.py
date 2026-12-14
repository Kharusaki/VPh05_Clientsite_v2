"""Тестовые заявки для проверки скоринга лидов.

10 персон:
- 4 горячих (разные причины высокого балла)
- 3 тёплых
- 3 холодных

Маркер TEST_DATA_MARKER в комментарии позволяет удалить только тестовые записи.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from models.admin_setting import AdminSetting
from models.application import Application
from models.behavior_metric import BehaviorMetric

TEST_DATA_MARKER = "[ТЕСТОВЫЕ ДАННЫЕ]"


@dataclass(frozen=True)
class SeedLead:
    client_name: str
    contact: str
    budget: str
    urgency: str
    comment: str
    time_on_page: float | None = None
    button_clicks: int = 0
    click_targets: list[str] | None = None
    cursor_positions: list[dict] | None = None
    return_count: int = 0
    expected: str = ""  # hot/warm/cold, for documentation only


# Координаты - условные точки внутри типового экрана (для heatmap).
_HEAT = [
    {"x": 420, "y": 320, "t": 1000},
    {"x": 460, "y": 340, "t": 1400},
    {"x": 520, "y": 390, "t": 1800},
    {"x": 560, "y": 430, "t": 2200},
]
_WARM_HEAT = [
    {"x": 300, "y": 260, "t": 900},
    {"x": 340, "y": 300, "t": 1300},
    {"x": 360, "y": 520, "t": 1700},
]
_COLD_HEAT = [{"x": 180, "y": 220, "t": 700}]


TEST_LEADS: list[SeedLead] = [
    # --- 4 HOT (разные профили) ---
    SeedLead(
        client_name="Алексей Гордеев",
        contact="+7 (999) 100-20-30",
        budget="600 000 ₽",
        urgency="high",
        comment=(
            f"{TEST_DATA_MARKER} Срочный запуск проекта после смены собственника. "
            "Нужна стратегия и план на 90 дней."
        ),
        time_on_page=None,  # горячий за счёт срочности+бюджета+полноты, без метрик
        button_clicks=0,
        click_targets=[],
        cursor_positions=[],
        return_count=0,
        expected="hot",
    ),
    SeedLead(
        client_name="Марина Соколова",
        contact="marina.sokolova@example.com",
        budget="300 000 ₽",
        urgency="normal",
        comment=(
            f"{TEST_DATA_MARKER} Нужен аудит процессов и дорожная карта. "
            "Готовы обсуждать в ближайшие недели."
        ),
        time_on_page=150,
        button_clicks=9,
        click_targets=["submit-button", "service-id", "budget-amount", "contact", "comment"],
        cursor_positions=_HEAT * 3,
        return_count=2,
        expected="hot",
    ),
    SeedLead(
        client_name="Игорь Романов",
        contact="+79991234567",
        budget="120 000 ₽",
        urgency="high",
        comment=f"{TEST_DATA_MARKER} Короткий запрос по срочному проекту.",
        time_on_page=55,
        button_clicks=3,
        click_targets=["service-id", "budget-amount", "submit-button"],
        cursor_positions=_WARM_HEAT,
        return_count=1,
        expected="hot",
    ),
    SeedLead(
        client_name="Екатерина Белова",
        contact="ekaterina.belova@company.ru",
        budget="550 000 ₽",
        urgency="normal",
        comment=(
            f"{TEST_DATA_MARKER} Ищем партнёра для сопровождения трансформации. "
            "Бюджет согласован, важно качество."
        ),
        time_on_page=60,
        button_clicks=4,
        click_targets=["service-id", "budget-slider", "comment", "submit-button"],
        cursor_positions=_HEAT,
        return_count=0,
        expected="hot",
    ),
    # --- 3 WARM (разные профили) ---
    SeedLead(
        client_name="Дмитрий Крылов",
        contact="+7 912 555-44-33",
        budget="150 000 ₽",
        urgency="normal",
        comment=f"{TEST_DATA_MARKER} Интересует консультация по управлению.",
        time_on_page=50,
        button_clicks=2,
        click_targets=["service-id", "submit-button"],
        cursor_positions=_WARM_HEAT,
        return_count=0,
        expected="warm",
    ),
    SeedLead(
        client_name="Ольга Новикова",
        contact="olga.novikova@mail.example",
        budget="500 000 ₽",
        urgency="low",
        comment=f"{TEST_DATA_MARKER} Пока изучаем варианты и сравниваем подходы.",
        time_on_page=50,
        button_clicks=4,
        click_targets=["service-id", "budget-amount", "urgency", "submit-button"],
        cursor_positions=_WARM_HEAT,
        return_count=1,
        expected="warm",
    ),
    SeedLead(
        client_name="Павел Орлов",
        contact="+7 903 000-11-22",
        budget="20 000 ₽",
        urgency="high",
        comment=f"{TEST_DATA_MARKER} Нужно быстро, но бюджет ограничен.",
        time_on_page=None,
        button_clicks=0,
        click_targets=[],
        cursor_positions=[],
        return_count=0,
        expected="warm",
    ),
    # --- 3 COLD (разные профили) ---
    SeedLead(
        client_name="Анна Лебедева",
        contact="+7 900 111-22-33",
        budget="20 000 ₽",
        urgency="low",
        comment=f"{TEST_DATA_MARKER} Просто смотрю.",
        time_on_page=None,
        button_clicks=0,
        click_targets=[],
        cursor_positions=[],
        return_count=0,
        expected="cold",
    ),
    SeedLead(
        client_name="Сергей Виноградов",
        contact="sergey.v@example.com",
        budget="0 ₽",
        urgency="normal",
        comment=f"{TEST_DATA_MARKER} Бюджет пока не определён.",
        time_on_page=None,
        button_clicks=0,
        click_targets=[],
        cursor_positions=[],
        return_count=0,
        expected="cold",
    ),
    SeedLead(
        client_name="Наталья Морозова",
        contact="n.morozova@example.com",
        budget="80 000 ₽",
        urgency="low",
        comment=f"{TEST_DATA_MARKER} Посмотрела предложение.",
        time_on_page=5,
        button_clicks=1,
        click_targets=["service-id"],
        cursor_positions=_COLD_HEAT,
        return_count=0,
        expected="cold",
    ),
]


def _ensure_service_id(db: Session) -> int:
    service = db.query(AdminSetting).order_by(AdminSetting.id.asc()).first()
    if service is None:
        raise ValueError(
            "В каталоге нет ни одной услуги. Сначала создайте услугу в админ-панели."
        )
    return service.id


def is_test_application(application: Application) -> bool:
    comment = application.comment or ""
    return comment.startswith(TEST_DATA_MARKER)


def seed_test_data(db: Session) -> dict:
    """Создаёт 10 тестовых заявок с метриками. Возвращает сводку."""
    # Чтобы не плодить дубликаты при повторном нажатии.
    clear_test_data(db)

    service_id = _ensure_service_id(db)
    created_ids: list[int] = []

    for index, lead in enumerate(TEST_LEADS, start=1):
        application = Application(
            client_name=lead.client_name,
            contact=lead.contact,
            budget=lead.budget,
            comment=lead.comment,
            urgency=lead.urgency,
            service_id=service_id,
        )
        db.add(application)
        db.flush()  # получаем application.id

        has_metric = (
            lead.time_on_page is not None
            or lead.button_clicks > 0
            or lead.return_count > 0
            or bool(lead.cursor_positions)
        )
        if has_metric:
            metric = BehaviorMetric(
                application_id=application.id,
                session_id=f"test-seed-{index:02d}",
                time_on_page=float(lead.time_on_page or 0),
                button_clicks=int(lead.button_clicks),
                click_targets=list(lead.click_targets or []),
                cursor_positions=list(lead.cursor_positions or []),
                return_count=int(lead.return_count),
            )
            db.add(metric)

        created_ids.append(application.id)

    db.commit()
    return {
        "created": len(created_ids),
        "application_ids": created_ids,
        "marker": TEST_DATA_MARKER,
    }


def clear_test_data(db: Session) -> dict:
    """Удаляет только заявки с маркером тестовых данных."""
    candidates = (
        db.query(Application)
        .filter(Application.comment.like(f"{TEST_DATA_MARKER}%"))
        .all()
    )
    deleted_ids = [item.id for item in candidates]
    for item in candidates:
        db.delete(item)
    db.commit()
    return {"deleted": len(deleted_ids), "application_ids": deleted_ids}

"""Прозрачный расчёт «температуры» лида.

Итоговый балл складывается из четырёх блоков:

* срочность заявки — 0–45 баллов;
* бюджет — 0–25 баллов;
* активность на сайте (время, клики, возвраты) — 0–20 баллов;
* полнота контакта и комментария — 0–10 баллов.

Пороговые значения: 70+ — «горячий», 38+ — «тёплый», остальные — «холодный».
Каждый шаг возвращается в списке reasons, чтобы балл можно было объяснить.
"""

import re
from dataclasses import dataclass
from typing import Literal

from models.application import Application

LeadTemperature = Literal["hot", "warm", "cold"]

URGENCY_POINTS = {"high": 45, "normal": 25, "low": 10}
URGENCY_LABELS = {
    "high": "срочно",
    "normal": "в течение недели",
    "low": "не спешу",
}


@dataclass(frozen=True)
class LeadScore:
    """Результат оценки заявки."""

    score: int
    temperature: LeadTemperature
    reasons: list[str]


def parse_budget(value: str) -> int:
    """Достаёт числовой бюджет из строки вида «225 000 ₽»."""
    digits = re.sub(r"\D", "", value or "")
    return int(digits) if digits else 0


def _format_money(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " ₽"


def score_application(application: Application) -> LeadScore:
    """Считает балл и температуру заявки по понятным правилам."""
    score = 0
    reasons: list[str] = []

    urgency_points = URGENCY_POINTS.get(application.urgency, URGENCY_POINTS["normal"])
    urgency_label = URGENCY_LABELS.get(application.urgency, "в течение недели")
    score += urgency_points
    reasons.append(f"Срочность «{urgency_label}»: +{urgency_points}")

    budget = parse_budget(application.budget)
    if budget >= 500_000:
        budget_points = 25
    elif budget >= 250_000:
        budget_points = 18
    elif budget >= 100_000:
        budget_points = 10
    elif budget >= 50_000:
        budget_points = 6
    elif budget > 0:
        budget_points = 2
    else:
        budget_points = 0
    score += budget_points
    reasons.append(f"Бюджет {_format_money(budget)}: +{budget_points}")

    metric = application.behavior_metric
    if metric is None:
        activity_points = 0
        reasons.append("Поведение на сайте: нет метрик (+0)")
    else:
        time_points = (
            12
            if metric.time_on_page >= 120
            else 8
            if metric.time_on_page >= 45
            else 4
            if metric.time_on_page > 0
            else 0
        )
        click_points = (
            5
            if metric.button_clicks >= 8
            else 3
            if metric.button_clicks >= 3
            else 1
            if metric.button_clicks > 0
            else 0
        )
        return_points = 3 if metric.return_count >= 2 else 2 if metric.return_count >= 1 else 0
        activity_points = min(20, time_points + click_points + return_points)
        score += activity_points
        reasons.append(
            "Активность: "
            f"{metric.time_on_page:.0f} с, {metric.button_clicks} кликов, "
            f"возвратов {metric.return_count}: +{activity_points}"
        )

    completeness = 0
    contact = application.contact or ""
    digits = re.sub(r"\D", "", contact)
    has_email = "@" in contact and "." in contact.split("@")[-1]
    if has_email or len(digits) >= 10:
        completeness += 5
        reasons.append("Контакт заполнен полностью: +5")
    elif contact.strip():
        completeness += 2
        reasons.append("Контакт указан частично: +2")

    if application.comment and len(application.comment.strip()) >= 10:
        completeness += 5
        reasons.append("Есть содержательный комментарий: +5")

    score += completeness
    score = max(0, min(100, score))

    if score >= 70:
        temperature: LeadTemperature = "hot"
    elif score >= 38:
        temperature = "warm"
    else:
        temperature = "cold"

    return LeadScore(score=score, temperature=temperature, reasons=reasons)

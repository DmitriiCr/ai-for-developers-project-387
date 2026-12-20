"""Модель типа встречи, сгенерированная из контракта, держит ограничения полей.

Правила: docs/product-rules.md, «Типы встреч владельца» и «Рабочие часы, шаг сетки
и длительность». Модель — настоящая, из `app.generated`, то есть из `spec/main.tsp`.
"""

from typing import Any

import pytest
from pydantic import ValidationError

from app.generated.models import EventType

VALID: dict[str, Any] = {
    "id": "consultation",
    "title": "Консультация",
    "description": "Разберём ваш вопрос",
    "durationMinutes": 30,
}


def invalid_fields(**changes: Any) -> list[str]:
    """Поля, которые модель отклонила, когда в верных данных заменили `changes`."""
    with pytest.raises(ValidationError) as error:
        EventType.model_validate(VALID | changes)
    return [".".join(str(part) for part in item["loc"]) for item in error.value.errors()]


@pytest.mark.parametrize("minutes", [15, 30, 240])
def test_duration_from_15_to_240_multiple_of_15_is_accepted(minutes: int) -> None:
    event_type = EventType.model_validate(VALID | {"durationMinutes": minutes})

    assert event_type.durationMinutes == minutes


@pytest.mark.parametrize("minutes", [0, 14, 20, 255])
def test_duration_out_of_range_or_off_grid_is_rejected(minutes: int) -> None:
    assert invalid_fields(durationMinutes=minutes) == ["durationMinutes"]


@pytest.mark.parametrize(
    "event_type_id", ["a", "7", "a" * 64, "consultation", "short-call", "review-2", "a-b-c"]
)
def test_id_of_lowercase_words_joined_by_single_hyphen_is_accepted(event_type_id: str) -> None:
    event_type = EventType.model_validate(VALID | {"id": event_type_id})

    assert event_type.id == event_type_id


@pytest.mark.parametrize(
    "event_type_id",
    [
        "",
        "a" * 65,
        "Consultation",
        "short--call",
        "-call",
        "call-",
        "short_call",
        "short call",
        "консультация",
        "call\n",
    ],
)
def test_id_out_of_format_is_rejected(event_type_id: str) -> None:
    assert invalid_fields(id=event_type_id) == ["id"]


@pytest.mark.parametrize("title", ["К", "К" * 100, " Разбор проекта ", "  к"])
def test_title_with_visible_character_up_to_100_is_accepted(title: str) -> None:
    event_type = EventType.model_validate(VALID | {"title": title})

    assert event_type.title == title


@pytest.mark.parametrize("title", ["", "К" * 101, " ", " \t\n "])
def test_empty_blank_or_long_title_is_rejected(title: str) -> None:
    assert invalid_fields(title=title) == ["title"]


@pytest.mark.parametrize("description", ["", " ", "о" * 1000])
def test_description_up_to_1000_is_accepted(description: str) -> None:
    event_type = EventType.model_validate(VALID | {"description": description})

    assert event_type.description == description


def test_description_longer_than_1000_is_rejected() -> None:
    assert invalid_fields(description="о" * 1001) == ["description"]


def test_violations_in_several_fields_are_reported_together() -> None:
    assert invalid_fields(id="Bad Id", title="", description="о" * 1001, durationMinutes=20) == [
        "id",
        "title",
        "description",
        "durationMinutes",
    ]

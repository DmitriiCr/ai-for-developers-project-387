"""Модель запроса бронирования, сгенерированная из контракта, держит ограничения полей.

Правила: docs/product-rules.md, «Бронирование» и «Время и часовой пояс». Модель — настоящая,
из `app.generated`, то есть из `spec/main.tsp`.
"""

from typing import Any

import pytest
from pydantic import ValidationError

from app.generated.models import BookingRequest

VALID: dict[str, Any] = {
    "eventTypeId": "consultation",
    "start": "2026-12-11T07:00:00Z",
    "guestName": "Анна",
    "guestEmail": "anna@example.com",
}


def invalid_fields(**changes: Any) -> list[str]:
    """Поля, которые модель отклонила, когда в верных данных заменили `changes`."""
    with pytest.raises(ValidationError) as error:
        BookingRequest.model_validate(VALID | changes)
    return [".".join(str(part) for part in item["loc"]) for item in error.value.errors()]


@pytest.mark.parametrize("name", ["А", "А" * 100, " Анна ", "  а"])
def test_guest_name_with_visible_character_up_to_100_is_accepted(name: str) -> None:
    booking = BookingRequest.model_validate(VALID | {"guestName": name})

    assert booking.guestName == name


@pytest.mark.parametrize("name", ["", "А" * 101, " ", " \t\n "])
def test_empty_blank_or_long_guest_name_is_rejected(name: str) -> None:
    assert invalid_fields(guestName=name) == ["guestName"]


@pytest.mark.parametrize(
    "email",
    ["a@b.c", "anna@example.com", "anna.k+call@mail.example.ru", "a@b." + "c" * 250],
)
def test_guest_email_by_pattern_up_to_254_is_accepted(email: str) -> None:
    booking = BookingRequest.model_validate(VALID | {"guestEmail": email})

    assert booking.guestEmail == email


@pytest.mark.parametrize(
    "email",
    [
        "",
        "anna",
        "anna@example",
        "@example.com",
        "anna@.com",
        "anna@@example.com",
        "an na@example.com",
        "anna@example.com\n",
        "a@b." + "c" * 251,
    ],
)
def test_guest_email_out_of_pattern_or_long_is_rejected(email: str) -> None:
    assert invalid_fields(guestEmail=email) == ["guestEmail"]


@pytest.mark.parametrize("event_type_id", ["", "Consultation", "short--call"])
def test_event_type_id_out_of_format_is_rejected(event_type_id: str) -> None:
    assert invalid_fields(eventTypeId=event_type_id) == ["eventTypeId"]


def test_start_without_offset_is_rejected() -> None:
    assert invalid_fields(start="2026-12-11T10:00:00") == ["start"]


def test_topic_is_optional_with_500_char_limit_in_schema() -> None:
    schema = BookingRequest.model_json_schema()
    assert "topic" in schema["properties"]
    assert "topic" not in schema.get("required", [])
    assert schema["properties"]["topic"]["maxLength"] == 500

    booking = BookingRequest.model_validate(VALID)

    assert "topic" not in booking.model_dump(exclude_unset=True)


@pytest.mark.parametrize(
    ("raw_topic", "expected_topic"),
    [
        (" Тема\nвторая строка ", "Тема\nвторая строка"),
        ("", ""),
        (" \t\n ", ""),
        ("т" * 500, "т" * 500),
        (" \n\t" + "т" * 500 + "\n \t", "т" * 500),
    ],
    ids=["padded-lines", "empty", "whitespace", "exact-500", "500-with-long-edges"],
)
def test_topic_is_trimmed_before_length_check(raw_topic: str, expected_topic: str) -> None:
    booking = BookingRequest.model_validate(VALID | {"topic": raw_topic})

    assert booking.topic == expected_topic


@pytest.mark.parametrize("topic", ["а" * 501, " \n\t" + "а" * 501 + "\n \t"])
def test_topic_longer_than_500_after_trim_is_rejected(topic: str) -> None:
    assert invalid_fields(topic=topic) == ["topic"]


@pytest.mark.parametrize("topic", [None, 123, 12.5, True, ["тема"], {"text": "тема"}])
def test_non_string_topic_is_rejected(topic: object) -> None:
    assert invalid_fields(topic=topic) == ["topic"]

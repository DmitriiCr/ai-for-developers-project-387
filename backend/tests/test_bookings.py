"""Бронирование через API: docs/product-rules.md, «Бронирование», «Ошибки API».

Часы стоят на опорном моменте: четверг `2026-12-10`, 12:00 по Москве (`09:00Z`).
"""

from typing import Any
from uuid import UUID

import pytest

from tests.contract import ContractClient
from tests.test_api_errors import assert_api_error

CONSULTATION: dict[str, Any] = {
    "id": "consultation",
    "title": "Консультация",
    "description": "",
    "durationMinutes": 60,
}


@pytest.fixture
def consultation(client: ContractClient) -> str:
    response = client.post("/api/owner/event-types", json=CONSULTATION)
    assert response.status_code == 201
    return CONSULTATION["id"]


def booking(event_type_id: str, start: str, **changes: Any) -> dict[str, Any]:
    """Тело запроса бронирования с верными именем и email гостя."""
    return {
        "eventTypeId": event_type_id,
        "start": start,
        "guestName": "Анна",
        "guestEmail": "anna@example.com",
    } | changes


def test_booking_is_created_with_server_id_and_end(
    client: ContractClient, consultation: str
) -> None:
    # Пятница 10:00 по Москве; имя и email хранятся как пришли, без обрезки пробелов.
    response = client.post(
        "/api/bookings",
        json=booking(consultation, "2026-12-11T07:00:00Z", guestName=" Анна К. "),
    )

    assert response.status_code == 201
    body = response.json()
    assert UUID(body.pop("id")).version == 4
    assert body == {
        "eventTypeId": consultation,
        "start": "2026-12-11T07:00:00Z",
        "end": "2026-12-11T08:00:00Z",
        "guestName": " Анна К. ",
        "guestEmail": "anna@example.com",
    }


def test_bookings_get_distinct_ids(client: ContractClient, consultation: str) -> None:
    first = client.post("/api/bookings", json=booking(consultation, "2026-12-11T07:00:00Z"))
    second = client.post("/api/bookings", json=booking(consultation, "2026-12-14T07:00:00Z"))

    assert first.json()["id"] != second.json()["id"]


@pytest.mark.parametrize(
    "start", ["2026-12-11T10:00:00+03:00", "2026-12-11T07:00:00Z", "2026-12-11T07:00:00.000Z"]
)
def test_start_with_any_offset_is_the_same_utc_start(
    client: ContractClient, consultation: str, start: str
) -> None:
    response = client.post("/api/bookings", json=booking(consultation, start))

    assert response.status_code == 201
    assert response.json()["start"] == "2026-12-11T07:00:00Z"
    assert response.json()["end"] == "2026-12-11T08:00:00Z"


@pytest.mark.parametrize(
    ("start", "code"),
    [
        ("2026-12-24T06:00:00Z", "outside_booking_window"),  # день за окном
        ("2026-12-10T09:00:00Z", "start_in_past"),  # ровно сейчас
        ("2026-12-11T07:07:00Z", "start_off_grid"),  # 10:07
        ("2026-12-11T07:15:00.500Z", "start_off_grid"),  # доли секунды не обрезаются
        ("2026-12-12T07:00:00Z", "outside_working_hours"),  # суббота 10:00
        ("2026-12-11T14:15:00Z", "outside_working_hours"),  # 17:15 на 60 минут
    ],
)
def test_start_breaking_a_rule_is_rejected_with_its_code(
    client: ContractClient, consultation: str, start: str, code: str
) -> None:
    response = client.post("/api/bookings", json=booking(consultation, start))

    assert_api_error(response, 422, code)


def test_unknown_event_type_in_body_is_event_type_not_found(client: ContractClient) -> None:
    response = client.post("/api/bookings", json=booking("short-call", "2026-12-11T07:00:00Z"))

    assert_api_error(response, 422, "event_type_not_found")


@pytest.mark.parametrize(
    ("event_type_id", "start", "code"),
    [
        # Вчера 10:07: сначала окно, а не сетка.
        ("consultation", "2026-12-09T07:07:00Z", "outside_booking_window"),
        # Сегодня 08:00 при now = 12:00: сначала прошедший старт, а не рабочие часы.
        ("consultation", "2026-12-10T05:00:00Z", "start_in_past"),
        # Несуществующий тип встречи на день вне окна: сначала тип встречи.
        ("short-call", "2026-12-24T06:00:00Z", "event_type_not_found"),
    ],
)
def test_rules_are_checked_in_order(
    client: ContractClient, consultation: str, event_type_id: str, start: str, code: str
) -> None:
    response = client.post("/api/bookings", json=booking(event_type_id, start))

    assert_api_error(response, 422, code)


def test_schema_violations_are_reported_together(client: ContractClient, consultation: str) -> None:
    response = client.post(
        "/api/bookings",
        json=booking(consultation, "2026-12-11T10:00:00", guestName="", guestEmail="anna@example"),
    )

    assert_api_error(response, 422, "validation_error", ["start", "guestName", "guestEmail"])


@pytest.mark.parametrize(
    "start",
    [
        1797058800,  # unix-время числом, а не строка
        1797058800.0,
        "1797058800",  # unix-время строкой
        "2026-12-11 07:00:00Z",  # пробел вместо T
        "2026-12-11T07:00Z",  # без секунд
    ],
)
def test_start_not_rfc3339_string_is_validation_error(
    client: ContractClient, consultation: str, start: object
) -> None:
    body = booking(consultation, "2026-12-11T07:00:00Z") | {"start": start}
    response = client.post("/api/bookings", json=body)

    assert_api_error(response, 422, "validation_error", ["start"])
    assert client.get("/api/owner/bookings").json() == []

"""Тема разговора в API бронирования: docs/product-rules.md, «Бронирование»,
«Предстоящие встречи», «Ошибки API».

Часы стоят на опорном моменте: четверг `2026-12-10`, 12:00 по Москве (`09:00Z`).
Конфликтные слоты — на пятнице `2026-12-11`, время стартов в UTC.
"""

from datetime import datetime
from typing import Any

import pytest
from httpx2 import Response

from tests.clock import FakeClock
from tests.contract import ContractClient
from tests.test_api_errors import assert_api_error
from tests.test_bookings import booking

START = "2026-12-11T06:00:00Z"  # пятница 09:00 по Москве
EVENT_TYPES: dict[str, int] = {
    "consultation": 60,
    "quick-sync": 45,
    "short-call": 30,
    "half-day": 240,
}


@pytest.fixture(autouse=True)
def event_types(client: ContractClient) -> None:
    for event_type_id, duration in EVENT_TYPES.items():
        event_type: dict[str, Any] = {
            "id": event_type_id,
            "title": event_type_id,
            "description": "",
            "durationMinutes": duration,
        }
        assert client.post("/api/owner/event-types", json=event_type).status_code == 201


def post_booking(
    client: ContractClient, event_type_id: str, start: str, **changes: Any
) -> Response:
    return client.post("/api/bookings", json=booking(event_type_id, start, **changes))


def owner_bookings(client: ContractClient) -> list[dict[str, Any]]:
    response = client.get("/api/owner/bookings")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("event_type_id", list(EVENT_TYPES))
def test_topic_is_saved_and_visible_to_owner(client: ContractClient, event_type_id: str) -> None:
    raw_topic = " \n\tРазобрать проект\nи подготовить вопросы \n"
    expected_topic = "Разобрать проект\nи подготовить вопросы"

    response = post_booking(client, event_type_id, START, topic=raw_topic)

    assert response.status_code == 201
    body = response.json()
    assert body["topic"] == expected_topic
    listings = owner_bookings(client)
    assert len(listings) == 1
    assert listings[0] == body
    assert listings[0]["topic"] == expected_topic


@pytest.mark.parametrize(
    "raw_topic",
    ["а" * 501, " \n\t" + "а" * 501 + "\n \t"],
    ids=["501", "501-after-trim"],
)
def test_topic_longer_than_500_is_rejected(client: ContractClient, raw_topic: str) -> None:
    response = post_booking(client, "consultation", START, topic=raw_topic)

    assert_api_error(response, 422, "validation_error", ["topic"])
    assert owner_bookings(client) == []


@pytest.mark.parametrize(
    ("raw_topic", "expected_topic"),
    [
        ("т" * 500, "т" * 500),
        (" \n\t" + "т" * 500 + "\n \t", "т" * 500),
    ],
    ids=["exact-500", "500-with-long-edges"],
)
def test_topic_of_500_chars_after_trim_is_accepted(
    client: ContractClient, raw_topic: str, expected_topic: str
) -> None:
    response = post_booking(client, "consultation", START, topic=raw_topic)

    assert response.status_code == 201
    assert response.json()["topic"] == expected_topic
    assert owner_bookings(client)[0]["topic"] == expected_topic


def test_too_long_topic_on_taken_slot_is_validation_error_not_conflict(
    client: ContractClient,
) -> None:
    first = post_booking(client, "consultation", START, topic="Первая тема")
    assert first.status_code == 201

    response = post_booking(client, "short-call", "2026-12-11T06:30:00Z", topic="а" * 501)

    assert_api_error(response, 422, "validation_error", ["topic"])
    assert owner_bookings(client) == [first.json()]


@pytest.mark.parametrize(
    ("event_type_id", "start"),
    [
        ("missing-type", START),
        ("consultation", "2026-12-24T06:00:00Z"),
        ("consultation", "2026-12-10T09:00:00Z"),
        ("consultation", "2026-12-11T06:07:00Z"),
        ("consultation", "2026-12-12T06:00:00Z"),
    ],
    ids=["unknown-type", "outside-window", "in-past", "off-grid", "outside-hours"],
)
def test_topic_schema_is_checked_before_booking_rules(
    client: ContractClient, event_type_id: str, start: str
) -> None:
    response = post_booking(client, event_type_id, start, topic="а" * 501)

    assert_api_error(response, 422, "validation_error", ["topic"])
    assert owner_bookings(client) == []


def test_topic_schema_violation_is_reported_with_other_schema_violations(
    client: ContractClient,
) -> None:
    response = post_booking(client, "consultation", START, guestName="", topic="а" * 501)

    assert_api_error(response, 422, "validation_error", ["guestName", "topic"])
    assert owner_bookings(client) == []


@pytest.mark.parametrize(
    "topic",
    [None, 123, 12.5, True, ["тема"], {"text": "тема"}],
    ids=["null", "integer", "float", "boolean", "array", "object"],
)
def test_non_string_topic_is_validation_error(client: ContractClient, topic: object) -> None:
    response = client.post("/api/bookings", json=booking("consultation", START) | {"topic": topic})

    assert_api_error(response, 422, "validation_error", ["topic"])
    assert owner_bookings(client) == []


@pytest.mark.parametrize(
    "changes",
    [{}, {"topic": ""}, {"topic": " \t\n\r "}],
    ids=["absent", "empty", "whitespace"],
)
def test_unfilled_topic_is_absent_in_creation_and_owner_responses(
    client: ContractClient, changes: dict[str, Any]
) -> None:
    response = post_booking(client, "consultation", START, **changes)

    assert response.status_code == 201
    assert "topic" not in response.json()
    listings = owner_bookings(client)
    assert len(listings) == 1
    assert "topic" not in listings[0]


@pytest.mark.parametrize(
    "first_topic", [None, "Первая тема"], ids=["first-without-topic", "first-with-topic"]
)
def test_conflict_preserves_first_booking_and_its_topic(
    client: ContractClient, first_topic: str | None
) -> None:
    first_changes = {} if first_topic is None else {"topic": first_topic}
    first = post_booking(client, "consultation", START, **first_changes)
    assert first.status_code == 201

    rejected = post_booking(client, "short-call", "2026-12-11T06:30:00Z", topic="Отклонённая тема")

    assert_api_error(rejected, 409, "slot_taken")
    listings = owner_bookings(client)
    assert listings == [first.json()]
    if first_topic is None:
        assert "topic" not in listings[0]
    else:
        assert listings[0]["topic"] == first_topic
    assert "Отклонённая тема" not in str(listings)


def test_upcoming_keeps_start_order_and_topic_presence(client: ContractClient) -> None:
    # Создаются не по порядку: понедельник без темы, пятница 14:00 с темой, пятница 10:00 без темы.
    created = []
    for event_type_id, start, changes in (
        ("consultation", "2026-12-14T07:00:00Z", {}),
        (
            "short-call",
            "2026-12-11T11:00:00Z",
            {"topic": "  Тема пятницы\nвторая строка  "},
        ),
        ("consultation", "2026-12-11T07:00:00Z", {}),
    ):
        response = post_booking(client, event_type_id, start, **changes)
        assert response.status_code == 201
        created.append(response.json())

    listings = owner_bookings(client)

    assert [item["start"] for item in listings] == [
        "2026-12-11T07:00:00Z",
        "2026-12-11T11:00:00Z",
        "2026-12-14T07:00:00Z",
    ]
    assert "topic" not in listings[0]
    assert listings[1]["topic"] == "Тема пятницы\nвторая строка"
    assert "topic" not in listings[2]
    assert {item["id"]: item for item in listings} == {item["id"]: item for item in created}


def test_upcoming_time_filter_preserves_topic_of_visible_booking(
    client: ContractClient, clock: FakeClock
) -> None:
    with_topic = post_booking(client, "consultation", "2026-12-11T07:00:00Z", topic="Тема")
    without_topic = post_booking(client, "short-call", "2026-12-11T08:00:00Z")
    assert with_topic.status_code == 201
    assert without_topic.status_code == 201

    assert owner_bookings(client) == [with_topic.json(), without_topic.json()]

    # 11:00 по Москве: консультация 10:00–11:00 закончилась, короткий звонок ещё идёт.
    clock.now = datetime.fromisoformat("2026-12-11T08:00:00+00:00")

    listings = owner_bookings(client)
    assert listings == [without_topic.json()]
    assert "topic" not in listings[0]


def test_topic_is_returned_only_in_booking_responses(client: ContractClient) -> None:
    created = post_booking(client, "consultation", START, topic="Тема")
    assert created.status_code == 201
    assert created.json()["topic"] == "Тема"

    for path in ("/api/event-types", "/api/event-types/consultation", "/api/profile"):
        response = client.get(path)
        assert response.status_code == 200
        assert "topic" not in response.text

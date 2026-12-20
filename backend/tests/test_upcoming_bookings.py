"""Предстоящие встречи через API: docs/product-rules.md, «Предстоящие встречи».

Бронирования создаются при опорном моменте (четверг `2026-12-10`, 12:00 по Москве),
потом тест сдвигает часы.
"""

from datetime import datetime
from typing import Any

import pytest

from tests.clock import FakeClock
from tests.contract import ContractClient
from tests.test_bookings import booking

CONSULTATION: dict[str, Any] = {
    "id": "consultation",
    "title": "Консультация",
    "description": "",
    "durationMinutes": 60,
}
SHORT_CALL: dict[str, Any] = {
    "id": "short-call",
    "title": "Короткий звонок",
    "description": "",
    "durationMinutes": 30,
}


@pytest.fixture(autouse=True)
def event_types(client: ContractClient) -> None:
    for event_type in (CONSULTATION, SHORT_CALL):
        assert client.post("/api/owner/event-types", json=event_type).status_code == 201


def book(client: ContractClient, event_type_id: str, start: str, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/bookings", json=booking(event_type_id, start, **changes))
    assert response.status_code == 201
    return response.json()


def upcoming(client: ContractClient) -> list[dict[str, Any]]:
    response = client.get("/api/owner/bookings")
    assert response.status_code == 200
    return response.json()


def test_no_bookings_give_empty_list(client: ContractClient) -> None:
    assert upcoming(client) == []


def test_bookings_of_all_event_types_go_by_start(client: ContractClient) -> None:
    # Создаются не по порядку: понедельник 10:00, пятница 15:00, пятница 10:00 (Москва).
    monday = book(client, "consultation", "2026-12-14T07:00:00Z", guestName="Борис")
    friday_afternoon = book(
        client, "short-call", "2026-12-11T12:00:00Z", guestEmail="vera@example.com"
    )
    friday_morning = book(client, "consultation", "2026-12-11T07:00:00Z")

    assert upcoming(client) == [friday_morning, friday_afternoon, monday]


@pytest.mark.parametrize(
    ("now", "visible_starts"),
    [
        # Пятница 10:00–11:00 и 11:00–11:30 по Москве.
        ("2026-12-11T06:59:59Z", ["2026-12-11T07:00:00Z", "2026-12-11T08:00:00Z"]),
        ("2026-12-11T07:00:00Z", ["2026-12-11T07:00:00Z", "2026-12-11T08:00:00Z"]),
        ("2026-12-11T07:59:59Z", ["2026-12-11T07:00:00Z", "2026-12-11T08:00:00Z"]),
        ("2026-12-11T08:00:00Z", ["2026-12-11T08:00:00Z"]),
        ("2026-12-11T08:29:59Z", ["2026-12-11T08:00:00Z"]),
        ("2026-12-11T08:30:00Z", []),
    ],
    ids=[
        "before",
        "first-starts",
        "first-ends-soon",
        "first-ended",
        "second-ends-soon",
        "all-ended",
    ],
)
def test_ongoing_booking_stays_and_ended_one_disappears(
    client: ContractClient, clock: FakeClock, now: str, visible_starts: list[str]
) -> None:
    book(client, "consultation", "2026-12-11T07:00:00Z")
    book(client, "short-call", "2026-12-11T08:00:00Z")

    clock.now = datetime.fromisoformat(now)

    assert [item["start"] for item in upcoming(client)] == visible_starts

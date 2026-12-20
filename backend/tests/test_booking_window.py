"""Дни окна записи и слоты дня через API: docs/product-rules.md, «Окно записи», «Показ слотов».

Часы стоят на опорном моменте: четверг `2026-12-10`, 12:00 по Москве.
"""

from datetime import UTC, datetime
from typing import Any

import pytest

from tests.clock import FakeClock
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


def test_days_are_fourteen_window_days_with_weekends_inactive(
    client: ContractClient, consultation: str
) -> None:
    response = client.get(f"/api/event-types/{consultation}/days")

    assert response.status_code == 200
    days = response.json()
    assert [day["date"] for day in days] == [f"2026-12-{number}" for number in range(10, 24)]
    assert [day["date"] for day in days if not day["hasFreeSlots"]] == [
        "2026-12-12",
        "2026-12-13",
        "2026-12-19",
        "2026-12-20",
    ]


def test_window_starts_next_day_at_owner_midnight(
    client: ContractClient, clock: FakeClock, consultation: str
) -> None:
    clock.now = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)

    days = client.get(f"/api/event-types/{consultation}/days").json()

    assert days[0]["date"] == "2026-12-11"
    assert days[-1]["date"] == "2026-12-24"
    assert len(days) == 14


def test_today_is_inactive_when_no_future_starts_remain(
    client: ContractClient, clock: FakeClock, consultation: str
) -> None:
    # 17:00 по Москве: последний старт на 60 минут уже не в будущем.
    clock.now = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)

    days = client.get(f"/api/event-types/{consultation}/days").json()

    assert days[0] == {"date": "2026-12-10", "hasFreeSlots": False}
    assert days[1] == {"date": "2026-12-11", "hasFreeSlots": True}


def test_days_of_unknown_event_type_are_not_found(
    client: ContractClient, consultation: str
) -> None:
    assert_api_error(client.get("/api/event-types/short-call/days"), 404, "not_found")


def test_days_of_event_type_id_off_format_are_validation_error(client: ContractClient) -> None:
    response = client.get("/api/event-types/Consultation/days")

    assert_api_error(response, 422, "validation_error", ["eventTypeId"])


def slots_of(client: ContractClient, event_type_id: str, day: str) -> list[str]:
    response = client.get(f"/api/event-types/{event_type_id}/slots", params={"date": day})
    assert response.status_code == 200
    return [slot["start"] for slot in response.json()]


def test_slots_of_today_are_future_starts_in_utc_ascending(
    client: ContractClient, consultation: str
) -> None:
    starts = slots_of(client, consultation, "2026-12-10")

    # Сейчас 12:00 по Москве: 12:00 уже не в будущем, первый старт 12:15, последний 17:00.
    assert starts[0] == "2026-12-10T09:15:00Z"
    assert starts[-1] == "2026-12-10T14:00:00Z"
    assert len(starts) == 20
    assert starts == sorted(starts)


def test_slots_of_last_window_day_start_at_working_hours(
    client: ContractClient, consultation: str
) -> None:
    starts = slots_of(client, consultation, "2026-12-23")

    assert starts[0] == "2026-12-23T06:00:00Z"
    assert starts[-1] == "2026-12-23T14:00:00Z"


def test_slots_of_weekend_in_window_are_empty(client: ContractClient, consultation: str) -> None:
    assert slots_of(client, consultation, "2026-12-12") == []


@pytest.mark.parametrize("day", ["2026-12-24", "2026-12-09"])
def test_slots_of_day_outside_window_are_rejected(
    client: ContractClient, consultation: str, day: str
) -> None:
    response = client.get(f"/api/event-types/{consultation}/slots", params={"date": day})

    assert_api_error(response, 422, "outside_booking_window")


def test_slots_window_moves_at_owner_midnight(
    client: ContractClient, clock: FakeClock, consultation: str
) -> None:
    clock.now = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)

    assert slots_of(client, consultation, "2026-12-24")[0] == "2026-12-24T06:00:00Z"
    response = client.get(f"/api/event-types/{consultation}/slots", params={"date": "2026-12-10"})
    assert_api_error(response, 422, "outside_booking_window")


@pytest.mark.parametrize(
    "day",
    [
        "2026-13-01",
        "2026-12-14T00:00:00",  # момент, а не дата
        "2026-12-14T00:00:00Z",
        "1797033600",  # unix-время полуночи 2026-12-14 UTC
        "20261214",
    ],
)
def test_slots_date_not_yyyy_mm_dd_is_validation_error(
    client: ContractClient, consultation: str, day: str
) -> None:
    response = client.get(f"/api/event-types/{consultation}/slots", params={"date": day})

    assert_api_error(response, 422, "validation_error", ["date"])


def test_slots_without_date_is_validation_error(client: ContractClient, consultation: str) -> None:
    response = client.get(f"/api/event-types/{consultation}/slots")

    assert_api_error(response, 422, "validation_error", ["date"])


def test_slots_schema_errors_come_together(client: ContractClient) -> None:
    response = client.get("/api/event-types/Consultation/slots", params={"date": "2026-13-01"})

    assert_api_error(response, 422, "validation_error", ["eventTypeId", "date"])


@pytest.mark.parametrize("day", ["2026-12-11", "2026-12-24"])
def test_slots_of_unknown_event_type_are_not_found_even_outside_window(
    client: ContractClient, consultation: str, day: str
) -> None:
    response = client.get("/api/event-types/short-call/slots", params={"date": day})

    assert_api_error(response, 404, "not_found")

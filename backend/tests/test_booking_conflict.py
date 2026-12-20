"""Конфликт бронирований через API: docs/product-rules.md, «Показ слотов», «Хранение данных».

Часы стоят на опорном моменте: четверг `2026-12-10`, 12:00 по Москве. Конфликты
проверяются на пятнице `2026-12-11`, время в тестах — по Москве.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from httpx2 import Response

from tests.contract import ContractClient
from tests.test_api_errors import assert_api_error
from tests.test_bookings import booking
from tests.test_upcoming_bookings import upcoming

CONFLICT_DAY = "2026-12-11"
EVENT_TYPES = {"consultation": 60, "quick-sync": 45, "short-call": 30, "half-day": 240}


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


def send(client: ContractClient, event_type_id: str, time: str) -> Response:
    return client.post(
        "/api/bookings", json=booking(event_type_id, f"{CONFLICT_DAY}T{time}:00+03:00")
    )


def slot_times(client: ContractClient, event_type_id: str) -> list[str]:
    """Свободные старты дня конфликтов по Москве, `HH:MM`."""
    response = client.get(f"/api/event-types/{event_type_id}/slots", params={"date": CONFLICT_DAY})
    assert response.status_code == 200
    # Старты в UTC с `Z`; Москва — UTC+3 без перехода на летнее время.
    return [
        f"{(int(slot['start'][11:13]) + 3):02d}:{slot['start'][14:16]}" for slot in response.json()
    ]


def test_conflict_rejects_overlapping_booking_and_allows_back_to_back(
    client: ContractClient,
) -> None:
    assert send(client, "consultation", "10:00").status_code == 201
    assert_api_error(send(client, "short-call", "10:30"), 409, "slot_taken")
    assert send(client, "consultation", "11:00").status_code == 201


def test_conflict_hides_booked_starts_from_slots_of_other_event_type(
    client: ContractClient,
) -> None:
    assert send(client, "consultation", "10:00").status_code == 201
    assert send(client, "consultation", "11:00").status_code == 201

    times = slot_times(client, "short-call")

    booked = [f"{hour}:{minute}" for hour in ("10", "11") for minute in ("00", "15", "30", "45")]
    assert set(booked).isdisjoint(times)
    assert "09:30" in times
    assert "12:00" in times


def test_conflict_first_free_short_start_after_booking_is_its_end(
    client: ContractClient,
) -> None:
    assert send(client, "quick-sync", "10:00").status_code == 201

    times = slot_times(client, "short-call")

    assert next(time for time in times if time >= "10:00") == "10:45"


def test_conflict_day_booked_to_the_end_has_no_free_slots(client: ContractClient) -> None:
    for time in ("09:00", "13:00"):
        assert send(client, "half-day", time).status_code == 201
    assert send(client, "consultation", "17:00").status_code == 201

    response = client.get("/api/event-types/short-call/days")

    assert response.status_code == 200
    free = {day["date"]: day["hasFreeSlots"] for day in response.json()}
    assert free[CONFLICT_DAY] is False
    assert free["2026-12-14"] is True
    assert slot_times(client, "short-call") == []


def test_conflict_concurrent_overlapping_bookings_create_exactly_one(
    client: ContractClient,
) -> None:
    # Страховка от регрессии, а не доказательство атомарности (ADR 0003).
    threads = 20
    barrier = threading.Barrier(threads)
    # Слоты разных типов встреч попарно пересекаются: 10:00–11:00, 10:30–11:00, 10:15–11:00.
    requests = [("consultation", "10:00"), ("short-call", "10:30"), ("quick-sync", "10:15")]

    def send_together(number: int) -> Response:
        event_type_id, time = requests[number % len(requests)]
        barrier.wait()
        return send(client, event_type_id, time)

    with ThreadPoolExecutor(max_workers=threads) as pool:
        responses = list(pool.map(send_together, range(threads)))

    created = [response for response in responses if response.status_code == 201]
    assert len(created) == 1
    for response in responses:
        if response.status_code != 201:
            assert_api_error(response, 409, "slot_taken")
    assert upcoming(client) == [created[0].json()]

"""Правила записи с явным `now`: docs/product-rules.md, «Окно записи» и «Показ слотов».

Опорный момент — четверг `2026-12-10`, 12:00 по Москве (`2026-12-10T09:00:00Z`).
"""

from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from app.booking_rules import (
    booking_start_error,
    booking_window,
    free_starts,
    slots_overlap,
    window_days,
)
from app.generated.models import Booking, ErrorCode
from app.owner_time import day_starts, owner_day_bounds
from tests.clock import REFERENCE_NOW

pytestmark = pytest.mark.usefixtures("process_time_zone")

TODAY = date(2026, 12, 10)


def at(moment: str) -> datetime:
    return datetime.fromisoformat(moment)


def test_booking_window_is_fourteen_days_from_owner_today() -> None:
    window = booking_window(REFERENCE_NOW)

    assert window[0] == TODAY
    assert window[-1] == date(2026, 12, 23)
    assert window == [TODAY + timedelta(days=offset) for offset in range(14)]
    assert TODAY - timedelta(days=1) not in window
    assert date(2026, 12, 24) not in window


@pytest.mark.parametrize(
    ("now", "first_day", "last_day"),
    [
        ("2026-12-10T20:59:59Z", date(2026, 12, 10), date(2026, 12, 23)),
        ("2026-12-10T21:00:00Z", date(2026, 12, 11), date(2026, 12, 24)),
    ],
)
def test_booking_window_moves_at_owner_midnight(now: str, first_day: date, last_day: date) -> None:
    window = booking_window(at(now))

    assert (window[0], window[-1], len(window)) == (first_day, last_day, 14)


@pytest.mark.parametrize("day", [date(2026, 12, 9), date(2026, 12, 24)])
def test_free_starts_of_day_outside_window_are_rejected(day: date) -> None:
    assert free_starts(day, 60, REFERENCE_NOW, []) == ErrorCode.outside_booking_window


def test_free_starts_today_are_only_starts_after_now() -> None:
    starts = free_starts(TODAY, 60, REFERENCE_NOW, [])

    assert isinstance(starts, list)
    # 12:15 и 17:00 по Москве.
    assert starts[0].isoformat() == "2026-12-10T09:15:00+00:00"
    assert starts[-1].isoformat() == "2026-12-10T14:00:00+00:00"
    assert len(starts) == 20


def test_start_equal_to_now_is_not_free() -> None:
    # 17:00 по Москве: последний старт на 60 минут ровно сейчас, остальные прошли.
    assert free_starts(TODAY, 60, at("2026-12-10T14:00:00Z"), []) == []


def test_free_starts_of_future_working_day_are_all_its_starts() -> None:
    day = date(2026, 12, 11)

    assert free_starts(day, 30, REFERENCE_NOW, []) == day_starts(day, 30)


@pytest.mark.parametrize("day", [date(2026, 12, 12), date(2026, 12, 13)])
def test_free_starts_of_weekend_in_window_are_empty(day: date) -> None:
    assert free_starts(day, 15, REFERENCE_NOW, []) == []


def test_window_days_tell_which_days_have_free_starts() -> None:
    days = window_days(60, REFERENCE_NOW, [])

    weekends = {date(2026, 12, 12), date(2026, 12, 13), date(2026, 12, 19), date(2026, 12, 20)}
    assert [day for day, _ in days] == booking_window(REFERENCE_NOW)
    assert {day for day, has_free_slots in days if not has_free_slots} == weekends


def test_today_has_no_free_starts_when_its_last_start_is_now() -> None:
    days = window_days(60, at("2026-12-10T14:00:00Z"), [])

    assert days[0] == (TODAY, False)
    assert days[1] == (date(2026, 12, 11), True)


# Проверка старта бронирования: порядок из docs/product-rules.md, «Ошибки API».


@pytest.mark.parametrize(
    ("start", "result"),
    [
        ("2026-12-09T07:07:00Z", ErrorCode.outside_booking_window),  # вчера 10:07
        ("2026-12-10T05:00:00Z", ErrorCode.start_in_past),  # сегодня 08:00
        ("2026-12-10T09:00:00Z", ErrorCode.start_in_past),  # ровно now
        ("2026-12-10T09:07:00Z", ErrorCode.start_off_grid),  # сегодня 12:07
        ("2026-12-10T09:15:00Z", None),  # сегодня 12:15
        ("2026-12-12T07:00:00Z", ErrorCode.outside_working_hours),  # суббота 10:00
        ("2026-12-11T14:15:00Z", ErrorCode.outside_working_hours),  # пятница 17:15
        ("2026-12-23T14:00:00Z", None),  # последний день окна, 17:00
        ("2026-12-24T06:00:00Z", ErrorCode.outside_booking_window),
    ],
)
def test_booking_start_check_follows_rule_order(start: str, result: ErrorCode | None) -> None:
    assert booking_start_error(at(start), 60, REFERENCE_NOW) == result


def test_booking_start_check_rejects_moment_without_offset() -> None:
    with pytest.raises(ValueError, match="смещения"):
        booking_start_error(at("2026-12-11T10:00:00"), 60, REFERENCE_NOW)


@pytest.mark.parametrize("duration_minutes", [15, 30, 60, 240])
def test_booking_start_check_passes_exactly_the_free_starts(duration_minutes: int) -> None:
    for day in booking_window(REFERENCE_NOW):
        free = free_starts(day, duration_minutes, REFERENCE_NOW, [])
        assert isinstance(free, list)
        day_start, day_end = owner_day_bounds(day)
        moments: list[datetime] = []
        moment = day_start
        while moment < day_end:
            moments.append(moment)
            moment += timedelta(minutes=15)

        passed = [
            m for m in moments if booking_start_error(m, duration_minutes, REFERENCE_NOW) is None
        ]

        assert passed == free, day


# Пересечение слотов: docs/product-rules.md, «Показ слотов».


@pytest.mark.parametrize(
    ("first", "second", "overlap"),
    [
        (("10:00", "11:00"), ("11:00", "11:30"), False),  # встык после
        (("10:00", "11:00"), ("09:30", "10:00"), False),  # встык до
        (("10:00", "11:00"), ("10:30", "11:30"), True),  # частичное, позже
        (("10:00", "11:00"), ("09:30", "10:15"), True),  # частичное, раньше
        (("10:00", "11:00"), ("10:15", "10:45"), True),  # вложенное
        (("10:15", "10:45"), ("10:00", "11:00"), True),  # охватывающее
        (("10:00", "11:00"), ("10:00", "11:00"), True),  # совпадающее
        (("10:00", "10:30"), ("12:00", "12:30"), False),  # далеко друг от друга
    ],
)
def test_slots_overlap_as_half_open_intervals(
    first: tuple[str, str], second: tuple[str, str], overlap: bool
) -> None:
    def slot(bounds: tuple[str, str]) -> tuple[datetime, datetime]:
        start, end = bounds
        return at(f"2026-12-11T{start}:00+03:00"), at(f"2026-12-11T{end}:00+03:00")

    assert slots_overlap(*slot(first), *slot(second)) is overlap
    assert slots_overlap(*slot(second), *slot(first)) is overlap


# Занятые старты: docs/product-rules.md, «Показ слотов». Конфликты — на 2026-12-11.

CONFLICT_DAY = date(2026, 12, 11)


def booked(start: str, end: str, event_type_id: str = "other-type") -> Booking:
    """Бронирование 2026-12-11 с `start` до `end` по Москве."""
    return Booking(
        id=uuid4(),
        eventTypeId=event_type_id,
        start=at(f"2026-12-11T{start}:00+03:00"),
        end=at(f"2026-12-11T{end}:00+03:00"),
        guestName="Анна",
        guestEmail="anna@example.com",
    )


def moscow_times(starts: list[datetime] | ErrorCode) -> list[str]:
    assert isinstance(starts, list)
    return [(start + timedelta(hours=3)).strftime("%H:%M") for start in starts]


def test_free_starts_skip_starts_whose_slot_overlaps_a_booking() -> None:
    times = moscow_times(free_starts(CONFLICT_DAY, 30, REFERENCE_NOW, [booked("10:00", "10:45")]))

    assert {"09:45", "10:00", "10:15", "10:30"}.isdisjoint(times)
    assert "09:30" in times
    assert "10:45" in times
    assert len(times) == 35 - 4


def test_free_starts_skip_bookings_of_any_event_type() -> None:
    bookings = [booked("09:00", "12:00", "consultation"), booked("15:00", "18:00", "short-call")]

    times = moscow_times(free_starts(CONFLICT_DAY, 60, REFERENCE_NOW, bookings))

    assert times == [
        "12:00",
        "12:15",
        "12:30",
        "12:45",
        "13:00",
        "13:15",
        "13:30",
        "13:45",
        "14:00",
    ]


def test_window_day_without_free_starts_left_by_bookings_has_no_free_slots() -> None:
    days = window_days(60, REFERENCE_NOW, [booked("09:00", "13:00"), booked("13:00", "18:00")])

    assert dict(days)[CONFLICT_DAY] is False
    assert dict(days)[date(2026, 12, 14)] is True

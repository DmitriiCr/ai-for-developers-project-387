from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise

import pytest

from app.generated.models import ErrorCode
from app.owner_time import (
    day_starts,
    grid_and_hours_error,
    owner_day_bounds,
    owner_day_of,
    owner_local_to_utc,
    to_utc,
)

pytestmark = pytest.mark.usefixtures("process_time_zone")


def test_owner_day_is_a_half_interval_of_utc_moments() -> None:
    start, end = owner_day_bounds(date(2026, 12, 8))

    assert start.tzinfo is UTC
    assert end.tzinfo is UTC
    assert start.isoformat() == "2026-12-07T21:00:00+00:00"
    assert end.isoformat() == "2026-12-08T21:00:00+00:00"


def test_owner_local_time_becomes_a_utc_moment() -> None:
    moment = owner_local_to_utc(date(2026, 12, 8), time(9, 0))

    assert moment.tzinfo is UTC
    assert moment.isoformat() == "2026-12-08T06:00:00+00:00"


@pytest.mark.parametrize(
    ("moment", "owner_day"),
    [
        ("2026-12-07T21:30:00Z", date(2026, 12, 8)),
        ("2026-12-08T20:59:59Z", date(2026, 12, 8)),
        ("2026-12-08T21:00:00Z", date(2026, 12, 9)),
    ],
)
def test_moment_belongs_to_owner_calendar_day(moment: str, owner_day: date) -> None:
    assert owner_day_of(datetime.fromisoformat(moment)) == owner_day


@pytest.mark.parametrize(
    "moment",
    ["2026-12-08T10:00:00+03:00", "2026-12-08T07:00:00Z", "2026-12-08T07:00:00.000Z"],
)
def test_moment_with_any_offset_becomes_the_same_utc_moment(moment: str) -> None:
    in_utc = to_utc(datetime.fromisoformat(moment))

    assert in_utc.tzinfo is UTC
    assert in_utc.isoformat() == "2026-12-08T07:00:00+00:00"


@pytest.mark.parametrize("convert", [to_utc, owner_day_of])
def test_moment_without_offset_is_rejected(convert: Callable[[datetime], object]) -> None:
    with pytest.raises(ValueError, match="смещения"):
        convert(datetime.fromisoformat("2026-12-08T10:00:00"))


# Перечень стартов дня: docs/product-rules.md, «Рабочие часы, шаг сетки и длительность».
# 2026-12-07 — понедельник, 2026-12-08 — вторник, 2026-12-11 — пятница, 2026-12-12 — суббота.


@pytest.mark.parametrize(
    ("duration_minutes", "last", "count"),
    [
        (60, "2026-12-08T14:00:00+00:00", 33),
        (30, "2026-12-08T14:30:00+00:00", 35),
        (15, "2026-12-08T14:45:00+00:00", 36),
        (240, "2026-12-08T11:00:00+00:00", 21),
    ],
)
def test_day_starts_cover_working_hours_for_duration(
    duration_minutes: int, last: str, count: int
) -> None:
    starts = day_starts(date(2026, 12, 8), duration_minutes)

    assert starts[0].isoformat() == "2026-12-08T06:00:00+00:00"
    assert starts[-1].isoformat() == last
    assert len(starts) == count
    assert all(start.tzinfo is UTC for start in starts)


def test_day_starts_go_up_by_grid_step() -> None:
    starts = day_starts(date(2026, 12, 8), 60)

    assert [later - earlier for earlier, later in pairwise(starts)] == [timedelta(minutes=15)] * 32


@pytest.mark.parametrize("day", [date(2026, 12, 7), date(2026, 12, 11)])
def test_monday_and_friday_are_full_working_days(day: date) -> None:
    starts = day_starts(day, 60)

    assert starts[0] == owner_local_to_utc(day, time(9, 0))
    assert starts[-1] == owner_local_to_utc(day, time(17, 0))
    assert len(starts) == 33


@pytest.mark.parametrize("day", [date(2026, 12, 12), date(2026, 12, 13)])
@pytest.mark.parametrize("duration_minutes", [15, 60, 240])
def test_weekend_has_no_starts(day: date, duration_minutes: int) -> None:
    assert day_starts(day, duration_minutes) == []


# Проверка сетки и рабочих часов: docs/product-rules.md, «Рабочие часы, шаг сетки и длительность».
# Причины проверяются в порядке из «Ошибки API»: `start_off_grid` → `outside_working_hours`.


@pytest.mark.parametrize(
    "start",
    [
        "2026-12-08T07:07:00Z",  # 10:07
        "2026-12-08T07:15:30Z",  # 10:15:30
        "2026-12-08T07:15:00.500Z",  # 10:15:00.500
        "2026-12-12T07:07:00Z",  # 10:07 в субботу: сетка проверяется раньше рабочего дня
    ],
)
def test_start_off_grid_is_rejected(start: str) -> None:
    assert grid_and_hours_error(datetime.fromisoformat(start), 60) == ErrorCode.start_off_grid


@pytest.mark.parametrize(
    ("start", "duration_minutes"),
    [
        ("2026-12-12T07:00:00Z", 60),  # суббота 10:00
        ("2026-12-08T05:45:00Z", 60),  # 08:45
        ("2026-12-08T14:15:00Z", 60),  # 17:15 на 60 минут кончается в 18:15
        ("2026-12-08T15:00:00Z", 15),  # 18:00
    ],
)
def test_start_outside_working_hours_is_rejected(start: str, duration_minutes: int) -> None:
    assert (
        grid_and_hours_error(datetime.fromisoformat(start), duration_minutes)
        == ErrorCode.outside_working_hours
    )


@pytest.mark.parametrize(
    ("start", "duration_minutes"),
    [
        ("2026-12-08T07:00:00.000Z", 60),  # 10:00
        ("2026-12-08T06:00:00Z", 60),  # 09:00
        ("2026-12-08T14:00:00Z", 60),  # 17:00 на 60 минут кончается ровно в 18:00
        ("2026-12-08T14:30:00Z", 30),  # 17:30 на 30 минут
    ],
)
def test_start_on_grid_inside_working_hours_passes(start: str, duration_minutes: int) -> None:
    assert grid_and_hours_error(datetime.fromisoformat(start), duration_minutes) is None


@pytest.mark.parametrize(
    ("moments", "result"),
    [
        (["2026-12-08T10:00:00+03:00", "2026-12-08T07:00:00Z", "2026-12-08T02:00:00-05:00"], None),
        (
            ["2026-12-08T08:00:00+03:00", "2026-12-08T05:00:00Z", "2026-12-08T00:00:00-05:00"],
            ErrorCode.outside_working_hours,
        ),
        (
            ["2026-12-08T10:07:00+03:00", "2026-12-08T07:07:00Z", "2026-12-08T02:07:00-05:00"],
            ErrorCode.start_off_grid,
        ),
    ],
)
def test_grid_and_hours_check_does_not_depend_on_offset(
    moments: list[str], result: ErrorCode | None
) -> None:
    assert [grid_and_hours_error(datetime.fromisoformat(m), 60) for m in moments] == [result] * 3


def test_grid_and_hours_check_rejects_moment_without_offset() -> None:
    with pytest.raises(ValueError, match="смещения"):
        grid_and_hours_error(datetime.fromisoformat("2026-12-08T10:00:00"), 60)


@pytest.mark.parametrize("duration_minutes", [15, 30, 60, 240])
def test_grid_and_hours_check_passes_exactly_the_starts_of_their_day(
    duration_minutes: int,
) -> None:
    # Все моменты 15-минутной сетки UTC с понедельника 2026-12-07 по воскресенье 2026-12-13
    # по поясу владельца.
    week_start, _ = owner_day_bounds(date(2026, 12, 7))
    _, week_end = owner_day_bounds(date(2026, 12, 13))
    moments: list[datetime] = []
    moment = week_start
    while moment < week_end:
        moments.append(moment)
        moment += timedelta(minutes=15)

    passed = [m for m in moments if grid_and_hours_error(m, duration_minutes) is None]

    listed = [
        start
        for offset in range(7)
        for start in day_starts(date(2026, 12, 7) + timedelta(days=offset), duration_minutes)
    ]
    assert passed == listed
    assert len(listed) > 0

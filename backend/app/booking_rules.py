"""Правила записи: окно записи, свободные старты и предстоящие встречи
(docs/product-rules.md, «Окно записи», «Показ слотов», «Предстоящие встречи»).

Все функции чистые и получают «сейчас» аргументом `now` (ADR 0006): модуль часов не
читает. Календарные дни и старты считает модуль времени владельца.
"""

from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from typing import Final, Literal, NamedTuple

from app.generated.models import Booking, ErrorCode
from app.owner_time import day_starts, grid_and_hours_error, owner_day_of, to_utc

BOOKING_WINDOW_DAYS: Final = 14
"""Длина окна записи в календарных днях, считая сегодняшний."""


class WindowDay(NamedTuple):
    """День окна записи и есть ли в нём свободные старты."""

    day: date
    has_free_slots: bool


def booking_window(now: datetime) -> list[date]:
    """Дни окна записи по возрастанию: `[D, D+13]`, где `D` — сегодня по поясу владельца."""
    today = owner_day_of(now)
    return [today + timedelta(days=offset) for offset in range(BOOKING_WINDOW_DAYS)]


def free_starts(
    day: date, duration_minutes: int, now: datetime, bookings: Sequence[Booking]
) -> list[datetime] | Literal[ErrorCode.outside_booking_window]:
    """Свободные старты дня по возрастанию, в UTC, или `outside_booking_window`.

    Свободен старт из перечня стартов дня строго позже `now`, чей слот не пересекается
    ни с одним бронированием снимка `bookings` (любого типа встречи). Нерабочий день
    и день, где ничего не осталось, дают пустой список.
    """
    if day not in booking_window(now):
        return ErrorCode.outside_booking_window
    return _free_starts(day, duration_minutes, now, bookings)


def slots_overlap(
    first_start: datetime, first_end: datetime, second_start: datetime, second_end: datetime
) -> bool:
    """Пересекаются ли слоты `[first_start, first_end)` и `[second_start, second_end)`.

    `[a, a+d)` и `[b, b+e)` пересекаются, если `a < b+e` и `b < a+d`. Встык (`a+d = b`) —
    не пересечение. Этой же функцией хранилище проверяет конфликт бронирования.
    """
    return first_start < second_end and second_start < first_end


def slot_end(start: datetime, duration_minutes: int) -> datetime:
    """Конец слота `[старт, старт + длительность)` в UTC."""
    return to_utc(start) + timedelta(minutes=duration_minutes)


def booking_start_error(start: datetime, duration_minutes: int, now: datetime) -> ErrorCode | None:
    """Старт бронирования → первая нарушенная причина или `None`, если старт допустим.

    Порядок — из docs/product-rules.md, «Ошибки API»: день старта вне окна записи
    (`outside_booking_window`) → старт прошёл, `start <= now` (`start_in_past`) → сетка
    и рабочие часы из модуля времени владельца. Бронирования проверка не смотрит:
    `slot_taken` решает хранилище. Момент без смещения — `ValueError`.
    """
    start = to_utc(start)
    if owner_day_of(start) not in booking_window(now):
        return ErrorCode.outside_booking_window
    if start <= now:
        return ErrorCode.start_in_past
    return grid_and_hours_error(start, duration_minutes)


def window_days(
    duration_minutes: int, now: datetime, bookings: Sequence[Booking]
) -> list[WindowDay]:
    """Все дни окна записи по возрастанию и есть ли в каждом свободные старты.

    Свободные старты — как в `free_starts`, со снимком бронирований `bookings`.
    """
    return [
        WindowDay(day, has_free_slots=bool(_free_starts(day, duration_minutes, now, bookings)))
        for day in booking_window(now)
    ]


def upcoming_bookings(bookings: Iterable[Booking], now: datetime) -> list[Booking]:
    """Бронирования, которые ещё не закончились (`end > now`), по возрастанию старта.

    Идущая встреча (`start <= now < end`) в списке остаётся.
    """
    return sorted((item for item in bookings if item.end > now), key=lambda item: item.start)


def _free_starts(
    day: date, duration_minutes: int, now: datetime, bookings: Sequence[Booking]
) -> list[datetime]:
    return [
        start
        for start in day_starts(day, duration_minutes)
        if start > now
        and not any(
            slots_overlap(start, slot_end(start, duration_minutes), booking.start, booking.end)
            for booking in bookings
        )
    ]

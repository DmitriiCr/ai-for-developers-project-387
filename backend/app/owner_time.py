"""Время владельца: единственное место, где известны Пояс владельца, Рабочие часы и Шаг сетки.

Правила: docs/product-rules.md, разделы «Время и часовой пояс» и «Рабочие часы, шаг сетки
и длительность», и ADR 0002. Литералы пояса, рабочих дней, рабочих часов и шага сетки
записаны только здесь.
Смещение вычисляется из IANA-имени. Модуль не читает пояс процесса (`TZ`)
и не берёт «сейчас»: текущий момент передаёт вызывающий код.
Все возвращаемые моменты — aware `datetime` в UTC.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Final, Literal
from zoneinfo import ZoneInfo

from app.generated.models import ErrorCode

OWNER_TIME_ZONE_NAME: Final = "Europe/Moscow"
OWNER_TIME_ZONE: Final = ZoneInfo(OWNER_TIME_ZONE_NAME)

GRID_STEP: Final = timedelta(minutes=15)
"""Шаг сетки: старт кратен ему от полуночи календарного дня владельца."""

WORKING_WEEKDAYS: Final = frozenset({0, 1, 2, 3, 4})
"""Рабочие дни по `date.weekday()`: понедельник–пятница."""

WORKING_HOURS_START: Final = time(9, 0)
WORKING_HOURS_END: Final = time(18, 0)
"""Рабочие часы `[WORKING_HOURS_START, WORKING_HOURS_END)` по поясу владельца."""


def to_utc(moment: datetime) -> datetime:
    """Момент с любым смещением → тот же момент в UTC.

    Момент без смещения отклоняется: его пояс пришлось бы угадывать.
    """
    if moment.utcoffset() is None:
        msg = f"Момент без смещения: {moment.isoformat()}"
        raise ValueError(msg)
    return moment.astimezone(UTC)


def owner_local_to_utc(day: date, time_of_day: time) -> datetime:
    """День и время по поясу владельца → момент UTC."""
    return datetime.combine(day, time_of_day, tzinfo=OWNER_TIME_ZONE).astimezone(UTC)


def owner_day_bounds(day: date) -> tuple[datetime, datetime]:
    """Календарный день владельца → полуинтервал моментов UTC `[начало, конец)`."""
    return owner_local_to_utc(day, time.min), owner_local_to_utc(day + timedelta(days=1), time.min)


def owner_day_of(moment: datetime) -> date:
    """Момент → календарный день владельца, к которому он относится."""
    return to_utc(moment).astimezone(OWNER_TIME_ZONE).date()


def _working_hours(day: date) -> tuple[datetime, datetime] | None:
    """Рабочие часы дня владельца — полуинтервал моментов UTC; в нерабочий день `None`."""
    if day.weekday() not in WORKING_WEEKDAYS:
        return None
    return owner_local_to_utc(day, WORKING_HOURS_START), owner_local_to_utc(day, WORKING_HOURS_END)


def _slot_within(hours: tuple[datetime, datetime], start: datetime, duration: timedelta) -> bool:
    """Слот `[start, start + duration)` целиком внутри рабочих часов `hours`."""
    opening, closing = hours
    return opening <= start and start + duration <= closing


def day_starts(day: date, duration_minutes: int) -> list[datetime]:
    """Календарный день владельца и длительность → все старты дня по возрастанию, в UTC.

    Старт лежит на сетке, а слот `[старт, старт + длительность)` целиком внутри рабочих
    часов. В нерабочий день стартов нет. Бронирования, «сейчас» и окно записи функция
    не учитывает. Длительность ограничивает контракт на входе API.
    """
    hours = _working_hours(day)
    if hours is None:
        return []
    duration = timedelta(minutes=duration_minutes)
    # Пояс владельца не переходит на летнее время, поэтому шаг в UTC равен шагу по его часам.
    start, _ = hours
    starts: list[datetime] = []
    while _slot_within(hours, start, duration):
        starts.append(start)
        start += GRID_STEP
    return starts


def grid_and_hours_error(
    start: datetime, duration_minutes: int
) -> Literal[ErrorCode.start_off_grid, ErrorCode.outside_working_hours] | None:
    """Старт и длительность → первая нарушенная причина или `None`, если старт допустим.

    Порядок причин — из docs/product-rules.md, «Ошибки API»: сначала сетка (время по
    поясу владельца кратно шагу от полуночи, секунды и доли секунды нулевые), затем
    рабочий день и рабочие часы для слота `[старт, старт + длительность)`. Рабочие часы
    и вмещение слота — те же, что у `day_starts`, поэтому проверка принимает ровно его
    старты. Момент без смещения — `ValueError`.
    """
    start = to_utc(start)
    day = owner_day_of(start)
    midnight, _ = owner_day_bounds(day)
    # Остаток от деления на шаг включает секунды и микросекунды.
    if (start - midnight) % GRID_STEP:
        return ErrorCode.start_off_grid
    hours = _working_hours(day)
    if hours is None or not _slot_within(hours, start, timedelta(minutes=duration_minutes)):
        return ErrorCode.outside_working_hours
    return None

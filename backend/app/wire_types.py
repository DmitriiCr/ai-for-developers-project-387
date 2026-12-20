"""Строгие момент и дата на входе API (docs/product-rules.md, «Время и часовой пояс»).

Строки, числа и логические значения моделей строгие по настройке генератора
(`strict-types` в `[tool.datamodel-codegen]`). Момент и дата так не делаются: в JSON и в строке
запроса они строки, а FastAPI проверяет значения как объекты Python, где строгий `datetime`
строку не принимает. Нестрогий же принимает и unix-время, и запись без секунд. Поэтому здесь:
строка ровно нужного формата или готовый объект, который создал сервер.
"""

import re
from datetime import date, datetime
from typing import Annotated

from pydantic import AwareDatetime, BeforeValidator, StrictStr

_MOMENT_TEXT = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})",
    re.IGNORECASE,
)
_DAY_TEXT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _moment_text(value: object) -> object:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and _MOMENT_TEXT.fullmatch(value):
        return value
    raise ValueError("ожидается строка RFC 3339 YYYY-MM-DDTHH:MM:SS со смещением")


def _day_text(value: object) -> object:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and _DAY_TEXT.fullmatch(value):
        return value
    raise ValueError("ожидается дата YYYY-MM-DD")


def _trimmed_topic(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def filled_topic(topic: object) -> str | None:
    """Заполненная тема разговора или `None`, если темы нет.

    В сгенерированной модели незаполненное необязательное поле — `MISSING`;
    пустая строка после обрезки краёв тоже означает бронирование без темы
    (docs/product-rules.md, «Бронирование»).
    """
    if isinstance(topic, str) and topic:
        return topic
    return None


Moment = Annotated[AwareDatetime, BeforeValidator(_moment_text)]
"""Момент со смещением; генератор ставит его полям-моментам запросов (`type-overrides`)."""

Day = Annotated[date, BeforeValidator(_day_text)]
"""Календарный день `YYYY-MM-DD`, например параметр `date` запроса слотов."""

Topic = Annotated[StrictStr, BeforeValidator(_trimmed_topic)]
"""Тема разговора: строка, у которой пробелы и переносы по краям обрезаются до проверки длины.

Генератор ставит тип полю `BookingRequest.topic` (`type-overrides`), чтобы `maxLength`
контракта проверялся уже после обрезки (docs/product-rules.md, «Бронирование»).
"""

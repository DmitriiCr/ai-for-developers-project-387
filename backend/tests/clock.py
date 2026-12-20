"""Часы тестов (ADR 0006): опорный момент и управляемые часы."""

from datetime import UTC, datetime, timedelta

REFERENCE_NOW = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
"""Опорный момент тестов: четверг `2026-12-10`, 12:00 по Москве."""


class FakeClock:
    """Часы, которые стоят на месте, пока тест их не сдвинет.

    Передаются в `create_app` вместо системного времени.
    """

    def __init__(self, now: datetime = REFERENCE_NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        """Сдвинуть «сейчас» на `delta` вперёд (или назад, если `delta` отрицательная)."""
        self.now += delta

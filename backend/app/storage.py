"""Хранилище в памяти процесса (docs/product-rules.md, «Хранение данных», ADR 0003).

Хранилище создаёт фабрика приложения, у каждого приложения своё. Все операции
идут под одной блокировкой: чтение отдаёт снимок, а запись проверяет и вставляет
одной операцией. Отдельных шагов «проверить» и «вставить» у хранилища нет.
"""

import threading

from app.booking_rules import slots_overlap
from app.generated.models import Booking, EventType


class Storage:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # dict хранит порядок вставки, это и есть порядок создания.
        self._event_types: dict[str, EventType] = {}
        self._bookings: list[Booking] = []

    def list_event_types(self) -> list[EventType]:
        """Снимок типов встреч в порядке создания."""
        with self._lock:
            return list(self._event_types.values())

    def get_event_type(self, event_type_id: str) -> EventType | None:
        """Тип встречи по id или `None`, если такого нет."""
        with self._lock:
            return self._event_types.get(event_type_id)

    def create_event_type(self, event_type: EventType) -> bool:
        """Сохранить тип встречи, если его id свободен.

        `True` — тип создан, `False` — id занят и хранилище не изменилось. Проверка и
        вставка идут под одной блокировкой: из одновременных запросов с одним id
        тип создаёт ровно один (docs/product-rules.md, «Хранение данных»).
        """
        with self._lock:
            if event_type.id in self._event_types:
                return False
            self._event_types[event_type.id] = event_type
            return True

    def list_bookings(self) -> list[Booking]:
        """Снимок всех бронирований всех типов встреч, без порядка."""
        with self._lock:
            return list(self._bookings)

    def create_booking(self, booking: Booking) -> bool:
        """Сохранить бронирование, если его слот не пересекается с другими.

        `True` — бронирование создано, `False` — слот пересекается с бронированием
        любого типа встречи и хранилище не изменилось. Правила старта маршрут проверил
        до вызова. Проверка пересечения и вставка идут под одной блокировкой: из
        одновременных запросов на пересекающиеся слоты бронирование создаёт ровно один
        (docs/product-rules.md, «Хранение данных», ADR 0003).
        """
        with self._lock:
            if any(
                slots_overlap(booking.start, booking.end, existing.start, existing.end)
                for existing in self._bookings
            ):
                return False
            self._bookings.append(booking)
            return True

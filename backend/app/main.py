import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path, PurePath
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi import Path as PathParam
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.routing import Match, Mount
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.booking_rules import (
    booking_start_error,
    free_starts,
    slot_end,
    upcoming_bookings,
    window_days,
)
from app.errors import (
    API_PREFIX,
    ApiFailure,
    error_responses,
    install_error_handlers,
    is_api_path,
)
from app.generated.models import (
    Booking,
    BookingRequest,
    BookingWindowDay,
    BookingWindowDays,
    ErrorCode,
    EventType,
    OwnerProfile,
    Slot,
)
from app.owner_profile import OWNER_PROFILE
from app.owner_time import to_utc
from app.storage import Storage
from app.wire_types import Day

api = APIRouter(prefix=API_PREFIX)


def get_storage(request: Request) -> Storage:
    """Хранилище приложения, которое обрабатывает запрос."""
    return request.app.state.storage


StorageDep = Annotated[Storage, Depends(get_storage)]

Clock = Callable[[], datetime]
"""Часы приложения: «сейчас» в UTC (ADR 0006)."""


def system_clock() -> datetime:
    """Системное время в UTC, часы рабочего приложения."""
    return datetime.now(UTC)


def get_now(request: Request) -> datetime:
    """«Сейчас» запроса. FastAPI кэширует зависимость, поэтому часы читаются раз на запрос."""
    return request.app.state.clock()


NowDep = Annotated[datetime, Depends(get_now)]


@api.get(
    "/profile",
    operation_id="Profile_get",
    tags=["guest"],
    responses=error_responses(),
)
def get_profile() -> OwnerProfile:
    return OWNER_PROFILE


@api.get(
    "/event-types",
    operation_id="EventTypes_list",
    tags=["guest"],
    responses=error_responses(),
)
def list_event_types(storage: StorageDep) -> list[EventType]:
    return storage.list_event_types()


# Ограничения id берутся из модели, сгенерированной из контракта, а не повторяются здесь.
EventTypeIdPath = Annotated[
    str, *EventType.model_fields["id"].metadata, PathParam(alias="eventTypeId")
]
"""Параметр пути `eventTypeId`: id не по формату — 422 `validation_error`."""


@api.get(
    "/event-types/{eventTypeId}",
    operation_id="EventTypes_get",
    tags=["guest"],
    responses=error_responses(404, 422),
)
def get_event_type(event_type_id: EventTypeIdPath, storage: StorageDep) -> EventType:
    return event_type_from_path(event_type_id, storage)


@api.get(
    "/event-types/{eventTypeId}/days",
    operation_id="EventTypes_listDays",
    tags=["guest"],
    responses=error_responses(404, 422),
)
def list_booking_window_days(
    event_type_id: EventTypeIdPath, storage: StorageDep, now: NowDep
) -> BookingWindowDays:
    event_type = event_type_from_path(event_type_id, storage)
    return BookingWindowDays(
        [
            BookingWindowDay(date=day, hasFreeSlots=has_free_slots)
            for day, has_free_slots in window_days(
                event_type.durationMinutes, now, storage.list_bookings()
            )
        ]
    )


@api.get(
    "/event-types/{eventTypeId}/slots",
    operation_id="EventTypes_listSlots",
    tags=["guest"],
    responses=error_responses(404, 422),
)
def list_day_slots(
    event_type_id: EventTypeIdPath,
    day: Annotated[Day, Query(alias="date")],
    storage: StorageDep,
    now: NowDep,
) -> list[Slot]:
    event_type = event_type_from_path(event_type_id, storage)
    starts = free_starts(day, event_type.durationMinutes, now, storage.list_bookings())
    if starts == ErrorCode.outside_booking_window:
        raise ApiFailure(starts, f"День {day.isoformat()} вне окна записи")
    return [Slot(start=start) for start in starts]


def event_type_from_path(event_type_id: str, storage: Storage) -> EventType:
    """Тип встречи по id из пути; нет такого — 404 `not_found`."""
    event_type = storage.get_event_type(event_type_id)
    if event_type is None:
        raise ApiFailure(ErrorCode.not_found, f"Типа встречи «{event_type_id}» нет")
    return event_type


# Сообщения для разработчика по коду правила старта; интерфейс их не показывает.
START_RULE_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.outside_booking_window: "День старта вне окна записи",
    ErrorCode.start_in_past: "Старт уже прошёл",
    ErrorCode.start_off_grid: "Старт не лежит на сетке",
    ErrorCode.outside_working_hours: "Слот вне рабочих часов владельца",
}


@api.post(
    "/bookings",
    operation_id="Bookings_create",
    tags=["guest"],
    status_code=201,
    responses=error_responses(409, 422),
)
def create_booking(booking_request: BookingRequest, storage: StorageDep, now: NowDep) -> Booking:
    """Схема → тип встречи из тела → правила старта → хранилище (docs/product-rules.md,
    «Бронирование»)."""
    event_type = storage.get_event_type(booking_request.eventTypeId)
    if event_type is None:
        raise ApiFailure(
            ErrorCode.event_type_not_found,
            f"Типа встречи «{booking_request.eventTypeId}» нет",
        )
    duration = event_type.durationMinutes
    if (error := booking_start_error(booking_request.start, duration, now)) is not None:
        raise ApiFailure(error, START_RULE_MESSAGES[error])
    booking = Booking(
        id=uuid4(),
        eventTypeId=event_type.id,
        start=to_utc(booking_request.start),
        end=slot_end(booking_request.start, duration),
        guestName=booking_request.guestName,
        guestEmail=booking_request.guestEmail,
    )
    # Незаполненная тема — MISSING или пустая строка после обрезки; тогда `topic` не задаётся,
    # и его нет в JSON ответа (docs/product-rules.md, «Бронирование»).
    topic = booking_request.topic
    if isinstance(topic, str) and topic:
        booking.topic = topic
    if not storage.create_booking(booking):
        raise ApiFailure(ErrorCode.slot_taken, "Слот пересекается с другим бронированием")
    return booking


@api.post(
    "/owner/event-types",
    operation_id="OwnerEventTypes_create",
    tags=["owner"],
    status_code=201,
    responses=error_responses(409, 422),
)
def create_event_type(event_type: EventType, storage: StorageDep) -> EventType:
    if not storage.create_event_type(event_type):
        raise ApiFailure(
            ErrorCode.event_type_id_taken,
            f"Тип встречи с идентификатором «{event_type.id}» уже есть",
        )
    return event_type


@api.get(
    "/owner/bookings",
    operation_id="OwnerBookings_list",
    tags=["owner"],
    responses=error_responses(),
)
def list_upcoming_bookings(storage: StorageDep, now: NowDep) -> list[Booking]:
    return upcoming_bookings(storage.list_bookings(), now)


class SpaStaticFiles(StaticFiles):
    """Сборка фронтенда: файл отдаётся как есть, любой другой путь страницы — index.html.

    Под `/assets` отсутствующий файл — 404, чтобы битая ссылка была видна.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            first_segment = next(iter(PurePath(path).parts), "")
            if exc.status_code != 404 or first_segment == "assets":
                raise
        return await super().get_response("index.html", scope)


class FrontendMount(Mount):
    """Фронтенд на `/`, который не забирает пути `/api` (ADR 0001).

    Под `/api` отвечает только роутер API. Иначе `/` совпал бы с любым путём целиком,
    и роутер не дошёл бы до своего 405 для пути API с другим методом.
    """

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if is_api_path(scope.get("path", "")):
            return Match.NONE, {}
        return super().matches(scope)


def create_app(frontend_dist: Path | None, clock: Clock = system_clock) -> FastAPI:
    """Приложение с API и, если папка сборки есть, с фронтендом (ADR 0001).

    `clock` — источник «сейчас» (ADR 0006): тесты передают свои часы.
    """
    app = FastAPI(title="Call Booking API")
    app.state.clock = clock
    install_error_handlers(app)
    # Своё пустое хранилище у каждого приложения, а значит и у каждого теста (ADR 0003).
    app.state.storage = Storage()
    # Пути `/api` статика не забирает (`FrontendMount`), остальные пути страниц — её.
    app.include_router(api)
    if frontend_dist is not None and frontend_dist.is_dir():
        app.router.routes.append(
            FrontendMount("/", app=SpaStaticFiles(directory=frontend_dist), name="frontend")
        )
    return app


app = create_app(Path(dist) if (dist := os.environ.get("FRONTEND_DIST")) else None)

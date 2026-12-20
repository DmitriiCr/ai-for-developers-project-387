# Code generated from openapi/openapi.yaml by mise run generate. DO NOT EDIT.

from datetime import date as date_aliased
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import (
    MISSING,
    AwareDatetime,
    BaseModel,
    Field,
    RootModel,
    StrictBool,
    StrictInt,
    StrictStr,
)

from app.wire_types import Moment, Topic


class Booking(BaseModel):
    id: Annotated[
        UUID,
        Field(
            description="Идентификатор бронирования, его создаёт сервер. См. docs/product-rules.md, «Бронирование»."
        ),
    ]
    eventTypeId: Annotated[
        StrictStr,
        Field(
            description="Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца».",
            max_length=64,
            min_length=1,
            pattern="^[a-z0-9]+(-[a-z0-9]+)*$",
        ),
    ]
    start: Annotated[
        AwareDatetime,
        Field(
            description="Момент старта в UTC. См. docs/product-rules.md, «Время и часовой пояс»."
        ),
    ]
    end: Annotated[
        AwareDatetime,
        Field(
            description="Момент конца в UTC: старт плюс длительность типа встречи. См. docs/product-rules.md, «Бронирование»."
        ),
    ]
    guestName: Annotated[
        StrictStr,
        Field(
            description="Имя гостя, как он его ввёл. См. docs/product-rules.md, «Бронирование».",
            max_length=100,
            min_length=1,
            pattern="\\S",
        ),
    ]
    guestEmail: Annotated[
        StrictStr,
        Field(
            description="Email гостя, как он его ввёл. См. docs/product-rules.md, «Бронирование».",
            max_length=254,
            pattern="^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$",
        ),
    ]
    topic: Annotated[
        StrictStr | MISSING,
        Field(
            description="Тема разговора, уже обрезанная по краям; незаполненная тема в ответе отсутствует. См. docs/product-rules.md, «Бронирование».",
            max_length=500,
        ),
    ] = MISSING


class BookingRequest(BaseModel):
    eventTypeId: Annotated[
        StrictStr,
        Field(
            description="Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца».",
            max_length=64,
            min_length=1,
            pattern="^[a-z0-9]+(-[a-z0-9]+)*$",
        ),
    ]
    start: Annotated[
        Moment,
        Field(
            description="Момент старта с любым смещением. См. docs/product-rules.md, «Время и часовой пояс»."
        ),
    ]
    guestName: Annotated[
        StrictStr,
        Field(
            description="Имя гостя; не из одних пробелов. См. docs/product-rules.md, «Бронирование».",
            max_length=100,
            min_length=1,
            pattern="\\S",
        ),
    ]
    guestEmail: Annotated[
        StrictStr,
        Field(
            description="Email гостя. См. docs/product-rules.md, «Бронирование».",
            max_length=254,
            pattern="^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$",
        ),
    ]
    topic: Annotated[
        Topic | MISSING,
        Field(
            description="Тема разговора: необязательный текст гостя до 500 символов после обрезки краёв. См. docs/product-rules.md, «Бронирование».",
            max_length=500,
        ),
    ] = MISSING


class BookingWindowDay(BaseModel):
    date: Annotated[
        date_aliased,
        Field(
            description="Календарный день по поясу владельца. См. docs/product-rules.md, «Время и часовой пояс»."
        ),
    ]
    hasFreeSlots: Annotated[
        StrictBool,
        Field(
            description="Есть ли в этот день свободные старты для типа встречи. См. docs/product-rules.md, «Показ слотов»."
        ),
    ]


class BookingWindowDays(RootModel[list[BookingWindowDay]]):
    root: Annotated[
        list[BookingWindowDay],
        Field(
            description="Все дни окна записи по возрастанию. См. docs/product-rules.md, «Окно записи».",
            max_length=14,
            min_length=14,
        ),
    ]


class ErrorCode(StrEnum):
    validation_error = "validation_error"
    event_type_not_found = "event_type_not_found"
    outside_booking_window = "outside_booking_window"
    start_in_past = "start_in_past"
    start_off_grid = "start_off_grid"
    outside_working_hours = "outside_working_hours"
    slot_taken = "slot_taken"
    event_type_id_taken = "event_type_id_taken"
    not_found = "not_found"
    method_not_allowed = "method_not_allowed"
    internal_error = "internal_error"


class EventType(BaseModel):
    id: Annotated[
        StrictStr,
        Field(
            description="Идентификатор типа встречи, его задаёт владелец. См. docs/product-rules.md, «Типы встреч владельца».",
            max_length=64,
            min_length=1,
            pattern="^[a-z0-9]+(-[a-z0-9]+)*$",
        ),
    ]
    title: Annotated[
        StrictStr,
        Field(
            description="Название, которое гость видит в Каталоге типов встреч; не из одних пробелов. См. docs/product-rules.md, «Типы встреч владельца».",
            max_length=100,
            min_length=1,
            pattern="\\S",
        ),
    ]
    description: Annotated[
        StrictStr,
        Field(
            description="Описание для гостя, может быть пустым. См. docs/product-rules.md, «Типы встреч владельца».",
            max_length=1000,
        ),
    ]
    durationMinutes: Annotated[
        StrictInt,
        Field(
            description="Длительность в минутах. См. docs/product-rules.md, «Рабочие часы, шаг сетки и длительность».",
            ge=15,
            le=240,
            multiple_of=15,
        ),
    ]


class FieldError(BaseModel):
    field: Annotated[StrictStr, Field(description="Имя поля или параметра запроса.")]
    message: Annotated[StrictStr, Field(description="Текст для разработчика.")]


class OwnerProfile(BaseModel):
    name: Annotated[
        StrictStr,
        Field(description="Имя владельца в именительном падеже, его показывает шапка гостя."),
    ]
    timeZone: Annotated[
        StrictStr,
        Field(
            description="Пояс владельца, IANA-имя. См. docs/product-rules.md, «Время и часовой пояс»."
        ),
    ]


class Slot(BaseModel):
    start: Annotated[
        AwareDatetime,
        Field(
            description="Момент старта в UTC. См. docs/product-rules.md, «Время и часовой пояс»."
        ),
    ]


class ApiError(BaseModel):
    code: Annotated[ErrorCode, Field(description="Код ошибки, по нему интерфейс выбирает текст.")]
    message: Annotated[
        StrictStr, Field(description="Текст для разработчика, интерфейс его не показывает.")
    ]
    fields: Annotated[
        list[FieldError] | MISSING,
        Field(description="Нарушения схемы, только у `validation_error`."),
    ] = MISSING

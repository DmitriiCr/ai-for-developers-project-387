"""Ошибки API: одно тело `ApiError` у любой ошибки (docs/product-rules.md, «Ошибки API», ADR 0004).

Ошибку правила продукта маршрут бросает исключением `ApiFailure` с кодом из контракта.
Остальные ошибки (схема запроса, 404 и 405 роутера, необработанное исключение)
приводят к тому же телу обработчики из `install_error_handlers`. Только у путей `/api`:
страницы и файлы фронтенда отвечают обычными ответами FastAPI (ADR 0001).
"""

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.generated.models import ApiError, ErrorCode, FieldError

logger = logging.getLogger(__name__)

STATUS_BY_CODE: dict[ErrorCode, int] = {
    ErrorCode.validation_error: 422,
    ErrorCode.event_type_not_found: 422,
    ErrorCode.outside_booking_window: 422,
    ErrorCode.start_in_past: 422,
    ErrorCode.start_off_grid: 422,
    ErrorCode.outside_working_hours: 422,
    ErrorCode.slot_taken: 409,
    ErrorCode.event_type_id_taken: 409,
    ErrorCode.not_found: 404,
    ErrorCode.method_not_allowed: 405,
    ErrorCode.internal_error: 500,
}

API_PREFIX = "/api"


def is_api_path(path: str) -> bool:
    """Путь принадлежит API: `/api` или `/api/...` (ADR 0001)."""
    return path == API_PREFIX or path.startswith(API_PREFIX + "/")


# Части `loc` ошибки Pydantic, которые называют место параметра, а не поле.
_LOCATIONS = {"body", "query", "path", "header", "cookie"}


class ApiFailure(Exception):
    """Ошибка правила продукта: обработчик отдаёт `ApiError` со статусом по коду."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """`responses=` маршрута: его статусы ошибок и `default`, все с телом `ApiError`.

    Объявленный `default` ещё и не даёт FastAPI дописать свой ответ 422.
    """
    responses: dict[int | str, dict[str, Any]] = {
        status: {"model": ApiError} for status in statuses
    }
    responses["default"] = {"model": ApiError, "description": "An unexpected error response."}
    return responses


def error_response(
    code: ErrorCode,
    message: str,
    *,
    fields: list[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
    status: int | None = None,
) -> JSONResponse:
    """Ответ `ApiError`; статус — по коду, если `status` не задан явно."""
    # В сгенерированной модели отсутствие необязательного `fields` — MISSING, а не None.
    if fields is None:
        body = ApiError(code=code, message=message)
    else:
        body = ApiError(code=code, message=message, fields=fields)
    return JSONResponse(
        body.model_dump(mode="json", exclude_none=True),
        status_code=STATUS_BY_CODE[code] if status is None else status,
        headers=headers,
    )


def _field_name(loc: tuple[int | str, ...]) -> str | None:
    """`("body", "items", 0, "title")` → `items.0.title`; `None` — ошибка всего тела."""
    parts = loc[1:] if loc and loc[0] in _LOCATIONS else loc
    return ".".join(str(part) for part in parts) or None


def _field_errors(exc: RequestValidationError) -> list[FieldError]:
    fields = []
    for error in exc.errors():
        name = _field_name(tuple(error["loc"]))
        # Тело не JSON или не объект: ошибка относится ко всему телу, поля у неё нет.
        if error["type"] == "json_invalid" or name is None:
            continue
        fields.append(FieldError(field=name, message=f"Не проходит схему: {error['msg']}"))
    return fields


async def _on_api_failure(_request: Request, exc: ApiFailure) -> JSONResponse:
    return error_response(exc.code, exc.message)


async def _on_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(
        ErrorCode.validation_error,
        "Запрос не соответствует схеме",
        fields=_field_errors(exc),
    )


async def _on_http_error(request: Request, exc: HTTPException) -> Response:
    if not is_api_path(request.url.path):
        return await http_exception_handler(request, exc)
    match exc.status_code:
        case 404:
            return error_response(ErrorCode.not_found, "Не найдено")
        case 405:
            return error_response(
                ErrorCode.method_not_allowed,
                f"Метод {request.method} не поддерживается",
                headers=exc.headers,
            )
        case 400:
            # FastAPI не смог прочитать тело (например, байты не в UTF-8): тело не JSON.
            return error_response(ErrorCode.validation_error, "Тело не JSON", fields=[])
        case status if 400 <= status < 500:
            # Запрос отклонён до правил продукта (например, 413): статус клиента сохраняется.
            return error_response(
                ErrorCode.validation_error,
                f"Запрос отклонён: {exc.detail}",
                fields=[],
                headers=exc.headers,
                status=status,
            )
        case _:
            return await _on_unexpected_error(request, exc)


async def _on_unexpected_error(request: Request, exc: Exception) -> Response:
    logger.error("Необработанная ошибка: %s %s", request.method, request.url.path, exc_info=exc)
    if not is_api_path(request.url.path):
        return PlainTextResponse("Internal Server Error", status_code=500)
    return error_response(ErrorCode.internal_error, "Внутренняя ошибка сервера")


class UnexpectedErrorMiddleware:
    """Необработанное исключение → ответ 500 и ровно одна запись в лог.

    Не обработчик `Exception`: его Starlette вызывает в `ServerErrorMiddleware`, которое после
    ответа бросает исключение дальше, и uvicorn пишет его в лог второй раз. Этот слой стоит
    внутри и исключение дальше не бросает. Если ответ уже начат, заменить его нечем:
    исключение уходит серверу как есть.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            if response_started:
                raise
            response = await _on_unexpected_error(Request(scope), exc)
            await response(scope, receive, send)


def install_error_handlers(app: FastAPI) -> None:
    # Декоратор `exception_handler`, а не `add_exception_handler`: тип второго принимает
    # только обработчик любого `Exception`, а у обработчиков здесь точный тип исключения.
    app.exception_handler(ApiFailure)(_on_api_failure)
    app.exception_handler(RequestValidationError)(_on_validation_error)
    app.exception_handler(HTTPException)(_on_http_error)
    app.add_middleware(UnexpectedErrorMiddleware)

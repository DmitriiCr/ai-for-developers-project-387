"""Приложение и контракт `openapi/openapi.yaml` не расходятся (ADR 0004)."""

from typing import Any

import pytest
from httpx2 import Request, Response

from app.main import create_app
from tests.contract import check_response, load_contract

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def operations(openapi: dict[str, Any]) -> dict[tuple[str, str], tuple[str, set[str]]]:
    """(путь, метод) → (operationId, статусы ответов)."""
    return {
        (path, method): (operation["operationId"], set(operation["responses"]))
        for path, path_item in openapi["paths"].items()
        for method, operation in path_item.items()
        if method in HTTP_METHODS
    }


def test_app_openapi_matches_contract() -> None:
    app_openapi = create_app(None).openapi()

    assert operations(app_openapi) == operations(load_contract())


def test_app_openapi_has_no_fastapi_validation_models() -> None:
    schemas = create_app(None).openapi().get("components", {}).get("schemas", {})

    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas


def response(method: str, path: str, status: int, body: object) -> Response:
    return Response(status, json=body, request=Request(method, f"http://testserver{path}"))


DAYS_PATH = "/api/event-types/consultation/days"


def window_days(count: int) -> list[dict[str, Any]]:
    return [{"date": f"2026-12-{day:02}", "hasFreeSlots": True} for day in range(1, count + 1)]


def test_contract_check_accepts_declared_status_and_body() -> None:
    check_response(response("GET", "/api/event-types", 200, []))
    check_response(response("GET", DAYS_PATH, 200, window_days(14)))
    check_response(
        response("GET", "/api/event-types", 500, {"code": "internal_error", "message": "x"})
    )


@pytest.mark.parametrize(
    ("method", "path", "status", "body"),
    [
        pytest.param("GET", "/api/event-types", 200, [{"id": "a"}], id="body-off-schema"),
        pytest.param("GET", "/api/event-types", 404, {"detail": "Not Found"}, id="detail-body"),
        pytest.param(
            "GET", "/api/event-types", 422, {"code": "nope", "message": "x"}, id="unknown-code"
        ),
        pytest.param("GET", "/api/nope", 404, {"detail": "Not Found"}, id="unknown-path"),
        pytest.param("GET", "/api/nope", 200, [], id="success-off-contract"),
        pytest.param("GET", DAYS_PATH, 200, window_days(13), id="thirteen-window-days"),
        pytest.param("GET", DAYS_PATH, 200, window_days(15), id="fifteen-window-days"),
    ],
)
def test_contract_check_rejects_response_off_contract(
    method: str, path: str, status: int, body: object
) -> None:
    with pytest.raises(AssertionError):
        check_response(response(method, path, status, body))

"""Форма ошибок API: docs/product-rules.md, «Ошибки API», ADR 0004.

Статус, `code` и `fields` сравниваются точно, у `message` — только что это непустая строка.
Ошибки, которых у маршрутов контракта пока нет, вызывают маршруты, добавленные тестом.
"""

import datetime as dt
import logging
from typing import Annotated, Any

import pytest
from fastapi import FastAPI, HTTPException, Query
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import AwareDatetime, BaseModel, Field

from app.errors import ApiFailure, error_responses
from app.generated.models import ErrorCode
from tests.contract import ContractClient


def assert_api_error(
    response: Response, status: int, code: str, fields: list[str] | None = None
) -> dict[str, Any]:
    body = response.json()
    assert response.status_code == status
    assert body["code"] == code
    assert isinstance(body["message"], str)
    assert body["message"].strip()
    if fields is None:
        assert "fields" not in body
    else:
        assert [item["field"] for item in body["fields"]] == fields
        assert all(isinstance(item["message"], str) and item["message"] for item in body["fields"])
    return body


def test_unknown_api_path_is_not_found(client: ContractClient) -> None:
    assert_api_error(client.get("/api/nope"), 404, "not_found")


def test_unsupported_method_is_method_not_allowed(client: ContractClient) -> None:
    response = client.request("DELETE", "/api/event-types")

    assert_api_error(response, 405, "method_not_allowed")
    assert response.headers["allow"] == "GET"


class ProbeItem(BaseModel):
    title: Annotated[str, Field(min_length=1)]


class ProbeBody(BaseModel):
    guestName: Annotated[str, Field(min_length=1)]
    start: AwareDatetime
    items: list[ProbeItem]


@pytest.fixture
def probe_app(app: FastAPI) -> FastAPI:
    """Приложение теста с маршрутами, которые вызывают ошибки разных видов."""

    @app.post("/api/probe", responses=error_responses(422))
    def probe(body: ProbeBody, date: Annotated[dt.date, Query()]) -> None:
        del body, date

    @app.get("/api/probe/rule", responses=error_responses(409))
    def probe_rule() -> None:
        raise ApiFailure(ErrorCode.slot_taken, "Слот пересекается с бронированием")

    @app.get("/api/probe/crash")
    def probe_crash() -> None:
        msg = "секретная подробность сбоя"
        raise RuntimeError(msg)

    @app.get("/api/probe/http/{status}")
    def probe_http(status: int) -> None:
        raise HTTPException(status)

    @app.get("/probe-page/crash")
    def probe_page_crash() -> None:
        msg = "сбой вне API"
        raise RuntimeError(msg)

    return app


def test_schema_errors_come_all_at_once_with_field_names(probe_app: FastAPI) -> None:
    client = ContractClient(probe_app)

    response = client.post(
        "/api/probe",
        params={"date": "2026-13-01"},
        json={"guestName": "", "start": "2026-12-11T10:00:00", "items": [{"title": ""}]},
    )

    assert_api_error(
        response, 422, "validation_error", ["date", "guestName", "start", "items.0.title"]
    )


@pytest.mark.parametrize(
    "request_body",
    [
        pytest.param({"content": b"{not json"}, id="not-json"),
        pytest.param({"content": b"\xff\xfe"}, id="not-utf8"),
        pytest.param({"json": ["guestName"]}, id="not-object"),
    ],
)
def test_body_that_is_not_a_json_object_has_empty_fields(
    probe_app: FastAPI, request_body: dict[str, Any]
) -> None:
    client = ContractClient(probe_app)

    response = client.post(
        "/api/probe",
        params={"date": "2026-12-11"},
        headers={"content-type": "application/json"},
        **request_body,
    )

    assert_api_error(response, 422, "validation_error", [])


def test_product_rule_failure_has_status_by_code(probe_app: FastAPI) -> None:
    client = ContractClient(probe_app)

    assert_api_error(client.get("/api/probe/rule"), 409, "slot_taken")


def test_unexpected_error_is_internal_error_and_logged(
    probe_app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    client = ContractClient(probe_app, raise_server_exceptions=False)

    with caplog.at_level(logging.ERROR):
        response = client.get("/api/probe/crash")

    body = assert_api_error(response, 500, "internal_error")
    assert set(body) == {"code", "message"}
    assert "секретная подробность сбоя" not in response.text
    logged = [record.exc_info[1] for record in caplog.records if record.exc_info]
    assert [str(exc) for exc in logged] == ["секретная подробность сбоя"]


def test_unexpected_error_is_not_raised_to_server(probe_app: FastAPI) -> None:
    # Исключение, которое ушло бы дальше ответа, сервер (uvicorn) записал бы в лог второй раз.
    client = ContractClient(probe_app, raise_server_exceptions=True)

    assert_api_error(client.get("/api/probe/crash"), 500, "internal_error")


@pytest.mark.parametrize("status", [401, 413])
def test_other_client_http_error_keeps_status_as_validation_error(
    probe_app: FastAPI, caplog: pytest.LogCaptureFixture, status: int
) -> None:
    client = ContractClient(probe_app)

    with caplog.at_level(logging.ERROR):
        response = client.get(f"/api/probe/http/{status}")

    assert_api_error(response, status, "validation_error", [])
    assert caplog.records == []


def test_crash_outside_api_is_plain_server_error(probe_app: FastAPI) -> None:
    client = TestClient(probe_app, raise_server_exceptions=False)

    response = client.get("/probe-page/crash")

    assert response.status_code == 500
    assert "internal_error" not in response.text

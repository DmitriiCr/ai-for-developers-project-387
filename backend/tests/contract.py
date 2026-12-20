"""Сверка ответов API-тестов с контрактом `openapi/openapi.yaml` (ADR 0004, ADR 0006).

`ContractClient` — обёртка над `TestClient`: каждый ответ проверяется по операции
контракта. Статус должен быть объявлен у операции (или покрыт её `default`), тело —
проходить схему ответа. Ответ на путь или метод, которых в контракте нет, должен быть
ошибкой с телом `ApiError`: так отвечают неизвестный путь, 405 и маршруты, которые
тест добавил в приложение сам.
"""

import re
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from jsonschema import Draft4Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "openapi" / "openapi.yaml"
# Адрес, под которым контракт лежит в реестре схем: `$ref` вида `#/components/...`
# разрешаются относительно него.
CONTRACT_URI = "urn:call-booking:openapi"
API_ERROR_SCHEMA = {"$ref": "#/components/schemas/ApiError"}


@cache
def load_contract() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))


@cache
def _registry() -> Registry:
    return Registry().with_resource(
        CONTRACT_URI, Resource(contents=load_contract(), specification=DRAFT4)
    )


def find_operation(method: str, path: str) -> dict[str, Any] | None:
    """Операция контракта для метода и пути запроса или `None`, если её нет.

    Из нескольких подходящих шаблонов выбирается тот, где меньше параметров:
    литеральный путь точнее шаблонного.
    """
    candidates = []
    for template, path_item in load_contract()["paths"].items():
        pattern = re.sub(r"\\\{[^/]+?\\\}", "[^/]+", re.escape(template))
        if re.fullmatch(pattern, path) and method.lower() in path_item:
            candidates.append((template.count("{"), path_item[method.lower()]))
    if not candidates:
        return None
    return min(candidates, key=lambda candidate: candidate[0])[1]


def _anchored(schema: Any) -> Any:
    """Копия схемы, где локальные `$ref` (`#/components/...`) указывают в контракт."""
    if isinstance(schema, dict):
        return {
            key: CONTRACT_URI + value
            if key == "$ref" and isinstance(value, str) and value.startswith("#")
            else _anchored(value)
            for key, value in schema.items()
        }
    if isinstance(schema, list):
        return [_anchored(item) for item in schema]
    return schema


def _validate(body: Any, schema: dict[str, Any]) -> None:
    validator = Draft4Validator(_anchored(schema), registry=_registry())
    errors = list(validator.iter_errors(body))
    assert not errors, "Тело не проходит схему контракта:\n" + "\n".join(
        f"{list(error.absolute_path)}: {error.message}" for error in errors
    )


def check_response(response: Response) -> None:
    """Падает с `AssertionError`, если ответ не совпадает с контрактом."""
    method = response.request.method
    path = response.request.url.path
    where = f"{method} {path} → {response.status_code}"
    operation = find_operation(method, path)
    if operation is None:
        assert response.status_code >= 400, f"{where}: операции нет в контракте"
        _validate(response.json(), API_ERROR_SCHEMA)
        return

    responses = operation["responses"]
    declared = responses.get(str(response.status_code), responses.get("default"))
    assert declared is not None, f"{where}: статус не объявлен у {operation['operationId']}"
    content = declared.get("content")
    if content is None:
        assert response.content == b"", f"{where}: у ответа без тела в контракте есть тело"
        return
    _validate(response.json(), content["application/json"]["schema"])


class ContractClient:
    """`TestClient`, который сверяет с контрактом каждый ответ."""

    def __init__(self, app: FastAPI, *, raise_server_exceptions: bool = True) -> None:
        self._client = TestClient(app, raise_server_exceptions=raise_server_exceptions)

    def request(self, method: str, url: str, **kwargs: Any) -> Response:
        response = self._client.request(method, url, **kwargs)
        check_response(response)
        return response

    def get(self, url: str, **kwargs: Any) -> Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> Response:
        return self.request("POST", url, **kwargs)

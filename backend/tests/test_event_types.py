"""Типы встреч через API: docs/product-rules.md, «Каталог типов встреч»,
«Страница типа встречи», «Типы встреч владельца», «Хранение данных»."""

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from httpx2 import Response

from tests.contract import ContractClient
from tests.test_api_errors import assert_api_error

CONSULTATION: dict[str, Any] = {
    "id": "consultation",
    "title": "Консультация",
    "description": "Разберём ваш вопрос",
    "durationMinutes": 30,
}
REVIEW: dict[str, Any] = {
    "id": "review-2",
    "title": "Разбор проекта",
    "description": "",
    "durationMinutes": 240,
}


def create(client: ContractClient, event_type: dict[str, Any]) -> Response:
    return client.post("/api/owner/event-types", json=event_type)


def test_list_event_types_is_empty_on_start(client: ContractClient) -> None:
    response = client.get("/api/event-types")

    assert response.status_code == 200
    assert response.json() == []


def test_created_event_type_is_returned_and_listed(client: ContractClient) -> None:
    response = create(client, CONSULTATION)

    assert response.status_code == 201
    assert response.json() == CONSULTATION
    assert client.get("/api/event-types").json() == [CONSULTATION]


def test_event_types_are_listed_in_creation_order(client: ContractClient) -> None:
    # Порядок создания не совпадает с алфавитным порядком id.
    create(client, REVIEW)
    create(client, CONSULTATION)

    assert client.get("/api/event-types").json() == [REVIEW, CONSULTATION]


def test_event_type_is_read_by_id(client: ContractClient) -> None:
    create(client, CONSULTATION)
    create(client, REVIEW)

    response = client.get("/api/event-types/review-2")

    assert response.status_code == 200
    assert response.json() == REVIEW


def test_unknown_event_type_id_is_not_found(client: ContractClient) -> None:
    create(client, CONSULTATION)

    assert_api_error(client.get("/api/event-types/short-call"), 404, "not_found")


@pytest.mark.parametrize("event_type_id", ["Consultation", "short--call", "call-", "a" * 65])
def test_event_type_id_off_format_in_path_is_validation_error(
    client: ContractClient, event_type_id: str
) -> None:
    response = client.get(f"/api/event-types/{event_type_id}")

    assert_api_error(response, 422, "validation_error", ["eventTypeId"])


def test_taken_id_is_conflict_and_keeps_first_event_type(client: ContractClient) -> None:
    create(client, CONSULTATION)

    response = create(client, REVIEW | {"id": CONSULTATION["id"]})

    assert_api_error(response, 409, "event_type_id_taken")
    assert client.get("/api/event-types").json() == [CONSULTATION]


def test_violations_in_several_fields_are_one_validation_error(client: ContractClient) -> None:
    response = create(
        client,
        {"id": "Bad Id", "title": " ", "description": "о" * 1001, "durationMinutes": 20},
    )

    assert_api_error(
        response, 422, "validation_error", ["id", "title", "description", "durationMinutes"]
    )
    assert client.get("/api/event-types").json() == []


@pytest.mark.parametrize("duration", ["60", 60.0, True])
def test_duration_not_a_json_integer_is_validation_error(
    client: ContractClient, duration: object
) -> None:
    response = create(client, CONSULTATION | {"durationMinutes": duration})

    assert_api_error(response, 422, "validation_error", ["durationMinutes"])
    assert client.get("/api/event-types").json() == []


@pytest.mark.parametrize("field", ["id", "title", "description"])
def test_text_field_given_a_number_is_validation_error(client: ContractClient, field: str) -> None:
    response = create(client, CONSULTATION | {field: 1})

    assert_api_error(response, 422, "validation_error", [field])


def test_same_id_sent_concurrently_creates_exactly_one_event_type(
    client: ContractClient,
) -> None:
    # Страховка от регрессии, а не доказательство атомарности (ADR 0003).
    threads = 20
    barrier = threading.Barrier(threads)

    def send(number: int) -> Response:
        barrier.wait()
        return create(client, CONSULTATION | {"title": f"Консультация {number}"})

    with ThreadPoolExecutor(max_workers=threads) as pool:
        responses = list(pool.map(send, range(threads)))

    created = [response for response in responses if response.status_code == 201]
    assert len(created) == 1
    for response in responses:
        if response.status_code != 201:
            assert_api_error(response, 409, "event_type_id_taken")
    assert client.get("/api/event-types").json() == [created[0].json()]

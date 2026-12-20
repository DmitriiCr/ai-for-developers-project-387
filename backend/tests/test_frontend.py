from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.contract import ContractClient

INDEX_HTML = "<!doctype html><title>Календарь звонков</title>"
ASSET_JS = "console.log('app')"
FAVICON_SVG = "<svg/>"


@pytest.fixture
def frontend_dist(tmp_path: Path) -> Path:
    (tmp_path / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-abc123.js").write_text(ASSET_JS, encoding="utf-8")
    (tmp_path / "favicon.svg").write_text(FAVICON_SVG, encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(frontend_dist: Path) -> TestClient:
    return TestClient(create_app(frontend_dist))


@pytest.fixture
def api_client(frontend_dist: Path) -> ContractClient:
    """Запросы к API рядом с фронтендом, ответы сверяются с контрактом."""
    return ContractClient(create_app(frontend_dist))


@pytest.mark.parametrize("path", ["/", "/book"])
def test_page_paths_serve_index_html(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == INDEX_HTML


@pytest.mark.parametrize(
    ("path", "body"), [("/assets/index-abc123.js", ASSET_JS), ("/favicon.svg", FAVICON_SVG)]
)
def test_build_file_is_served_as_is(client: TestClient, path: str, body: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert response.text == body


def test_missing_asset_is_404_not_index_html(client: TestClient) -> None:
    response = client.get("/assets/nope.js")

    assert response.status_code == 404
    assert response.text != INDEX_HTML
    assert "not_found" not in response.text  # тело ApiError только у путей /api (ADR 0001)


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("path", ["/api/nope", "/api/assets/index-abc123.js", "/api/"])
def test_unknown_api_path_is_not_found_not_index_html(
    api_client: ContractClient, method: str, path: str
) -> None:
    response = api_client.request(method, path)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_unsupported_api_method_is_not_masked_by_frontend(api_client: ContractClient) -> None:
    response = api_client.request("POST", "/api/event-types")

    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"


def test_api_still_answers_next_to_frontend(api_client: ContractClient) -> None:
    response = api_client.get("/api/event-types")

    assert response.status_code == 200
    assert response.json() == []


def test_missing_build_folder_serves_api_only(tmp_path: Path) -> None:
    app = create_app(tmp_path / "missing")

    assert ContractClient(app).get("/api/event-types").json() == []
    for path in ["/", "/book"]:
        response = TestClient(app).get(path)
        assert response.status_code == 404
        assert "not_found" not in response.text

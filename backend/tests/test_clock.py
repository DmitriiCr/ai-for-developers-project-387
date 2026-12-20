"""«Сейчас» приходит из часов, переданных в фабрику приложения (ADR 0006)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import NowDep
from tests.clock import FakeClock
from tests.e2e_server import create_e2e_app


def add_now_probe(app: FastAPI) -> TestClient:
    """Маршрут теста, который отдаёт «сейчас» запроса, и клиент к нему."""

    @app.get("/api/probe/now")
    def probe_now(now: NowDep) -> str:
        return now.isoformat()

    return TestClient(app)


def test_fake_clock_starts_at_reference_moment() -> None:
    assert FakeClock()() == datetime(2026, 12, 10, 9, 0, tzinfo=UTC)


def test_route_reads_now_from_app_clock_on_each_request(app: FastAPI, clock: FakeClock) -> None:
    client = add_now_probe(app)

    assert client.get("/api/probe/now").json() == "2026-12-10T09:00:00+00:00"

    clock.advance(timedelta(hours=12))

    assert client.get("/api/probe/now").json() == "2026-12-10T21:00:00+00:00"


@pytest.fixture
def frontend_dist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path))
    return tmp_path


@pytest.mark.usefixtures("frontend_dist")
def test_e2e_app_clock_stands_at_reference_moment_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("E2E_NOW", raising=False)

    assert (
        add_now_probe(create_e2e_app()).get("/api/probe/now").json() == "2026-12-10T09:00:00+00:00"
    )


@pytest.mark.usefixtures("frontend_dist")
def test_e2e_app_clock_is_frozen_at_e2e_now_in_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("E2E_NOW", "2026-12-11T17:30:00+03:00")
    client = add_now_probe(create_e2e_app())

    assert client.get("/api/probe/now").json() == "2026-12-11T14:30:00+00:00"
    assert client.get("/api/probe/now").json() == "2026-12-11T14:30:00+00:00"


@pytest.mark.usefixtures("frontend_dist")
def test_e2e_now_without_offset_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("E2E_NOW", "2026-12-11T17:30:00")

    with pytest.raises(ValueError, match="E2E_NOW"):
        create_e2e_app()

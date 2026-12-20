import time as time_module
from collections.abc import Iterator

import pytest
from fastapi import FastAPI

from app.main import create_app
from tests.clock import FakeClock
from tests.contract import ContractClient


@pytest.fixture
def clock() -> FakeClock:
    """Часы приложения теста, стоят на опорном моменте, пока тест их не сдвинет."""
    return FakeClock()


@pytest.fixture
def app(clock: FakeClock) -> FastAPI:
    """Приложение без фронтенда с часами `clock` и своим пустым хранилищем."""
    return create_app(None, clock)


@pytest.fixture
def client(app: FastAPI) -> ContractClient:
    """Клиент API-тестов: каждый ответ сверяется с openapi/openapi.yaml."""
    return ContractClient(app)


@pytest.fixture(
    params=[None, "America/New_York", "Asia/Vladivostok"],
    ids=["process-tz-unchanged", "process-tz-America/New_York", "process-tz-Asia/Vladivostok"],
)
def process_time_zone(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Тест идёт и под поясом процесса, отличным от пояса владельца.

    Модули правил времени включают его через `pytestmark = pytest.mark.usefixtures(...)`.

    Пояс процесса меняется через TZ и time.tzset, которого нет под Windows.
    """
    zone = request.param
    if zone is None:
        yield
        return
    if not hasattr(time_module, "tzset"):
        pytest.skip("time.tzset недоступен под Windows")
    monkeypatch.setenv("TZ", zone)
    time_module.tzset()
    yield
    monkeypatch.undo()
    time_module.tzset()

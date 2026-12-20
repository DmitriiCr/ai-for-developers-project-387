"""Точка входа сервера браузерных тестов (ADR 0006).

Запуск из `backend/`: `uvicorn tests.e2e_server:create_e2e_app --factory`.
Его делает `e2e/playwright.config.ts`. Модуль лежит вне `app/`, поэтому в
Docker-образ не попадает: подменить «сейчас» в рабочем образе нельзя.

Часы застывшие: «сейчас» — момент RFC 3339 со смещением из `E2E_NOW`, по умолчанию
опорный момент тестов. `E2E_NOW` читает только этот модуль.
"""

import os
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI

from app.main import create_app
from tests.clock import REFERENCE_NOW


def _frozen_now() -> datetime:
    value = os.environ.get("E2E_NOW")
    if value is None:
        return REFERENCE_NOW
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        msg = f"E2E_NOW без смещения: {value}. Нужен момент вида 2026-12-10T09:00:00Z"
        raise ValueError(msg)
    return moment.astimezone(UTC)


def create_e2e_app() -> FastAPI:
    """Приложение со сборкой фронтенда из обязательной `FRONTEND_DIST` и застывшими часами."""
    frontend_dist = Path(os.environ["FRONTEND_DIST"])
    if not (frontend_dist / "index.html").is_file():
        msg = f"Нет сборки фронтенда в {frontend_dist}: запустите mise run e2e"
        raise RuntimeError(msg)
    now = _frozen_now()
    return create_app(frontend_dist, lambda: now)

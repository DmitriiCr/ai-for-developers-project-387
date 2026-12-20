"""Модели, сгенерированные из контракта, принимают только моменты со смещением.

Правила: docs/product-rules.md, раздел «Время и часовой пояс», ADR 0002.
Модель генерируется с той же конфигурацией `[tool.datamodel-codegen]`, что и `mise run generate`.
"""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest
from datamodel_code_generator import generate, load_pyproject_config
from pydantic import BaseModel, ValidationError

from app.owner_time import to_utc

BACKEND_DIR = Path(__file__).resolve().parents[1]

OPENAPI_FRAGMENT = {
    "openapi": "3.0.0",
    "info": {"title": "Фрагмент для теста", "version": "0.0.0"},
    "paths": {},
    "components": {
        "schemas": {
            "Meeting": {
                "type": "object",
                "required": ["startsAt"],
                "properties": {"startsAt": {"type": "string", "format": "date-time"}},
            },
        },
    },
}


@pytest.fixture(scope="module")
def meeting_model(tmp_path_factory: pytest.TempPathFactory) -> type[BaseModel]:
    output = tmp_path_factory.mktemp("generated") / "models.py"
    # Замены типов полей контракта (`type-overrides`) к фрагменту не относятся.
    config = load_pyproject_config(BACKEND_DIR, overrides={"output": output, "type_overrides": {}})
    generate(OPENAPI_FRAGMENT, config=config)

    spec = importlib.util.spec_from_file_location("generated_fragment_models", output)
    assert spec is not None
    assert spec.loader is not None
    module: ModuleType = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model: type[BaseModel] = module.Meeting
    return model


@pytest.mark.parametrize("moment", ["2026-12-08T10:00:00+03:00", "2026-12-08T07:00:00.000Z"])
def test_moment_with_offset_is_accepted(meeting_model: type[BaseModel], moment: str) -> None:
    meeting = meeting_model.model_validate({"startsAt": moment})

    assert meeting.model_dump() == {"startsAt": datetime(2026, 12, 8, 7, tzinfo=UTC)}


def test_moment_without_offset_is_rejected(meeting_model: type[BaseModel]) -> None:
    with pytest.raises(ValidationError) as error:
        meeting_model.model_validate({"startsAt": "2026-12-08T10:00:00"})

    assert [item["type"] for item in error.value.errors()] == ["timezone_aware"]


def test_moment_in_utc_is_serialized_with_z_and_without_fractions(
    meeting_model: type[BaseModel],
) -> None:
    received = meeting_model.model_validate({"startsAt": "2026-12-08T10:00:00.000+03:00"})
    in_utc = to_utc(received.model_dump()["startsAt"])

    meeting = meeting_model.model_validate({"startsAt": in_utc})

    assert meeting.model_dump(mode="json") == {"startsAt": "2026-12-08T07:00:00Z"}

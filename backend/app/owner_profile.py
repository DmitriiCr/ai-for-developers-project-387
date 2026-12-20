"""Профиль владельца: имя и пояс (docs/product-rules.md, «Владелец и роли», ADR 0005).

Владелец один и задан константами бэкенда. Пояс берётся из модуля времени владельца:
своего литерала пояса здесь нет.
"""

from typing import Final

from app.generated.models import OwnerProfile
from app.owner_time import OWNER_TIME_ZONE_NAME

OWNER_NAME: Final = "Дмитрий"

OWNER_PROFILE: Final = OwnerProfile(name=OWNER_NAME, timeZone=OWNER_TIME_ZONE_NAME)

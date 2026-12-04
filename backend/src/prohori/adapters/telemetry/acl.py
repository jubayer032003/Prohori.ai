from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ALIASES = {
    "http.method": "http.request.method",
    "http.target": "url.path",
    "service.name": "service.name",
}


@dataclass(frozen=True, slots=True)
class NormalizedAttributes:
    values: dict[str, Any]
    raw: dict[str, Any]
    conflicts: tuple[str, ...]


def normalize_attributes(raw: dict[str, Any]) -> NormalizedAttributes:
    values = dict(raw)
    conflicts: list[str] = []
    for legacy, current in ALIASES.items():
        if legacy in raw and current in raw and raw[legacy] != raw[current]:
            conflicts.append(current)
        elif legacy in raw and current not in values:
            values[current] = raw[legacy]
    return NormalizedAttributes(values, dict(raw), tuple(conflicts))

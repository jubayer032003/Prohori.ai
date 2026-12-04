from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ALLOWED_PROVENANCE = {"official", "specification-derived", "synthetic", "operator-captured"}


@dataclass(frozen=True, slots=True)
class ValidationReport:
    valid: bool
    errors: tuple[str, ...]
    checksum: str


@dataclass(frozen=True, slots=True)
class ScenarioFixture:
    manifest: dict[str, Any]
    records: tuple[dict[str, Any], ...]
    report: ValidationReport


class FixtureLoader:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def list(self) -> list[dict[str, Any]]:
        values = []
        for path in sorted(self.root.glob("*/manifest.json")):
            try:
                values.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return values

    def load(self, scenario_id: str) -> ScenarioFixture:
        if not scenario_id or any(
            char not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for char in scenario_id
        ):
            raise ValueError("invalid scenario id")
        directory = self.root / scenario_id
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        dataset = manifest["dataset"]
        if (
            not isinstance(dataset, str)
            or Path(dataset).name != dataset
            or not dataset.endswith(".json")
        ):
            raise ValueError("Invalid fixture dataset filename")
        data_path = (directory / dataset).resolve()
        if data_path.parent != directory.resolve() or not directory.resolve().is_relative_to(
            self.root.resolve()
        ):
            raise ValueError("Fixture dataset is outside its scenario directory")
        raw = data_path.read_bytes()
        checksum = hashlib.sha256(raw).hexdigest()
        errors: list[str] = []
        if manifest.get("provenance") not in ALLOWED_PROVENANCE:
            errors.append("unsupported provenance")
        if manifest.get("sha256") != checksum:
            errors.append("dataset checksum mismatch")
        records = json.loads(raw)
        required = {"kind", "service_id", "original_timestamp", "attributes"}
        for index, record in enumerate(records):
            missing = required - set(record)
            if missing:
                errors.append(f"record {index} missing {sorted(missing)}")
        report = ValidationReport(not errors, tuple(errors), checksum)
        if errors:
            raise ValueError("; ".join(errors))
        return ScenarioFixture(manifest, tuple(records), report)

import json
import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from yaml.nodes import MappingNode
from yaml.tokens import AliasToken, AnchorToken, TagToken

from prohori.domain.attribution.investigation import Change, ObjectIdentity, configuration_diff
from prohori.domain.value_objects import ensure_aware

_SENSITIVE = re.compile(r"password|secret|token|api[_-]?key|credential|private[_-]?key", re.I)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[redacted]" if _SENSITIVE.search(key) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


class SnapshotLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        if any(not isinstance(key, str) for key in keys) or len(set(keys)) != len(keys):
            raise ValueError("Configuration keys must be unique strings")
        return super().construct_mapping(node, deep=deep)


def configuration(value: Any) -> dict:
    if isinstance(value, str):
        if len(value) > 32_768:
            raise ValueError("Configuration snapshot exceeds the byte budget")
        try:
            if any(
                isinstance(token, (AliasToken, AnchorToken, TagToken)) for token in yaml.scan(value)
            ):
                raise ValueError("Aliases, anchors and explicit YAML tags are unsupported")
            value = yaml.load(value, Loader=SnapshotLoader)
        except yaml.YAMLError as exc:
            raise ValueError("Malformed configuration snapshot") from exc
    if not isinstance(value, dict) or len(json.dumps(value, allow_nan=False)) > 32_768:
        raise ValueError("Expected a bounded JSON-compatible configuration mapping")
    return value


def decode_change(row: dict, source: str, locator: str, provenance: str, offset=None) -> Change:
    def effective(value):
        if not value:
            return None
        timestamp = ensure_aware(datetime.fromisoformat(value))
        return timestamp + offset if offset is not None else timestamp

    obj = ObjectIdentity(**row["object"])
    if not all(
        isinstance(value, str) and 0 < len(value) <= 200
        for value in (
            obj.kind,
            obj.namespace,
            obj.name,
            obj.service,
            row["id"],
        )
    ):
        raise ValueError("Invalid change identity")
    before, after = configuration(row["before"]), configuration(row["after"])
    metadata = {
        key: row[key]
        for key in (
            "repository",
            "path",
            "commit",
            "author",
            "merger",
            "actor",
            "bot",
            "service_account",
            "controller",
            "message",
            "change_record_id",
            "sync_status",
            "drift",
            "self_healing",
            "authored_at",
            "committed_at",
            "merged_at",
            "synced_at",
            "effective_at",
        )
        if isinstance(row.get(key), (str, bool))
    }
    metadata = {
        key: value[:1000] if isinstance(value, str) else value for key, value in metadata.items()
    }
    fields = tuple(
        replace(field, before=_redact(field.before), after=_redact(field.after))
        for field in configuration_diff(before, after)
        if not any(_SENSITIVE.search(segment) for segment in field.path)
    )
    return Change(
        row["id"],
        source,
        obj,
        effective(row.get("effective_at")),
        fields,
        locator,
        provenance,
        metadata,
    )


def read_export(root: Path, source: str) -> tuple[dict, str]:
    path = root / f"{source}.json"
    with path.open("rb") as file:
        raw = file.read(524_289)
    if len(raw) > 524_288:
        raise ValueError("Change source exceeds byte budget")
    result = json.loads(raw)
    if not isinstance(result, dict) or not isinstance(result.get("records"), list):
        raise ValueError("Invalid change export")
    return result, f"{source}.json"

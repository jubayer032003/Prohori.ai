"""Import one development configuration from an isolated repository snapshot."""

import argparse
import asyncio
import json
import re
from datetime import datetime
from pathlib import Path

from prohori.bootstrap import build_container
from prohori.domain.value_objects import ensure_aware


async def seed(arguments):
    container = build_container()
    try:
        if container.remediation is None:
            raise ValueError("Development remediation simulator is disabled")
        with arguments.snapshot.open("rb") as handle:
            raw = handle.read(65537)
        if len(raw) > 65536 or not re.fullmatch(r"[0-9a-f]{40}", arguments.revision):
            raise ValueError("Provide a bounded JSON snapshot and a full Git revision")
        snapshot = json.loads(raw)
        target = snapshot["target"]
        config = snapshot["configuration"]
        if (
            set(target) != {"kind", "namespace", "name", "service"}
            or target["kind"] != "DestinationRule"
            or any(not isinstance(value, str) or not value for value in target.values())
            or config["kind"] != target["kind"]
            or config["metadata"]["name"] != target["name"]
            or config["metadata"]["namespace"] != target["namespace"]
        ):
            raise ValueError("Snapshot identity does not match the exact target")
        if target["service"] not in {"ledger-service", "fx-rates-service", "fx-rates-cache"}:
            raise ValueError("Target is not an allowed development workload")
        changed_at = ensure_aware(datetime.fromisoformat(arguments.changed_at))
        await container.remediation.simulator.seed(target, config, arguments.revision, changed_at)
        print("Simulator snapshot imported. Existing targets are preserved.")
    finally:
        await container.database.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--changed-at", required=True)
    asyncio.run(seed(parser.parse_args()))


if __name__ == "__main__":
    main()

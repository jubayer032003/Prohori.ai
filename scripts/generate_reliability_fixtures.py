"""Generate a replayable development fixture from explicit request volume and policies."""

import argparse
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random

ORIGIN = datetime(2026, 1, 15, 10, tzinfo=UTC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture_root", type=Path)
    parser.add_argument("id")
    parser.add_argument("--requests", type=int, default=300)
    parser.add_argument("--failed", type=int, default=0, help="Failed stable requests")
    parser.add_argument("--canary-failed", type=int, default=0)
    parser.add_argument("--shed", type=int, default=0)
    parser.add_argument(
        "--retries", type=int, default=0, help="Retries per failed stable request"
    )
    parser.add_argument("--slow", type=int, default=0)
    parser.add_argument("--slow-ms", type=int, default=450)
    parser.add_argument("--minutes", type=int, default=5)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--affected-pod")
    parser.add_argument("--failed-merchant")
    args = parser.parse_args()
    if not args.id or any(
        char not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for char in args.id
    ):
        parser.error(
            "Fixture ID must use lowercase ASCII letters, digits, underscores or hyphens."
        )
    if (
        min(args.failed, args.canary_failed, args.shed, args.retries, args.slow) < 0
        or not 1 <= args.minutes <= 43200
        or args.failed + args.canary_failed + args.shed > args.requests
        or args.slow > args.requests
        or args.slow_ms < 1
        or not 1 <= args.requests + args.failed * args.retries <= 99_999
    ):
        parser.error("Invalid request counts, duration or retry budget.")

    classes = (
        ["failed"] * args.failed
        + ["canary"] * args.canary_failed
        + ["shed"] * args.shed
        + ["healthy"] * (args.requests - args.failed - args.canary_failed - args.shed)
    )
    random = Random(args.seed)
    random.shuffle(classes)
    slow = set(random.sample(range(args.requests), args.slow))
    seconds = args.minutes * 60
    common = {"route": "edge-payment"}
    records = []
    for index, classification in enumerate(classes):
        count = args.retries + 1 if classification == "failed" else 1
        at = ORIGIN + timedelta(seconds=index * seconds // args.requests)
        for attempt in range(1, count + 1):
            attributes = {
                **common,
                "request_id": f"request-{index}",
                "attempt_number": attempt,
                "final": attempt == count,
                "is_canary": classification == "canary",
                "local_rate_limited": classification == "shed",
                "outcome": "success" if classification == "healthy" else "error",
                "http_status": 200
                if classification == "healthy"
                else 429
                if classification == "shed"
                else 503,
                "latency_ms": args.slow_ms if index in slow else 60,
            }
            if classification == "failed":
                if args.affected_pod:
                    attributes["pod"] = args.affected_pod
                if args.failed_merchant:
                    attributes["merchant_id"] = args.failed_merchant
            records.append(
                {
                    "kind": "request",
                    "service_id": "gateway-edge",
                    "original_timestamp": at.isoformat(),
                    "attributes": attributes,
                }
            )
    records.append(
        {
            "kind": "coverage",
            "service_id": "gateway-edge",
            "original_timestamp": (ORIGIN + timedelta(seconds=seconds)).isoformat(),
            "attributes": {**common, "complete_seconds": seconds},
        }
    )
    directory = args.fixture_root.resolve() / args.id
    directory.mkdir(parents=True, exist_ok=False)
    dataset = (json.dumps(records, separators=(",", ":")) + "\n").encode()
    (directory / "dataset.json").write_bytes(dataset)
    manifest = {
        "id": args.id,
        "title": args.id,
        "description": "Generated request development fixture",
        "provenance": "synthetic",
        "dataset": "dataset.json",
        "schema_version": 1,
        "sha256": hashlib.sha256(dataset).hexdigest(),
        "signals": ["requests", "coverage"],
        "limitations": ["Artificial traffic"],
    }
    (directory / "manifest.json").write_bytes(
        (json.dumps(manifest, indent=2) + "\n").encode()
    )
    print(directory)


if __name__ == "__main__":
    main()

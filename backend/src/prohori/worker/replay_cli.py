import argparse
import asyncio
from uuid import uuid4

from prohori.bootstrap import build_container


async def run(scenario: str, key: str) -> None:
    container = build_container()
    try:
        row = await container.replay.create(scenario, key)
        print(row.id)
    finally:
        await container.database.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Queue a validated telemetry fixture replay")
    parser.add_argument("scenario")
    parser.add_argument("--idempotency-key", default=f"cli-{uuid4().hex}")
    args = parser.parse_args()
    asyncio.run(run(args.scenario, args.idempotency_key))


if __name__ == "__main__":
    main()

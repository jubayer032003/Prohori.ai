"""Inject or clear an independent controller reversion in the isolated simulator."""

import argparse
import asyncio

from prohori.bootstrap import build_container


async def action(identity: str, revision: str, recover: bool) -> None:
    container = build_container()
    try:
        if not container.remediation or not container.settings.simulator_faults_enabled:
            raise ValueError(
                "Controller fault injection requires explicit isolated simulator opt-in"
            )
        await container.remediation.demonstrate_controller(identity, revision, recover=recover)
    finally:
        await container.database.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saga")
    parser.add_argument("applied_revision")
    parser.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    asyncio.run(action(args.saga, args.applied_revision, args.recover))


if __name__ == "__main__":
    main()

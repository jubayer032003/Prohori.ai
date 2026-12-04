from datetime import UTC, datetime
from pathlib import Path
from subprocess import run
from sys import executable

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.application.reliability import EvaluationInput, ReliabilityService
from prohori.config import Settings


class FixedClock:
    def now(self):
        return datetime(2026, 12, 4, tzinfo=UTC)


class MemoryStore:
    def __init__(self):
        self.options = {}

    async def policy_options(self, service):
        return self.options.get(service, {})

    async def save_policy_options(self, service, options):
        self.options[service] = options

    async def read(self, service, start, end, replay, route):
        return EvaluationInput(True, [], [], [])


async def test_active_policy_is_service_scoped_and_preview_is_read_only():
    store = MemoryStore()
    service = ReliabilityService(store, FixedClock(), Settings(_env_file=None).slo)
    preview = await service.set_policy("gateway-edge", {"target": 0.99}, dry_run=True)
    initial = await service.evaluate_configured("gateway-edge")
    assert initial["objective"] == "0.999"
    saved = await service.set_policy("gateway-edge", {"target": 0.99}, dry_run=False)
    assert saved["revision"] == preview["revision"]
    recomputed = await service.evaluate_configured("gateway-edge")
    assert recomputed["objective"] == "0.99"
    assert recomputed["policy_version"] != initial["policy_version"]
    assert (await service.evaluate_configured("payments-api"))["objective"] == "0.999"


def test_generator_creates_replayable_deterministic_observations(tmp_path):
    script = Path(__file__).resolve().parents[3] / "scripts" / "generate_reliability_fixtures.py"
    for identity in ("first", "second"):
        run(
            [
                executable,
                str(script),
                str(tmp_path),
                identity,
                "--requests",
                "20",
                "--failed",
                "4",
                "--retries",
                "2",
                "--canary-failed",
                "2",
            ],
            check=True,
            capture_output=True,
        )
    loader = FixtureLoader(tmp_path)
    one, two = (loader.load(identity) for identity in ("first", "second"))
    assert one.report.checksum == two.report.checksum
    assert len(one.records) == 29
    assert one.manifest["provenance"] == "synthetic"

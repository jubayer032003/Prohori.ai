"""Reproducible external Prometheus 72-hour historical backfill verification (DEFER-001)."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "src"))

from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.config import Settings
from prohori.domain.slo.counters import RequestCounterSample, evaluate_counters
from prohori.domain.slo.policy import BurnRateTier, LowTrafficPolicy, SLOConfiguration


def _policy() -> SLOConfiguration:
    return SLOConfiguration(
        target=0.999,
        error_budget_window_days=30,
        tiers=(
            BurnRateTier(1, 60, 5, 14.4),
            BurnRateTier(2, 360, 30, 6.0),
            BurnRateTier(3, 1_440, 120, 3.0),
            BurnRateTier(4, 4_320, 360, 1.0),
        ),
        exclusions=("active_canary_route", "local_rate_limit", "retry_deduplication"),
        low_traffic=LowTrafficPolicy(minimum_requests=100, no_data_is_alert=True),
    )


def _generate_openmetrics(end: datetime) -> tuple[str, dict[str, int]]:
    """Build deterministic 72h 1-min counter series across 3 services with resets & gaps."""
    start = end - timedelta(hours=72)
    lines = [
        "# TYPE prohori_eligible_requests_total counter",
        "# TYPE prohori_eligible_failed_requests_total counter",
    ]
    gw_total = gw_fail = 0
    pay_total = pay_fail = 0
    chk_total = chk_fail = 0
    resets = gaps = 0

    for minute in range(4321):
        ts = int((start + timedelta(minutes=minute)).timestamp())
        req_step = 200 if minute >= 3600 else 150
        err_step = (
            8 if minute >= 3900 else 0
        )  # Last 7h degraded -> all 4 tiers exceed thresholds
        if minute > 0:
            gw_total += req_step
            gw_fail += err_step
            pay_total += 120
        lines.append(
            f'prohori_eligible_requests_total{{service_name="gateway-edge",route="/v1/pay"}} '
            f"{gw_total} {ts}"
        )
        lines.append(
            "prohori_eligible_failed_requests_total"
            f'{{service_name="gateway-edge",route="/v1/pay"}} {gw_fail} {ts}'
        )
        lines.append(
            f'prohori_eligible_requests_total{{service_name="payments-api",route="/charge"}} '
            f"{pay_total} {ts}"
        )
        lines.append(
            "prohori_eligible_failed_requests_total"
            f'{{service_name="payments-api",route="/charge"}} {pay_fail} {ts}'
        )

        # checkout-api exercises a 10m scrape outage (1500..1509, exceeds Prometheus 5m lookback)
        # plus an explicit counter_reset at minute 2800
        if 1500 <= minute < 1510:
            gaps += 1
            continue
        if minute == 2800:
            chk_total = 0
            chk_fail = 0
            resets += 1
        elif minute > 0:
            chk_total += 100
            chk_fail += 1 if minute >= 4200 else 0
        lines.append(
            f'prohori_eligible_requests_total{{service_name="checkout-api",route="/checkout"}} '
            f"{chk_total} {ts}"
        )
        lines.append(
            "prohori_eligible_failed_requests_total"
            f'{{service_name="checkout-api",route="/checkout"}} {chk_fail} {ts}'
        )
    lines.append("# EOF")
    return "\n".join(lines) + "\n", {"resets": resets, "gaps": gaps, "minutes": 4321}


async def _verify(prom_url: str, start: datetime, end: datetime) -> dict:
    gw = TelemetryGateway(Settings(_env_file=None, prometheus_url=prom_url))
    hist_gw = await gw.query_counter_history(
        "gateway-edge", "/v1/pay", start, end, step="60s", prometheus_url=prom_url
    )
    hist_pay = await gw.query_counter_history(
        "payments-api", "/charge", start, end, step="60s", prometheus_url=prom_url
    )
    hist_chk = await gw.query_counter_history(
        "checkout-api", "/checkout", start, end, step="60s", prometheus_url=prom_url
    )

    def to_samples(rows: list[dict]) -> list[RequestCounterSample]:
        return [
            RequestCounterSample(
                s["timestamp"], s["total"], s["failed"], s["evidence_id"]
            )
            for s in rows
        ]

    res_gw = evaluate_counters(to_samples(hist_gw["samples"]), end, _policy())
    res_pay = evaluate_counters(to_samples(hist_pay["samples"]), end, _policy())
    res_chk = evaluate_counters(to_samples(hist_chk["samples"]), end, _policy())

    return {
        "gateway_samples": len(hist_gw["samples"]),
        "payments_samples": len(hist_pay["samples"]),
        "checkout_samples": len(hist_chk["samples"]),
        "gateway_tiers_triggered": [t["triggered"] for t in res_gw["tiers"]],
        "gateway_long_burns": [
            str(round(float(t["long"]["burn"]), 3))
            if t["long"]["burn"] is not None
            else None
            for t in res_gw["tiers"]
        ],
        "gateway_72h_sli": str(
            round(float(res_gw["tiers"][-1]["long"]["sli"]), 6)
            if res_gw["tiers"][-1]["long"]["sli"] is not None
            else None
        ),
        "payments_tiers_triggered": [t["triggered"] for t in res_pay["tiers"]],
        "payments_72h_eligible": res_pay["tiers"][-1]["long"]["eligible"],
        "payments_72h_sli": str(
            Fraction(1)
            if res_pay["tiers"][-1]["long"]["sli"] == 1
            else res_pay["tiers"][-1]["long"]["sli"]
        ),
        "checkout_gaps": [g[2] for g in res_chk["gaps"]],
        "checkout_no_data_alert": res_chk["no_data_alert"],
    }


def main() -> int:
    end = datetime.now(UTC).replace(second=0, microsecond=0) - timedelta(hours=2)
    start = end - timedelta(hours=72)
    text, meta = _generate_openmetrics(end)
    name = f"prohori-backfill-prom-{int(time.time())}"
    with tempfile.TemporaryDirectory(prefix="prohori-72h-") as tmp:
        root = Path(tmp)
        om_file = root / "history.om"
        tsdb_dir = root / "tsdb"
        tsdb_dir.mkdir()
        om_file.write_bytes(text.encode("utf-8"))
        (root / "prom.yml").write_bytes(b"global:\n  scrape_interval: 15s\n")

        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-v",
                f"{root}:/work",
                "--entrypoint",
                "promtool",
                "prom/prometheus:v3.16.0",
                "tsdb",
                "create-blocks-from",
                "openmetrics",
                "/work/history.om",
                "/work/tsdb",
            ],
            check=True,
        )
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                name,
                "-p",
                "19090:9090",
                "-v",
                f"{tsdb_dir}:/prometheus",
                "-v",
                f"{root / 'prom.yml'}:/etc/prometheus/prometheus.yml:ro",
                "prom/prometheus:v3.16.0",
                "--config.file=/etc/prometheus/prometheus.yml",
                "--storage.tsdb.path=/prometheus",
                "--storage.tsdb.retention.time=35d",
            ],
            check=True,
        )
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                try:
                    if httpx.get(
                        "http://127.0.0.1:19090/-/ready", timeout=1
                    ).is_success:
                        break
                except httpx.HTTPError:
                    time.sleep(0.5)
            out = asyncio.run(_verify("http://127.0.0.1:19090", start, end))
            print(json.dumps({"metadata": meta, "verification": out}, indent=2))
            assert out["gateway_samples"] == 4321
            assert out["payments_samples"] == 4321
            assert out["checkout_samples"] < 4321
            assert all(x is True for x in out["gateway_tiers_triggered"])
            assert all(x is False for x in out["payments_tiers_triggered"])
            assert "counter_reset" in out["checkout_gaps"]
            assert "scrape_gap" in out["checkout_gaps"]
            assert out["checkout_no_data_alert"] is True
            return 0
        finally:
            subprocess.run(
                ["docker", "rm", "-f", name], check=False, capture_output=True
            )


if __name__ == "__main__":
    raise SystemExit(main())

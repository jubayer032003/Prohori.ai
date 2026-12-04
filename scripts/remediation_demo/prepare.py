import copy
import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from environment import project, root

root = root.resolve()
infra = root / "infra"
infra.mkdir(exist_ok=False)
docker = "docker"
target = {
    "kind": "DestinationRule",
    "namespace": "payments",
    "name": "ledger-service",
    "service": "ledger-service",
}
degraded = json.loads(Path("fixtures/remediation/workload.json").read_text())
baseline = copy.deepcopy(degraded)
pool = baseline["spec"]["trafficPolicy"]["connectionPool"]
pool["tcp"]["maxConnections"] = 200
pool["http"]["http1MaxPendingRequests"] = 100


def git(*args):
    return subprocess.check_output(["git", "-C", str(infra), *args], text=True).strip()


git("init", "-b", "main")
git("config", "user.name", "PROHORI development fixture")
git("config", "user.email", "development@example.invalid")
for config, message in (
    (baseline, "Development baseline"),
    (degraded, "Development pool reduction"),
):
    (infra / "workload.json").write_text(json.dumps(config, indent=2) + "\n")
    git("add", "workload.json")
    git("commit", "-m", message)
revision = git("rev-parse", "HEAD")
effective = datetime.now(UTC) - timedelta(hours=3)
start = effective - timedelta(hours=25)
end = datetime.now(UTC) + timedelta(hours=1)
export = {
    "id": f"development-{revision[:12]}",
    "object": target,
    "before": baseline,
    "after": degraded,
    "effective_at": effective.isoformat(),
    "repository": f"{project}-isolated-infrastructure",
    "path": "workload.json",
    "commit": revision,
    "author": "development-operator",
    "merger": "development-review",
}
for source in ("git", "gitops", "feature_flag", "kubernetes_audit"):
    (root / "changes" / (source + ".json")).write_text(
        json.dumps(
            {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "records": [export] if source == "git" else [],
            }
        )
    )
(root / "changes/simulator.json").write_text(
    json.dumps({"target": target, "configuration": degraded})
)
subprocess.run(
    [
        docker,
        "exec",
        f"{project}-backend-1",
        "python",
        "-m",
        "prohori.worker.simulator_seed",
        "/app/fixtures/changes/simulator.json",
        "--revision",
        revision,
        "--changed-at",
        effective.isoformat(),
    ],
    check=True,
)
(root / "baseline.json").write_text(
    json.dumps(
        {
            "baseline": baseline,
            "applied": degraded,
            "revision": revision,
            "effective_at": effective.isoformat(),
        }
    )
)
print("Development baseline and degraded revision", git("rev-parse", "HEAD^"), revision)

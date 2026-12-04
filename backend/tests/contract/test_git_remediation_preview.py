import json
import subprocess

import pytest

from prohori.adapters.git.preview import IsolatedGitPreview
from prohori.domain.safety.authorization import AuthorizedRemediation


def test_real_isolated_git_preview_preserves_unrelated_config_and_base(tmp_path):
    work, bare = tmp_path / "work", tmp_path / "infra.git"
    work.mkdir()

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(work), *args], capture_output=True, text=True, check=True, timeout=5
        ).stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Remediation test")
    git("config", "user.email", "test@example.invalid")
    path = work / "workload.json"
    target = {
        "kind": "DestinationRule",
        "namespace": "payments",
        "name": "ledger-service",
        "service": "ledger-service",
    }
    path.write_text(
        json.dumps(
            {
                "kind": target["kind"],
                "metadata": {"name": target["name"], "namespace": target["namespace"]},
                "spec": {"limit": 20, "unrelated": 3},
            }
        ),
        encoding="utf-8",
    )
    git("add", "workload.json")
    git("commit", "-m", "Baseline")
    path.write_text(path.read_text().replace('"limit": 20', '"limit": 2'), encoding="utf-8")
    (work / "README.txt").write_text("Keep this file", encoding="utf-8")
    git("add", "workload.json", "README.txt")
    git("commit", "-m", "Development degradation and unrelated file")
    base = git("rev-parse", "HEAD")
    git("clone", "--bare", str(work), str(bare))
    subprocess.run(
        ["git", "--git-dir", str(bare), "remote", "remove", "origin"], check=True, timeout=5
    )
    adapter = IsolatedGitPreview(bare, tmp_path)
    action = AuthorizedRemediation(
        "proposal",
        "a" * 64,
        "incident",
        1,
        "policy",
        1,
        base,
        target,
        [{"path": ["spec", "limit"], "operation": "modified", "before": 20, "after": 2}],
        "approval",
        "expiry",
        "key",
        "verify",
        "compensate",
        "postgres-simulated",
    )
    result = adapter.prepare(action)
    assert result == adapter.prepare(action)
    assert result.commit != base and adapter._git("rev-parse", "refs/heads/main").decode() == base
    assert adapter._git("diff", "--name-only", base, result.commit) == b"workload.json"
    assert json.loads(adapter._git("show", f"{result.commit}:workload.json"))["spec"] == {
        "limit": 20,
        "unrelated": 3,
    }
    with pytest.raises(ValueError, match="git_base_changed"):
        from dataclasses import replace

        adapter.prepare(replace(action, revision=result.commit))

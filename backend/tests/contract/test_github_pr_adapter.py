"""Contract tests for Remote GitHub Pull Request remediation adapter."""

from __future__ import annotations

import base64
import json

import httpx
import pytest

from prohori.adapters.git.github_pr import GitHubPullRequestAdapter
from prohori.domain.safety.authorization import AuthorizedRemediation

BASE_SHA = "a" * 40
COMMIT_SHA = "b" * 40


def _action(revision: str = BASE_SHA) -> AuthorizedRemediation:
    return AuthorizedRemediation(
        proposal_id="prop-1",
        action_digest="c" * 64,
        incident_id="inc-1",
        incident_version=1,
        policy_version="pol-1",
        control_version=1,
        revision=revision,
        target={
            "kind": "DestinationRule",
            "namespace": "payments",
            "name": "ledger-service",
            "service": "ledger-service",
        },
        fields=[
            {
                "path": [
                    "spec",
                    "trafficPolicy",
                    "connectionPool",
                    "http",
                    "http1MaxPendingRequests",
                ],
                "before": 100,
                "after": 10,
                "operation": "modified",
            }
        ],
        approval_id="appr-1",
        expires_at="2026-12-06T00:00:00+00:00",
        idempotency_key="idem-1",
        verification="300s",
        compensation="revert",
        provenance="remote-git",
    )


def test_github_adapter_forbids_source_repo_and_requires_allowlist() -> None:
    with pytest.raises(ValueError, match="Application source repository"):
        GitHubPullRequestAdapter(
            "jubayer032003/Prohori.ai",
            "fake-token",
            ("jubayer032003/Prohori.ai", "org/kolapata-infra"),
        )
    with pytest.raises(ValueError, match="allowlist"):
        GitHubPullRequestAdapter("org/other-repo", "fake-token", ("org/kolapata-infra",))
    with pytest.raises(ValueError, match=r"api\.github\.com"):
        GitHubPullRequestAdapter(
            "org/kolapata-infra",
            "fake-token",
            ("org/kolapata-infra",),
            base_url="http://api.github.com",
        )


@pytest.mark.asyncio
async def test_github_adapter_full_pr_review_ci_and_conditional_merge() -> None:
    calls: list[tuple[str, str]] = []
    review_state = {"approved": True, "ci": "success"}
    workload_doc = {
        "kind": "DestinationRule",
        "metadata": {"namespace": "payments", "name": "ledger-service"},
        "spec": {"trafficPolicy": {"connectionPool": {"http": {"http1MaxPendingRequests": 10}}}},
    }
    encoded_workload = base64.b64encode(json.dumps(workload_doc).encode()).decode()

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET" and request.url.path.endswith("/git/ref/heads/main"):
            return httpx.Response(200, json={"object": {"sha": BASE_SHA}})
        if request.method == "GET" and "/contents/workload.json" in request.url.path:
            return httpx.Response(200, json={"sha": "blob123", "content": encoded_workload})
        if request.method == "POST" and request.url.path.endswith("/git/refs"):
            return httpx.Response(201, json={"ref": "refs/heads/prohori-remediate"})
        if request.method == "PUT" and request.url.path.endswith("/contents/workload.json"):
            payload = json.loads(request.content)
            updated = json.loads(base64.b64decode(payload["content"]).decode())
            assert (
                updated["spec"]["trafficPolicy"]["connectionPool"]["http"][
                    "http1MaxPendingRequests"
                ]
                == 100
            )
            return httpx.Response(200, json={"commit": {"sha": COMMIT_SHA}})
        if request.method == "POST" and request.url.path.endswith("/pulls"):
            return httpx.Response(
                201,
                json={"number": 42, "html_url": "https://github.com/org/kolapata-infra/pull/42"},
            )
        if request.method == "GET" and request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json={"state": "open", "head": {"sha": COMMIT_SHA}})
        if request.method == "GET" and request.url.path.endswith("/pulls/42/reviews"):
            reviews = [{"state": "APPROVED"}] if review_state["approved"] else []
            return httpx.Response(200, json=reviews)
        if request.method == "GET" and request.url.path.endswith(f"/commits/{COMMIT_SHA}/status"):
            return httpx.Response(200, json={"state": review_state["ci"]})
        if request.method == "PUT" and request.url.path.endswith("/pulls/42/merge"):
            body = json.loads(request.content)
            assert body["sha"] == COMMIT_SHA
            assert body["merge_method"] == "squash"
            return httpx.Response(200, json={"merged": True, "sha": "d" * 40})
        return httpx.Response(404)

    adapter = GitHubPullRequestAdapter(
        "org/kolapata-infra",
        "fake-token",
        ("org/kolapata-infra",),
        transport=httpx.MockTransport(handler),
    )
    action = _action()
    pr = await adapter.create_restoration_pr(action)
    assert pr.pr_number == 42 and pr.commit_sha == COMMIT_SHA

    status = await adapter.check_pr_status(42)
    assert status["mergeable_by_policy"] is True

    # Review gate blocks unapproved merge
    review_state["approved"] = False
    with pytest.raises(ValueError, match="pr_review_approval_required"):
        await adapter.merge_restoration_pr(
            42, action, expected_head_sha=COMMIT_SHA, revalidated_digest=action.action_digest
        )

    # Revalidated digest mismatch blocks stale authorization merge
    review_state["approved"] = True
    with pytest.raises(ValueError, match="authorization_digest_changed"):
        await adapter.merge_restoration_pr(
            42, action, expected_head_sha=COMMIT_SHA, revalidated_digest="f" * 64
        )

    merged = await adapter.merge_restoration_pr(
        42, action, expected_head_sha=COMMIT_SHA, revalidated_digest=action.action_digest
    )
    assert merged["merged"] is True

    # Stale base revision fails closed
    with pytest.raises(ValueError, match="git_base_changed"):
        await adapter.create_restoration_pr(_action(revision="9" * 40))

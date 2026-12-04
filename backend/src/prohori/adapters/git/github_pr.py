"""Remote GitHub Pull Request remediation adapter bounded to explicitly approved infra repos."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

from prohori.domain.remediation import restore_fields
from prohori.domain.safety.authorization import AuthorizedRemediation

_FORBIDDEN_REPOS = frozenset({"jubayer032003/prohori.ai"})
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
_SHA_RE = re.compile(r"^[0-9a-f]{40}\Z")


@dataclass(frozen=True, slots=True)
class RemotePRResult:
    repository: str
    base_sha: str
    branch: str
    commit_sha: str
    pr_number: int
    pr_url: str


def _validate_base_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "api.github.com"
        or parsed.username
        or parsed.query
    ):
        raise ValueError("Remote GitHub PR adapter requires https://api.github.com")
    return cleaned


def _validate_repo(repository: str, allowed_repositories: tuple[str, ...]) -> str:
    cleaned = repository.strip()
    if not _REPO_RE.fullmatch(cleaned):
        raise ValueError("Invalid repository slug")
    if cleaned.lower() in _FORBIDDEN_REPOS:
        raise ValueError("Application source repository cannot be mutated as workload infra")
    allowed = {item.strip().lower() for item in allowed_repositories if item.strip()}
    if cleaned.lower() not in allowed:
        raise ValueError("Repository is not in explicit remediation allowlist")
    return cleaned


class GitHubPullRequestAdapter:
    """Authorized GitHub Contents + Pull Request workflow without force-push."""

    def __init__(
        self,
        repository: str,
        token: str,
        allowed_repositories: tuple[str, ...],
        *,
        base_url: str = "https://api.github.com",
        timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.repository = _validate_repo(repository, allowed_repositories)
        self.token = token.strip()
        if not self.token:
            raise ValueError("GitHub token is required")
        self.base_url = _validate_base_url(base_url)
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def _request(
        self, method: str, path: str, *, json_body: dict[str, Any] | None = None
    ) -> Any:
        url = f"{self.base_url}/repos/{self.repository}{path}"
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds, transport=self.transport, trust_env=False
        ) as client:
            resp = await client.request(method, url, headers=self._headers(), json=json_body)
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    async def get_base_revision(self, branch: str = "main") -> str:
        data = await self._request("GET", f"/git/ref/heads/{branch}")
        sha = str(data.get("object", {}).get("sha", ""))
        if not _SHA_RE.fullmatch(sha):
            raise ValueError("Unexpected base branch SHA")
        return sha

    async def create_restoration_pr(
        self,
        action: AuthorizedRemediation,
        *,
        base_branch: str = "main",
        target_path: str = "workload.json",
    ) -> RemotePRResult:
        if action.provenance != "remote-git" and action.provenance != "postgres-simulated":
            raise ValueError("Unsupported authorization provenance for PR preparation")
        base_sha = await self.get_base_revision(base_branch)
        if _SHA_RE.fullmatch(action.revision) and base_sha != action.revision:
            raise ValueError("git_base_changed")

        file_obj = await self._request("GET", f"/contents/{target_path}?ref={base_sha}")
        raw_content = base64.b64decode(file_obj["content"]).decode("utf-8")
        current = json.loads(raw_content)
        meta = current.get("metadata", {})
        if (current.get("kind"), meta.get("namespace"), meta.get("name")) != (
            action.target.get("kind"),
            action.target.get("namespace"),
            action.target.get("name"),
        ):
            raise ValueError("git_target_identity_mismatch")

        restored = restore_fields(current, action)
        branch = f"prohori-remediate/{action.action_digest[:20]}"
        await self._request(
            "POST",
            "/git/refs",
            json_body={"ref": f"refs/heads/{branch}", "sha": base_sha},
        )
        encoded = base64.b64encode((json.dumps(restored, indent=2) + "\n").encode("utf-8")).decode(
            "ascii"
        )
        commit_resp = await self._request(
            "PUT",
            f"/contents/{target_path}",
            json_body={
                "message": f"Restore authorized configuration ({action.action_digest[:12]})",
                "content": encoded,
                "sha": file_obj["sha"],
                "branch": branch,
            },
        )
        commit_sha = str(commit_resp.get("commit", {}).get("sha", ""))
        pr_resp = await self._request(
            "POST",
            "/pulls",
            json_body={
                "title": f"PROHORI remediation {action.target.get('name')} ({action.incident_id})",
                "head": branch,
                "base": base_branch,
                "body": (
                    f"Authorized action_digest={action.action_digest}\n"
                    f"proposal_id={action.proposal_id}"
                ),
            },
        )
        return RemotePRResult(
            repository=self.repository,
            base_sha=base_sha,
            branch=branch,
            commit_sha=commit_sha,
            pr_number=int(pr_resp["number"]),
            pr_url=str(pr_resp["html_url"]),
        )

    async def check_pr_status(self, pr_number: int) -> dict[str, Any]:
        pr = await self._request("GET", f"/pulls/{pr_number}")
        head_sha = str(pr.get("head", {}).get("sha", ""))
        reviews = await self._request("GET", f"/pulls/{pr_number}/reviews")
        checks = await self._request("GET", f"/commits/{head_sha}/status")
        approved = any(r.get("state") == "APPROVED" for r in reviews)
        ci_green = checks.get("state") == "success"
        return {
            "pr_number": pr_number,
            "state": pr.get("state"),
            "head_sha": head_sha,
            "approved": approved,
            "ci_green": ci_green,
            "mergeable_by_policy": approved and ci_green and pr.get("state") == "open",
        }

    async def merge_restoration_pr(
        self,
        pr_number: int,
        action: AuthorizedRemediation,
        *,
        expected_head_sha: str,
        revalidated_digest: str,
    ) -> dict[str, Any]:
        if revalidated_digest != action.action_digest:
            raise ValueError("authorization_digest_changed")
        status = await self.check_pr_status(pr_number)
        if status["head_sha"] != expected_head_sha:
            raise ValueError("pr_head_changed")
        if not status["approved"]:
            raise ValueError("pr_review_approval_required")
        if not status["ci_green"]:
            raise ValueError("pr_ci_checks_not_green")
        return await self._request(
            "PUT",
            f"/pulls/{pr_number}/merge",
            json_body={
                "sha": expected_head_sha,
                "merge_method": "squash",
                "commit_title": f"PROHORI merge {action.action_digest[:12]}",
            },
        )

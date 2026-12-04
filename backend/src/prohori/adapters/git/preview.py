"""Read-only Git input and isolated branch preparation for development review."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from prohori.domain.remediation import restore_fields
from prohori.domain.safety.authorization import AuthorizedRemediation

_OID = re.compile(r"[0-9a-f]{40}\Z")
_PATH = "workload.json"


@dataclass(frozen=True, slots=True)
class GitPreview:
    base: str
    commit: str
    branch: str


class IsolatedGitPreview:
    """Prepare an isolated ref. Deployment or merge authority remains with the Saga."""

    def __init__(self, directory: Path, allowed_root: Path) -> None:
        self.directory = directory.resolve()
        if (
            self.directory == allowed_root.resolve()
            or not self.directory.is_relative_to(allowed_root.resolve())
            or self._git("rev-parse", "--is-bare-repository") != b"true"
            or self._git("remote")
        ):
            raise ValueError("Expected an isolated bare repository with no remotes")
        if (
            Path(os.fsdecode(self._git("rev-parse", "--absolute-git-dir"))).resolve()
            != self.directory
        ):
            raise ValueError("Unexpected Git repository directory")

    def _git(self, *args: str, data: bytes | None = None) -> bytes:
        env = {
            key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")
        }
        env |= {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "PROHORI development",
            "GIT_AUTHOR_EMAIL": "dev@example.invalid",
            "GIT_COMMITTER_NAME": "PROHORI development",
            "GIT_COMMITTER_EMAIL": "dev@example.invalid",
        }
        try:
            return subprocess.run(
                [
                    "git",
                    "-c",
                    f"core.hooksPath={os.devnull}",
                    "--git-dir",
                    str(self.directory),
                    *args,
                ],
                input=data,
                capture_output=True,
                timeout=3,
                check=True,
                env=env,
            ).stdout.rstrip(b"\r\n")
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("isolated_git_operation_failed") from exc

    def prepare(self, action: AuthorizedRemediation) -> GitPreview:
        base = action.revision
        if action.provenance != "postgres-simulated" or not _OID.fullmatch(base):
            raise ValueError("simulation_git_revision_required")
        if self._git("rev-parse", "refs/heads/main").decode() != base:
            raise ValueError("git_base_changed")
        # The fixed JSON file is the only editable object. All other tree entries survive.
        if int(self._git("cat-file", "-s", f"{base}:{_PATH}")) > 65536:
            raise ValueError("git_snapshot_exceeds_limit")
        original = json.loads(self._git("show", f"{base}:{_PATH}"))
        metadata = original.get("metadata", {})
        if (original.get("kind"), metadata.get("namespace"), metadata.get("name")) != (
            action.target.get("kind"),
            action.target.get("namespace"),
            action.target.get("name"),
        ):
            raise ValueError("git_target_identity_mismatch")
        updated = restore_fields(original, action)
        name = f"refs/heads/prohori-review/{action.action_digest[:24]}"
        if not re.fullmatch(r"[0-9a-f]{64}", action.action_digest):
            raise ValueError("invalid_action_digest")
        previous = self._git("for-each-ref", "--format=%(objectname)", name).decode()
        if previous:
            if (
                self._git("rev-parse", f"{previous}^").decode() != base
                or json.loads(self._git("show", f"{previous}:{_PATH}")) != updated
            ):
                raise ValueError("prepared_git_ref_conflict")
            return GitPreview(base, previous, name)
        blob = self._git(
            "hash-object", "-w", "--stdin", data=(json.dumps(updated, indent=2) + "\n").encode()
        )
        entries = self._git("ls-tree", "-z", base).split(b"\0")
        tree_entries = []
        edited = False
        for entry in filter(None, entries):
            descriptor, path = entry.split(b"\t", 1)
            if path == _PATH.encode():
                if not descriptor.startswith(b"100644 blob "):
                    raise ValueError("git_target_is_not_a_plain_file")
                entry = b"100644 blob " + blob + b"\t" + path
                edited = True
            tree_entries.append(entry + b"\0")
        if not edited:
            raise ValueError("git_target_identity_mismatch")
        tree = self._git("mktree", "-z", data=b"".join(tree_entries)).decode()
        commit = self._git(
            "commit-tree",
            tree,
            "-p",
            base,
            data=f"Prepare authorized restoration {action.action_digest}\n".encode(),
        ).decode()
        self._git("update-ref", name, commit, "0" * 40)
        return GitPreview(base, commit, name)

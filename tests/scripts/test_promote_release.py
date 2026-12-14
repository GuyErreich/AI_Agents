# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Verify release handoff and publishing guards with a local Git fixture."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

import pytest

import promote_release as promotion
from harness.model import JsonObject


@pytest.mark.parametrize(
    "state", ["fresh", "resume", "branch-moved", "wrong-tree", "unsigned"]
)
def test_publish_uses_only_the_validated_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Fixture")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "fixture@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Fixture")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@example.invalid")

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], text=True).strip()

    git("init", "-q")
    path = tmp_path / "ankyr"
    path.write_bytes(b"old")
    git("add", "ankyr")
    git("-c", "commit.gpgSign=false", "commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    path.write_bytes(b"source")
    git("add", "ankyr")
    git("-c", "commit.gpgSign=false", "commit", "-qm", "source")
    source = git("rev-parse", "HEAD")
    git("-c", "tag.gpgSign=false", "tag", "1.0.0-dev")
    path.write_bytes(b"\x00\xff")
    path.chmod(0o755)
    git("add", "ankyr")
    tree = git("write-tree")

    artifact = tmp_path / "artifact"
    artifact.mkdir()
    patch = subprocess.check_output(["git", "diff", "--cached", "--binary", source])
    (artifact / "candidate.patch").write_bytes(patch)
    (artifact / "candidate.json").write_text(
        json.dumps(
            {
                "base": base,
                "source": source,
                "source_tag": "1.0.0-dev",
                "tree": tree,
                "branch": "staging",
                "version": "1.0.0-rc",
            }
        ),
        encoding="utf-8",
    )

    candidate_sha = "1" * 40
    branch = "refs/heads/staging"
    tag = "refs/tags/1.0.0-rc"
    remote = {branch: base, "refs/tags/1.0.0-dev": source}
    if state in {"resume", "branch-moved"}:
        remote[branch] = candidate_sha
    monkeypatch.setattr(promotion, "_remote", lambda ref: remote.get(ref, ""))

    writes: list[str] = []

    def api(
        method: str, endpoint: str, payload: JsonObject | None = None
    ) -> JsonObject:
        if endpoint.endswith("/git/blobs"):
            assert payload is not None
            assert base64.b64decode(str(payload["content"])) == b"\x00\xff"
            return {"sha": git("rev-parse", f"{tree}:ankyr")}
        if endpoint.endswith("/git/trees"):
            assert payload is not None
            assert payload["tree"] == [
                {
                    "path": "ankyr",
                    "mode": "100755",
                    "sha": git("rev-parse", f"{tree}:ankyr"),
                    "type": "blob",
                }
            ]
            return {"sha": "2" * 40 if state == "wrong-tree" else tree}
        if "/git/commits" in endpoint:
            return {
                "sha": candidate_sha,
                "tree": {"sha": "2" * 40 if state == "branch-moved" else tree},
                "parents": [{"sha": base}],
                "verification": {"verified": state != "unsigned"},
            }
        if method == "PATCH":
            assert payload == {"sha": candidate_sha, "force": False}
            remote[branch] = candidate_sha
            writes.append("branch")
            return {}
        assert payload == {"ref": tag, "sha": candidate_sha}
        remote[tag] = candidate_sha
        writes.append("tag")
        return {}

    monkeypatch.setattr(promotion, "_api", api)
    args = (artifact, "staging", "1.0.0-dev", "test/ankyr")
    if state in {"branch-moved", "wrong-tree", "unsigned"}:
        with pytest.raises(ValueError, match="tree|signed promotion"):
            promotion.publish(*args)
        assert writes == []
    else:
        promotion.publish(*args)
        assert writes == (["tag"] if state == "resume" else ["branch", "tag"])

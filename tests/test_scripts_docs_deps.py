"""The executors write-docs and upgrade-deps: the link check of the documents and the facts of an upgrade."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from conftest import SKILLS, make_repo, run_json

LINKS = SKILLS / "write-docs" / "scripts" / "doc_links.py"
UPGRADE = SKILLS / "upgrade-deps" / "scripts" / "upgrade_facts.py"
GIT = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


def links(*args: str) -> tuple[int, Any]:
    proc = subprocess.run([sys.executable, str(LINKS), *args], capture_output=True, text=True, check=False, timeout=60)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else proc.stderr


# ---------------------------------------------------------------------------- doc_links.py (write-docs)

DOCS = {
    "README.md": "# App\n\nSee [the docs](docs/README.md), [the API](docs/api.md#routes) and [CI](.github/ci.yml).\n",
    "docs/README.md": "# Docs\n\n1. [Overview](architecture/overview.md#the-goal)\n2. [Upstream](https://example.com/x)\n",
    "docs/api.md": "# API\n\n## Routes\n\n## Routes\n\nSee [the second](#routes-1) and [top](#api).\n",
    "docs/architecture/overview.md": "# Overview\n\n## The goal\n\nText.\n",
    ".github/ci.yml": "on: push\n",
}


def test_a_repository_whose_links_resolve_passes(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", DOCS)
    code, out = links(str(repo))
    assert code == 0, out
    assert (out["files"], out["links"], out["broken"], out["local_paths"]) == (4, 7, [], [])


def test_a_broken_file_anchor_or_escape_fails_with_its_line(tmp_path: Path) -> None:
    files = dict(DOCS)
    files["docs/README.md"] = (
        "# Docs\n\n[gone](guides/setup.md)\n[anchor](api.md#nowhere)\n[out](../../elsewhere.md)\n[empty]()\n"
        "```\n[in code](not-checked.md)\n```\nInline `[code](no.md)` too.\n"
    )
    code, out = links(str(make_repo(tmp_path / "repo", files)), "docs/README.md")
    assert code == 1
    assert [(b["line"], b["target"], b["why"].split(" ")[0]) for b in out["broken"]] == [
        (3, "guides/setup.md", "no"),
        (4, "api.md#nowhere", "no"),
        (5, "../../elsewhere.md", "the"),
        (6, "", "the"),
    ]
    assert out["files"] == 1


def test_a_moved_document_lists_every_link_still_pointing_at_its_old_place(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", DOCS)
    (repo / "docs" / "reference").mkdir()
    subprocess.run(["git", "mv", "docs/api.md", "docs/reference/api.md"], cwd=repo, check=True)
    code, out = links(str(repo), "--moved", "docs/api.md=docs/reference/api.md")
    assert code == 1
    assert [(b["file"], b["target"], b.get("suggest")) for b in out["broken"]] == [
        ("README.md", "docs/api.md#routes", "docs/reference/api.md#routes")
    ]
    assert "moved" in out["broken"][0]["why"]


def test_a_path_of_one_machine_is_listed(tmp_path: Path) -> None:
    files = {"README.md": "# App\n\nRun it from /home/someone/projects/app or /tmp/build-1.\nA rule: no `/tmp/…`.\n"}
    code, out = links(str(make_repo(tmp_path / "repo", files)))
    assert code == 1 and [p["text"] for p in out["local_paths"]] == ["/home/someone/", "/tmp/build-1"]


def test_usage_errors_exit_2(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", DOCS)
    assert links(str(tmp_path / "missing"))[0] == 2
    assert links(str(repo), "docs/none.md")[0] == 2
    assert links(str(repo), "--moved", "docs/api.md")[0] == 2


# ---------------------------------------------------------------------------- upgrade_facts.py (upgrade-deps)

PYPROJECT = """[project]
name = "app"
dependencies = ["requests==2.19.1", "PyYAML==5.3.1", "Jinja2>=2.10,<3"]

[project.optional-dependencies]
dev = ["pytest==7.1.0"]
"""
UV_LOCK = """version = 1
[[package]]
name = "requests"
version = "{requests}"
[[package]]
name = "urllib3"
version = "{urllib3}"
"""


def test_the_tool_is_the_lock_files_own(tmp_path: Path) -> None:
    bare = make_repo(tmp_path / "bare", {"pyproject.toml": PYPROJECT})
    out = run_json(UPGRADE, "tool", str(bare))
    assert (out["manifests"], out["lock_files"], out["tools"]) == (["pyproject.toml"], [], [])
    assert out["note"].startswith("No lock file")
    files = {"pyproject.toml": PYPROJECT, "uv.lock": "version = 1\n", "package.json": "{}", "package-lock.json": "{}"}
    out = run_json(UPGRADE, "tool", str(make_repo(tmp_path / "both", files)))
    assert [(t["tool"], t["command"], t["offline"]) for t in out["tools"]] == [
        ("uv", "uv lock", "uv lock --offline"),
        ("npm", "npm install --package-lock-only", "npm install --package-lock-only --offline"),
    ]
    assert out["note"].startswith("Two lock tools")


def test_the_diff_lists_declared_and_locked_versions_with_the_transitive_ones(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "repo",
        {"pyproject.toml": PYPROJECT, "uv.lock": UV_LOCK.format(requests="2.19.1", urllib3="1.23")},
    )
    (repo / "pyproject.toml").write_text(PYPROJECT.replace("2.19.1", "2.34.2"), encoding="utf-8")
    (repo / "uv.lock").write_text(UV_LOCK.format(requests="2.34.2", urllib3="2.8.0"), encoding="utf-8")
    (repo / "package.json").write_text('{"dependencies": {"left-pad": "^1.3.0"}}', encoding="utf-8")
    subprocess.run(["git", *GIT, "commit", "-qam", "deps"], cwd=repo, check=True)
    subprocess.run(["git", "add", "package.json"], cwd=repo, check=True)
    subprocess.run(["git", *GIT, "commit", "-qm", "npm"], cwd=repo, check=True)
    out = run_json(UPGRADE, "diff", str(repo), "HEAD~2")
    assert [(c["package"], c["from"], c["to"], c["kind"], c["change"]) for c in out["changes"]] == [
        ("left-pad", None, "^1.3.0", "declared", "added"),
        ("requests", "==2.19.1", "==2.34.2", "declared", "changed"),
        ("requests", "2.19.1", "2.34.2", "locked", "changed"),
        ("urllib3", "1.23", "2.8.0", "locked", "changed"),
    ]
    assert (out["declared_changed"], out["locked_changed"], out["transitive_changed"]) == (2, 2, 1)


def test_the_diff_refuses_an_unknown_commit(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"pyproject.toml": PYPROJECT})
    proc = subprocess.run(
        [sys.executable, str(UPGRADE), "diff", str(repo), "no-such-commit"],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 2 and "no-such-commit" in proc.stderr

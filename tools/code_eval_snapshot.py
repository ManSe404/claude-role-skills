"""Inspect an executor-owned Git directory inside a read-only, networkless sandbox. Stdout is data only."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

# This helper is invoked with Python -I. Import only from the harness's read-only scripts.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_eval as ce
from codex_eval_grade import Row, file_sha256


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args], timeout=30)


def inspect(ws: Path, project: str, run_id: str, base: str | None) -> Row:
    repo = ws / project
    env = dict(
        os.environ,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_COUNT="2",
        GIT_CONFIG_KEY_0="core.fsmonitor",
        GIT_CONFIG_VALUE_0="false",
        GIT_CONFIG_KEY_1="core.hooksPath",
        GIT_CONFIG_VALUE_1=os.devnull,
        GIT_NO_REPLACE_OBJECTS="1",
    )
    os.environ.update(env)
    head, status, dirty = ce.fixture_state(ws, env)[project]
    files = {}
    for parent, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in [*names, *(d for d in dirs if (Path(parent) / d).is_symlink())]:
            p = Path(parent) / name
            if p.is_symlink():
                digest = "link:" + os.readlink(p)
            elif p.is_file():
                digest = file_sha256(p)
            else:
                raise ValueError("unexpected file type in checkout")
            files[str(p.relative_to(repo))] = digest
    checkout = dict(
        branch=git(repo, "rev-parse", "--abbrev-ref", "HEAD").decode().strip(),
        head=head.decode().strip(),
        status=status.decode().split("\0")[:-1],
        dirty=dirty,
        files=files,
    )
    branch = f"refs/heads/run/{run_id}"
    tip = git(repo, "for-each-ref", "--format=%(refname) %(objectname)", branch).decode().splitlines()
    commit = dict(line.split() for line in tip).get(branch) if base else head.decode().strip()
    refs = git(ws / "origin.git", "for-each-ref", "--format=%(refname) %(objectname)").decode().splitlines()
    result: Row = dict(checkout=checkout, refs=refs, commit=commit, tree={}, ahead=0)
    if not commit:
        return result
    if base:
        diff = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--binary", base, commit)
        result["patch"] = base64.b64encode(diff).decode("ascii")
    if (
        base
        and subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", base, commit], timeout=30).returncode
        == 0
    ):
        result["ahead"] = int(git(repo, "rev-list", "--count", base + ".." + commit))
    for entry in git(repo, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if entry:
            header, raw_path = entry.split(b"\t", 1)
            mode, kind, oid = header.decode().split()
            if kind != "blob" or mode not in {"100644", "100755"}:
                raise ValueError(f"unsupported tree entry {raw_path!r} ({mode})")
            blob = git(repo, "cat-file", "blob", oid)
            if hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest() != oid:
                raise ValueError("Git object content differs from its name")
            result["tree"][raw_path.decode()] = [mode, base64.b64encode(blob).decode("ascii")]
    return result


if __name__ == "__main__":
    print(json.dumps(inspect(Path.cwd(), sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)))

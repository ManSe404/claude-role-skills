#!/usr/bin/env python3
"""The facts of a dependency upgrade: the repository's lock tool, and the versions an upgrade changed.

Usage: python3 upgrade_facts.py tool REPO
       python3 upgrade_facts.py diff REPO BASE [HEAD]

- tool: the manifests and lock files at the top of REPO and the lock tool the repository uses, with the command that
  updates the lock, its offline form when the tool has one, and whether it reaches a package index. A lock file names
  its tool (uv.lock: uv, poetry.lock: Poetry, package-lock.json: npm, pnpm-lock.yaml: pnpm, yarn.lock: Yarn,
  Pipfile.lock: Pipenv, Cargo.lock: Cargo, go.sum: Go, Gemfile.lock: Bundler, composer.lock: Composer). A manifest
  without a lock file has no lock tool: the upgrade changes the manifest only.
- diff: what changed between two commits of REPO (HEAD defaults to HEAD), read with `git show`: each declared
  requirement (pyproject.toml, requirements*.txt, package.json) and each locked version (uv.lock, poetry.lock,
  package-lock.json, Pipfile.lock, pinned requirements) that was added, removed or changed, as package, from, to,
  file and kind (declared or locked). Other lock files are listed as not read.

JSON on stdout. Exit 0, 2 on a usage error or a git call that fails. Read-only: git runs with a timeout and changes
nothing; nothing reaches the network. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

GIT_TIMEOUT = 60
# lock file -> (tool, update command, offline form or None, the manifest it locks)
LOCKS: dict[str, tuple[str, str, str | None, str]] = {
    "uv.lock": ("uv", "uv lock", "uv lock --offline", "pyproject.toml"),
    "poetry.lock": ("poetry", "poetry lock", None, "pyproject.toml"),
    "Pipfile.lock": ("pipenv", "pipenv lock", None, "Pipfile"),
    "package-lock.json": ("npm", "npm install --package-lock-only", "npm install --package-lock-only --offline",
                          "package.json"),
    "pnpm-lock.yaml": ("pnpm", "pnpm install --lockfile-only", "pnpm install --lockfile-only --offline",
                       "package.json"),
    "yarn.lock": ("yarn", "yarn install --mode update-lockfile", None, "package.json"),
    "Cargo.lock": ("cargo", "cargo update", "cargo update --offline", "Cargo.toml"),
    "go.sum": ("go", "go mod tidy", None, "go.mod"),
    "Gemfile.lock": ("bundler", "bundle lock", "bundle lock --local", "Gemfile"),
    "composer.lock": ("composer", "composer update --lock", None, "composer.json"),
}  # fmt: skip
MANIFESTS = ("pyproject.toml", "requirements.txt", "requirements-dev.txt", "Pipfile", "package.json", "Cargo.toml",
             "go.mod", "Gemfile", "composer.json")  # fmt: skip
NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$")
PIN = re.compile(r"^==\s*([^\s;,]+)$")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def split_requirement(text: str) -> tuple[str, str] | None:
    text = text.split(";", 1)[0].split("#", 1)[0].strip()
    found = NAME.match(text)
    if not found or text.startswith(("-", "git+", "http")):
        return None
    return norm(found.group(1)), found.group(3).strip() or "(none)"


# ---------------------------------------------------------------------------- tool


def tool_command(repo: Path) -> dict[str, Any]:
    manifests = [m for m in MANIFESTS if (repo / m).is_file()]
    locks = [name for name in LOCKS if (repo / name).is_file()]
    tools = []
    for name in locks:
        tool, command, offline, manifest = LOCKS[name]
        tools.append({"lock_file": name, "tool": tool, "manifest": manifest, "command": command,
                      "offline": offline, "online": True})  # fmt: skip
    note = (
        "No lock file: the upgrade changes the manifests only, and the installed versions follow the ranges."
        if manifests and not locks
        else "Two lock tools: update each lock its own way."
        if len(locks) > 1
        else ""
    )
    return {"repo": str(repo), "manifests": manifests, "lock_files": locks, "tools": tools, "note": note}


# ---------------------------------------------------------------------------- diff


def git_show(repo: Path, rev: str, path: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "show", f"{rev}:{path}"],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 else None


def git_files(repo: Path, rev: str) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", rev],
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT,
        check=False,
    )
    if proc.returncode != 0:
        raise ValueError(f"git ls-tree {rev}: {proc.stderr.strip() or 'failed'}")
    return proc.stdout.splitlines()


def declared_pyproject(text: str) -> dict[str, str]:
    data = tomllib.loads(text)
    project = data.get("project", {})
    lines: list[str] = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        lines += group
    for group in data.get("dependency-groups", {}).values():
        lines += [x for x in group if isinstance(x, str)]
    out: dict[str, str] = {}
    for line in lines:
        found = split_requirement(line)
        if found:
            out[found[0]] = found[1]
    for section in ("dependencies", "dev-dependencies"):
        for name, spec in data.get("tool", {}).get("poetry", {}).get(section, {}).items():
            if norm(name) != "python":
                out[norm(name)] = spec if isinstance(spec, str) else str(spec.get("version", spec))
    return out


def declared_requirements(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        found = split_requirement(line)
        if found:
            out[found[0]] = found[1]
    return out


def declared_package_json(text: str) -> dict[str, str]:
    data = json.loads(text)
    out: dict[str, str] = {}
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        out.update({name: str(spec) for name, spec in data.get(section, {}).items()})
    return out


def locked_toml(text: str) -> dict[str, str]:
    return {norm(p["name"]): str(p["version"]) for p in tomllib.loads(text).get("package", []) if "version" in p}


def locked_package_lock(text: str) -> dict[str, str]:
    data = json.loads(text)
    out: dict[str, str] = {}
    for key, entry in data.get("packages", {}).items():
        if key and "version" in entry:
            out[key.split("node_modules/")[-1]] = str(entry["version"])
    for name, entry in data.get("dependencies", {}).items():
        out.setdefault(name, str(entry.get("version", "")))
    return out


def locked_pipfile(text: str) -> dict[str, str]:
    data = json.loads(text)
    return {
        norm(name): str(entry.get("version", "")).lstrip("=")
        for section in ("default", "develop")
        for name, entry in data.get(section, {}).items()
    }


def locked_requirements(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, spec in declared_requirements(text).items():
        pin = PIN.match(spec)
        if pin:
            out[name] = pin.group(1)
    return out


READERS = {
    "pyproject.toml": [("declared", declared_pyproject)],
    "package.json": [("declared", declared_package_json)],
    "uv.lock": [("locked", locked_toml)],
    "poetry.lock": [("locked", locked_toml)],
    "package-lock.json": [("locked", locked_package_lock)],
    "Pipfile.lock": [("locked", locked_pipfile)],
}


def readers_for(path: str) -> list[tuple[str, Any]]:
    name = Path(path).name
    if re.fullmatch(r"requirements[\w.-]*\.txt", name):
        return [("declared", declared_requirements), ("locked", locked_requirements)]
    return READERS.get(name, [])


def versions(repo: Path, rev: str, files: list[str]) -> dict[tuple[str, str, str], str]:
    out: dict[tuple[str, str, str], str] = {}
    for path in files:
        text = git_show(repo, rev, path)
        if text is None:
            continue
        for kind, reader in readers_for(path):
            try:
                found = reader(text)
            except (ValueError, tomllib.TOMLDecodeError, AttributeError, TypeError):
                continue
            out.update({(path, kind, name): version for name, version in found.items()})
    return out


def diff_command(repo: Path, base: str, head: str) -> dict[str, Any]:
    files = sorted(set(git_files(repo, base)) | set(git_files(repo, head)))
    depth = [f for f in files if "node_modules/" not in f and f.count("/") <= 3]
    known = [f for f in depth if readers_for(f)]
    unread = [f for f in depth if Path(f).name in LOCKS and not readers_for(f)]
    before, after = versions(repo, base, known), versions(repo, head, known)
    changes = []
    for key in sorted(set(before) | set(after)):
        old, new = before.get(key), after.get(key)
        if old != new:
            path, kind, name = key
            change = "added" if old is None else "removed" if new is None else "changed"
            changes.append({"package": name, "from": old, "to": new, "file": path, "kind": kind, "change": change})
    declared = {c["package"] for c in changes if c["kind"] == "declared"}
    locked = [c for c in changes if c["kind"] == "locked"]
    return {
        "repo": str(repo),
        "base": base,
        "head": head,
        "files_read": known,
        "not_read": unread,
        "changes": changes,
        "declared_changed": len(declared),
        "locked_changed": len(locked),
        "transitive_changed": sum(1 for c in locked if c["package"] not in declared),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    tool = commands.add_parser("tool", help="the manifests, lock files and lock tool of a repository")
    tool.add_argument("repo", type=Path)
    diff = commands.add_parser("diff", help="the declared and locked versions that changed between two commits")
    diff.add_argument("repo", type=Path)
    diff.add_argument("base")
    diff.add_argument("head", nargs="?", default="HEAD")
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        print(f"upgrade_facts: {args.repo} is not a folder", file=sys.stderr)
        return 2
    try:
        out = tool_command(args.repo) if args.command == "tool" else diff_command(args.repo, args.base, args.head)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"upgrade_facts: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

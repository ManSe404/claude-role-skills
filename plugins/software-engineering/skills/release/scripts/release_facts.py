#!/usr/bin/env python3
"""Gather what a release needs: what changed since the last tag, the version bump by Conventional Commits, a changelog
entry in the repository's format, the checks to run before, and the facts the rollback steps rest on.

Usage: python3 release_facts.py REPO [--since REF] [--to REF] [--prs PRS.json] [--date YYYY-MM-DD]

Read-only and offline: every git call has a timeout and lists, never a shell; nothing is tagged, committed or pushed.

- The range is the last tag reachable from --to (default HEAD) up to --to, or --since REF..--to; with no tag it is the
  whole history (a first release).
- Each commit is read as a Conventional Commit, `type(scope)!: subject` with the types feat, fix, perf, refactor,
  docs, test, build, ci, chore, style and revert, and `BREAKING CHANGE:` in the body. A subject in another form is
  `unclassified` (an `area: subject` form keeps its area as `prefix`): the bump stays uncertain until a person or the
  model reads it. Merged pull requests come from merge
  subjects (`Merge pull request #N`), squash subjects ending in `(#N)`, and a saved export, --prs, the JSON of
  `gh pr list --state merged --json number,title,mergedAt,mergeCommit,labels`.
- The bump: a breaking change raises the major version (the minor before 1.0.0), a feat the minor, a fix or perf the
  patch, anything else nothing. The current version is the tag's, and each version file (pyproject.toml,
  package.json, Cargo.toml, setup.cfg, a .csproj, .claude-plugin/plugin.json, `__version__`) is read to say whether
  they agree.
- The changelog: CHANGELOG.md, CHANGES.md, HISTORY.md or NEWS.md, at the root or in docs/; its format is Keep a
  Changelog (`## [x.y.z] - date`, `## [Unreleased]`), version headings (`## 1.2.3`) or none. The draft entry follows
  the format, Keep a Changelog when there is none, with --date (default today): Breaking, Added (feat), Changed (perf,
  refactor), Fixed (fix). Docs, tests, build, CI, chores and unclassified commits are listed, not drafted.
- Checks before: Makefile targets (check, test, lint, typecheck, build, verify), package.json scripts, the `run:`
  lines of GitHub workflows; and from the range, every test removed (`def test_`, `it(`, `test(`, `[Fact]`, `[Test]`,
  `func Test`), with its commit.
- Rollback facts: the previous release, schema and migration changes (a redeploy alone does not undo them), changed
  dependency manifests and lockfiles, settings the code newly reads, changed deployment files.

JSON on stdout. Exit 0, or 2 when REPO is not a git repository or an input cannot be read.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

GIT_TIMEOUT = 60
MAX_COMMITS = 500
TYPES = ("feat", "fix", "perf", "refactor", "docs", "test", "build", "ci", "chore", "style", "revert")
CONVENTIONAL = re.compile(r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?:\s+(?P<subject>.+)$")
BREAKING = re.compile(r"^BREAKING[ -]CHANGE:", re.M)
SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
PR_SQUASH = re.compile(r"\(#(\d+)\)\s*$")
PR_MERGE = re.compile(r"^Merge pull request #(\d+)")
CHANGELOGS = ("CHANGELOG.md", "CHANGES.md", "HISTORY.md", "NEWS.md")
KEEP = re.compile(r"^##\s+\[(Unreleased|v?\d+\.\d+\.\d+[^\]]*)\]", re.M | re.I)
VERSION_HEADING = re.compile(r"^##\s+v?\d+\.\d+\.\d+", re.M)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
SECTIONS = (("Breaking", "breaking"), ("Added", "feat"), ("Changed", "changed"), ("Fixed", "fix"))
CHECK_TARGETS = ("check", "test", "lint", "typecheck", "build", "verify")
TEST_LINE = re.compile(r"^\s*(def test_\w+|async def test_\w+|it\(|test\(|\[Fact\]|\[Test\]|func Test\w+|@Test\b)")
SETTING = [
    re.compile(r"os\.environ(?:\.get)?\(\s*[\"']([A-Z][A-Z0-9_]{2,})[\"']"),
    re.compile(r"os\.environ\[\s*[\"']([A-Z][A-Z0-9_]{2,})[\"']\s*\]"),
    re.compile(r"getenv\(\s*[\"']([A-Z][A-Z0-9_]{2,})[\"']"),
    re.compile(r"process\.env\.([A-Z][A-Z0-9_]{2,})"),
    re.compile(r"GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]{2,})\""),
]
SCHEMA_DIRS = {"migrations", "alembic", "migrate", "db-migrations"}
SCHEMA_LINE = re.compile(r"\b(CREATE|ALTER|DROP)\s+(TABLE|INDEX|VIEW|COLUMN)\b", re.I)
DEPENDENCY_FILES = re.compile(
    r"(^|/)(pyproject\.toml|requirements[\w.-]*\.txt|setup\.(py|cfg)|uv\.lock|poetry\.lock|Pipfile(\.lock)?|"
    r"package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|go\.(mod|sum)|Cargo\.(toml|lock)|[\w.-]+\.csproj|"
    r"packages\.lock\.json|pom\.xml|build\.gradle(\.kts)?)$"
)
DEPLOY_FILES = re.compile(
    r"(^|/)(Dockerfile[\w.-]*|(docker-)?compose[\w.-]*\.ya?ml|[\w.-]+\.tf|[\w.-]+\.bicep|Chart\.yaml|"
    r"values[\w.-]*\.ya?ml|\.github/workflows/[\w.-]+\.ya?ml|azure-pipelines[\w.-]*\.ya?ml)$"
)


class UsageError(Exception):
    pass


def git(repo: Path, *args: str, check: bool = False) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        if check:
            raise UsageError(f"git {' '.join(args)}: {exc}") from exc
        return ""
    if done.returncode != 0:
        if check:
            raise UsageError(f"git {' '.join(args)}: {done.stderr.strip()}")
        return ""
    return done.stdout


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ---------------------------------------------------------------------------- the range


def last_tag(repo: Path, to: str) -> dict[str, str] | None:
    name = git(repo, "describe", "--tags", "--abbrev=0", to).strip()
    if not name:
        return None
    commit = git(repo, "rev-list", "-n", "1", name).strip()
    date = git(repo, "log", "-1", "--format=%cI", commit).strip()
    return {"name": name, "commit": commit[:7], "date": date}


def parse_commit(sha: str, short: str, date: str, subject: str, body: str) -> dict[str, Any]:
    match = CONVENTIONAL.match(subject)
    kind = match.group("type").lower() if match else None
    conventional = kind in TYPES
    pr = PR_SQUASH.search(subject) or PR_MERGE.match(subject)
    return {
        "sha": short,
        "date": date,
        "subject": subject,
        "conventional": conventional,
        "type": kind if conventional else None,
        "scope": (match.group("scope") or None) if match else None,
        "prefix": kind if match and not conventional else None,
        "breaking": bool(conventional and match and (match.group("bang") or BREAKING.search(body))),
        "pr": int(pr.group(1)) if pr else None,
        "files": [],
        "tests_added": 0,
        "tests_removed": [],
        "settings_added": [],
        "schema_lines": 0,
        "_full": sha,
    }


def commits_in(repo: Path, span: str) -> list[dict[str, Any]]:
    out = git(
        repo, "log", "--no-merges", f"--max-count={MAX_COMMITS}", "--format=\x1e%H\x1f%h\x1f%cI\x1f%s\x1f%b\x1d", span
    )
    found: list[dict[str, Any]] = []
    for chunk in out.split("\x1e"):
        if "\x1f" not in chunk:
            continue
        head, _, _ = chunk.partition("\x1d")
        sha, short, date, subject, body = (head.split("\x1f") + [""] * 5)[:5]
        found.append(parse_commit(sha, short, date, subject.strip(), body))
    return found


def read_diffs(repo: Path, span: str, by_sha: dict[str, dict[str, Any]]) -> None:
    """Fill each commit's files, tests added and removed, settings newly read and schema lines from one log call."""
    out = git(repo, "log", "--no-merges", f"--max-count={MAX_COMMITS}", "--format=\x1e%H", "-p", "-U0", span)
    for chunk in out.split("\x1e"):
        lines = chunk.splitlines()
        if not lines or lines[0] not in by_sha:
            continue
        commit = by_sha[lines[0]]
        current = ""
        for line in lines[1:]:
            header = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
            if header:
                current = header.group(2)
                commit["files"].append({"status": "M", "path": current})
                continue
            if commit["files"] and line.startswith(("new file mode", "deleted file mode", "rename from")):
                commit["files"][-1]["status"] = {"n": "A", "d": "D", "r": "R"}[line[0]]
                continue
            if line.startswith(("+++ ", "--- ")):
                continue
            if line.startswith("-") and TEST_LINE.match(line[1:]):
                name = re.search(r"(test_\w+|Test\w+|it\(|test\()", line[1:])
                commit["tests_removed"].append({"file": current, "test": name.group(1) if name else line[1:].strip()})
            elif line.startswith("+") and TEST_LINE.match(line[1:]):
                commit["tests_added"] += 1
            if line.startswith("+"):
                for pattern in SETTING:
                    commit["settings_added"] += [n for n in pattern.findall(line) if n not in commit["settings_added"]]
            if line[:1] in "+-" and SCHEMA_LINE.search(line):
                commit["schema_lines"] += 1


# ---------------------------------------------------------------------------- the version


def version_tuple(text: str | None) -> tuple[int, int, int] | None:
    match = SEMVER.match(text or "")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None


def version_files(repo: Path, files: list[str]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []

    def add(rel: str, value: Any) -> None:
        if isinstance(value, str) and value:
            found.append({"file": rel, "version": value})

    for rel in files:
        name = PurePosixPath(rel).name
        if len(PurePosixPath(rel).parts) > 4:
            continue
        text = read(repo / rel)
        try:
            if name == "pyproject.toml":
                data = tomllib.loads(text)
                add(
                    rel, data.get("project", {}).get("version") or data.get("tool", {}).get("poetry", {}).get("version")
                )
            elif name == "Cargo.toml":
                add(rel, tomllib.loads(text).get("package", {}).get("version"))
            elif name == "package.json" or rel.endswith(".claude-plugin/plugin.json"):
                add(rel, json.loads(text or "{}").get("version"))
            elif name == "setup.cfg":
                match = re.search(r"^version\s*=\s*([\w.+-]+)", text, re.M)
                add(rel, match.group(1) if match else None)
            elif name.endswith(".csproj"):
                match = re.search(r"<Version>([^<]+)</Version>", text)
                add(rel, match.group(1) if match else None)
            elif name in ("__init__.py", "_version.py", "version.py"):
                match = re.search(r"^__version__\s*=\s*[\"']([^\"']+)[\"']", text, re.M)
                add(rel, match.group(1) if match else None)
        except (tomllib.TOMLDecodeError, json.JSONDecodeError, AttributeError):
            continue
    return found


def bump(commits: list[dict[str, Any]], current: tuple[int, int, int] | None) -> dict[str, Any]:
    rank = {"none": 0, "patch": 1, "minor": 2, "major": 3}
    level = "none"
    by: list[str] = []
    for commit in commits:
        wanted = (
            "major"
            if commit["breaking"]
            else "minor"
            if commit["type"] == "feat"
            else "patch"
            if commit["type"] in ("fix", "perf")
            else "none"
        )
        if rank[wanted] > rank[level]:
            level, by = wanted, [commit["sha"]]
        elif wanted == level and wanted != "none":
            by.append(commit["sha"])
    rule = "Conventional Commits: a breaking change raises the major version, feat the minor, fix or perf the patch"
    effective = level
    if current is not None and current[0] == 0 and level == "major":
        effective = "minor"
        rule += "; before 1.0.0 a breaking change raises the minor version"
    following = None
    if current is not None and effective != "none":
        major, minor, patch = current
        following = {
            "major": f"{major + 1}.0.0",
            "minor": f"{major}.{minor + 1}.0",
            "patch": f"{major}.{minor}.{patch + 1}",
        }[effective]
    unclassified = [c["sha"] for c in commits if not c["conventional"]]
    return {
        "level": effective,
        "next": following,
        "by": by,
        "rule": rule,
        "certain": not unclassified and current is not None,
        "unclassified": unclassified,
    }


# ---------------------------------------------------------------------------- the changelog


def changelog(
    repo: Path, files: list[str], version: str | None, date: str, commits: list[dict[str, Any]]
) -> dict[str, Any]:
    names = {n.casefold() for n in CHANGELOGS}
    candidates = [f for f in files if PurePosixPath(f).name.casefold() in names and len(PurePosixPath(f).parts) <= 2]
    path = sorted(candidates, key=lambda f: (len(PurePosixPath(f).parts), f))[0] if candidates else None
    text = read(repo / path) if path else ""
    if KEEP.search(text) or "keepachangelog.com" in text:
        kind = "keep-a-changelog"
    elif VERSION_HEADING.search(text):
        kind = "version-headings"
    else:
        kind = "none"
    headings = re.findall(r"^##\s+.*$", text, re.M)
    last = next((h for h in headings if not re.search(r"unreleased", h, re.I)), None)
    shown = version or "<next version>"
    if kind == "version-headings" and last:
        heading = re.sub(r"\d+\.\d+\.\d+", shown, last, count=1)
        heading = DATE.sub(date, heading, count=1)
    else:
        heading = f"## [{shown}] - {date}"
    groups: dict[str, list[str]] = {key: [] for _, key in SECTIONS}
    left_out: list[str] = []
    for commit in commits:
        line = f"- {CONVENTIONAL.sub(lambda m: m.group('subject'), commit['subject'])} ({commit['sha']})"
        if commit["breaking"]:
            groups["breaking"].append(line)
        elif commit["type"] in ("feat", "fix"):
            groups[str(commit["type"])].append(line)
        elif commit["type"] in ("perf", "refactor"):
            groups["changed"].append(line)
        else:
            left_out.append(commit["sha"])
    body = [heading]
    for title, key in SECTIONS:
        if groups[key]:
            body += ["", f"### {title}", "", *groups[key]]
    return {
        "file": path,
        "format": kind,
        "draft_format": kind if kind != "none" else "keep-a-changelog",
        "last_heading": last,
        "sections_used": sorted(set(re.findall(r"^###\s+(.+)$", text, re.M))),
        "draft": "\n".join(body) + "\n",
        "left_out": left_out,
    }


# ---------------------------------------------------------------------------- checks and rollback


def checks(repo: Path, files: list[str]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []

    def add(command: str, source: str) -> None:
        if command and command not in {f["command"] for f in found}:
            found.append({"command": command, "source": source})

    if "Makefile" in files:
        for target in re.findall(r"^([A-Za-z][\w-]*)\s*:(?!=)", read(repo / "Makefile"), re.M):
            if target in CHECK_TARGETS:
                add(f"make {target}", "Makefile")
    if "package.json" in files:
        try:
            scripts = json.loads(read(repo / "package.json") or "{}").get("scripts", {})
        except json.JSONDecodeError:
            scripts = {}
        for name in CHECK_TARGETS:
            if isinstance(scripts, dict) and name in scripts:
                add(f"npm run {name}", "package.json")
    for rel in files:
        if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml")):
            for match in re.finditer(r"^\s*-?\s*run:\s*(?![|>])(.+)$", read(repo / rel), re.M):
                add(match.group(1).strip().strip("'\""), rel)
    return found


def rollback(tag: dict[str, str] | None, commits: list[dict[str, Any]], base: str | None) -> dict[str, Any]:
    touched = [(c["sha"], f["path"]) for c in commits for f in c["files"]]
    schema = [
        {"commit": sha, "path": path}
        for sha, path in touched
        if {p.lower() for p in PurePosixPath(path).parts[:-1]} & SCHEMA_DIRS or path.endswith(".sql")
    ]
    schema += [{"commit": c["sha"], "path": "(schema lines in code)"} for c in commits if c["schema_lines"]]
    settings = sorted({name for c in commits for name in c["settings_added"]})
    return {
        "previous": tag or ({"name": None, "commit": base[:7], "date": ""} if base else None),
        "schema_changes": schema,
        "dependency_changes": sorted({p for _, p in touched if DEPENDENCY_FILES.search(p)}),
        "settings_added": settings,
        "deploy_changes": sorted({p for _, p in touched if DEPLOY_FILES.search(p)}),
    }


# ---------------------------------------------------------------------------- the whole


def prs_from_export(path: Path, since: str | None) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, list):
        raise UsageError(f"{path}: a saved `gh pr list --json` export is a list of pull requests")
    start = datetime.datetime.fromisoformat(since) if since else None
    found = []
    for pr in data:
        if not isinstance(pr, dict) or not pr.get("mergedAt"):
            continue
        merged = datetime.datetime.fromisoformat(str(pr["mergedAt"]).replace("Z", "+00:00"))
        if start is not None and merged <= start:
            continue
        labels = [str(label.get("name")) for label in pr.get("labels") or [] if isinstance(label, dict)]
        found.append({"number": pr.get("number"), "title": pr.get("title"), "merged": pr["mergedAt"], "labels": labels})
    return found


def facts(repo: Path, since: str | None, to: str, prs: Path | None, date: str) -> dict[str, Any]:
    git(repo, "rev-parse", "--git-dir", check=True)
    head = git(repo, "rev-parse", "--short", to, check=True).strip()
    tag = None if since else last_tag(repo, to)
    start = since or (tag["name"] if tag else None)
    span = f"{start}..{to}" if start else to
    found = commits_in(repo, span)
    by_sha = {c["_full"]: c for c in found}
    read_diffs(repo, span, by_sha)
    for commit in found:
        commit.pop("_full")
    files = [f for f in git(repo, "ls-files").splitlines() if f]
    current_text = tag["name"] if tag else None
    current = version_tuple(current_text)
    in_files = version_files(repo, files)
    decided = bump(found, current)
    merged = sorted({c["pr"] for c in found if c["pr"]})
    merge_subjects = git(repo, "log", "--merges", "--format=%s", span).splitlines()
    merged = sorted(set(merged) | {int(m.group(1)) for s in merge_subjects if (m := PR_MERGE.match(s))})
    base = git(repo, "rev-parse", f"{found[-1]['sha']}^").strip() if found and not tag else None
    removed = [{"commit": c["sha"], "subject": c["subject"], **t} for c in found for t in c["tests_removed"]]
    return {
        "repo": repo.resolve().name,
        "head": head,
        "last_tag": tag,
        "range": span,
        "first_release": tag is None and since is None,
        "commits": found,
        "counts": {
            "commits": len(found),
            "conventional": sum(1 for c in found if c["conventional"]),
            "unclassified": sum(1 for c in found if not c["conventional"]),
            "breaking": sum(1 for c in found if c["breaking"]),
            "files": len({f["path"] for c in found for f in c["files"]}),
            "tests_removed": len(removed),
        },
        "pull_requests": {
            "from_history": merged,
            "from_export": prs_from_export(prs, tag["date"] if tag else None) if prs else None,
        },
        "version": {
            "current": current_text.lstrip("v") if current_text else None,
            "files": in_files,
            "agree": all(version_tuple(f["version"]) == current for f in in_files) if current else None,
        },
        "bump": decided,
        "changelog": changelog(repo, files, decided["next"], date, found),
        "checks": checks(repo, files),
        "tests_removed": removed,
        "rollback": rollback(tag, found, base),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", type=Path, help="the repository")
    parser.add_argument("--since", help="the start of the range instead of the last tag")
    parser.add_argument("--to", default="HEAD", help="the end of the range (default HEAD)")
    parser.add_argument("--prs", type=Path, help="a saved `gh pr list --state merged --json ...` export")
    parser.add_argument("--date", default=datetime.date.today().isoformat(), help="the date in the changelog draft")
    args = parser.parse_args(argv)
    try:
        if not args.repo.is_dir():
            raise UsageError(f"not a folder: {args.repo}")
        if not DATE.fullmatch(args.date):
            raise UsageError(f"--date {args.date}: give YYYY-MM-DD")
        result = facts(args.repo, args.since, args.to, args.prs, args.date)
    except UsageError as exc:
        print(f"release_facts: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

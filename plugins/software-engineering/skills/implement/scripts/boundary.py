#!/usr/bin/env python3
"""Find the boundary a change crosses: the deployable of each path, the contract surfaces it holds, and its tests.

Usage: python3 boundary.py REPO [PATH ...]   # the deployables of REPO, and for each PATH what it belongs to
       python3 boundary.py --rules           # the level rules of ADR 0020, as JSON

Single source: shared/boundary.py; never edit a copy under a skill (tools/sync_shared.py). A skill takes it by naming
`scripts/boundary.py` in its SKILL.md; `feature-spec`, `ticket-split` and `estimate` do.

- A deployable is a folder with a manifest that ships on its own (pyproject.toml, setup.py, package.json, a .csproj,
  go.mod, Cargo.toml, pom.xml, build.gradle) or the build context of a Compose service. A path belongs to the deepest
  such folder above it; a path under none belongs to the repository root, named after the repository's folder.
- A contract surface is a line other processes or people depend on the shape of, found by pattern: an HTTP route, a
  command line (a subcommand, an option, a script entry), a message published or consumed, a schema (SQL DDL in code,
  a .sql, .proto, .avsc, .graphql or .xsd file, an OpenAPI or JSON Schema file, a migration). Test files hold none.
- The tests of a path are the test files that name its module: a Python file by its dotted module, any other file by
  its stem in an import line. A path that does not exist yet is `new`, with no lines and no tests.
- `paths_in_ticket` reads the paths a task ticket's "What it touches" names, for the skills that check a split.
- `summary` says which deployables the paths reach, how many contract surfaces they touch, which code files have no
  test and which paths are new. `hint` is the level the files alone show: `epic` when the paths reach several
  deployables (ADR 0020), else null, because whether the work adds a contract or a capability a user sees is read
  from the request.

Read-only, standard library only, JSON on stdout; the git call has a timeout. Exit 2 when REPO is not a folder.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "bin", "obj", ".tox"}
GIT_TIMEOUT = 30
MAX_FILES = 20000
MAX_SURFACES = 20
TEXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".cs", ".java", ".kt", ".go", ".rb", ".php", ".sql"}
MANIFESTS = ("pyproject.toml", "setup.py", "package.json", "go.mod", "Cargo.toml", "pom.xml", "build.gradle")
SCHEMA_SUFFIXES = {".sql", ".proto", ".avsc", ".graphql", ".gql", ".xsd"}
SCHEMA_NAME = re.compile(r"^(openapi|swagger)[\w.-]*\.(json|ya?ml)$|[.-]schema\.json$", re.I)
MIGRATION_DIRS = {"migrations", "alembic", "migrate", "db-migrations"}
# The level rules of ADR 0020, highest first, in the words a record and a work item quote.
RULES: list[dict[str, str]] = [
    {
        "level": "architecture",
        "rule": "a rule of ADR 0011 holds: it crosses a service boundary or changes a contract between services, "
        "changes where data lives or who owns it, the security model, the platform or the way the system deploys, "
        "or the order of magnitude of its cost; a revert does not undo it; it touches more than one team or "
        "repository; or it chooses between technologies or patterns",
    },
    {"level": "epic", "rule": "several features, or work across several deployables"},
    {"level": "feature", "rule": "one capability a user sees, or a new contract (an API, a message, a schema)"},
    {"level": "task", "rule": "one pull request in one deployable, with no new contract"},
]
SURFACES: list[tuple[str, re.Pattern[str]]] = [
    ("route", re.compile(r"@\w+\.(get|post|put|patch|delete|route|api_route|websocket)\(")),
    ("route", re.compile(r"\bself\.path\s*(==|\.startswith\()|\bdef do_(GET|POST|PUT|PATCH|DELETE)\(")),
    ("route", re.compile(r"\b(app|router|server)\.(get|post|put|patch|delete)\(\s*['\"`]/")),
    ("route", re.compile(r"\[(Http(Get|Post|Put|Patch|Delete)|Route)\b|\.Map(Get|Post|Put|Patch|Delete)\(")),
    ("route", re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\b|\bHandleFunc\(")),
    ("command", re.compile(r"\.add_parser\(|\.add_argument\(|@click\.(command|option|argument|group)\b")),
    ("command", re.compile(r"@\w+\.command\(")),
    ("message", re.compile(r"\b(basic_publish|basic_consume|queue_declare|exchange_declare|send_message)\(")),
    ("message", re.compile(r"\b(producer\.send|\w+\.publish|\w+\.subscribe)\(")),
    ("schema", re.compile(r"\b(CREATE|ALTER|DROP)\s+(TABLE|INDEX|VIEW)\b", re.I)),
]
TOUCHES = {"what it touches", "šta dira"}  # the ticket section that names the paths, in English and Serbian
PATHLIKE = re.compile(r"^[\w.@-]+(/[\w.@<>{}-]+)+$|^[\w.-]+\.\w{1,5}$")
IMPORT_LINE = re.compile(r"^\s*(import|from|using|require|const .*require\(|.*\bimport\()")


def rules() -> list[dict[str, str]]:
    return [dict(r) for r in RULES]


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", text)).strip().rstrip(".:").casefold()


def paths_in_ticket(body: str) -> list[dict[str, Any]]:
    """The paths a task ticket's "What it touches" names, each with whether it is new or only read.

    Inline code is taken first, else the first word of each list item; `(new)` marks a new file, and "read" or "not
    changed" one the task only reads.
    """
    found: list[dict[str, Any]] = []
    inside = False
    for line in body.splitlines():
        if line.startswith("#"):
            inside = squash(line.lstrip("#")) in TOUCHES
            continue
        item = re.match(r"^\s*[-*+]\s+(.*)$", line) if inside else None
        if not item:
            continue
        text = item.group(1)
        words = re.findall(r"`([^`]+)`", text) or text.split()[:1]
        rest = re.sub(r"`[^`]*`", "", text).casefold()
        for word in words:
            word = word.strip().strip(",;").removeprefix("./")
            if PATHLIKE.match(word) and word not in {f["path"] for f in found}:
                found.append(
                    {
                        "path": word,
                        "new": "(new)" in rest,
                        "read_only": bool(re.search(r"\bread\b|not changed", rest)),
                    }
                )
    return found


def list_files(repo: Path) -> list[str]:
    """The files git tracks or would track (untracked but not ignored); every file when REPO is not a git repo."""
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        done = None
    if done is not None and done.returncode == 0:
        files = [line for line in done.stdout.splitlines() if line and (repo / line).is_file()]
    else:
        files = []
        for path in sorted(repo.rglob("*")):
            rel = path.relative_to(repo)
            if path.is_file() and not set(rel.parts) & SKIP_DIRS:
                files.append(rel.as_posix())
    return sorted(f for f in files if not set(PurePosixPath(f).parts) & SKIP_DIRS)[:MAX_FILES]


def is_test(rel: str) -> bool:
    path = PurePosixPath(rel)
    name = path.name.lower()
    return bool({p.lower() for p in path.parts[:-1]} & {"test", "tests", "__tests__", "spec"}) or bool(
        re.match(r"(test_.*|.*_test|.*\.(test|spec))\.\w+$", name)
    )


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def manifest_name(repo: Path, rel: str) -> str | None:
    """The name a manifest gives its project, when it gives one."""
    path = repo / rel
    name = PurePosixPath(rel).name
    try:
        if name == "pyproject.toml":
            value = tomllib.loads(read(path)).get("project", {}).get("name")
        elif name == "Cargo.toml":
            value = tomllib.loads(read(path)).get("package", {}).get("name")
        elif name == "package.json":
            value = json.loads(read(path) or "{}").get("name")
        elif name.endswith(".csproj"):
            value = PurePosixPath(name).stem
        elif name == "go.mod":
            found = re.search(r"^module\s+(\S+)", read(path), re.M)
            value = found.group(1).rsplit("/", 1)[-1] if found else None
        else:
            value = None
    except (tomllib.TOMLDecodeError, json.JSONDecodeError, AttributeError):
        value = None
    return value if isinstance(value, str) and value else None


def compose_contexts(text: str) -> list[tuple[str, str]]:
    """(service, build context) for each Compose service that is built here, read by indentation."""
    found: list[tuple[str, str]] = []
    in_services = False
    service = ""
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            in_services = line.strip() == "services:"
            continue
        if not in_services:
            continue
        top = re.match(r"^ {2}([\w.-]+):\s*$", line)
        if top:
            service = top.group(1)
            continue
        build = re.match(r"^\s+(build|context):\s*['\"]?([^'\"#\s]+)", line)
        if build and service and build.group(2) not in ("", "|", ">"):
            found.append((service, build.group(2)))
    return found


def deployables(repo: Path, files: list[str]) -> list[dict[str, str]]:
    """Each folder that ships on its own, with its name and what marks it."""
    folders: dict[str, dict[str, str]] = {}
    for rel in files:
        path = PurePosixPath(rel)
        if is_test(rel):
            continue
        if path.name in MANIFESTS or path.name.startswith("build.gradle") or path.suffix == ".csproj":
            folder = path.parent.as_posix()
            if folder not in folders:
                folders[folder] = {"folder": folder, "manifest": rel, "name": manifest_name(repo, rel) or ""}
    for rel in files:
        if re.fullmatch(r"(docker-)?compose([.\w-]*)\.ya?ml", PurePosixPath(rel).name):
            base = PurePosixPath(rel).parent
            for service, context in compose_contexts(read(repo / rel)):
                folder = PurePosixPath(*(base / context).parts).as_posix().removeprefix("./")
                folder = str(PurePosixPath(folder)) if folder not in ("", ".") else "."
                entry = folders.setdefault(folder, {"folder": folder, "manifest": rel, "name": ""})
                entry["name"] = entry["name"] or service
    for entry in folders.values():
        entry["name"] = entry["name"] or (repo.resolve().name if entry["folder"] == "." else entry["folder"])
    return sorted(folders.values(), key=lambda d: d["folder"])


def deployable_of(rel: str, found: list[dict[str, str]], repo_name: str) -> str:
    matches = [d for d in found if d["folder"] == "." or rel.startswith(f"{d['folder']}/")]
    return max(matches, key=lambda d: len(d["folder"]))["name"] if matches else repo_name


def surfaces(repo: Path, rel: str) -> list[dict[str, Any]]:
    """The contract surfaces of one file: a whole-file schema, or the lines that match a pattern."""
    path = PurePosixPath(rel)
    if is_test(rel):
        return []
    found: list[dict[str, Any]] = []
    if path.suffix.lower() in SCHEMA_SUFFIXES or SCHEMA_NAME.search(path.name):
        found.append({"kind": "schema", "line": None, "text": f"a {path.suffix or path.name} file"})
    if {p.lower() for p in path.parts[:-1]} & MIGRATION_DIRS:
        found.append({"kind": "schema", "line": None, "text": "a migration"})
    if path.name == "pyproject.toml" and "[project.scripts]" in read(repo / rel):
        found.append({"kind": "command", "line": None, "text": "[project.scripts]"})
    if path.suffix.lower() not in TEXT:
        return found
    for number, line in enumerate(read(repo / rel).splitlines(), 1):
        for kind, pattern in SURFACES:
            if pattern.search(line):
                found.append({"kind": kind, "line": number, "text": line.strip()[:120]})
                break
        if len(found) >= MAX_SURFACES:
            break
    return found


def python_module(rel: str) -> str | None:
    path = PurePosixPath(rel)
    if path.suffix != ".py":
        return None
    parts = list(path.with_suffix("").parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or None


def names_module(text: str, rel: str) -> bool:
    """Whether a test file's text names the module of REL."""
    module = python_module(rel)
    if module:
        package, _, leaf = module.rpartition(".")
        if re.search(rf"\b{re.escape(module)}\b", text):
            return True
        return bool(package) and bool(
            re.search(rf"^\s*from\s+{re.escape(package)}\s+import\s+[^\n]*\b{re.escape(leaf)}\b", text, re.M)
        )
    stem = PurePosixPath(rel).stem.split(".")[0]
    return any(IMPORT_LINE.match(line) and re.search(rf"\b{re.escape(stem)}\b", line) for line in text.splitlines())


def tests_for(repo: Path, rel: str, files: list[str]) -> list[str]:
    if is_test(rel):
        return [rel]
    texts = (t for t in files if is_test(t) and PurePosixPath(t).suffix.lower() in TEXT)
    return [t for t in texts if names_module(read(repo / t), rel)]


def describe(repo: Path, paths: list[str]) -> dict[str, Any]:
    files = list_files(repo)
    found = deployables(repo, files)
    repo_name = repo.resolve().name
    described: list[dict[str, Any]] = []
    for raw in paths:
        rel = PurePosixPath(raw.strip().strip("`")).as_posix().removeprefix("./")
        exists = (repo / rel).is_file()
        described.append(
            {
                "path": rel,
                "exists": exists,
                "lines": len(read(repo / rel).splitlines()) if exists else 0,
                "deployable": deployable_of(rel, found, repo_name),
                "test": is_test(rel),
                "contracts": surfaces(repo, rel) if exists else [],
                "tests": tests_for(repo, rel, files) if exists else [],
            }
        )
    reached = sorted({d["deployable"] for d in described})
    hint = None
    if len(reached) > 1:
        hint = {"level": "epic", "rule": RULES[1]["rule"]}
    return {
        "repo": repo_name,
        "deployables": found or [{"folder": ".", "manifest": "", "name": repo_name}],
        "paths": described,
        "summary": {
            "deployables": reached,
            "contracts": sum(len(d["contracts"]) for d in described),
            "untested": [
                d["path"]
                for d in described
                if d["exists"] and not d["test"] and not d["tests"] and PurePosixPath(d["path"]).suffix in TEXT
            ],
            "new": [d["path"] for d in described if not d["exists"]],
            "hint": hint,
        },
        "rules": rules(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", type=Path, nargs="?", help="the repository")
    parser.add_argument("paths", nargs="*", help="paths relative to the repository root")
    parser.add_argument("--rules", action="store_true", help="print the level rules of ADR 0020")
    args = parser.parse_args(argv)
    if args.rules:
        print(json.dumps({"rules": rules()}, ensure_ascii=False, indent=1))
        return 0
    if args.repo is None or not args.repo.is_dir():
        print(f"boundary: not a folder: {args.repo}", file=sys.stderr)
        return 2
    print(json.dumps(describe(args.repo, args.paths), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

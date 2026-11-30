#!/usr/bin/env python3
"""Merge a repository's profile from its three layers and print it, with the layer that set each field.

Usage: python3 profile.py [REPO] [--profile NAME]   # the merged profile of REPO (default: the current folder)
       python3 profile.py --check FILE              # check one profile file against the schema

Single source: shared/profile.py, shared/profile-default.toml and shared/profile-schema.json; never edit a copy
under a skill (tools/sync_shared.py).

The layers (ADR 0018), each overriding the one before field by field, a table inside a section (tracker.types,
ADR 0025) key by key; a list such as gates.commands is replaced whole:
1. the built-in default, profile-default.toml beside this script (in references/ in a skill): the GitHub flow;
2. a named profile, $CLAUDE_PROCESS_DIR/profiles/<name>.toml (the folder defaults to ~/.claude/process), chosen by
   --profile, else by `extends` in the repository's file, else by matching the repository's git remote against
   $CLAUDE_PROCESS_DIR/remotes.toml. A named profile may `extends` another; the name `default` is the built-in alone;
3. the repository's own file, REPO/.claude/process.toml: `extends` and the fields that differ.

remotes.toml maps remote patterns to profile names: `"github.com/example-user/*" = "personal"`. A remote and a
pattern are compared without scheme, user, port and `.git`, so the https and the ssh form of one remote match the same
pattern. A pattern is a shell glob (`*` crosses `/`), case-insensitive; the longest matching pattern wins. Without
remotes.toml, and without any user configuration, the built-in default applies.

Exit 0 with {"status": "ok", "profile", "sources", "layers", ...}; 1 when a profile is invalid (not TOML, an unknown
key, a value outside its enum, a named profile that does not exist, an extends cycle); 2 on a usage error; 3 when
remotes.toml exists and the remote matches none of its patterns, with the remote and the known profiles, so the person
names one. JSON on stdout; read-only; standard library only; git is called with a timeout.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

DEFAULT_FILE = "profile-default.toml"
SCHEMA_FILE = "profile-schema.json"
REPO_FILE = Path(".claude") / "process.toml"
REMOTES_FILE = "remotes.toml"
BUILT_IN = "default"
FOLLOW_DOCS = "docs"
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
SCP = re.compile(r"^(?:[^@/:]+@)?([^/:]+):(.*)$")
GIT_TIMEOUT = 10
EXIT_INVALID = 1
EXIT_UNKNOWN_REMOTE = 3
_TYPES: dict[str, tuple[type, str]] = {
    "object": (dict, "a table"),
    "array": (list, "a list"),
    "string": (str, "a string"),
    "boolean": (bool, "true or false"),
}

Layer = tuple[str, Path, dict[str, Any]]


class ProfileError(Exception):
    """A profile that cannot be used, with every problem and the file it is in."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("; ".join(e["message"] for e in errors))
        self.errors = errors


class UnknownRemote(Exception):
    """remotes.toml exists and the repository's remote matches none of its patterns."""

    def __init__(self, remote: str | None, known: list[str], remotes: Path) -> None:
        super().__init__(remote or "no remote")
        self.remote, self.known, self.remotes = remote, known, remotes

    def as_json(self) -> dict[str, Any]:
        found = (
            "the repository's remote matches no pattern in remotes.toml"
            if self.remote
            else "the repository has no remote origin to match against remotes.toml"
        )
        return {
            "status": "unknown-remote",
            "remote": self.remote,
            "normalized": normalize(self.remote) if self.remote else None,
            "known_profiles": self.known,
            "remotes_file": str(self.remotes),
            "message": f"{found}: name a profile with --profile NAME (`{BUILT_IN}` is the built-in), set extends in "
            f"{REPO_FILE.as_posix()}, or add the remote to remotes.toml",
        }


def reference(name: str) -> Path:
    """A file shipped beside this script: shared/ in the repository, references/ in a skill."""
    here = Path(__file__).resolve().parent
    for candidate in (here / name, here.parent / "references" / name):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"{name} is neither beside {Path(__file__).name} nor in references/")


def config_dir() -> Path:
    """The user's process configuration: $CLAUDE_PROCESS_DIR, else ~/.claude/process."""
    value = os.environ.get("CLAUDE_PROCESS_DIR")
    return Path(value).expanduser() if value else Path.home() / ".claude" / "process"


def load_schema() -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(reference(SCHEMA_FILE).read_text(encoding="utf-8"))
    return schema


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def schema_problems(value: Any, schema: dict[str, Any], path: str = "", *, partial: bool = False) -> list[str]:
    """Check value against the subset of JSON Schema that profile-schema.json uses; every problem with its key.

    Supported: type, enum, required, properties, additionalProperties false, items, minItems, minLength and pattern.
    partial skips `required`, for a profile file that holds only the fields it changes.
    """
    kind = schema.get("type")
    if kind is not None:
        expected, words = _TYPES[kind]
        if not isinstance(value, expected) or (isinstance(value, bool) and kind != "boolean"):
            return [f"{path or 'the profile'}: must be {words}"]
    errs: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} is not one of {', '.join(schema['enum'])}")
    if isinstance(value, dict):
        props: dict[str, Any] = schema.get("properties", {})
        if not partial:
            errs += [f"{_join(path, key)}: missing" for key in schema.get("required", []) if key not in value]
        for key, item in value.items():
            if key in props:
                errs += schema_problems(item, props[key], _join(path, key), partial=partial)
            elif schema.get("additionalProperties", True) is False:
                errs.append(f"{_join(path, key)}: unknown key (known: {', '.join(sorted(props))})")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{path}: at least {schema['minItems']} item(s)")
        for i, item in enumerate(value):
            errs += schema_problems(item, schema.get("items", {}), f"{path}[{i}]", partial=partial)
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errs.append(f"{path}: must not be empty")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: {value!r} must match {schema['pattern']}")
    return errs


def read_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ProfileError([{"file": str(path), "message": f"not valid TOML: {exc}"}]) from exc
    except OSError as exc:
        raise ProfileError([{"file": str(path), "message": f"cannot read: {exc.strerror or exc}"}]) from exc


def read_layer(path: Path, schema: dict[str, Any]) -> dict[str, Any]:
    """One profile file, checked against the schema without `required`."""
    data = read_toml(path)
    problems = schema_problems(data, schema, partial=True)
    if problems:
        raise ProfileError([{"file": str(path), "message": p} for p in problems])
    return data


def known_profiles(folder: Path) -> list[str]:
    return sorted(p.stem for p in (folder / "profiles").glob("*.toml"))


def named_chain(name: str, folder: Path, schema: dict[str, Any]) -> list[Layer]:
    """The named profile and every profile it extends, base first; empty for the built-in default."""
    chain: list[Layer] = []
    seen: list[str] = []
    while name != BUILT_IN:
        if not NAME.match(name):
            raise ProfileError([{"file": str(folder / "profiles"), "message": f"{name!r} is not a profile name"}])
        if name in seen:
            cycle = " -> ".join([*seen, name])
            raise ProfileError([{"file": str(folder / "profiles"), "message": f"extends cycle: {cycle}"}])
        seen.append(name)
        path = folder / "profiles" / f"{name}.toml"
        if not path.is_file():
            known = ", ".join(known_profiles(folder)) or "none"
            raise ProfileError([{"file": str(path), "message": f"no profile {name!r} (known: {known})"}])
        data = read_layer(path, schema)
        chain.append((f"profile:{name}", path, data))
        name = data.get("extends", BUILT_IN)
    return chain[::-1]


def git(repo: Path, *args: str) -> str | None:
    """One line of git output, or None when git fails, is missing or takes too long."""
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = done.stdout.strip()
    return out if done.returncode == 0 and out else None


def normalize(remote: str) -> str:
    """host/path of a git remote or a pattern, without scheme, user, port and `.git`, in lower case."""
    text = remote.strip()
    scheme = SCHEME.match(text)
    if scheme:
        host, _, path = text[scheme.end() :].partition("/")
        host = host.rpartition("@")[2].partition(":")[0]
        text = f"{host}/{path}" if host else path
    elif scp := SCP.match(text):
        text = f"{scp.group(1)}/{scp.group(2)}"
    return text.rstrip("/").removesuffix(".git").lower()


def read_remotes(path: Path) -> dict[str, str]:
    data = read_toml(path)
    bad = [k for k, v in data.items() if not isinstance(v, str)]
    if bad:
        message = f"every entry must be a pattern = a profile name; not so for: {', '.join(bad)}"
        raise ProfileError([{"file": str(path), "message": message}])
    return {str(k): str(v) for k, v in data.items()}


def match_remote(remote: str, remotes: dict[str, str]) -> str | None:
    """The profile of the longest pattern that matches the remote (the first in the file on a tie), or None."""
    target = normalize(remote)
    hits = [
        (len(normalize(pattern)), -i, name)
        for i, (pattern, name) in enumerate(remotes.items())
        if fnmatch.fnmatchcase(target, normalize(pattern))
    ]
    return max(hits)[2] if hits else None


def _merge_table(
    target: dict[str, Any], fields: dict[str, Any], path: str, label: str, sources: dict[str, str]
) -> None:
    """fields laid over target: a table key by key, any other value (a list too) replaced whole."""
    for key, value in fields.items():
        where = f"{path}.{key}"
        if isinstance(value, dict):
            _merge_table(target.setdefault(key, {}), value, where, label, sources)
        else:
            target[key] = value
            sources[where] = label


def merge(layers: list[Layer]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The layers merged field by field, and the label of the layer that set each `section.field`.

    A table inside a section, such as tracker.types, merges key by key, and each of its keys has its own source
    (`tracker.types.task`).
    """
    merged: dict[str, dict[str, Any]] = {}
    sources: dict[str, str] = {}
    for label, _, data in layers:
        for section, fields in data.items():
            if section == "extends":
                continue
            _merge_table(merged.setdefault(section, {}), fields, section, label, sources)
    return merged, sources


def resolve(repo: Path, chosen: str | None = None, folder: Path | None = None) -> dict[str, Any]:
    """The merged profile of a repository, with its sources and layers; raises ProfileError or UnknownRemote."""
    folder = config_dir() if folder is None else folder
    schema = load_schema()
    root = Path(git(repo, "rev-parse", "--show-toplevel") or repo).resolve()
    remote = git(repo, "remote", "get-url", "origin")
    default = reference(DEFAULT_FILE)
    layers: list[Layer] = [("default", default, read_layer(default, schema))]
    repo_file = root / REPO_FILE
    own = read_layer(repo_file, schema) if repo_file.is_file() else None
    remotes = folder / REMOTES_FILE
    if chosen is not None:
        name, chosen_by = chosen, "option"
    elif own is not None and "extends" in own:
        name, chosen_by = own["extends"], "repository"
    elif remotes.is_file():
        matched = match_remote(remote, read_remotes(remotes)) if remote else None
        if matched is None:
            raise UnknownRemote(remote, known_profiles(folder), remotes)
        name, chosen_by = matched, "remote"
    else:
        name, chosen_by = BUILT_IN, "none"
    layers += named_chain(name, folder, schema)
    if own is not None:
        layers.append(("repository", repo_file, own))
    merged, sources = merge(layers)
    problems = schema_problems(merged, schema)
    if problems:
        raise ProfileError([{"file": "the merged profile", "message": p} for p in problems])
    language = merged["language"]
    if language["reports"] == FOLLOW_DOCS:
        language["reports"] = language["docs"]
    return {
        "status": "ok",
        "repo": str(root),
        "remote": remote,
        "name": name,
        "chosen_by": chosen_by,
        "layers": [{"layer": label, "file": str(path)} for label, path, _ in layers],
        "profile": merged,
        "sources": sources,
    }


def check_file(path: Path) -> dict[str, Any]:
    """One profile file against the schema; the fields it leaves out come from the layers below."""
    try:
        read_layer(path, load_schema())
    except ProfileError as exc:
        return {"status": "invalid", "file": str(path), "errors": exc.errors}
    return {"status": "ok", "file": str(path), "errors": []}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", type=Path, nargs="?", default=Path("."), help="the repository (default: here)")
    parser.add_argument("--profile", metavar="NAME", help="the named profile to use instead of the remote's")
    parser.add_argument("--check", type=Path, metavar="FILE", help="check one profile file and stop")
    args = parser.parse_args(argv)
    if args.check is None and not args.repo.is_dir():
        parser.error(f"{args.repo} is not a folder")
    code = 0
    try:
        if args.check is not None:
            result = check_file(args.check)
            code = 0 if result["status"] == "ok" else EXIT_INVALID
        else:
            result = resolve(args.repo, args.profile)
    except ProfileError as exc:
        result, code = {"status": "invalid", "errors": exc.errors}, EXIT_INVALID
    except UnknownRemote as exc:
        result, code = exc.as_json(), EXIT_UNKNOWN_REMOTE
    except (OSError, json.JSONDecodeError) as exc:
        print(f"profile: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())

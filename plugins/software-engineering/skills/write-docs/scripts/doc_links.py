#!/usr/bin/env python3
"""Check the relative links of a repository's Markdown documents, and the paths that exist only on one machine.

Usage: python3 doc_links.py ROOT [FILE ...] [--moved OLD=NEW ...]

ROOT is the repository or the run's worktree. Without FILE every Markdown file under ROOT is checked (not .git,
node_modules, virtual environments or build output); with FILE only those, each a path under ROOT or relative to it.

For every link in the text, outside code blocks and inline code: `[text](target)`, `![alt](target)` and a reference
definition `[label]: target`.
- A target with a scheme (`https:`, `mailto:`) or one that starts with `/` is not followed; an empty target is broken.
- `#anchor` alone must name a heading of the same file, `path#anchor` a heading of that file, by GitHub's rule
  (lower case, spaces to hyphens, punctuation dropped, a repeated heading gets `-1`, `-2`).
- A relative path must exist under ROOT, a folder or a file, and must not leave ROOT.
- `--moved OLD=NEW` (paths relative to ROOT, as `git mv` took them): a link that still points at OLD is broken, with
  the relative link to NEW as the suggestion.
A path that exists only on one machine, anywhere in the text (`/home/<user>/`, `/Users/<user>/`, `/tmp/`,
`C:\\Users\\`), is listed under `local_paths`.

JSON on stdout: root, files, links checked, broken [{file, line, target, why, suggest?}], local_paths [{file, line,
text}], ok. Exit 0 when nothing is broken and no local path is found, 1 otherwise, 2 on a usage error. Read-only,
standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".tox", ".mypy_cache", "site"}
INLINE = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*<?([^)\s>]*)>?(?:\s+[\"'(][^)]*[\"')])?\s*\)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+[\"'(].*)?$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
CODE_SPAN = re.compile(r"`+[^`]*`+")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
LOCAL = re.compile(
    r"(/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|(?<![\w.])/tmp/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\[A-Za-z0-9._-]+)"
)
MAX_FILES = 5000
MAX_BYTES = 2_000_000


def markdown_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name.lower().endswith((".md", ".markdown")):
                found.append(Path(folder) / name)
                if len(found) >= MAX_FILES:
                    return found
    return found


def slug(text: str) -> str:
    """GitHub's anchor for a heading: lower case, markup and punctuation dropped, spaces to hyphens."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "").lower()
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    return text.replace(" ", "-")


def read_lines(path: Path) -> list[str]:
    try:
        if path.stat().st_size > MAX_BYTES:
            return []
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def prose(lines: list[str]) -> list[tuple[int, str]]:
    """The lines outside fenced code, numbered from 1."""
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for number, line in enumerate(lines, 1):
        found = FENCE.match(line)
        if found:
            fence = None if fence == found.group(1) else fence or found.group(1)
            continue
        if fence is None:
            out.append((number, line))
    return out


def anchors(lines: list[str]) -> set[str]:
    seen: dict[str, int] = {}
    result: set[str] = set()
    for _, line in prose(lines):
        heading = HEADING.match(line)
        if not heading:
            continue
        base = slug(heading.group(2))
        count = seen.get(base, 0)
        seen[base] = count + 1
        result.add(base if count == 0 else f"{base}-{count}")
    return result


def links_in(lines: list[str]) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for number, line in prose(lines):
        reference = REFERENCE.match(line)
        if reference:
            found.append((number, reference.group(1)))
            continue
        text = CODE_SPAN.sub("", line)
        found += [(number, m.group(1)) for m in INLINE.finditer(text)]
    return found


def relative(target: Path, start: Path) -> str:
    return Path(os.path.relpath(target, start)).as_posix()


class Checker:
    def __init__(self, root: Path, moved: dict[Path, Path]) -> None:
        self.root = root
        self.moved = moved
        self.cache: dict[Path, set[str]] = {}

    def anchors_of(self, path: Path) -> set[str]:
        if path not in self.cache:
            self.cache[path] = anchors(read_lines(path))
        return self.cache[path]

    def check(self, path: Path, number: int, target: str) -> dict[str, Any] | None:
        where = {"file": relative(path, self.root), "line": number, "target": target}
        if not target:
            return {**where, "why": "the link has no target"}
        if SCHEME.match(target) or target.startswith("/"):
            return None
        part, _, anchor = target.partition("#")
        part = part.split("?", 1)[0]
        dest = (path.parent / part).resolve() if part else path.resolve()
        if not dest.is_relative_to(self.root):
            return {**where, "why": "the link leaves the repository"}
        for old, new in self.moved.items():
            if dest == old or dest.is_relative_to(old):
                moved_to = new / dest.relative_to(old) if dest != old else new
                suggest = relative(moved_to, path.parent) + (f"#{anchor}" if anchor else "")
                return {**where, "why": f"it points at {relative(old, self.root)}, which moved", "suggest": suggest}
        if not dest.exists():
            return {**where, "why": "no such file or folder in the repository"}
        markdown = dest.is_file() and dest.suffix.lower() in (".md", ".markdown")
        if anchor and markdown and anchor.lower() not in self.anchors_of(dest):
            return {**where, "why": f"no heading gives the anchor #{anchor}"}
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path, help="the repository or the run's worktree")
    parser.add_argument("files", nargs="*", type=Path, help="the Markdown files to check (default: all under ROOT)")
    parser.add_argument("--moved", action="append", default=[], metavar="OLD=NEW", help="a document git mv moved")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"doc_links: {args.root} is not a folder", file=sys.stderr)
        return 2
    moved: dict[Path, Path] = {}
    for pair in args.moved:
        old, sep, new = pair.partition("=")
        if not sep or not old or not new:
            print(f"doc_links: --moved takes OLD=NEW, not {pair!r}", file=sys.stderr)
            return 2
        moved[(root / old).resolve()] = (root / new).resolve()
    files: list[Path] = []
    for given in args.files:
        path = (given if given.is_absolute() else root / given).resolve()
        if not path.is_file() or not path.is_relative_to(root):
            print(f"doc_links: {given} is not a file under {args.root}", file=sys.stderr)
            return 2
        files.append(path)
    files = files or markdown_files(root)
    checker = Checker(root, moved)
    broken: list[dict[str, Any]] = []
    local: list[dict[str, Any]] = []
    count = 0
    for path in files:
        lines = read_lines(path)
        for number, target in links_in(lines):
            count += 1
            problem = checker.check(path, number, target)
            if problem:
                broken.append(problem)
        for number, line in enumerate(lines, 1):
            found = LOCAL.search(line)
            if found:
                local.append({"file": relative(path, root), "line": number, "text": found.group(1)})
    out = {
        "root": str(args.root),
        "files": len(files),
        "links": count,
        "broken": broken,
        "local_paths": local,
        "ok": not broken and not local,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

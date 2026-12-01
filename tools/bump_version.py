#!/usr/bin/env python3
"""Move the one version every pack shares (ADR 0027), in every plugin.json and in the marketplace, together.

Usage: python3 tools/bump_version.py patch     # 0.5.0 -> 0.5.1: a fix, a changed skill, a new copy of a shared file
       python3 tools/bump_version.py minor     # 0.5.1 -> 0.6.0: a new skill or a new pack
       python3 tools/bump_version.py 1.0.0     # a version given whole, higher than the current one
       python3 tools/bump_version.py --check   # print the version; exit 1 when the packs disagree

The example record of every skill on records (references/example-record.json) names its pack's version, so its
top-level "version" moves with it. Only those values change; the rest of each file stays byte for byte. JSON on
stdout. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKET = Path(".claude-plugin") / "marketplace.json"
VERSION = re.compile(r'("version":\s*")(\d+)\.(\d+)\.(\d+)(")')
SEMVER = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def manifests(root: Path) -> list[Path]:
    """The marketplace and the plugin.json of every pack it lists, in the marketplace's order."""
    market = json.loads((root / MARKET).read_text(encoding="utf-8"))
    packs = [root / entry["source"] / ".claude-plugin" / "plugin.json" for entry in market["plugins"]]
    return [root / MARKET, *packs]


def versions(root: Path) -> dict[str, list[str]]:
    """Every version written in the manifests, by file relative to the root."""
    found: dict[str, list[str]] = {}
    for path in manifests(root):
        text = path.read_text(encoding="utf-8")
        found[str(path.relative_to(root))] = [".".join(m.group(2, 3, 4)) for m in VERSION.finditer(text)]
    return found


def current(root: Path) -> tuple[str | None, list[str]]:
    """The one version all packs share, or None and the problems when they disagree or a file has none."""
    found = versions(root)
    problems = [f"{name}: no version" for name, values in found.items() if not values]
    distinct = sorted({v for values in found.values() for v in values}, key=_key)
    if len(distinct) > 1:
        problems.append("the packs disagree: " + ", ".join(distinct))
    return (distinct[0] if len(distinct) == 1 and not problems else None), problems


def _key(version: str) -> tuple[int, int, int]:
    major, minor, patch = (int(x) for x in version.split("."))
    return major, minor, patch


def next_version(version: str, step: str) -> str:
    """patch and minor move from version; a whole version must be higher than it."""
    major, minor, patch = _key(version)
    if step == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if step == "minor":
        return f"{major}.{minor + 1}.0"
    if not SEMVER.fullmatch(step):
        raise ValueError(f"{step!r} is not patch, minor or a version such as 0.6.0")
    if _key(step) <= _key(version):
        raise ValueError(f"{step} is not higher than {version}; Claude Code installs a new copy only when it moves")
    return step


def examples(root: Path) -> list[tuple[Path, str]]:
    """Each example record with the version its pack has now: the record's own version must equal it."""
    found = []
    for plugin in manifests(root)[1:]:
        pack = json.loads(plugin.read_text(encoding="utf-8"))["version"]
        found += [(path, pack) for path in sorted(plugin.parent.parent.glob("skills/*/references/example-record.json"))]
    return found


def _example(path: Path, old: str, version: str) -> str | None:
    """The example's text with its top-level version moved, or None when it does not name old there. A record can
    hold other "version" keys (a dependency's, a model's); only the header's changes, which the parsed check proves."""
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("version") != old:
        return None
    new = text.replace(f'"version": "{old}"', f'"version": "{version}"', 1)
    moved = json.loads(new)
    if moved.get("version") != version or {**moved, "version": old} != data:
        raise ValueError(f"{path}: the first version in the file is not the record's own; move it by hand")
    return new


def write(root: Path, version: str) -> list[str]:
    """Set every version in the manifests and the example records to version; return the files that changed."""
    changed = []
    pending = [(path, _example(path, old, version)) for path, old in examples(root)]  # read before the manifests move
    for path in manifests(root):
        text = path.read_text(encoding="utf-8")
        new = VERSION.sub(lambda m: f"{m.group(1)}{version}{m.group(5)}", text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed.append(str(path.relative_to(root)))
    for path, moved in pending:
        if moved is not None:
            path.write_text(moved, encoding="utf-8")
            changed.append(str(path.relative_to(root)))
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", nargs="?", help="patch, minor or a whole version such as 0.6.0")
    parser.add_argument("--check", action="store_true", help="print the shared version; exit 1 when the packs disagree")
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository root (default: this repository)")
    args = parser.parse_args(argv)
    if args.check == bool(args.step):
        parser.error("give patch, minor or a version, or --check")
    version, problems = current(args.root)
    if args.check:
        print(json.dumps({"ok": not problems, "version": version, "problems": problems}, indent=2))
        return 0 if not problems else 1
    if version is None:  # the packs disagree: a whole version higher than every one of them brings them together
        highest = max((v for vs in versions(args.root).values() for v in vs), key=_key, default="0.0.0")
        if args.step in ("patch", "minor"):
            print(json.dumps({"ok": False, "problems": [*problems, "give a whole version above " + highest]}, indent=2))
            return 1
        version = highest
    try:
        target = next_version(version, args.step)
    except ValueError as exc:
        print(json.dumps({"ok": False, "problems": [str(exc)]}, indent=2))
        return 1
    changed = write(args.root, target)
    print(json.dumps({"ok": True, "from": version, "version": target, "changed": changed}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Write docs/reference/skills.md from the marketplace, the pack manifests and the SKILL.md frontmatter.

Usage: python3 tools/skills_reference.py          # write the file
       python3 tools/skills_reference.py --check  # exit 1 if the file differs from what would be written

`make lint` runs the check, so a skill or manifest change that leaves the file stale fails CI. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "reference" / "skills.md"
FENCE = "`" * 3


def frontmatter(path: Path) -> dict[str, str]:
    """The top-level scalar keys of a SKILL.md frontmatter, and the guard commands as `hooks`."""
    lines = path.read_text("utf-8").splitlines()
    end = lines.index("---", 1)
    keys: dict[str, str] = {"hooks": ""}
    for line in lines[1:end]:
        match = re.match(r"^([a-z_-]+):\s*(.*)$", line)
        if match and match.group(2):
            keys[match.group(1)] = match.group(2).strip().strip("\"'")
        if "guard.py" in line:
            keys["hooks"] += line
    return keys


def cell(text: str) -> str:
    return text.replace("|", "\\|").strip()


def packs_of(root: Path) -> list[dict[str, Any]]:
    """Each pack in marketplace order, with its manifest and what the table needs of each skill."""
    shared = {p.name for p in (root / "shared").glob("*.py")}
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text("utf-8"))
    packs: list[dict[str, Any]] = []
    for entry in market["plugins"]:
        folder = root / entry["source"]
        manifest = json.loads((folder / ".claude-plugin" / "plugin.json").read_text("utf-8"))
        skills = []
        for skill_md in sorted(folder.glob("skills/*/SKILL.md")):
            meta = frontmatter(skill_md)
            text = skill_md.read_text("utf-8")
            archetype = re.search(r"^Page archetype: `([a-z]+)`", text, re.M)
            section = re.search(r"^Section template: `([a-z]+)`", text, re.M)
            scripts = sorted(p.name for p in (skill_md.parent / "scripts").glob("*.py"))
            skills.append(
                {
                    "name": meta.get("name", skill_md.parent.name),
                    "path": skill_md.relative_to(root).as_posix(),
                    "description": meta.get("description", ""),
                    "when": meta.get("when_to_use", ""),
                    "argument": meta.get("argument-hint", ""),
                    "own": [s for s in scripts if s not in shared],
                    "copies": [s for s in scripts if s in shared],
                    "personal": " personal" in meta["hooks"],
                    "executor": " executor" in meta["hooks"],
                    "archetype": archetype.group(1) if archetype else "none",
                    "section": section.group(1) if section else None,
                }
            )
        packs.append({"entry": entry, "manifest": manifest, "skills": skills})
    return packs


def render(root: Path) -> str:
    """The text of docs/reference/skills.md for the repository at ROOT."""
    packs = packs_of(root)
    skills = [s for p in packs for s in p["skills"]]
    everywhere: set[str] = set.intersection(*(set(s["copies"]) for s in skills))
    # A skill that writes records draws no page (ADR 0022), so the renderer is common only to the skills with a page.
    drawing = [set(s["copies"]) for s in skills if s["archetype"] != "none"]
    with_page: set[str] = (set.intersection(*drawing) if drawing else set()) - everywhere
    total = sum(len(p["skills"]) for p in packs)
    out = [
        "# Packs and skills",
        "",
        "Generated from `.claude-plugin/marketplace.json`, each pack's `.claude-plugin/plugin.json` and the "
        "frontmatter",
        "and `scripts/` folder of each `SKILL.md`. Do not edit it by hand: change the manifest or the skill, then",
        "regenerate it (see [How to regenerate](#how-to-regenerate)). What each skill writes, in words, is in",
        "[product/features/](../product/features/).",
        "",
        f"{len(packs)} packs, {total} skills.",
        "",
        "| Pack | Version | Skills | Installs with it |",
        "|---|---|--:|---|",
    ]
    for pack in packs:
        name = pack["entry"]["name"]
        deps = ", ".join(f"`{d}`" for d in pack["manifest"].get("dependencies", [])) or "nothing"
        out.append(f"| [{name}](#{name}) | {pack['manifest']['version']} | {len(pack['skills'])} | {deps} |")
    out += [
        "",
        "Every skill carries copies of "
        + " and ".join(f"`shared/{s}`" for s in sorted(everywhere))
        + " in its `scripts/`"
        + (
            ", and every skill that draws a page also "
            + " and ".join(f"`shared/{s}`" for s in sorted(with_page))
            + " (a skill whose page column says `record` writes step records instead, with its section template in"
            " brackets, and the report of the run draws its part; `none` writes the plan or the run's summary)"
            if with_page
            else ""
        )
        + ". The table lists a skill's own scripts and its other copies from `shared/`. "
        "The guard column says how the skill's `hooks:` block calls `guard.py`: `pre` asks before changes and before "
        "going online; `pre + personal` also keeps personal data out; `pre + executor`, for a skill that changes code, "
        "lets its changes through only in the run's worktree and refuses a push (see "
        "[architecture/crosscutting.md](../architecture/crosscutting.md)). The page column is the archetype a skill's "
        "page declares and `render_page.py --check` holds it to (see "
        "[ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)).",
    ]
    for pack in packs:
        name = pack["entry"]["name"]
        out += ["", f"## {name}", "", pack["manifest"]["description"], ""]
        out += [
            "| Skill | What it does | When to use it | Page | Own scripts | Other shared copies | Guard |",
            "|---|---|---|---|---|---|---|",
        ]
        for s in pack["skills"]:
            call = f"`/{name}:{s['name']}" + (f" {s['argument']}`" if s["argument"] else "`")
            own = ", ".join(f"`{x}`" for x in s["own"]) or "none"
            common = everywhere | (with_page if s["archetype"] != "none" else set())
            copies = ", ".join(f"`{x}`" for x in s["copies"] if x not in common) or "none"
            guard = "pre + personal" if s["personal"] else "pre + executor" if s["executor"] else "pre"
            page = f"`record` (`{s['section']}`)" if s["section"] else f"`{s['archetype']}`"
            out.append(
                f"| [{s['name']}](../../{s['path']})<br>{cell(call)} | {cell(s['description'])} | {cell(s['when'])} "
                f"| {page} | {own} | {copies} | {guard} |"
            )
    out += [
        "",
        "## How to regenerate",
        "",
        "From the repository root, after a skill or a manifest changes:",
        "",
        FENCE + "bash",
        "python3 tools/skills_reference.py",
        FENCE,
        "",
        "`make lint` runs it with `--check`, which fails while this file differs from what the script would write.",
        "",
    ]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(ROOT)
    shown = OUT.relative_to(ROOT).as_posix() if OUT.is_relative_to(ROOT) else str(OUT)
    if args.check:
        if not OUT.is_file() or OUT.read_text("utf-8") != text:
            print(f"{shown} is out of date, run python3 tools/skills_reference.py", file=sys.stderr)
            return 1
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

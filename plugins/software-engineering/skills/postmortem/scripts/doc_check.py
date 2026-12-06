#!/usr/bin/env python3
"""Check a document against a template of the repository standard, or print the template as a skeleton.

Usage: python3 doc_check.py FILE --template NAME [--lang en|sr]   # check; JSON on stdout, exit 1 on a problem
       python3 doc_check.py --skeleton NAME [--lang en|sr]        # print the skeleton to fill, in that language
       python3 doc_check.py --list                                # the templates and their headings, as JSON

Single source: shared/doc_check.py and shared/templates/; never edit a copy under a skill (tools/sync_shared.py).

A template is Markdown. Its headings are the sections a document of that kind has, in order; a heading may carry
attributes at its end in braces: `{sr: Kontekst}` gives the heading in another language, `{optional}` lets the
document leave the section out, `{title}` marks the free-text title (the one level-1 heading). `{{...}}` is a
placeholder and `<!-- guide: ... -->` is guidance; neither may remain in a finished document. In template text
outside fences, `{english|srpski}` selects a field name, enum value or table label for the skeleton.

What the check reports:
- problems (exit 1): a missing heading, headings out of order, a second title, a placeholder or a guide comment
  left in the text, Mermaid's C4 syntax instead of a flowchart, a node id without a kind prefix, a class used but
  never defined;
- warnings: a heading the template does not have at a section's level, an arrow without a label, a classDef that
  is not one of the four statuses.

The language is the one whose headings the document matches best, unless --lang names it. Read-only, standard
library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LANGS = ("en", "sr")
KINDS = ("usr_", "svc_", "db_", "q_", "st_", "ext_", "job_", "mdl_")
STATUSES = ("shipped", "partial", "planned", "broken")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
ATTRS = re.compile(r"\s+\{((?:title|optional|[a-z]{2}:\s*[^{};]+)(?:;\s*(?:title|optional|[a-z]{2}:\s*[^{};]+))*)\}$")
FENCE = re.compile(r"^\s*(```|~~~)\s*([\w-]*)")
PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}")
BILINGUAL = re.compile(r"(?<!\{)\{([^{}|]+)\|([^{}|]+)\}(?!\})")
GUIDE = re.compile(r"<!--\s*guide:")
C4 = re.compile(r"^\s*C4(Context|Container|Component|Dynamic|Deployment)\b")
ARROW = re.compile(r"<?(?:-{2,}|={2,}|-\.+-?)(?:>|x|o)?")
MERMAID_KEYWORDS = {"subgraph", "end", "classDef", "class", "style", "linkStyle", "click", "direction", "flowchart"}


@dataclass
class Heading:
    level: int
    texts: dict[str, str]
    optional: bool = False
    title: bool = False


@dataclass
class Report:
    problems: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)

    def problem(self, line: int | None, message: str) -> None:
        self.problems.append({"line": line, "message": message})

    def warning(self, line: int | None, message: str) -> None:
        self.warnings.append({"line": line, "message": message})


def templates_dir() -> Path:
    """shared/templates beside the script in the repository, references/templates in a skill."""
    here = Path(__file__).resolve().parent
    for candidate in (here / "templates", here.parent / "references" / "templates"):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("no templates folder beside the script or in references/")


def template_names(folder: Path) -> list[str]:
    return sorted(p.stem for p in folder.glob("*.md") if not p.name.startswith("_"))


def parse_heading_line(line: str) -> tuple[int, str, dict[str, str], bool, bool] | None:
    """(level, text, other languages, optional, title) for a template heading line, or None."""
    match = HEADING.match(line)
    if not match:
        return None
    level, text = len(match.group(1)), match.group(2)
    others: dict[str, str] = {}
    optional = title = False
    attrs = ATTRS.search(text)
    if attrs:
        text = text[: attrs.start()]
        for part in attrs.group(1).split(";"):
            part = part.strip()
            if part == "optional":
                optional = True
            elif part == "title":
                title = True
            else:
                lang, _, value = part.partition(":")
                others[lang.strip()] = value.strip()
    return level, text.strip(), others, optional, title


def outside_fences(lines: list[str]) -> list[tuple[int, str, str | None]]:
    """(line number, line, fence language or None when outside a fence) for every line."""
    result: list[tuple[int, str, str | None]] = []
    fence: str | None = None
    marker = ""
    for number, line in enumerate(lines, 1):
        match = FENCE.match(line)
        if fence is None and match:
            marker, fence = match.group(1), (match.group(2) or "text")
            result.append((number, line, fence))
            continue
        if fence is not None and line.strip().startswith(marker):
            result.append((number, line, fence))
            fence = None
            continue
        result.append((number, line, fence))
    return result


def load_template(name: str, folder: Path) -> tuple[str, list[Heading]]:
    path = folder / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"no template {name!r}; known: {', '.join(template_names(folder))}")
    text = path.read_text(encoding="utf-8")
    headings: list[Heading] = []
    for _, line, fence in outside_fences(text.splitlines()):
        if fence is not None:
            continue
        parsed = parse_heading_line(line)
        if parsed:
            level, en, others, optional, title = parsed
            headings.append(Heading(level, {"en": en, **others}, optional, title))
    return text, headings


def skeleton(text: str, lang: str) -> str:
    """Print the template's headings and bilingual text in the selected language."""
    out: list[str] = []
    for _, line, fence in outside_fences(text.splitlines()):
        parsed = parse_heading_line(line) if fence is None else None
        if parsed:
            level, en, others, _, _ = parsed
            out.append(f"{'#' * level} {others.get(lang, en)}")
        elif fence is None:
            out.append(BILINGUAL.sub(r"\2" if lang == "sr" else r"\1", line))
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def normalise(text: str) -> str:
    text = re.sub(r"[*_`]", "", text)
    text = text.replace("„", '"').replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip().rstrip(".:").casefold()


def document_headings(lines: list[tuple[int, str, str | None]]) -> list[tuple[int, int, str]]:
    """(line number, level, text) outside fences and the opening YAML header."""
    result = []
    if lines and lines[0][1] == "---":
        end = next((n for n, line, _ in lines[1:] if line == "---"), 0)
        lines = lines[end:]
    for number, line, fence in lines:
        if fence is None:
            match = HEADING.match(line)
            if match:
                result.append((number, len(match.group(1)), match.group(2)))
    return result


def match_headings(found: list[tuple[int, int, str]], expected: list[Heading], lang: str, report: Report | None) -> int:
    """How many expected headings the document has in order; records problems when a report is given."""
    sections = [h for h in expected if not h.title]
    titles = [f for f in found if f[1] == 1]
    if report is not None and any(h.title for h in expected):
        if not titles:
            report.problem(None, "no title: the document must start with one level-1 heading")
        elif len(titles) > 1:
            report.problem(titles[1][0], "a second level-1 heading: a document has one title")
    body = [f for f in found if f[1] > 1] if any(h.title for h in expected) else found
    wanted = {(h.level, normalise(h.texts.get(lang, h.texts["en"]))) for h in sections}
    position, matched = -1, 0
    for heading in sections:
        key = (heading.level, normalise(heading.texts.get(lang, heading.texts["en"])))
        later = [i for i, f in enumerate(body) if i > position and (f[1], normalise(f[2])) == key]
        if later:
            position, matched = later[0], matched + 1
            continue
        earlier = [i for i, f in enumerate(body) if (f[1], normalise(f[2])) == key]
        if report is None:
            continue
        text = heading.texts.get(lang, heading.texts["en"])
        if earlier:
            report.problem(body[earlier[0]][0], f"heading out of order: {'#' * heading.level} {text}")
        elif not heading.optional:
            report.problem(None, f"missing heading: {'#' * heading.level} {text}")
    if report is not None:
        levels = {h.level for h in sections}
        for number, level, text in body:
            if level in levels and (level, normalise(text)) not in wanted:
                report.warning(number, f"heading not in the template: {'#' * level} {text}")
    return matched


def check_text(lines: list[tuple[int, str, str | None]], report: Report) -> None:
    for number, line, fence in lines:
        if fence is not None and fence != "mermaid":
            continue
        for placeholder in PLACEHOLDER.findall(line):
            report.problem(number, f"placeholder left: {placeholder}")
        if GUIDE.search(line):
            report.problem(number, "guide comment left: remove <!-- guide: ... -->")


def mermaid_blocks(lines: list[tuple[int, str, str | None]]) -> list[list[tuple[int, str]]]:
    blocks: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] | None = None
    for number, line, fence in lines:
        if fence == "mermaid":
            if FENCE.match(line) and current is None:
                current = []
                continue
            if FENCE.match(line) or line.strip().startswith(("```", "~~~")):
                if current is not None:
                    blocks.append(current)
                current = None
                continue
            if current is not None:
                current.append((number, line))
        elif current is not None:
            blocks.append(current)
            current = None
    if current is not None:
        blocks.append(current)
    return blocks


def strip_shapes(line: str) -> str:
    """The line without quoted text, arrow labels and shape contents, so only ids and arrows remain."""
    line = PLACEHOLDER.sub("x", line)
    line = re.sub(r'"[^"]*"', "", line)
    line = re.sub(r"\|[^|]*\|", " ", line)
    previous = None
    while previous != line:
        previous = line
        line = re.sub(r"\[[^\[\]]*\]|\([^()]*\)|\{[^{}]*\}", " ", line)
    return re.sub(r">\s*\]", " ", line)


def check_mermaid(block: list[tuple[int, str]], report: Report) -> None:
    body = [(n, line) for n, line in block if line.strip() and not line.strip().startswith("%%")]
    if not body:
        return
    first_number, first = body[0]
    if C4.match(first):
        report.problem(first_number, "Mermaid C4 syntax: draw C4 levels as a flowchart by the conventions")
        return
    if not re.match(r"^\s*(flowchart|graph)\b", first):
        return
    defined: set[str] = set()
    used: list[tuple[int, str]] = []
    subgraphs: set[str] = set()
    bad: set[str] = set()
    for number, line in body[1:]:
        stripped = line.strip()
        word = stripped.split()[0] if stripped.split() else ""
        if word == "classDef":
            name = stripped.split()[1] if len(stripped.split()) > 1 else ""
            defined.add(name)
            if name not in STATUSES:
                report.warning(number, f"classDef {name}: status classes are {', '.join(STATUSES)}")
            continue
        if word == "class":
            parts = stripped.split()
            if len(parts) >= 3:
                used.append((number, parts[-1]))
            continue
        if word == "subgraph":
            sub = re.match(r"subgraph\s+([A-Za-z_][\w-]*)", PLACEHOLDER.sub("x", stripped))
            if sub:
                subgraphs.add(sub.group(1))
            continue
        if word in MERMAID_KEYWORDS:
            continue
        for name in re.findall(r":::([A-Za-z_][\w-]*)", stripped):
            used.append((number, name))
        clean = re.sub(r":::[A-Za-z_][\w-]*", "", strip_shapes(stripped))
        arrows = ARROW.findall(clean)
        labels = len(re.findall(r"\|[^|]+\|", stripped))
        if arrows and labels < len(arrows):
            report.warning(number, "an arrow without a label: an arrow says verb and protocol")
        for token in re.split(r"[\s&]+", ARROW.sub(" ", clean)):
            token = token.strip(";,")
            if not re.fullmatch(r"[A-Za-z_][\w-]*", token) or token in subgraphs or token in MERMAID_KEYWORDS:
                continue
            if not token.startswith(KINDS) and token not in bad:
                bad.add(token)
                report.problem(number, f"node id {token!r} has no kind prefix ({', '.join(KINDS)})")
    for number, name in used:
        if name not in defined:
            report.problem(number, f"class {name!r} is used but never defined with classDef")


def check(path: Path, name: str, lang: str | None, folder: Path) -> dict[str, Any]:
    _, expected = load_template(name, folder)
    lines = outside_fences(path.read_text(encoding="utf-8").splitlines())
    found = document_headings(lines)

    def score(candidate: str) -> tuple[int, bool, bool]:
        # A one-sentence DEC has only its free title. A translated skeleton title can break the tie.
        titles = {normalise(h.texts.get(candidate, h.texts["en"])) for h in expected if h.title}
        title_matches = any(level == 1 and normalise(text) in titles for _, level, text in found)
        return match_headings(found, expected, candidate, None), title_matches, candidate == "en"

    chosen = lang or max(LANGS, key=score)
    report = Report()
    matched = match_headings(found, expected, chosen, report)
    check_text(lines, report)
    for block in mermaid_blocks(lines):
        check_mermaid(block, report)
    return {
        "file": str(path),
        "template": name,
        "lang": chosen,
        "ok": not report.problems,
        "headings": {"expected": len([h for h in expected if not h.title]), "matched": matched},
        "problems": report.problems,
        "warnings": report.warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, nargs="?", help="the document to check")
    parser.add_argument("--template", help="the template the document follows")
    parser.add_argument("--skeleton", metavar="NAME", help="print the template NAME as a skeleton to fill")
    parser.add_argument("--list", action="store_true", help="list the templates and their headings")
    parser.add_argument("--lang", choices=LANGS, help="document language (default: detected; en for --skeleton)")
    parser.add_argument("--templates", type=Path, help="a templates folder other than the one beside the script")
    args = parser.parse_args(argv)
    try:
        folder = args.templates or templates_dir()
        if args.list:
            listing = {n: [h.__dict__ for h in load_template(n, folder)[1]] for n in template_names(folder)}
            print(json.dumps(listing, ensure_ascii=False, indent=2))
            return 0
        if args.skeleton:
            text, _ = load_template(args.skeleton, folder)
            sys.stdout.write(skeleton(text, args.lang or "en"))
            return 0
        if args.file is None or not args.template:
            parser.error("give FILE --template NAME, --skeleton NAME or --list")
        result = check(args.file, args.template, args.lang, folder)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"doc_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

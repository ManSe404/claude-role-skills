"""Read headings, lists, tables and the supported Mermaid flowcharts from Markdown.

Single source: shared/notebook_markdown.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

Block = dict[str, Any]
FENCE = re.compile(r"^ *(`{3,}|~{3,})([^\n]*)\n(.*?)^ *\1 *$", re.M | re.S)
LINK = re.compile(r"`[^`\n]*`|\[([^\]\n]+)\]\((<[^>\n]+>|(?:[^()\s]|\([^()\s]*\))+)\)")
ITEM = re.compile(r"^([-*+]|\d+[.)])\s+(.*)")


def source(docs: Path, path: Path) -> str:
    if path.is_file() and path.resolve().is_relative_to(docs):
        return path.read_text(encoding="utf-8")
    return ""


def heading(text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.M)
    return match[1].strip() if match else fallback


def paragraph(text: str) -> str:
    prose = re.sub(r"^#{1,6} .*$", "", FENCE.sub("", text), flags=re.M)
    for part in re.split(r"\n\s*\n", prose.strip()):
        if part and not part.startswith(("#", "|", "<!--", "![", "[![", "```", "~~~")):
            return " ".join(line.strip() for line in part.splitlines())
    return ""


def relative_links(text: str, document: Path) -> str:
    """Markdown destinations are relative to their source. A fragment alone points back to that document."""

    def rebase(match: re.Match[str]) -> str:
        if match[2] is None:  # code span
            return match[0]
        label, target = match[1], match[2].strip("<>")
        if re.match(r"https?://", target, re.I):
            return match[0]
        if target.startswith(("/", "\\")) or re.match(r"^[\w+.-]+:", target) or "\\" in target:
            return label
        path = urlsplit(target).path
        suffix = target[len(path) :]
        location = posixpath.normpath(str(document.parent / path)) if path else document.as_posix()
        if path.endswith("/") and not location.endswith("/"):
            location += "/"
        # The renderer accepts a query or a complex fragment on an explicitly relative URL.
        if suffix and not location.startswith(".") and not re.fullmatch(r"#[\w-]*", suffix):
            location = "./" + location
        return f"[{label}]({quote(location, safe='/%._-')}{suffix})"

    return LINK.sub(rebase, text)


def link(label: str, document: Path) -> str:
    return f"[{label}]({quote(document.as_posix())})"


def item_blocks(text: str, document: Path) -> Iterator[Block]:
    """The pipe tables and consecutive list items in source order, excluding fenced examples."""

    def cells(row: str) -> list[str]:
        return [
            relative_links(c.strip().replace(r"\|", "|"), document)
            for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))
        ]

    lines = FENCE.sub("", text).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if "|" in line and i < len(lines) and re.fullmatch(r"[\s|:\-]+", lines[i]) and "-" in lines[i]:
            columns = cells(line)
            if not all(re.fullmatch(r":?-+:?", c) for c in cells(lines[i])):
                continue
            i += 1
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                row = cells(lines[i])
                rows.append((row + [""] * len(columns))[: len(columns)])
                i += 1
            yield {"type": "table", "columns": columns, "rows": rows}
        elif item := ITEM.match(line):
            ordered = item[1][0].isdigit()
            items = [item[2]]
            while i < len(lines):
                if following := ITEM.match(lines[i]):
                    if following[1][0].isdigit() != ordered:
                        break
                    items.append(following[2])
                elif lines[i].startswith((" ", "\t")) and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            yield {"type": "list", "ordered": ordered, "items": [relative_links(s, document) for s in items]}


# A deliberately small Mermaid grammar. Unknown statements leave the whole fenced diagram as source.
ID = r"[A-Za-z_][\w-]*"
STATUS = r"shipped|partial|planned|broken"
NODE = re.compile(rf'({ID})(?:(\[\(|\[\[|\[|\{{|\()"([^"]+)"(\)\]|\]\]|\]|\}}|\)))?(?::::({STATUS}))?')
EDGE = re.compile(r'\s*(?:-->|-\.->)(?:\|(?:"([^"]*)"|([^|]*))\|)?\s*')
KINDS = {
    "usr": "user",
    "svc": "service",
    "db": "store",
    "q": "store",
    "st": "store",
    "ext": "system",
    "job": "ops",
    "mdl": "model",
}
CLOSE = {"[(": ")]", "[[": "]]", "[": "]", "{": "}", "(": ")"}


def mermaid(code: str) -> Block:
    """Map flowcharts to nested boxes, preserving boundaries, technologies, labelled links and status."""
    fallback = {"type": "code", "code": code}
    lines = [s.strip().removesuffix(";") for s in code.splitlines() if s.strip() and not s.lstrip().startswith("%%")]
    if not lines or not re.fullmatch(r"flowchart\s+(?:LR|TB|TD)", lines[0]):
        return fallback
    boxes: dict[str, Block] = {}
    parents: list[str] = []
    links: list[Block] = []
    statuses: dict[str, str] = {}
    for line in lines[1:]:
        if group := re.fullmatch(rf'subgraph\s+({ID})(?:\s*\["([^"]+)"\])?', line):
            key = group[1]
            if key in boxes:
                return fallback
            boxes[key] = {"id": key, "label": group[2] or key}
            if parents:
                boxes[key]["parent"] = parents[-1]
            parents.append(key)
            continue
        if line == "end" and parents:
            parents.pop()
            continue
        if re.fullmatch(rf"classDef\s+(?:{STATUS})\s+.+", line):
            continue  # styles are supplied by the renderer, never by the document
        if assignment := re.fullmatch(rf"class\s+({ID}(?:,\s*{ID})*)\s+({STATUS})", line):
            statuses.update((key.strip(), assignment[2]) for key in assignment[1].split(","))
            continue
        previous = ""
        label = ""
        while True:
            node = NODE.match(line)
            if not node or (node[2] and CLOSE[node[2]] != node[4]):
                return fallback
            key, shape, caption, _, status = node.groups()
            if not shape and key not in boxes and "_" not in key:
                return fallback
            if key not in boxes:
                boxes[key] = {"id": key, "label": key, "kind": KINDS.get(key.partition("_")[0], "service")}
                if parents:
                    boxes[key]["parent"] = parents[-1]
            box = boxes[key]
            if shape:
                parts = re.split(r"<br\s*/?>", caption, flags=re.I)
                box["label"] = parts[0].strip() or key
                if len(parts) > 1 and (tech := " · ".join(filter(None, parts[1:]))):
                    box["tech"] = tech
            if status:
                statuses[key] = status
            if previous:
                links.append({"from": previous, "to": key, **({"label": label} if label else {})})
            line = line[node.end() :].strip()
            if not line:
                break
            edge = EDGE.match(line)
            if not edge:
                return fallback
            previous, label, line = key, edge[1] or edge[2] or "", line[edge.end() :]
    if parents or not boxes or statuses.keys() - boxes.keys():
        return fallback
    for key, status in statuses.items():
        boxes[key]["note"] = status
        if status in {"partial", "broken"}:
            boxes[key]["flag"] = "warn" if status == "partial" else "bad"
    return {"type": "nested", "layout": "down", "boxes": list(boxes.values()), "links": links}


def diagrams(docs: Path) -> Iterator[Block]:
    def order(path: Path) -> tuple[int, str]:
        return ({"context": 0, "container": 1}.get(path.stem, 2 if path.stem.startswith("flow-") else 3), path.name)

    for path in sorted((docs / "diagrams").glob("*.md"), key=order):
        text = source(docs, path)
        if not text:
            continue
        document = path.relative_to(docs)
        title = heading(text, path.stem)
        fences = [f for f in FENCE.finditer(text) if f[2].strip() == "mermaid"]
        for fence in fences:
            subtitle = re.findall(r"^### (.+)$", text[: fence.start()], re.M)
            name = f"{title} — {subtitle[-1]}" if len(fences) > 1 and subtitle else title
            yield {**mermaid(fence[3]), "title": link(name, document)}
        if not fences:
            yield {"type": "code", "title": link(title, document), "code": text}

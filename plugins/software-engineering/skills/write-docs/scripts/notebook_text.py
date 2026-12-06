"""Escape notebook values and render source-relative Markdown, labels and links.

Single source: shared/notebook_text.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from html import escape, unescape
from pathlib import Path
from urllib.parse import quote

import notebook_markdown as md
import render_page as renderer
from notebook_model import ENUMS, Document, Notebook, Record

LABELS = json.loads(Path(__file__).with_name("notebook_labels.json").read_text(encoding="utf-8"))
INLINE = re.compile(r"`([^`\n]+)`|\*\*([^*\n]+)\*\*|\[([^\]\n]+)\]\(([^()\s]+)\)")

# Use canonical schema values for both languages. Feature catalogues can also use prose statuses.
TONES = {
    word: color
    for color, words in {
        "green": ("ok", "working", "met", "confirmed", "within", "accepted", "shipped", "done", "current", "y"),
        "amber": ("partial", "testing", "check", "lags the code", "lags a decision", "in progress", "p"),
        "red": ("down", "risk", "violated", "violates", "changes a decision", "rejected", "broken", "n"),
        "muted": ("unchecked", "planned", "superseded", "not measured", "draft"),
        "blue": ("proposal", "proposed"),
    }.items()
    for word in words
}

STATUS_WORDS = {word: word for word in TONES}
for group in (
    "solution_status",
    "component_status",
    "decision_status",
    "goal_status",
    "step_status",
    "retention_status",
):
    STATUS_WORDS.update((sr, en) for en, sr in ENUMS[group].items())
STATUS_WORDS.update({"isporučeno": "shipped", "u toku": "in progress"})
STATUS_PREFIX = re.compile(r"^(" + "|".join(map(re.escape, sorted(STATUS_WORDS, key=len, reverse=True))) + r")\b", re.I)


def tone(value: str) -> str:
    return TONES.get(value.casefold(), "muted")


def pill(value: str, label: str) -> str:
    return f'<span class="pill tone-{tone(value)}">{label}</span>'


def anchor(href: str, label: str) -> str:
    return f'<a href="{escape(href)}">{label}</a>'


def section(title: str, body: str) -> str:
    return f'<div class="topic"><h3>{title}</h3>{body}</div>' if body else ""


def table(
    heads: Iterable[str], rows: Iterable[list[str]], attrs: Iterable[str] | None = None, *, stacked: bool = False
) -> str:
    heads = list(heads)
    labels = [escape(unescape(re.sub(r"<[^>]+>", "", h))) for h in heads]
    content = []
    attributes = iter(attrs or [])
    for row in rows:
        cells = "".join(
            f'<td data-label="{label}"><div>{c}</div></td>' if stacked else f"<td>{c}</td>"
            for label, c in zip(labels, row, strict=True)
        )
        content.append(f"<tr{next(attributes, '')}>{cells}</tr>")
    return table_body(heads, "".join(content))


def table_body(heads: Iterable[str], body: str) -> str:
    if not body:
        return ""
    headings = "".join(f'<th scope="col">{h}</th>' for h in heads)
    return f'<div class="table-scroll"><table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>'


class NotebookText:
    def __init__(self, book: Notebook) -> None:
        self.book = book
        self.lang = book.lang or "en"
        self.static_selectors: set[str] = set()
        self.routes = {
            k: (
                "component-"
                if kind == "component"
                else "decision-"
                if kind in {"decision", "small_decision"}
                else "fact-"
            )
            + k
            for k, (kind, _) in book.ids.items()
        }
        # Headerless ADRs have bare numbers. Only link those numbers when the register explicitly names them.
        keys = sorted((k for k in self.routes if not k.isdigit()), key=lambda k: (-len(k), k))
        pattern = "|".join(re.escape(k) for k in keys)
        self.mentions = re.compile(rf"(?<![\w-])({pattern})(?:/D\d+)?(?![\w-])") if keys else None

    def label(self, key: str) -> str:
        value = LABELS.get(key, key)
        if isinstance(value, list):
            return escape(value[1 if self.lang == "sr" else 0])
        return escape(value if self.lang == "sr" else key)

    def enum(self, group: str, value: str) -> str:
        return escape(ENUMS[group].get(value, value) if self.lang == "sr" else value)

    def status(self, group: str, value: str) -> str:
        return pill(value, self.enum(group, value)) if value else ""

    def chips(self, values: Iterable[str]) -> str:
        return "".join(f'<span class="chip">{self.text(value)}</span>' for value in values)

    def filter(self, key: str, options: dict[str, str]) -> str:
        for value in options:
            # Escape arbitrary catalogue wording for a quoted CSS attribute, including a literal style end tag.
            token = re.sub(r"[^\w -]", lambda m: f"\\{ord(m[0]):x} ", value)
            self.static_selectors.add(
                f'html:not(.interactive) [data-register]:has([data-filter="{key}"] option[value="{token}"]:checked) '
                f'tr[data-{key}]:not([data-{key}="{token}"]) {{display:none}}'
            )
        items = "".join(f'<option value="{escape(v)}">{label}</option>' for v, label in options.items())
        return (
            f'<label>{self.label(key.title())} <select data-filter="{key}">'
            f'<option value="">{self.label("All")}</option>{items}</select></label>'
        )

    def text(self, value: object) -> str:
        if isinstance(value, list):
            return " · ".join(self.text(v) for v in value)
        s = str(value) if value is not None else ""
        if not self.mentions:
            return escape(s)
        parts: list[str] = []
        end = 0
        for m in self.mentions.finditer(s):
            parts.extend((escape(s[end : m.start()]), anchor("#" + self.routes[m[1]], escape(m[0]))))
            end = m.end()
        return "".join(parts) + escape(s[end:])

    def inline(self, s: str) -> str:
        parts: list[str] = []
        end = 0
        for m in INLINE.finditer(s):
            parts.append(self.text(s[end : m.start()]))
            if m[1]:
                parts.append(f"<code>{self.text(m[1])}</code>")
            elif m[2]:
                parts.append(f"<strong>{self.text(m[2])}</strong>")
            else:
                dest = m[4]
                if m[3] in self.routes:
                    dest = "#" + self.routes[m[3]]
                safe = not (re.match(r"^[\w+.\-]+:", dest) or dest.startswith(("/", "\\")) or "\\" in dest)
                parts.append(anchor(dest, escape(m[3])) if safe else self.text(m[3]))
            end = m.end()
        return "".join(parts) + self.text(s[end:])

    def source(self, doc: Document) -> str:
        return anchor(quote(doc.file), self.label("Source"))

    def markdown_table(self, block: Record, *, stacked: bool = False) -> tuple[str, dict[str, str]]:
        heads = block["columns"]
        idx = next((i for i, c in enumerate(heads) if c.casefold() in {"status", "stanje", "state"}), None)
        rows, attrs = [], []
        options: dict[str, str] = {}
        for row in block["rows"]:
            values = [self.inline(c) for c in row]
            if idx is not None:
                original = row[idx].strip()
                match = STATUS_PREFIX.match(original)
                name = match[0] if match else original
                key = STATUS_WORDS.get(name.casefold(), name.casefold())
                if name:
                    values[idx] = pill(key, self.inline(name)) + self.inline(original[len(name) :])
                    options.setdefault(key, escape(name))
                attrs.append(f' data-status="{escape(key)}"')
            rows.append(values)
        return table(map(self.inline, heads), rows, attrs, stacked=stacked), options

    def block(self, b: Record) -> str:
        if b["type"] == "table":
            return self.markdown_table(b)[0]
        if b["type"] == "list":
            tag = "ol" if b.get("ordered") else "ul"
            return f"<{tag}>" + "".join(f"<li>{self.inline(s)}</li>" for s in b["items"]) + f"</{tag}>"
        drawn = renderer._block(b)
        return re.sub(r' href="(?:https?:)?//[^"]*"', "", drawn, flags=re.I)

    def prose(self, doc: Document, *, only: str = "", omit: str = "") -> str:
        text = doc.body
        if omit:
            text = re.sub(rf"^## (?:{omit})[ \t]*\n.*?(?=^## |\Z)", "", text, flags=re.M | re.S | re.I)
        if only:
            m = re.search(rf"^## (?:{only})\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
            text = m[1] if m else ""
        chunks = re.split(r"(^ *```[^\n]*\n.*?^ *```\s*$)", text, flags=re.M | re.S)
        parts: list[str] = []
        for i, chunk in enumerate(chunks):
            if i % 2:
                parts.append(f"<pre><code>{self.text(chr(10).join(chunk.splitlines()[1:-1]))}</code></pre>")
                continue
            for p in re.split(r"\n\s*\n", re.sub(r"(?m)^(#{1,6} [^\n]+)$", r"\n\n\1\n\n", chunk).strip()):
                if not p or p.startswith("# "):
                    continue
                if h := re.fullmatch(r"#{2,6} (.+)", p):
                    parts.append(f"<h4>{self.text(h[1])}</h4>")
                elif blocks := list(md.item_blocks(p, Path(doc.file))):
                    parts.extend(self.block(b) for b in blocks)
                else:
                    parts.append(f"<p>{self.inline(md.relative_links(' '.join(p.splitlines()), Path(doc.file)))}</p>")
        return "".join(parts)

    def metadata(self, values: Iterable[tuple[str, str]]) -> str:
        items = "".join(f"<div><dt>{self.label(k)}</dt><dd>{v}</dd></div>" for k, v in values if v)
        return f'<dl class="meta">{items}</dl>' if items else ""

    def fact(self, r: Record, field: str) -> str:
        key = r["id"]
        return (
            f'<span class="fact-id" id="{escape(self.routes[key])}">{self.text(key)}</span>'
            f'<span class="fact-name">{self.text(r.get(field, ""))}</span>'
        )

    def from_file(self, title: str, file: str, *, first: bool = False) -> str:
        d = self.book.files.get(file)
        if not d:
            return ""
        blocks = list(md.item_blocks(d.body, Path(file)))
        if blocks and first and blocks[0]["type"] == "list":
            blocks[0]["items"] = blocks[0]["items"][:1]
        return section(
            anchor(quote(file), self.label(title)),
            self.block(blocks[0]) if blocks else self.inline(md.relative_links(md.paragraph(d.body), Path(file))),
        )

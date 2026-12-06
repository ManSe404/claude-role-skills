"""Read, normalize and check notebook sources. The schema describes both languages.

Single source: shared/notebook_model.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from notebook_yaml import Header, HeaderError, Key, Locations, header

# Records have heterogeneous schema-defined fields; their types are validated during normalization.
Record = dict[str, Any]
SCHEMA = json.loads(Path(__file__).with_name("notebook-schema.json").read_text(encoding="utf-8"))
ENUMS = SCHEMA["enums"]
IDENT = r"[A-Za-z][A-Za-z0-9_-]*"
CODES = "|".join(SCHEMA["ids"].values())
MENTION = re.compile(rf"(?<![\w-])([\w]+(?:-[\w]+)*?-(?:{CODES})-\d+)(?:/(D\d+))?(?![\w-])")
OPEN = {"draft", "proposed"}


@dataclass
class Document:
    file: str
    kind: str
    body: str
    data: Record = field(default_factory=dict)
    lines: Locations = field(default_factory=dict)
    structured: bool = False
    body_line: int = 1


class Notebook:
    def __init__(self, docs: Path) -> None:
        self.docs = docs
        self.digest = ""
        self.files: dict[str, Document] = {}
        self.lang = ""
        self.ids: dict[str, tuple[str, Document]] = {}
        self.errors: list[Record] = []
        self.warnings: list[Record] = []
        self.cards: list[Record] = []

    def issue(self, doc: Document, path: Key, code: str, message: str, *, warning: bool = False) -> None:
        issue = {"file": f"docs/{doc.file}", "code": code, "message": message}
        while path and path not in doc.lines:
            path = path[:-1]
        (self.warnings if warning else self.errors).append({**issue, "line": doc.lines.get(path, 1)})

    def language(self, doc: Document, path: Key, english: str, serbian: str, actual: str) -> None:
        if english == serbian:
            return
        lang = "en" if actual == english else "sr"
        if self.lang and self.lang != lang:
            self.issue(doc, path, "mixed-language", actual)
        else:
            self.lang = lang

    def normalize(self, doc: Document, spec: str, value: Any, path: Key, raw: Key, loc: Locations) -> Any:
        doc.lines[path] = loc.get(raw, doc.lines.get(path[:-1], 1))
        if spec.startswith("*") and isinstance(value, list):
            return [self.normalize(doc, spec[1:], v, (*path, i), (*raw, i), loc) for i, v in enumerate(value)]
        if spec.startswith("@") and isinstance(value, dict):
            return {k: self.normalize(doc, spec[1:], v, (*path, k), (*raw, k), loc) for k, v in value.items()}
        if spec in SCHEMA["records"] and isinstance(value, dict):
            record = SCHEMA["records"][spec]
            fields = record["fields"]
            aliases = {alias: k for k, (sr, _) in fields.items() for alias in (k, sr)}
            out: Record = {}
            for actual, item in value.items():
                key = aliases.get(actual)
                child = (*path, key or actual)
                doc.lines[child] = loc.get((*raw, actual), doc.lines[path])
                if key is None:
                    self.issue(doc, child, "unknown-field", f"{spec}.{actual}")
                    continue
                sr, typ = fields[key]
                self.language(doc, child, key, sr, actual)
                if key in out:
                    self.issue(doc, child, "duplicate-field", key)
                if item is None and key not in record["required"]:
                    continue
                out[key] = self.normalize(doc, typ, item, child, (*raw, actual), loc)
            for key in record["required"]:
                if key not in out:
                    self.issue(doc, path, "missing-field", f"{spec}.{key}")
            return out
        if spec in ENUMS and isinstance(value, str):
            for en, sr in ENUMS[spec].items():
                if value in (en, sr):
                    self.language(doc, path, en, sr, value)
                    return en
        if spec == "score" and isinstance(value, list) and len(value) == 2:
            return [
                self.normalize(doc, t, v, (*path, i), (*raw, i), loc)
                for i, (t, v) in enumerate(zip(("grade", "text"), value, strict=True))
            ]
        if spec == "texts" and isinstance(value, list) and all(isinstance(v, str) for v in value):
            return value
        if spec == "scalar" and isinstance(value, (str, int)) and not isinstance(value, bool):
            return value
        if spec in {"int", "positive"} and type(value) is int and (value >= 0 if spec == "int" else value > 0):
            return value
        if isinstance(value, str) and value.strip():
            if spec in {"text", "texts"} or (spec == "prefix" and re.fullmatch(r"[A-Z][A-Z0-9]*", value)):
                return value
            if spec == "date" and re.fullmatch(r"\d{4}-\d\d-\d\d", value):
                try:
                    date.fromisoformat(value)
                    return value
                except ValueError:
                    pass
        self.issue(doc, path, "invalid-value", f"{'.'.join(map(str, path))}: {value!r} ({spec})")
        return None

    def group(self, kind: str) -> list[Document]:
        return [d for d in self.files.values() if d.kind == kind]

    def one(self, kind: str) -> Document:
        return next(iter(self.group(kind)), Document(SCHEMA["files"][kind], kind, ""))

    def read(self) -> None:
        if not self.docs.is_dir() or self.docs.is_symlink():
            raise ValueError("the repository needs a docs/ directory")
        digest = hashlib.sha256()
        for path in sorted(self.docs.rglob("*.md")):
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(self.docs):
                continue
            rel = path.relative_to(self.docs)
            kind = next(
                (k for k, pat in SCHEMA["files"].items() if rel.match(pat) and len(rel.parts) == len(Path(pat).parts)),
                "",
            )
            doc = Document(rel.as_posix(), kind, "")
            raw = path.read_bytes()
            digest.update(doc.file.encode() + b"\0" + raw + b"\0")
            try:
                doc.body = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            except UnicodeDecodeError as exc:
                doc.lines[()] = 1 + raw[: exc.start].count(b"\n")
                self.issue(doc, (), "read", "invalid UTF-8")
                continue
            self.files[doc.file] = doc
            if not kind:
                continue
            try:
                h = header(doc.body)
            except HeaderError as exc:
                doc.lines[()] = exc.line
                self.issue(doc, (), "yaml", str(exc))
                continue
            if h is not None:
                self.read_header(doc, h)
        self.digest = digest.hexdigest()
        if any(d.structured for d in self.files.values()):
            for kind in ("project", "privacy"):
                d = self.one(kind)
                if not d.structured:
                    self.issue(d, (), "missing-header", kind)
            for d in self.group("component") + self.group("small_decision"):
                if not d.structured:
                    self.issue(d, (), "missing-header", d.kind)
        if not self.errors:
            self.check()

    def read_header(self, doc: Document, h: Header) -> None:
        doc.structured = True
        doc.body_line = len(doc.body.splitlines()) - len(h.body.splitlines()) + 1
        doc.body = h.body
        doc.data = self.normalize(doc, doc.kind, h.fields, (), (), h.lines)

    def register(self, doc: Document, path: Key, key: str, kind: str) -> None:
        prefix = self.one("project").data.get("prefix", "")
        if kind == "component":
            if key != Path(doc.file).stem or not re.fullmatch(IDENT, key):
                self.issue(doc, path, "invalid-id", f"{key} must match the component filename")
        else:
            code = SCHEMA["ids"][kind]
            suffix = r"(?:-[A-Z0-9]+)?-ADR-\d{4}" if code == "ADR" else rf"-{code}-\d+"
            if not key.startswith(prefix + "-"):
                self.issue(doc, path, "wrong-prefix", key)
            elif not re.fullmatch(re.escape(prefix) + suffix, key):
                self.issue(doc, path, "invalid-id", key)
        if key in self.ids:
            self.issue(doc, path, "duplicate-id", f"{key} ({self.ids[key][1].file})")
        else:
            self.ids[key] = kind, doc

    def legacy(self, doc: Document) -> None:
        number = Path(doc.file).name.split("-", 1)[0]
        prefix = self.one("project").data.get("prefix")
        key = f"{prefix}-ADR-{number}" if prefix else number
        title = re.search(r"^#\s+(.+)$", doc.body, re.M)
        status = re.search(r"^## Status[^\n]*\n+(.*?)(?:\n\s*\n|\Z)", doc.body, re.M | re.S | re.I)
        word = re.match(r"\w+", status[1].strip()) if status else None
        value = word[0].lower() if word else ""
        for en, sr in ENUMS["decision_status"].items():
            if value in (en, sr):
                value = en
        day = re.search(r"^(?:Date|Datum):\s*(\d{4}-\d\d-\d\d)", doc.body, re.M | re.I)
        if not day and status:
            day = re.search(r"(\d{4}-\d\d-\d\d)", status[1])
        doc.data = {
            "id": key,
            "title": re.sub(rf"^{number}[. :\u2013-]+", "", title[1]) if title else number,
            "date": day[1] if day else "",
            "status": value,
            "status_text": status[1].strip() if status else "",
        }
        if prefix:
            self.register(doc, (), key, "decision")
        else:
            self.ids[key] = "decision", doc

    def ref(self, doc: Document, path: Key, key: str, kinds: set[str] | None = None) -> None:
        base, separator, point = key.partition("/")
        hit = self.ids.get(base)
        if separator and (not re.fullmatch(r"D\d+", point) or not hit or hit[0] != "decision"):
            hit = None
        if not hit or (kinds and hit[0] not in kinds):
            self.issue(doc, path, "unknown-reference", key)

    def disagreement(self, doc: Document, path: Key, what: str, kind: str, *, reason: str = "", **fields: str) -> None:
        self.cards.append(
            {"what": what, "kind": kind, "reason": reason, **fields, "file": doc.file, "line": doc.lines.get(path, 1)}
        )
        self.issue(doc, path, "disagreement", f"{reason} · {what}" if reason else what, warning=True)

    def check(self) -> None:
        vision = self.one("vision")
        privacy = self.one("privacy")
        for doc in self.files.values():
            if doc.kind == "decision" and not doc.structured:
                self.legacy(doc)
            elif "id" in doc.data:
                self.register(doc, ("id",), doc.data["id"], doc.kind)
        for doc, group, kind in [
            (vision, k, v)
            for k, v in (
                ("problems", "problem"),
                ("quality_goals", "goal"),
                ("constraints", "constraint"),
                ("open_questions", "question"),
            )
        ] + [(privacy, "data", "category")]:
            for i, r in enumerate(doc.data.get(group, [])):
                self.register(doc, (group, i, "id"), r["id"], kind)
        outcome = vision.data.get("outcome", {})
        if outcome:
            self.register(vision, ("outcome", "id"), outcome["id"], "outcome")
        if any(d.structured for d in self.files.values()) and not all(
            outcome.get(k) is not None for k in ("metric", "baseline", "today", "target")
        ):
            self.issue(vision, ("outcome",), "unmeasured-outcome", "outcome", warning=True)
        day = self.one("project").data.get("valid_as_of")
        for i, q in enumerate(vision.data.get("quality_goals", [])):
            if q["status"] != "met":
                self.issue(
                    vision, ("quality_goals", i, "status"), "quality-goal", f"{q['id']} · {q['status']}", warning=True
                )
        for i, q in enumerate(vision.data.get("open_questions", [])):
            if day and q.get("due", day) < day:
                self.issue(vision, ("open_questions", i, "due"), "overdue-question", q["id"], warning=True)
        for i, sol in enumerate(vision.data.get("solutions", [])):
            p = ("solutions", i)
            self.ref(vision, (*p, "problem"), sol["problem"], {"problem"})
            self.references(vision, p, sol)
        for doc in self.group("component"):
            self.check_component(doc, day)
        for doc in self.group("decision") + self.group("small_decision"):
            if doc.structured:
                self.check_decision(doc, day)
        runtime = self.one("runtime")
        for i, flow in enumerate(runtime.data.get("flows", [])):
            for j, step in enumerate(flow["steps"]):
                self.references(runtime, ("flows", i, "steps", j), step)
                refs = step.get("ref", [])
                for key in re.split(r"[,\s]+", refs.strip()) if isinstance(refs, str) else refs:
                    self.ref(runtime, ("flows", i, "steps", j, "ref"), key)
        risks = self.one("risks")
        for i, card in enumerate(risks.data.get("disagreements", [])):
            self.disagreement(risks, ("disagreements", i), **card)
        layout = self.one("layout")
        zones = {c.data.get("zone") for c in self.group("component")}
        for zone in layout.data.get("zones", {}):
            if zone not in zones:
                self.issue(layout, ("zones", zone), "unknown-reference", zone)
        for key in layout.data.get("nodes", {}):
            self.ref(layout, ("nodes", key), key, {"component"})
        edges = {
            f"{d.data['id']}>{e['to']}" for d in self.group("component") if d.data for e in d.data.get("links", [])
        }
        for key in layout.data.get("links", {}):
            if key not in edges:
                self.issue(layout, ("links", key), "unknown-reference", key)

        for doc in self.files.values():
            if doc.structured:
                self.prose_references(doc)

    def prose_references(self, doc: Document) -> None:
        """Structured reference fields are checked by kind. Prose may mention ids anywhere else."""

        def mentions(value: str, path: Key) -> None:
            for m in MENTION.finditer(value):
                key = m[0]
                self.ref(doc, path, key)
                if doc.kind in {"decision", "small_decision", "component"} and m[1] != doc.data.get("id"):
                    self.superseded(doc, path, key)

        def walk(value: Any, path: Key) -> None:
            if isinstance(value, dict):
                for k, v in value.items():
                    typed_refs = {
                        "id",
                        "decisions",
                        "components",
                        "goals",
                        "drivers",
                        "supersedes",
                        "implements",
                        "ref",
                        "problem",
                        "from",
                        "to",
                    }
                    if k not in typed_refs and (k != "data" or isinstance(v, list)):
                        walk(v, (*path, k))
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    walk(item, (*path, i))
            elif isinstance(value, str):
                mentions(value, path)

        walk(doc.data, ())
        for i, line in enumerate(doc.body.splitlines(), doc.body_line):
            path = ("@body", i)
            doc.lines[path] = i
            mentions(line, path)

    def references(self, doc: Document, path: Key, obj: Record) -> None:
        for field_name, kinds in (
            ("components", {"component"}),
            ("goals", {"goal", "constraint", "outcome"}),
            ("decisions", {"decision", "small_decision"}),
            ("drivers", {"goal", "constraint", "problem", "outcome"}),
        ):
            for i, key in enumerate(obj.get(field_name, [])):
                self.ref(doc, (*path, field_name, i), key, kinds)

    def superseded(self, doc: Document, path: Key, key: str) -> None:
        found = self.ids.get(key.partition("/")[0])
        if found and found[1].data.get("status") == "superseded":
            self.disagreement(
                doc, path, f"{doc.data['id']} → {key}", "lags a decision", reason="Uses a superseded decision"
            )

    def check_component(self, doc: Document, day: str | None) -> None:
        c = doc.data
        if not c:
            return
        self.references(doc, (), c)
        for i, edge in enumerate(c.get("links", [])):
            self.ref(doc, ("links", i, "to"), edge["to"], {"component"})
        for i, pd in enumerate(c.get("personal_data", [])):
            self.ref(doc, ("personal_data", i, "data"), pd["data"], {"category"})
            if pd["status"] != "within":
                self.issue(
                    doc,
                    ("personal_data", i, "status"),
                    "retention",
                    f"{c['id']} · {pd['data']} · {pd['status']}",
                    warning=True,
                )
        if day and c.get("checked") and (date.fromisoformat(day) - date.fromisoformat(c["checked"])).days > 90:
            self.issue(doc, ("checked",), "stale-component", c["id"], warning=True)
        decisions = c.get("decisions", [])
        for i, key in enumerate(decisions):
            self.superseded(doc, ("decisions", i), key)
        if c["status"] == "ok" and len(decisions) == 1:
            found = self.ids.get(decisions[0])
            if found and found[1].data.get("status") == "proposed":
                self.disagreement(
                    doc,
                    ("decisions", 0),
                    f"{c['id']} → {decisions[0]}",
                    "lags a decision",
                    reason="Only decision is proposed",
                )

    def check_decision(self, doc: Document, day: str | None) -> None:
        d = doc.data
        self.references(doc, (), d)
        for i, key in enumerate(d.get("components", [])):
            if key not in self.ids or self.ids[key][0] != "component":
                self.disagreement(
                    doc,
                    ("components", i),
                    f"{d['id']} → {key}",
                    "changes a decision",
                    reason="Decision names an unknown component",
                )
        if day and d["status"] in OPEN and d.get("due", day) < day:
            self.issue(doc, ("due",), "overdue-decision", d["id"], warning=True)
        for k in ("supersedes", "implements"):
            v = d.get(k, [])
            for key in [v] if isinstance(v, str) else v:
                if k == "supersedes" or MENTION.fullmatch(key):
                    self.ref(doc, (k,), key, {"decision", "small_decision"})
                    if k != "supersedes":  # a historical replacement is intentional
                        self.superseded(doc, (k,), key)
        for i, opt in enumerate(d.get("options", [])):
            for key in opt["scores"]:
                if key not in d.get("drivers", []):
                    self.issue(doc, ("options", i, "scores", key), "unknown-reference", f"{key} (driver)")
        impact = d.get("impact", {})
        proposed = set()
        for i, comp in enumerate(impact.get("new_components", [])):
            key = comp["id"]
            if key in proposed or key in self.ids:
                self.issue(doc, ("impact", "new_components", i, "id"), "duplicate-id", key)
            if not re.fullmatch(IDENT, key):
                self.issue(doc, ("impact", "new_components", i, "id"), "invalid-id", key)
            proposed.add(key)
        for action in ("adds", "removes"):
            for i, edge in enumerate(impact.get(action, [])):
                for end in ("from", "to"):
                    if action != "adds" or edge[end] not in proposed:
                        self.ref(doc, ("impact", action, i, end), edge[end], {"component"})

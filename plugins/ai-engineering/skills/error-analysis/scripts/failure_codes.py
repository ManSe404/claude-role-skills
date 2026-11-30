#!/usr/bin/env python3
"""Count and sample failed LLM outputs for error analysis: the script counts, the person or Claude names the kinds.

Usage: python3 failure_codes.py profile OUTPUTS.jsonl [--citation REGEX] [--lang-key KEY]
       python3 failure_codes.py sample OUTPUTS.jsonl [--n 30] [--start 0] [--seed 7] [--stratify KEY]
                                [--fields input,output] [--chars 400]
       python3 failure_codes.py count OUTPUTS.jsonl (--codes CODES.json | --codes-field FIELD) [--axial AXIAL.json]
                                [--by KEY ...] [--examples 3] [--batch 10] [--confidence 0.95]

OUTPUTS.jsonl holds one output per line: `id`, `input`, `output` and any of `expected`, `slice` ({key: value}) and a
verdict (`pass`, `passed`, `human` or `judges`). A row whose verdict says it passed is left out; with no verdict field
at all, every row is a failure (a file of thumbs-down answers, say).

`profile` counts the failures, their slices, their output lengths and signals a script can see without judging:
empty, a refusal, cut off mid-sentence, no citation (when most outputs carry one), the language of the answer against
the slice's language, the same answer to three or more different questions, an echo of the question, invalid JSON
where JSON was expected. Each signal gives its count and the first ids.

`sample` gives a seeded batch of failures to read for open coding: a fixed shuffled order, so `--start 30` continues
where `--start 0 --n 30` stopped. `--stratify KEY` keeps each value of the slice at its share all along the order, so
every batch from the start is a proportional sample and the shares `count` scales to the whole file stay unbiased.
It prints each row's id, line, slices, signals and the chosen text fields cut to `--chars`; a field whose name says it
holds personal data is never printed.

`count` reads the codes given to the rows, as CODES.json ({id: [code, ...]}, or JSON Lines of {"id", "codes"}, in the
order they were coded) or a field of the file itself, and AXIAL.json ({category: [code, ...]}) that groups codes into
categories. It prints each code and category with its count, its share of the coded rows and a Wilson interval, the
estimate for all failures in the file, examples by id and line, the categories per slice, the categories that occur
together, the signals of each category, the codes no category takes, and saturation: the new codes in each batch of
`--batch` rows in coding order.

Read-only, standard library only, JSON on stdout. It never writes a file and never calls a model.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# The other scripts of this skill are copies in the same folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_profile
import model_stats as ms

REFUSAL = re.compile(
    r"\b(I can(?:no|')t|I cannot|I'm unable to|I am unable to|I'm not able to)\b.{0,30}\b(help|assist|answer|do that|"
    r"provide)|\bI'm sorry, but\b|\bas an AI\b|\bne mogu da (pomognem|odgovorim)|\bžao mi je\b",
    re.I,
)
CITATION = r"\[source:|\[\d+\]|https?://"
ENDINGS = tuple(".!?…])\"'`*:;")
STOPWORDS = {
    "en": {"the", "you", "your", "and", "to", "of", "is", "can", "we", "within", "it", "for", "that", "this", "in"},
    "sr": {"je", "da", "se", "na", "u", "za", "vaša", "vas", "možete", "dana", "ne", "i", "sa", "od", "mi", "su"},
}
REPEATED = 3
SAMPLE_CHARS = 400


@dataclass
class Row:
    id: str
    line: int
    data: dict[str, Any]
    slices: dict[str, str] = field(default_factory=dict)
    signals: list[str] = field(default_factory=list)


def as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in ("pass", "fail", "true", "false", "1", "0"):
        return value.strip().lower() in ("pass", "true", "1")
    return None


def passed(row: dict[str, Any]) -> bool | None:
    for key in ("pass", "passed", "human"):
        verdict = as_bool(row.get(key))
        if verdict is not None:
            return verdict
    judges = row.get("judges")
    if isinstance(judges, dict) and judges:
        flags = [as_bool(v) for v in judges.values()]
        if all(f is not None for f in flags):
            return all(bool(f) for f in flags)
    return None


def personal(key: str) -> str | None:
    for label, pattern in data_profile.PERSONAL_NAMES:
        if re.search(pattern, key, re.I):
            return label
    return None


def text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return "" if value is None else json.dumps(value, ensure_ascii=False)


def read(path: Path) -> tuple[list[Row], dict[str, Any]]:
    """The failed rows, and what was read: rows, passes left out, rows without an id, whether any verdict exists."""
    rows: list[Row] = []
    stats = {"rows": 0, "passed": 0, "no_id": 0, "verdict_field": False, "repeated_ids": 0}
    seen: set[str] = set()
    with path.open(encoding="utf-8-sig") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as error:
                raise SystemExit(f"{path.name}:{number} is not JSON ({error.msg})") from None
            if not isinstance(data, dict):
                raise SystemExit(f"{path.name}:{number} is not an object")
            stats["rows"] += 1
            key = data.get("id")
            if key is None or str(key).strip() == "":
                stats["no_id"] += 1
                continue
            verdict = passed(data)
            if verdict is not None:
                stats["verdict_field"] = True
            if verdict:
                stats["passed"] += 1
                continue
            if str(key) in seen:
                stats["repeated_ids"] += 1
            seen.add(str(key))
            slices: dict[str, Any] = data["slice"] if isinstance(data.get("slice"), dict) else {}
            clean = {k: str(v) for k, v in slices.items() if not personal(k) and not isinstance(v, dict | list)}
            rows.append(Row(id=str(key), line=number, data=data, slices=clean))
    return rows, stats


def language(value: str) -> str | None:
    words = re.findall(r"[a-zčćžšđ]+", value.casefold())
    hits = {lang: sum(1 for w in words if w in stop) for lang, stop in STOPWORDS.items()}
    best = max(hits, key=lambda k: hits[k])
    if hits[best] < 2 or list(hits.values()).count(hits[best]) > 1:
        return None
    return best


def signals(rows: list[Row], citation: str, lang_key: str) -> dict[str, Any]:
    """Mark each row with what a script can see, and say which signals were looked for."""
    pattern = re.compile(citation, re.I)
    outputs = [text(r.data.get("output")).strip() for r in rows]
    cited = sum(1 for o in outputs if pattern.search(o))
    citing = bool(outputs) and cited / len(outputs) >= 0.5
    answers: dict[str, set[str]] = {}
    for row, output in zip(rows, outputs, strict=True):
        if output:
            answers.setdefault(" ".join(output.casefold().split()), set()).add(text(row.data.get("input")))
    for row, output in zip(rows, outputs, strict=True):
        found = []
        if not output:
            found.append("empty")
        else:
            if REFUSAL.search(output):
                found.append("refusal")
            if len(output) >= 20 and not output.endswith(ENDINGS):
                found.append("cut_off")
            if citing and not pattern.search(output):
                found.append("no_citation")
            wanted = row.slices.get(lang_key)
            got = language(output)
            if wanted in STOPWORDS and got is not None and got != wanted:
                found.append("wrong_language")
            if len(answers.get(" ".join(output.casefold().split()), set())) >= REPEATED:
                found.append("repeated_answer")
            if output == text(row.data.get("input")).strip():
                found.append("echo")
            expected = text(row.data.get("expected")).strip()
            if expected[:1] in ("{", "["):
                try:
                    json.loads(output)
                except ValueError:
                    found.append("invalid_json")
        row.signals = found
    return {"citation_convention": citing, "cited_share": round(cited / len(outputs), 4) if outputs else None}


def profile(args: argparse.Namespace) -> dict[str, Any]:
    rows, stats = read(Path(args.file))
    convention = signals(rows, args.citation, args.lang_key)
    lengths = sorted(len(text(r.data.get("output"))) for r in rows)
    counts: Counter[str] = Counter(s for r in rows for s in r.signals)
    slices: dict[str, Counter[str]] = {}
    for row in rows:
        for key, value in row.slices.items():
            slices.setdefault(key, Counter())[value] += 1
    fields = Counter(k for r in rows for k in r.data)
    return {
        "file": Path(args.file).name,
        "read": {**stats, "failures": len(rows)},
        "every_row_a_failure": not stats["verdict_field"],
        "fields": {k: n for k, n in sorted(fields.items())},
        "personal_fields": sorted({k for k in fields if personal(k)}),
        "slices": {k: dict(sorted(v.items())) for k, v in sorted(slices.items())},
        "output_chars": {
            "min": lengths[0] if lengths else None,
            "median": ms.percentile(lengths, 0.5) if lengths else None,
            "p90": ms.percentile(lengths, 0.9) if lengths else None,
            "max": lengths[-1] if lengths else None,
        },
        "signals": {
            name: {"rows": n, "ids": [r.id for r in rows if name in r.signals][:10]}
            for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        },
        **convention,
    }


def order(rows: list[Row], seed: int, stratify: str | None) -> list[Row]:
    """A fixed shuffled order. With a slice key, every value keeps its share in each stretch of the order (row j of a
    value with n rows sits at (j + 0.5) / n), so any batch from the start is a proportional stratified sample and the
    shares `count` scales to the file stay unbiased."""
    rng = random.Random(seed)
    shuffled = [rows[i] for i in ms.shuffled(len(rows), rng)]
    if not stratify:
        return shuffled
    groups: dict[str, list[Row]] = {}
    for row in shuffled:
        groups.setdefault(row.slices.get(stratify, "(none)"), []).append(row)
    keyed = [
        ((j + 0.5) / len(members), value, j, row) for value, members in groups.items() for j, row in enumerate(members)
    ]
    return [row for *_, row in sorted(keyed, key=lambda item: (item[0], item[1], item[2]))]


def sample(args: argparse.Namespace) -> dict[str, Any]:
    if args.stratify and personal(args.stratify):
        raise SystemExit(f"{args.stratify!r} names personal data: it cannot be a stratum")
    rows, stats = read(Path(args.file))
    signals(rows, args.citation, args.lang_key)
    wanted = [f for f in args.fields.split(",") if f]
    hidden = [f for f in wanted if personal(f)]
    shown = [f for f in wanted if f not in hidden]
    ordered = order(rows, args.seed, args.stratify)
    batch = ordered[args.start : args.start + args.n]
    items = []
    for row in batch:
        item: dict[str, Any] = {"id": row.id, "line": row.line, "slice": row.slices, "signals": row.signals}
        for name in shown:
            value = text(row.data.get(name))
            item[name] = value if len(value) <= args.chars else value[: args.chars] + " [cut]"
        items.append(item)
    return {
        "file": Path(args.file).name,
        "failures": len(rows),
        "seed": args.seed,
        "stratify": args.stratify,
        "start": args.start,
        "next_start": args.start + len(batch) if args.start + len(batch) < len(rows) else None,
        "fields_hidden": hidden,
        "rows": items,
        "read": stats,
    }


def load_codes(path: Path) -> dict[str, list[str]]:
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except ValueError:
        data = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if isinstance(data, dict):
        pairs = list(data.items())
    elif isinstance(data, list):
        pairs = [(d.get("id"), d.get("codes")) for d in data if isinstance(d, dict)]
    else:
        raise SystemExit(f"{path.name}: codes must be {{id: [code, ...]}} or JSON Lines of {{id, codes}}")
    codes: dict[str, list[str]] = {}
    for key, value in pairs:
        items = [value] if isinstance(value, str) else value if isinstance(value, list) else []
        codes[str(key)] = [str(c).strip() for c in items if str(c).strip()]
    return codes


def count(args: argparse.Namespace) -> dict[str, Any]:
    for key in args.by or []:
        if personal(key):
            raise SystemExit(f"{key!r} names personal data: it cannot be a slice")
    rows, stats = read(Path(args.file))
    signals(rows, args.citation, args.lang_key)
    by_id = {r.id: r for r in rows}
    if args.codes_field:
        codes = {}
        for row in rows:
            value = row.data.get(args.codes_field)
            if value is not None:
                items = value if isinstance(value, list) else [value]
                codes[row.id] = [str(c).strip() for c in items if str(c).strip()]
    elif args.codes:
        codes = load_codes(Path(args.codes))
    else:
        raise SystemExit("count needs --codes CODES.json or --codes-field FIELD")
    missing = [i for i in codes if i not in by_id]
    coded = {i: c for i, c in codes.items() if i in by_id}
    if not coded:
        raise SystemExit("no coded id is a failure of the file")
    axial: dict[str, list[str]] = {}
    if args.axial:
        loaded = json.loads(Path(args.axial).read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise SystemExit("AXIAL.json must be {category: [code, ...]}")
        axial = {str(k): [str(c) for c in v] for k, v in loaded.items()}
    category_of: dict[str, str] = {}
    for category, members in axial.items():
        for code in members:
            if code in category_of and category_of[code] != category:
                raise SystemExit(f"code {code!r} is in two categories: {category_of[code]} and {category}")
            category_of[code] = category
    n = len(coded)
    population = len(rows)
    confidence = args.confidence

    def share(k: int) -> dict[str, Any]:
        low, high = ms.wilson(k, n, confidence)
        estimate = [round(low * population), round(high * population)]
        return {"share": round(k / n, 4), "interval": [round(low, 4), round(high, 4)], "in_file": estimate}

    code_counts: Counter[str] = Counter(c for cs in coded.values() for c in set(cs))
    codes_out = [
        {"code": code, "rows": k, **share(k), "category": category_of.get(code)}
        for code, k in sorted(code_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    row_categories = {i: sorted({category_of[c] for c in cs if c in category_of}) for i, cs in coded.items()}
    categories_out = []
    for category in axial:
        ids = [i for i, cats in row_categories.items() if category in cats]
        sig: Counter[str] = Counter(s for i in ids for s in by_id[i].signals)
        categories_out.append(
            {
                "category": category,
                "rows": len(ids),
                **share(len(ids)),
                "codes": [c for c in axial[category] if c in code_counts],
                "examples": [{"id": i, "line": by_id[i].line} for i in ids[: args.examples]],
                "signals": dict(sorted(sig.items(), key=lambda kv: (-kv[1], kv[0]))),
            }
        )
    categories_out.sort(key=lambda c: (-c["rows"], c["category"]))
    slices_out: dict[str, Any] = {}
    for key in args.by or sorted({k for i in coded for k in by_id[i].slices}):
        table: dict[str, dict[str, int]] = {}
        for i, cats in row_categories.items():
            value = by_id[i].slices.get(key, "(none)")
            cell = table.setdefault(value, {"rows": 0})
            cell["rows"] += 1
            for category in cats:
                cell[category] = cell.get(category, 0) + 1
        slices_out[key] = dict(sorted(table.items()))
    pairs: Counter[tuple[str, str]] = Counter()
    for cats in row_categories.values():
        for position, one in enumerate(cats):
            for two in cats[position + 1 :]:
                pairs[(one, two)] += 1
    seen: set[str] = set()
    batches = []
    ids = list(coded)
    for start in range(0, n, args.batch):
        new = {c for i in ids[start : start + args.batch] for c in coded[i]} - seen
        seen |= new
        batches.append({"rows": f"{start + 1}-{min(n, start + args.batch)}", "new_codes": len(new)})
    return {
        "file": Path(args.file).name,
        "failures_in_file": population,
        "coded_rows": n,
        "rows_without_a_code": sum(1 for cs in coded.values() if not cs),
        "ids_not_in_file": missing[:20],
        "codes": codes_out,
        "categories": categories_out,
        "uncategorised_codes": sorted(c for c in code_counts if axial and c not in category_of),
        "rows_without_a_category": sum(1 for cats in row_categories.values() if not cats) if axial else None,
        "by_slice": slices_out,
        "together": [{"categories": list(k), "rows": v} for k, v in pairs.most_common(10)],
        "saturation": {
            "batches": batches,
            "saturated": len(batches) >= 2 and batches[-1]["new_codes"] == 0,
        },
        "confidence": confidence,
        "read": stats,
    }


def read_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("profile", "sample", "count"):
        part = sub.add_parser(name)
        part.add_argument("file")
        part.add_argument("--citation", default=CITATION)
        part.add_argument("--lang-key", default="lang")
        if name == "sample":
            part.add_argument("--n", type=int, default=30)
            part.add_argument("--start", type=int, default=0)
            part.add_argument("--seed", type=int, default=7)
            part.add_argument("--stratify")
            part.add_argument("--fields", default="input,output")
            part.add_argument("--chars", type=int, default=SAMPLE_CHARS)
        if name == "count":
            part.add_argument("--codes")
            part.add_argument("--codes-field")
            part.add_argument("--axial")
            part.add_argument("--by", action="append")
            part.add_argument("--examples", type=int, default=3)
            part.add_argument("--batch", type=int, default=10)
            part.add_argument("--confidence", type=float, default=0.95)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = read_args(argv)
    result = {"profile": profile, "sample": sample, "count": count}[args.command](args)
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

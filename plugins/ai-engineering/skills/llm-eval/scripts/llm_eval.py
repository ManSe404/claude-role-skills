#!/usr/bin/env python3
"""Read an evaluation of an LLM feature from files of cases and outputs, so that a gain inside the noise is called that.

Usage: python3 llm_eval.py RUN.jsonl [RUN2.jsonl ...] [--names A,B] [--verdict auto|pass|human|match|judge:NAME|
                           all-judges|mean-judges] [--judge-threshold X] [--slice KEY ...] [--min-slice N]
                           [--margin 0.05] [--detect 0.05] [--confidence 0.95] [--flips N]

Each file is one run (a prompt, a model or a repeat) as JSON Lines, one case per line: `id`, and any of `input`,
`expected` or `rubric`, `output`, `pass` (the harness's verdict), `judges` ({name: score}), `human` (a person's label)
and `slice` ({key: value}). The first file is the baseline; the others are compared with it case by case, on the ids
both hold. A case whose id repeats inside a file is one case sampled several times: it passes when more than half its
samples pass, and the cases whose samples disagree are listed as unstable.

The verdict of a case comes from `--verdict`. `auto` takes `pass` when every case has it, else the one judge, else the
judge that agrees best with the human labels (Cohen's kappa, at least 20 labelled cases), else every judge must pass,
else an exact match of `output` and `expected` after case and spacing are normalised. A judge's score is a verdict
when it is 0, 1, true, false, "pass" or "fail"; any other number needs `--judge-threshold` (a score at or above it
passes).

It prints each run's pass rate with a Wilson interval, the same per slice (a slice with fewer than `--min-slice`
cases is listed but never ranked), how far the cases go (the interval's half-width, the cases a `--margin` needs, the
paired difference `--detect` needs), the agreement of every pair of judges and of each judge with the human labels,
and each run against the baseline: the cases fixed and broken, the paired difference with an Agresti-Min interval
and an exact McNemar p-value, per run and per slice, the slices of one key corrected together (Holm). A difference
reads "better" or "worse" only when its interval leaves out zero and its p-value is under 1 - confidence; otherwise
it is "inside the noise".

It never calls a model and never prints a case's text: ids, counts, rates and slice values only, and a slice key that
names personal data is refused. Read-only, standard library only, JSON on stdout.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import NormalDist
from typing import Any

# The other scripts of this skill are copies in the same folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_profile
import model_stats as ms

MIN_SLICE = 30
MIN_HUMAN_FOR_AUTO = 20
TRUE_WORDS = {"1", "true", "pass", "passed", "yes", "ok", "correct"}
FALSE_WORDS = {"0", "false", "fail", "failed", "no", "wrong", "incorrect"}


@dataclass
class Case:
    id: str
    lines: list[int] = field(default_factory=list)
    passes: list[bool] = field(default_factory=list)
    judges: dict[str, list[float | bool]] = field(default_factory=dict)
    human: bool | None = None
    slices: dict[str, str] = field(default_factory=dict)
    expected: str | None = None
    outputs: list[str] = field(default_factory=list)


@dataclass
class Run:
    name: str
    file: str
    rows: int = 0
    no_id: int = 0
    cases: dict[str, Case] = field(default_factory=dict)


def as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in TRUE_WORDS | FALSE_WORDS:
        return value.strip().lower() in TRUE_WORDS
    return None


def as_score(value: Any) -> float | bool | None:
    flag = as_bool(value)
    if flag is not None:
        return flag
    if isinstance(value, int | float) and math.isfinite(value):
        return float(value)
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    return None


def personal(key: str) -> str | None:
    for label, pattern in data_profile.PERSONAL_NAMES:
        if re.search(pattern, key, re.I):
            return label
    return None


def read_run(path: Path, name: str, slice_keys: list[str] | None) -> Run:
    run = Run(name=name, file=path.name)
    with path.open(encoding="utf-8-sig") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise SystemExit(f"{path.name}:{number} is not JSON ({error.msg})") from None
            if not isinstance(row, dict):
                raise SystemExit(f"{path.name}:{number} is not an object")
            run.rows += 1
            key = row.get("id", row.get("case_id"))
            if key is None or str(key).strip() == "":
                run.no_id += 1
                continue
            case = run.cases.setdefault(str(key), Case(id=str(key)))
            case.lines.append(number)
            verdict = as_bool(row.get("pass", row.get("passed")))
            if verdict is not None:
                case.passes.append(verdict)
            judges: dict[str, Any] = row["judges"] if isinstance(row.get("judges"), dict) else {}
            if "score" in row and "score" not in judges:
                judges = {**judges, "score": row["score"]}
            for judge, value in judges.items():
                score = as_score(value)
                if score is not None:
                    case.judges.setdefault(str(judge), []).append(score)
            human = as_bool(row.get("human", row.get("human_label")))
            if human is not None:
                case.human = human
            slices: dict[str, Any] = row["slice"] if isinstance(row.get("slice"), dict) else {}
            for slice_key in slice_keys if slice_keys is not None else list(slices):
                value = slices.get(slice_key, row.get(slice_key))
                if value is not None and not isinstance(value, dict | list):
                    case.slices[slice_key] = str(value)
            if isinstance(row.get("expected"), str):
                case.expected = row["expected"]
            if isinstance(row.get("output"), str):
                case.outputs.append(row["output"])
    return run


def normalise(text: str) -> str:
    return " ".join(text.casefold().split()).strip(" .!?\"'")


def binary(score: float | bool, threshold: float | None, judge: str) -> bool:
    if isinstance(score, bool):
        return score
    if threshold is None:
        raise SystemExit(f"judge {judge!r} gives scores such as {score:g}: give --judge-threshold, the lowest pass")
    return score >= threshold


def judge_verdicts(case: Case, threshold: float | None) -> dict[str, bool]:
    """Each judge's verdict on a case; several samples of a case pass when more than half do."""
    out = {}
    for judge, scores in case.judges.items():
        flags = [binary(s, threshold, judge) for s in scores]
        out[judge] = sum(flags) * 2 > len(flags)
    return out


def kappa(pairs: list[tuple[bool, bool]]) -> dict[str, Any]:
    """Agreement and Cohen's kappa of two binary raters on the same cases."""
    n = len(pairs)
    both = sum(1 for a, b in pairs if a and b)
    neither = sum(1 for a, b in pairs if not a and not b)
    a_only = sum(1 for a, b in pairs if a and not b)
    b_only = sum(1 for a, b in pairs if b and not a)
    if n == 0:
        return {"n": 0, "agreement": None, "kappa": None, "first_pass_second_fail": 0, "first_fail_second_pass": 0}
    observed = (both + neither) / n
    expected = ((both + a_only) * (both + b_only) + (neither + b_only) * (neither + a_only)) / (n * n)
    value = None if expected >= 1 else (observed - expected) / (1 - expected)
    return {
        "n": n,
        "agreement": round(observed, 4),
        "kappa": None if value is None else round(value, 4),
        "first_pass_second_fail": a_only,
        "first_fail_second_pass": b_only,
    }


def kappa_band(value: float | None) -> str:
    if value is None:
        return "undefined (one rater gave one answer only)"
    for floor, word in ((0.8, "strong"), (0.6, "substantial"), (0.4, "moderate"), (0.2, "weak")):
        if value >= floor:
            return word
    return "none to slight"


def choose_verdict(runs: list[Run], wanted: str, threshold: float | None) -> tuple[str, str]:
    cases = [c for run in runs for c in run.cases.values()]
    judges = sorted({j for c in cases for j in c.judges})
    if wanted != "auto":
        if wanted.startswith("judge:") and wanted[6:] not in judges:
            raise SystemExit(f"no judge {wanted[6:]!r}; the files have: {', '.join(judges) or 'none'}")
        return wanted, "chosen with --verdict"
    if cases and all(c.passes for c in cases):
        return "pass", "every case carries the harness's own pass field"
    if len(judges) == 1:
        return f"judge:{judges[0]}", "the files hold one judge"
    if len(judges) > 1:
        best: tuple[float, str] | None = None
        for judge in judges:
            pairs = [
                (judge_verdicts(c, threshold)[judge], c.human)
                for c in cases
                if c.human is not None and judge in c.judges
            ]
            if len(pairs) >= MIN_HUMAN_FOR_AUTO:
                value = kappa([(a, bool(b)) for a, b in pairs])["kappa"]
                if value is not None and (best is None or value > best[0]):
                    best = (value, judge)
        if best is not None:
            return f"judge:{best[1]}", f"of {len(judges)} judges, {best[1]} agrees best with the human labels"
        return "all-judges", "several judges and too few human labels to choose one: a case passes when all pass"
    if any(c.expected is not None and c.outputs for c in cases):
        return "match", "no verdict field and no judge: output must equal expected after normalising"
    raise SystemExit("no verdict in the files: no pass field, no judges, no human labels and no expected answers")


def verdict_of(case: Case, source: str, threshold: float | None) -> bool | None:
    if source == "pass":
        return sum(case.passes) * 2 > len(case.passes) if case.passes else None
    if source == "human":
        return case.human
    if source == "match":
        if case.expected is None or not case.outputs:
            return None
        hits = [normalise(o) == normalise(case.expected) for o in case.outputs]
        return sum(hits) * 2 > len(hits)
    verdicts = judge_verdicts(case, threshold)
    if source.startswith("judge:"):
        return verdicts.get(source[6:])
    if not verdicts:
        return None
    if source == "all-judges":
        return all(verdicts.values())
    if source == "mean-judges":
        return sum(verdicts.values()) * 2 >= len(verdicts)
    raise SystemExit(f"unknown --verdict {source!r}")


def unstable(case: Case, source: str, threshold: float | None) -> bool:
    """Samples of one case that disagree under the chosen verdict."""
    if source == "pass":
        return len(set(case.passes)) > 1
    if source.startswith("judge:"):
        scores = case.judges.get(source[6:], [])
        return len({binary(s, threshold, source[6:]) for s in scores}) > 1
    if source == "match" and case.expected is not None:
        return len({normalise(o) == normalise(case.expected) for o in case.outputs}) > 1
    return False


def rate(passed: int, n: int, confidence: float) -> dict[str, Any]:
    low, high = ms.wilson(passed, n, confidence)
    return {
        "cases": n,
        "passed": passed,
        "pass_rate": round(passed / n, 4) if n else None,
        "interval": [round(low, 4), round(high, 4)],
        "half_width": round((high - low) / 2, 4),
    }


def binomial_two_sided(k: int, n: int) -> float:
    """Exact McNemar: the chance of a split at least this uneven among n discordant cases, two-sided."""
    if n == 0:
        return 1.0
    low = min(k, n - k)
    tail = sum(math.comb(n, i) for i in range(low + 1)) / (1 << n)
    return min(1.0, 2 * tail)


def paired(fixed: int, broken: int, n: int, confidence: float) -> dict[str, Any]:
    """Other minus baseline on the same cases: the difference, an Agresti-Min interval and the exact McNemar p."""
    z = ms.z_for(confidence)
    b, c, m = fixed + 0.5, broken + 0.5, n + 2
    centre = (b - c) / m
    se = math.sqrt(max(0.0, (b + c) - (b - c) ** 2 / m)) / m
    low, high = centre - z * se, centre + z * se
    p_value = binomial_two_sided(fixed, fixed + broken)
    return {
        "cases": n,
        "fixed": fixed,
        "broken": broken,
        "difference": round((fixed - broken) / n, 4) if n else None,
        "interval": [round(low, 4), round(high, 4)],
        "p_value": round(p_value, 4),
        "reading": reading(low, high, p_value, confidence),
    }


def reading(low: float, high: float, p_value: float, confidence: float) -> str:
    """Better or worse only when the interval leaves out zero and the p-value is under 1 - confidence."""
    if low <= 0 <= high or p_value >= 1 - confidence:
        return "inside the noise"
    return "better" if low > 0 else "worse"


def set_size(cases: int, passed: int, discordant: int | None, args: argparse.Namespace) -> dict[str, Any]:
    z = ms.z_for(args.confidence)
    p = passed / cases if cases else 0.5
    spread = max(p * (1 - p), 0.01)
    out: dict[str, Any] = {
        "cases": cases,
        "half_width": rate(passed, cases, args.confidence)["half_width"],
        "margin": args.margin,
        "cases_for_margin": math.ceil(z * z * spread / args.margin**2),
    }
    if discordant is not None and cases:
        share = max(discordant / cases, 1 / cases)
        power = NormalDist().inv_cdf(0.8)
        out["discordant_share"] = round(discordant / cases, 4)
        out["detectable_difference"] = round((z + power) * math.sqrt(share / cases), 4)
        out["detect"] = args.detect
        out["cases_to_detect"] = math.ceil((z + power) ** 2 * share / args.detect**2)
    return out


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    paths = [Path(p) for p in args.files]
    names = args.names.split(",") if args.names else [p.stem for p in paths]
    if len(names) != len(paths) or len(set(names)) != len(names):
        raise SystemExit("--names needs one distinct name per file")
    slice_keys = args.slice or None
    for key in slice_keys or []:
        if personal(key):
            raise SystemExit(f"slice {key!r} names personal data ({personal(key)}): it cannot be a slice")
    runs = [read_run(path, name, slice_keys) for path, name in zip(paths, names, strict=True)]
    for run in runs:
        for case in run.cases.values():
            for key in list(case.slices):
                if personal(key):
                    del case.slices[key]
    source, why = choose_verdict(runs, args.verdict, args.judge_threshold)
    verdicts: dict[str, dict[str, bool]] = {}
    files: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    slices: list[dict[str, Any]] = []
    notes: list[str] = []
    for run in runs:
        known = {}
        for case in run.cases.values():
            verdict = verdict_of(case, source, args.judge_threshold)
            if verdict is not None:
                known[case.id] = verdict
        verdicts[run.name] = known
        repeated = sum(1 for c in run.cases.values() if len(c.lines) > 1)
        files.append(
            {
                "name": run.name,
                "file": run.file,
                "rows": run.rows,
                "cases": len(run.cases),
                "dropped": {"no_id": run.no_id, "no_verdict": len(run.cases) - len(known)},
                "repeated_ids": repeated,
                "unstable": sorted(c.id for c in run.cases.values() if unstable(c, source, args.judge_threshold)),
            }
        )
        if not known:
            raise SystemExit(f"{run.file}: no case has a verdict under {source}")
        results.append({"name": run.name, **rate(sum(known.values()), len(known), args.confidence)})
        groups: dict[tuple[str, str], list[bool]] = {}
        for case_id, verdict in known.items():
            for key, value in run.cases[case_id].slices.items():
                groups.setdefault((key, value), []).append(verdict)
        for (key, value), flags in sorted(groups.items()):
            entry: dict[str, Any] = {"run": run.name, "key": key, "value": value}
            entry.update(rate(sum(flags), len(flags), args.confidence))
            entry["ranked"] = len(flags) >= args.min_slice
            slices.append(entry)
    base = runs[0]
    comparisons: list[dict[str, Any]] = []
    slice_comparisons: list[dict[str, Any]] = []
    for run in runs[1:]:
        common = sorted(set(verdicts[base.name]) & set(verdicts[run.name]))
        if len(common) < len(verdicts[base.name]) or len(common) < len(verdicts[run.name]):
            notes.append(f"{run.name} and {base.name} share {len(common)} cases; the others are not compared")
        fixed = [i for i in common if verdicts[run.name][i] and not verdicts[base.name][i]]
        broken = [i for i in common if verdicts[base.name][i] and not verdicts[run.name][i]]
        compared: dict[str, Any] = {"baseline": base.name, "other": run.name}
        compared.update(paired(len(fixed), len(broken), len(common), args.confidence))
        compared["fixed_ids"] = fixed[: args.flips]
        compared["broken_ids"] = broken[: args.flips]
        comparisons.append(compared)
        groups_ids: dict[tuple[str, str], list[str]] = {}
        for case_id in common:
            for key, value in base.cases[case_id].slices.items():
                groups_ids.setdefault((key, value), []).append(case_id)
        by_key: dict[str, list[dict[str, Any]]] = {}
        for (key, value), ids in sorted(groups_ids.items()):
            f = sum(1 for i in ids if i in fixed)
            b = sum(1 for i in ids if i in broken)
            item: dict[str, Any] = {"baseline": base.name, "other": run.name, "key": key, "value": value}
            item.update(paired(f, b, len(ids), args.confidence))
            item["ranked"] = len(ids) >= args.min_slice
            by_key.setdefault(key, []).append(item)
        for items in by_key.values():
            ranked = [i for i in items if i["ranked"]]
            for item, adjusted in zip(ranked, ms.holm([i["p_value"] for i in ranked]), strict=True):
                item["p_holm"] = round(adjusted, 4)
                low, high = item["interval"]
                item["reading"] = reading(low, high, adjusted, args.confidence)
            for item in items:
                if not item["ranked"]:
                    item["reading"] = "not ranked: too few cases"
            slice_comparisons += items
    judges_out: list[dict[str, Any]] = []
    for run in runs:
        cases = [c for c in run.cases.values() if c.judges]
        names_j = sorted({j for c in cases for j in c.judges})
        if not names_j:
            continue
        per_case = {c.id: judge_verdicts(c, args.judge_threshold) for c in cases}
        pairs_out: list[dict[str, Any]] = []
        for i, one in enumerate(names_j):
            for two in names_j[i + 1 :]:
                both = [(v[one], v[two]) for v in per_case.values() if one in v and two in v]
                stats = kappa(both)
                pairs_out.append({"first": one, "second": two, **stats, "band": kappa_band(stats["kappa"])})
        humans: list[dict[str, Any]] = []
        for judge in names_j:
            labelled = [
                (per_case[c.id][judge], bool(c.human)) for c in cases if c.human is not None and judge in per_case[c.id]
            ]
            stats = kappa(labelled)
            false_pass, false_fail = stats.pop("first_pass_second_fail"), stats.pop("first_fail_second_pass")
            human_fails = sum(1 for _, h in labelled if not h)
            human_passes = sum(1 for _, h in labelled if h)
            humans.append(
                {
                    "judge": judge,
                    **stats,
                    "band": kappa_band(stats["kappa"]),
                    "false_pass": false_pass,
                    "false_fail": false_fail,
                    "false_pass_rate": round(false_pass / human_fails, 4) if human_fails else None,
                    "false_fail_rate": round(false_fail / human_passes, 4) if human_passes else None,
                }
            )
        judges_out.append({"run": run.name, "judges": names_j, "pairs": pairs_out, "against_human": humans})
    first = results[0]
    discordant = comparisons[0]["fixed"] + comparisons[0]["broken"] if comparisons else None
    size = set_size(first["cases"], first["passed"], discordant, args)
    size["slices_too_small"] = sorted({f"{s['key']}={s['value']}" for s in slices if not s["ranked"]})
    if any(f["unstable"] for f in files):
        notes.append("some cases were sampled more than once and their samples disagree: see each file's unstable")
    if source.startswith("judge:") and all(h["n"] == 0 for j in judges_out for h in j["against_human"]):
        notes.append("no human labels: the judge's own error rate is unknown")
    return {
        "verdict": {"source": source, "why": why},
        "files": files,
        "runs": results,
        "slices": slices,
        "comparisons": comparisons,
        "slice_comparisons": slice_comparisons,
        "judges": judges_out,
        "set_size": size,
        "confidence": args.confidence,
        "notes": notes,
    }


def read_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--names")
    parser.add_argument("--verdict", default="auto")
    parser.add_argument("--judge-threshold", type=float)
    parser.add_argument("--slice", action="append")
    parser.add_argument("--min-slice", type=int, default=MIN_SLICE)
    parser.add_argument("--margin", type=float, default=0.05)
    parser.add_argument("--detect", type=float, default=0.05)
    parser.add_argument("--confidence", type=float, default=0.95)
    parser.add_argument("--flips", type=int, default=20)
    args = parser.parse_args(argv)
    if not 0.5 <= args.confidence < 1:
        raise SystemExit("--confidence must be between 0.5 and 1")
    if not 0 < args.margin < 0.5 or not 0 < args.detect < 1:
        raise SystemExit("--margin must be between 0 and 0.5, --detect between 0 and 1")
    return args


def main(argv: list[str] | None = None) -> int:
    args = read_args(argv)
    json.dump(evaluate(args), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

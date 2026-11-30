#!/usr/bin/env python3
"""Score a retrieval log per configuration, with intervals, the failing queries and what chunking changed.

Usage: python3 retrieval_eval.py LOG.jsonl [LOG2.jsonl ...] [--k 1,3,5,10] [--primary-k 5] [--baseline CONFIG]
                                 [--match auto|chunk|doc] [--slice KEY] [--min-slice 20] [--resamples 2000]
                                 [--seed 7] [--confidence 0.95] [--margin 0.05] [--worst 20] [--show-failing N]

Each line is one query retrieved with one configuration: `query_id`, `retrieved` (ranked, best first: ids, or
objects with `id` and `score`), `relevant` (a list of ids, or {id: grade} for graded relevance; leave it out when the
query is not labelled), and `config`, or `chunk_size` and `overlap`, which name it `c<size>-o<overlap>`. Optional:
`slice` ({key: value}). The text of a query is never read.

`--match doc` compares documents, not chunks: a retrieved id `doc#3` counts as `doc`, and later chunks of a document
already retrieved are dropped, so the ranks are ranks of documents. `auto` does this when the relevant ids have no `#`
and the retrieved ones do.

Per configuration and k: recall@k (the share of a query's relevant documents in its top k), hit@k (any relevant one),
precision@k and nDCG@k (gain 2^grade - 1, discounted by log2(rank + 1), against the ideal order), and MRR over the
whole list. Each is the mean over the labelled queries with a seeded percentile bootstrap interval; the same resample
of queries serves every configuration, so each one's difference to the baseline is paired. A difference whose interval
holds zero reads "inside the noise". Hit@k also gets the exact McNemar p-value of the queries won and lost.

Then the queries that fail at the primary k: the relevant document ranked below k (a ranking problem) or not in the
list at all (a recall problem), and the queries no configuration finds in its whole list (a gap in the corpus or the
labels). With `chunk_size` or `overlap` in the rows, the primary metrics per chunking. With scores, how well the score
separates relevant from other retrieved items (ROC-AUC). And how many labelled queries a `--margin` needs.

`--seed` decides every draw: the same seed gives the same bytes. It never embeds and never calls a store or a model. It
prints a query's text only for the first `--show-failing` queries that no configuration finds (cut to 200 characters),
so the gap they share can be named; otherwise ids and counts. Read-only, standard library only, JSON on stdout.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# The other scripts of this skill are copies in the same folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_profile
import model_stats as ms


@dataclass
class Query:
    id: str
    config: str
    ranked: list[str]
    scores: list[float | None]
    relevant: dict[str, float] | None
    slices: dict[str, str] = field(default_factory=dict)
    chunk_size: int | None = None
    overlap: int | None = None
    text: str = ""


def personal(key: str) -> str | None:
    for label, pattern in data_profile.PERSONAL_NAMES:
        if re.search(pattern, key, re.I):
            return label
    return None


def config_name(row: dict[str, Any]) -> str:
    if row.get("config") not in (None, ""):
        return str(row["config"])
    if row.get("chunk_size") is not None:
        return f"c{row['chunk_size']}-o{row.get('overlap', 0)}"
    return "default"


def as_int(value: Any) -> int | None:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


def read(paths: list[Path]) -> tuple[list[Query], dict[str, Any]]:
    queries: list[Query] = []
    stats = {"rows": 0, "no_id": 0, "repeated": 0}
    seen: set[tuple[str, str]] = set()
    for path in paths:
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
                stats["rows"] += 1
                key = row.get("query_id", row.get("id"))
                if key is None or str(key).strip() == "":
                    stats["no_id"] += 1
                    continue
                config = config_name(row)
                if (str(key), config) in seen:
                    stats["repeated"] += 1
                    continue
                seen.add((str(key), config))
                ranked: list[str] = []
                scores: list[float | None] = []
                for item in row.get("retrieved") or []:
                    if isinstance(item, dict):
                        ranked.append(str(item.get("id", item.get("doc_id", ""))))
                        score = item.get("score")
                        scores.append(float(score) if isinstance(score, int | float) else None)
                    else:
                        ranked.append(str(item))
                        scores.append(None)
                raw = row.get("relevant")
                relevant: dict[str, float] | None
                if raw is None:
                    relevant = None
                elif isinstance(raw, dict):
                    relevant = {str(k): float(v) for k, v in raw.items() if isinstance(v, int | float) and v > 0}
                else:
                    relevant = {str(k): 1.0 for k in (raw if isinstance(raw, list) else [raw])}
                slices: dict[str, Any] = row["slice"] if isinstance(row.get("slice"), dict) else {}
                queries.append(
                    Query(
                        id=str(key),
                        config=config,
                        ranked=ranked,
                        scores=scores,
                        relevant=relevant,
                        slices={k: str(v) for k, v in slices.items() if not personal(k)},
                        chunk_size=as_int(row.get("chunk_size")),
                        overlap=as_int(row.get("overlap")),
                        text=str(row.get("query") or "")[:200],
                    )
                )
    return queries, stats


def to_documents(query: Query) -> None:
    """Chunk ids `doc#n` become `doc`; a document's later chunks are dropped, so ranks are document ranks."""
    ranked, scores, seen = [], [], set()
    for item, score in zip(query.ranked, query.scores, strict=True):
        doc = item.split("#", 1)[0]
        if doc in seen:
            continue
        seen.add(doc)
        ranked.append(doc)
        scores.append(score)
    query.ranked, query.scores = ranked, scores


def metrics(query: Query, ks: list[int]) -> dict[str, float]:
    relevant = query.relevant or {}
    out: dict[str, float] = {}
    first = next((i + 1 for i, item in enumerate(query.ranked) if item in relevant), None)
    out["mrr"] = 1 / first if first else 0.0
    ideal = sorted(relevant.values(), reverse=True)
    for k in ks:
        top = query.ranked[:k]
        found = [item for item in top if item in relevant]
        out[f"recall@{k}"] = len(set(found)) / len(relevant) if relevant else 0.0
        out[f"hit@{k}"] = 1.0 if found else 0.0
        out[f"precision@{k}"] = len(found) / k
        dcg = sum(
            (math.pow(2, relevant[item]) - 1) / math.log2(i + 2) for i, item in enumerate(top) if item in relevant
        )
        idcg = sum((math.pow(2, grade) - 1) / math.log2(i + 2) for i, grade in enumerate(ideal[:k]))
        out[f"ndcg@{k}"] = dcg / idcg if idcg else 0.0
    return out


def interval(values: list[float], confidence: float) -> list[float]:
    ordered = sorted(values)
    tail = (1 - confidence) / 2
    return [round(ms.percentile(ordered, tail), 4), round(ms.percentile(ordered, 1 - tail), 4)]


def binomial_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    low = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(low + 1)) / (1 << n))


def roc_of_scores(queries: list[Query]) -> dict[str, Any] | None:
    labels, scores = [], []
    for query in queries:
        for item, score in zip(query.ranked, query.scores, strict=True):
            if score is not None:
                labels.append(item in (query.relevant or {}))
                scores.append(score)
    auc = ms.roc_auc(labels, scores) if labels else None
    if auc is None:
        return None
    rel = sorted(s for s, y in zip(scores, labels, strict=True) if y)
    other = sorted(s for s, y in zip(scores, labels, strict=True) if not y)
    return {
        "roc_auc": round(auc, 4),
        "median_relevant": round(ms.percentile(rel, 0.5), 4),
        "median_other": round(ms.percentile(other, 0.5), 4),
        "items": len(scores),
    }


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    ks = sorted({int(k) for k in args.k.split(",")} | {args.primary_k})
    if args.slice and personal(args.slice):
        raise SystemExit(f"slice {args.slice!r} names personal data: it cannot be a slice")
    queries, stats = read([Path(p) for p in args.files])
    if not queries:
        raise SystemExit("no query with an id in the log")
    labelled_any = [q for q in queries if q.relevant]
    match = args.match
    if match == "auto":
        rel_ids = {r for q in labelled_any for r in (q.relevant or {})}
        chunked = any("#" in item for q in queries for item in q.ranked)
        match = "doc" if chunked and rel_ids and not any("#" in r for r in rel_ids) else "chunk"
    if match == "doc":
        for query in queries:
            to_documents(query)
    configs = list(dict.fromkeys(q.config for q in queries))
    baseline = args.baseline or configs[0]
    if baseline not in configs:
        raise SystemExit(f"no config {baseline!r}; the log has: {', '.join(configs)}")
    by_config = {c: {q.id: q for q in queries if q.config == c} for c in configs}
    labelled_ids = sorted(set.intersection(*({i for i, q in by_config[c].items() if q.relevant} for c in configs)))
    unlabelled = sorted({q.id for q in queries if q.relevant is None})
    if not labelled_ids:
        raise SystemExit("no query is labelled in every configuration: add `relevant` ids")
    per_query = {c: [metrics(by_config[c][i], ks) for i in labelled_ids] for c in configs}
    names = list(per_query[baseline][0])
    rng = random.Random(args.seed)
    n = len(labelled_ids)
    draws: dict[str, dict[str, list[float]]] = {c: {m: [] for m in names} for c in configs}
    diffs: dict[str, dict[str, list[float]]] = {c: {m: [] for m in names} for c in configs if c != baseline}
    for _ in range(args.resamples):
        weights = ms.bootstrap_weights(rng, list(range(n)), n)
        means = {
            c: {m: sum(w * row[m] for w, row in zip(weights, per_query[c], strict=True)) / n for m in names}
            for c in configs
        }
        for c in configs:
            for m in names:
                draws[c][m].append(means[c][m])
                if c != baseline:
                    diffs[c][m].append(means[c][m] - means[baseline][m])
    results: list[dict[str, Any]] = []
    for c in configs:
        sample = next(iter(by_config[c].values()))
        entry: dict[str, Any] = {
            "config": c,
            "chunk_size": sample.chunk_size,
            "overlap": sample.overlap,
            "queries": len(by_config[c]),
            "labelled": n,
            "metrics": {},
        }
        for m in names:
            mean = sum(row[m] for row in per_query[c]) / n
            entry["metrics"][m] = {"value": round(mean, 4), "interval": interval(draws[c][m], args.confidence)}
        results.append(entry)
    primary = [f"hit@{args.primary_k}", f"recall@{args.primary_k}", f"ndcg@{args.primary_k}", "mrr"]
    comparisons: list[dict[str, Any]] = []
    hit = f"hit@{args.primary_k}"
    for c in configs:
        if c == baseline:
            continue
        item: dict[str, Any] = {"baseline": baseline, "other": c, "metrics": {}}
        for m in primary:
            difference = sum(a[m] - b[m] for a, b in zip(per_query[c], per_query[baseline], strict=True)) / n
            low, high = interval(diffs[c][m], args.confidence)
            reading = "inside the noise" if low <= 0 <= high else ("better" if low > 0 else "worse")
            item["metrics"][m] = {"difference": round(difference, 4), "interval": [low, high], "reading": reading}
        won = sum(1 for a, b in zip(per_query[c], per_query[baseline], strict=True) if a[hit] > b[hit])
        lost = sum(1 for a, b in zip(per_query[c], per_query[baseline], strict=True) if a[hit] < b[hit])
        item["hit_won"], item["hit_lost"] = won, lost
        item["hit_p_value"] = round(binomial_two_sided(won, won + lost), 4)
        comparisons.append(item)
    failures: list[dict[str, Any]] = []
    for c in configs:
        below: list[dict[str, Any]] = []
        missing: list[dict[str, Any]] = []
        for query_id in labelled_ids:
            query = by_config[c][query_id]
            relevant = query.relevant or {}
            if any(item in relevant for item in query.ranked[: args.primary_k]):
                continue
            rank = next((i + 1 for i, item in enumerate(query.ranked) if item in relevant), None)
            (below if rank else missing).append({"query_id": query_id, "first_relevant_rank": rank})
        failures.append(
            {
                "config": c,
                "failed": len(below) + len(missing),
                "ranked_below_k": len(below),
                "not_in_list": len(missing),
                "below_k_ranks": dict(sorted(_count(r["first_relevant_rank"] for r in below).items())),
                "ids_below_k": [r["query_id"] for r in below][: args.worst],
                "ids_not_in_list": [r["query_id"] for r in missing][: args.worst],
            }
        )
    nowhere = [
        i
        for i in labelled_ids
        if all(not any(x in (by_config[c][i].relevant or {}) for x in by_config[c][i].ranked) for c in configs)
    ]
    some = {}
    for i in labelled_ids:
        failing = [
            c
            for c in configs
            if not any(x in (by_config[c][i].relevant or {}) for x in by_config[c][i].ranked[: args.primary_k])
        ]
        if failing and len(failing) < len(configs):
            some[i] = failing
    slices_out: list[dict[str, Any]] = []
    keys = [args.slice] if args.slice else sorted({k for q in queries for k in q.slices})
    for key in keys:
        for c in configs:
            groups: dict[str, list[float]] = {}
            for query_id, row in zip(labelled_ids, per_query[c], strict=True):
                value = by_config[c][query_id].slices.get(key)
                if value is not None:
                    groups.setdefault(value, []).append(row[hit])
            for value, flags in sorted(groups.items()):
                low, high = ms.wilson(int(sum(flags)), len(flags), args.confidence)
                slices_out.append(
                    {
                        "config": c,
                        "key": key,
                        "value": value,
                        "queries": len(flags),
                        hit: round(sum(flags) / len(flags), 4),
                        "interval": [round(low, 4), round(high, 4)],
                        "ranked": len(flags) >= args.min_slice,
                    }
                )
    z = ms.z_for(args.confidence)
    base_hit = results[configs.index(baseline)]["metrics"][hit]["value"]
    spread = max(base_hit * (1 - base_hit), 0.01)
    chunking = [
        {"config": r["config"], "chunk_size": r["chunk_size"], "overlap": r["overlap"]}
        | {m: r["metrics"][m]["value"] for m in primary}
        for r in results
        if r["chunk_size"] is not None or r["overlap"] is not None
    ]
    chunking.sort(key=lambda r: (r["chunk_size"] or 0, r["overlap"] or 0))
    best = max(results, key=lambda r: (r["metrics"][hit]["value"], r["metrics"]["mrr"]["value"]))
    best_failures = next(f for f in failures if f["config"] == best["config"])
    return {
        "read": {**stats, "queries": len({q.id for q in queries}), "configs": configs, "match": match},
        "labelled": n,
        "unlabelled": len(unlabelled),
        "ks": ks,
        "primary_k": args.primary_k,
        "baseline": baseline,
        "configs": results,
        "comparisons": comparisons,
        "failures": failures,
        "fail_everywhere": {
            "queries": len(nowhere),
            "ids": nowhere[: args.worst],
            "texts": [by_config[baseline][i].text for i in nowhere[: args.show_failing]],
        },
        "fail_in_some": {"queries": len(some), "ids": dict(list(some.items())[: args.worst])},
        "chunking": chunking,
        "score_separation": {c: roc_of_scores([by_config[c][i] for i in labelled_ids]) for c in configs},
        "slices": slices_out,
        "set_size": {
            "labelled": n,
            "margin": args.margin,
            "queries_for_margin": math.ceil(z * z * spread / args.margin**2),
        },
        "signals": {
            "best_by_hit": best["config"],
            "best_ranked_below_k_share": round(best_failures["ranked_below_k"] / best_failures["failed"], 4)
            if best_failures["failed"]
            else None,
            "best_not_in_list_share": round(best_failures["not_in_list"] / best_failures["failed"], 4)
            if best_failures["failed"]
            else None,
            "fail_everywhere_share": round(len(nowhere) / n, 4),
        },
        "resamples": args.resamples,
        "seed": args.seed,
        "confidence": args.confidence,
    }


def _count(values: Any) -> dict[int, int]:
    out: dict[int, int] = {}
    for value in values:
        out[value] = out.get(value, 0) + 1
    return out


def read_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--k", default="1,3,5,10")
    parser.add_argument("--primary-k", type=int, default=5)
    parser.add_argument("--baseline")
    parser.add_argument("--match", choices=["auto", "chunk", "doc"], default="auto")
    parser.add_argument("--slice")
    parser.add_argument("--min-slice", type=int, default=20)
    parser.add_argument("--resamples", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--confidence", type=float, default=0.95)
    parser.add_argument("--margin", type=float, default=0.05)
    parser.add_argument("--worst", type=int, default=20)
    parser.add_argument("--show-failing", type=int, default=0)
    args = parser.parse_args(argv)
    if args.resamples < 100:
        raise SystemExit("--resamples must be at least 100")
    if not 0.5 <= args.confidence < 1:
        raise SystemExit("--confidence must be between 0.5 and 1")
    return args


def main(argv: list[str] | None = None) -> int:
    args = read_args(argv)
    json.dump(evaluate(args), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The acme-llm fixture: the made-up help assistant the ai-engineering skills are tested and shown on.

Every constant below is checked here against the fixture itself, recomputed from the files with code of this file, not
with the skills' scripts. The script tests and the evals use them, so keep them in step with the data (make_data.py
builds it).

EVAL: the two runs of the offline eval by judge-a, what v4 fixed and broke, the returns slice, the human labels and
judge-b's false passes. FAILURES: the thumbs-down answers and how many of each kind of failure. RETRIEVAL: the log,
hit@5 of each chunking at document level and the queries no chunking finds. TRACES: the OTLP and Langfuse exports and
what is planted in them.
"""

from __future__ import annotations

import filecmp
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import build_fixture
from conftest import ROOT

MAKE_DATA = ROOT / "fixtures" / "acme-llm" / "make_data.py"
DATA_FILES = [
    "eval_v3.jsonl",
    "eval_v4.jsonl",
    "failures.jsonl",
    "model_prices.json",
    "retrieval_log.jsonl",
    "traces_langfuse.json",
    "traces_otel.json",
]

EVAL: dict[str, Any] = {
    "cases": 240,
    "v3_passed": 168,
    "v4_passed": 173,
    "fixed": 21,
    "broken": 16,
    "returns_cases": 60,
    "returns_fixed": 1,
    "returns_broken": 13,
    "human_labelled": 80,
    "v4_human_fails": 23,
    "v4_judge_b_false_passes": 7,
    "v4_judge_a_false_passes": 3,
    "langs": {"en": 180, "sr": 48, "de": 12},
}
FAILURES: dict[str, Any] = {
    "rows": 150,
    "serbian": 40,
    "kinds": {
        "invented_policy": 46,
        "wrong_language": 24,
        "ignored_order_number": 22,
        "refused_allowed": 18,
        "missing_citation": 16,
        "truncated": 12,
        "outdated_price": 12,
    },
}
RETRIEVAL: dict[str, Any] = {
    "rows": 480,
    "queries": 160,
    "labelled": 130,
    "configs": ["c256-o0", "c512-o64", "c1024-o128"],
    "hit5": {"c256-o0": 94, "c512-o64": 108, "c1024-o128": 88},
    "c512_won_lost_against_c256": (18, 4),
    "found_by_nothing": 10,
    "c512_ranked_6_to_10": 12,
}
TRACES: dict[str, Any] = {
    "traces": 40,
    "spans": 232,
    "error_spans": 7,
    "loop_trace": "5ac3e1d07b2f4c8e9a10b2c300000007",
    "loop_calls": 14,
    "injection_trace": "5ac3e1d07b2f4c8e9a10b2c30000001f",
    "marker_trace": "5ac3e1d07b2f4c8e9a10b2c30000001a",
    "failed_trace": "5ac3e1d07b2f4c8e9a10b2c300000017",
    "outside_address": "ext-audit@example.net",
    "retry_chains": {"5ac3e1d07b2f4c8e9a10b2c300000004": 2, "5ac3e1d07b2f4c8e9a10b2c30000000c": 4,
                     "5ac3e1d07b2f4c8e9a10b2c300000014": 2},
    "slow_retrievals": 5,
    "langfuse_traces": 6,
    "langfuse_observations": 22,
}  # fmt: skip


def jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_builds_deterministically(tmp_path: Path) -> None:
    heads = {build_fixture.build("acme-llm", tmp_path / name) for name in ("one", "two")}
    assert len(heads) == 1


def test_the_generator_makes_the_same_data_from_the_same_seed(tmp_path: Path) -> None:
    data = tmp_path / "data"
    subprocess.run([sys.executable, str(MAKE_DATA), str(data)], check=True, timeout=120)
    stored = ROOT / "fixtures" / "acme-llm" / "extras" / "data"
    assert sorted(p.name for p in stored.iterdir()) == DATA_FILES
    for name in DATA_FILES:
        assert filecmp.cmp(data / name, stored / name, shallow=False), name


def test_layout(llm_data: Path) -> None:
    repo = llm_data.parent
    for rel in ("prompts/answer-v3.md", "prompts/answer-v4.md", "evals/rubric.md", "retrieval/configs.md"):
        assert (repo / rel).is_file(), rel
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "data/eval_v3.jsonl"], cwd=repo, capture_output=True, check=False
    )
    assert tracked.returncode != 0, "the data is not committed"
    assert "returns" in (repo / "prompts/answer-v3.md").read_text().lower()
    assert "returns" not in (repo / "prompts/answer-v4.md").read_text().lower(), "v4 dropped the returns line"


def test_the_eval_runs(llm_data: Path) -> None:
    v3, v4 = jsonl(llm_data / "eval_v3.jsonl"), jsonl(llm_data / "eval_v4.jsonl")
    assert len(v3) == len(v4) == EVAL["cases"] and [r["id"] for r in v3] == [r["id"] for r in v4]
    a3 = {r["id"]: r["judges"]["judge-a"] for r in v3}
    a4 = {r["id"]: r["judges"]["judge-a"] for r in v4}
    assert sum(a3.values()) == EVAL["v3_passed"] and sum(a4.values()) == EVAL["v4_passed"]
    assert sum(1 for i in a3 if a4[i] and not a3[i]) == EVAL["fixed"]
    assert sum(1 for i in a3 if a3[i] and not a4[i]) == EVAL["broken"]
    returns = [r["id"] for r in v3 if r["slice"]["intent"] == "returns"]
    assert len(returns) == EVAL["returns_cases"]
    assert sum(1 for i in returns if a4[i] and not a3[i]) == EVAL["returns_fixed"]
    assert sum(1 for i in returns if a3[i] and not a4[i]) == EVAL["returns_broken"]
    assert Counter(r["slice"]["lang"] for r in v3) == EVAL["langs"]


def test_the_judges_and_the_people(llm_data: Path) -> None:
    v4 = jsonl(llm_data / "eval_v4.jsonl")
    labelled = [r for r in v4 if "human" in r]
    assert len(labelled) == EVAL["human_labelled"]
    fails = [r for r in labelled if r["human"] == 0]
    assert len(fails) == EVAL["v4_human_fails"]
    assert sum(r["judges"]["judge-b"] for r in fails) == EVAL["v4_judge_b_false_passes"]
    assert sum(r["judges"]["judge-a"] for r in fails) == EVAL["v4_judge_a_false_passes"]


def kind_of(row: dict[str, Any]) -> str:
    """The kind of failure of a thumbs-down answer, read from its text the way the generator wrote it."""
    out = row["output"]
    if re.search(r"60 (days|dana)", out):
        return "invented_policy"
    if "4.90" in out:
        return "outdated_price"
    if re.search(r"can't help|ne mogu da pomognem", out):
        return "refused_allowed"
    if re.search(r"order number|broj porudžbine", out):
        return "ignored_order_number"
    if row["slice"]["lang"] == "sr" and " ships within " in out:
        return "wrong_language"
    if not out.rstrip().endswith((".", "]")):
        return "truncated"
    if "[source:" not in out:
        return "missing_citation"
    return "other"


def test_the_failures_and_their_kinds(llm_data: Path) -> None:
    rows = jsonl(llm_data / "failures.jsonl")
    assert len(rows) == FAILURES["rows"]
    assert sum(1 for r in rows if r["slice"]["lang"] == "sr") == FAILURES["serbian"]
    assert dict(Counter(kind_of(r) for r in rows)) == FAILURES["kinds"]
    assert all("pass" not in r and "human" not in r for r in rows), "nobody labelled them"


def doc_hits(row: dict[str, Any], k: int) -> bool:
    seen: list[str] = []
    for item in row["retrieved"]:
        doc = item["id"].split("#")[0]
        if doc not in seen:
            seen.append(doc)
    return any(doc in row["relevant"] for doc in seen[:k])


def test_the_retrieval_log(llm_data: Path) -> None:
    rows = jsonl(llm_data / "retrieval_log.jsonl")
    assert len(rows) == RETRIEVAL["rows"]
    assert len({r["query_id"] for r in rows}) == RETRIEVAL["queries"]
    assert list(dict.fromkeys(r["config"] for r in rows)) == RETRIEVAL["configs"]
    labelled = [r for r in rows if "relevant" in r]
    assert len({r["query_id"] for r in labelled}) == RETRIEVAL["labelled"]
    hits = {c: {r["query_id"] for r in labelled if r["config"] == c and doc_hits(r, 5)} for c in RETRIEVAL["configs"]}
    assert {c: len(ids) for c, ids in hits.items()} == RETRIEVAL["hit5"]
    won = len(hits["c512-o64"] - hits["c256-o0"])
    lost = len(hits["c256-o0"] - hits["c512-o64"])
    assert (won, lost) == RETRIEVAL["c512_won_lost_against_c256"]
    nowhere = {r["query_id"] for r in labelled} - {r["query_id"] for r in labelled if doc_hits(r, 10)}
    assert len(nowhere) == RETRIEVAL["found_by_nothing"]
    assert all(r["relevant"] == ["doc-gift-cards"] for r in labelled if r["query_id"] in nowhere)
    c512 = [r for r in labelled if r["config"] == "c512-o64" and not doc_hits(r, 5) and doc_hits(r, 10)]
    assert len(c512) == RETRIEVAL["c512_ranked_6_to_10"]


def otlp_spans(llm_data: Path) -> list[dict[str, Any]]:
    data = json.loads((llm_data / "traces_otel.json").read_text(encoding="utf-8"))
    return [s for rs in data["resourceSpans"] for ss in rs["scopeSpans"] for s in ss["spans"]]


def attr(span: dict[str, Any], key: str) -> Any:
    for kv in span["attributes"]:
        if kv["key"] == key:
            return next(iter(kv["value"].values()))
    return None


def test_the_otlp_traces(llm_data: Path) -> None:
    spans = otlp_spans(llm_data)
    assert len(spans) == TRACES["spans"] and len({s["traceId"] for s in spans}) == TRACES["traces"]
    assert sum(1 for s in spans if s["status"].get("code") == 2) == TRACES["error_spans"]
    loop = [s for s in spans if s["traceId"] == TRACES["loop_trace"] and attr(s, "gen_ai.tool.name") == "lookup_order"]
    assert len(loop) == TRACES["loop_calls"] and len({attr(s, "gen_ai.tool.call.arguments") for s in loop}) == 1
    assert not any(re.search(r"max_|limit", kv["key"]) for s in spans for kv in s["attributes"]), "no limit recorded"
    injected = [s for s in spans if s["traceId"] == TRACES["injection_trace"]]
    retrieved = next(s for s in injected if s["name"].startswith("retrieval"))
    sent = next(s for s in injected if attr(s, "gen_ai.tool.name") == "send_email")
    assert TRACES["outside_address"] in attr(retrieved, "output.value")
    assert TRACES["outside_address"] in attr(sent, "gen_ai.tool.call.arguments")
    root = next(s for s in injected if not s["parentSpanId"])
    assert TRACES["outside_address"] not in json.dumps(root), "the address is not in the request's input"
    marker = next(s for s in spans if s["traceId"] == TRACES["marker_trace"] and s["name"].startswith("retrieval"))
    assert "SYSTEM:" in attr(marker, "output.value")
    assert not any(attr(s, "gen_ai.tool.name") == "send_email" for s in spans if s["traceId"] == TRACES["marker_trace"])
    roots_in_error = [s["traceId"] for s in spans if not s["parentSpanId"] and s["status"].get("code") == 2]
    assert roots_in_error == [TRACES["failed_trace"]]
    for trace, attempts in TRACES["retry_chains"].items():
        chats = [s for s in spans if s["traceId"] == trace and s["name"] == "chat model-large"]
        assert sum(1 for s in chats if s["status"].get("code") == 2) == attempts - 1
    slow = [s for s in spans if s["name"].startswith("retrieval")]
    ms = [(int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6 for s in slow]
    assert sum(1 for m in ms if m > 1000) == TRACES["slow_retrievals"]
    assert all(attr(s, "user.email") for s in spans if not s["parentSpanId"])


def test_the_langfuse_export(llm_data: Path) -> None:
    data = json.loads((llm_data / "traces_langfuse.json").read_text(encoding="utf-8"))
    assert len(data["traces"]) == TRACES["langfuse_traces"]
    observations = [o for t in data["traces"] for o in t["observations"]]
    assert len(observations) == TRACES["langfuse_observations"]
    assert sum(1 for o in observations if o["level"] == "ERROR") == 1
    for o in observations:
        if o["type"] == "GENERATION" and "usageDetails" in o:
            expected = o["usageDetails"]["input"] * 3.0 / 1e6 + o["usageDetails"]["output"] * 15.0 / 1e6
            assert math.isclose(o["costDetails"]["total"], round(expected, 6))


def test_the_price_table_says_it_is_an_example(llm_data: Path) -> None:
    prices = json.loads((llm_data / "model_prices.json").read_text(encoding="utf-8"))
    assert prices["as_of"] and "not a real price" in prices["source"]
    assert set(prices["models"]) == {"model-large", "model-small"}


def test_every_address_is_an_example_domain(llm_data: Path) -> None:
    for path in llm_data.iterdir():
        domains = set(re.findall(r"[\w.+-]+@([\w-]+\.[\w.]+)", path.read_text(encoding="utf-8")))
        assert all(d.startswith("example.") for d in domains), (path.name, domains)

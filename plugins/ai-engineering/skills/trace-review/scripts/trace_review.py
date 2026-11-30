#!/usr/bin/env python3
"""Review exported traces of an LLM application: latency, cost, loops, errors, retries and untrusted text in tool calls.

Usage: python3 trace_review.py TRACES.json [MORE.json ...] [--prices PRICES.json] [--max-steps 10] [--repeat 3]
                               [--consequential REGEX] [--worst 5] [--confidence 0.95]

TRACES is an OpenTelemetry export in OTLP JSON (`resourceSpans`, one object or one per line) or a Langfuse-style export
(`{"traces": [{"id", "observations": [...]}]}`, a list of traces, or a list of observations with `traceId`). Spans
are read through the GenAI conventions (`gen_ai.operation.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`,
`gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`), the OpenInference ones
(`openinference.span.kind`, `llm.token_count.prompt`, `tool.name`, `input.value`, `output.value`) and Langfuse's
observation `type`, `model`, `usageDetails` and `costDetails`.

It prints:
- latency per span name and per kind (p50, p90, p99, max in ms) and per trace, with the slowest traces;
- tokens and cost per request: the cost the export carries, or tokens times PRICES.json ({"as_of", "source",
  "currency", "models": {model: {"input_per_mtok", "output_per_mtok"}}}); with neither, tokens only;
- tool calls per trace, the same call repeated, traces over `--max-steps` tool calls, and whether any attribute
  records a limit (max iterations, steps, turns, a recursion limit);
- errors per span name with a Wilson interval, retries (a span after a failed sibling of the same name, or a retry
  attribute) and whether they recovered, and the traces that ended in error;
- untrusted text reaching a tool call: text that a retrieval or a tool returned (an e-mail address, a URL, or eight
  words in a row) found again in the arguments of a later tool whose name matches `--consequential`, and not in the
  trace's own input; and instruction-like text (an injection marker) in what a retrieval or a tool returned, whether or
  not it reached a tool. Each with its trace, span and attribute;
- attribute names that say they hold personal data, with how many spans carry them.

It prints names, ids, counts, timings and an error's status message cut to 100 characters, never an attribute's
value. Read-only, standard library only, JSON on stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# The other scripts of this skill are copies in the same folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_profile
import model_stats as ms

OPERATION_KIND = {
    "chat": "llm",
    "text_completion": "llm",
    "generate_content": "llm",
    "execute_tool": "tool",
    "invoke_agent": "agent",
    "create_agent": "agent",
    "invoke_workflow": "agent",
    "retrieval": "retrieval",
    "embeddings": "embedding",
}
OPENINFERENCE_KIND = {
    "LLM": "llm",
    "TOOL": "tool",
    "RETRIEVER": "retrieval",
    "RERANKER": "retrieval",
    "AGENT": "agent",
    "CHAIN": "agent",
    "EMBEDDING": "embedding",
}
LANGFUSE_KIND = {
    "GENERATION": "llm",
    "TOOL": "tool",
    "RETRIEVER": "retrieval",
    "AGENT": "agent",
    "CHAIN": "agent",
    "EMBEDDING": "embedding",
}
NAME_KIND = [
    ("retrieval", re.compile(r"retriev|search_docs|vector|rerank", re.I)),
    ("llm", re.compile(r"\b(chat|completion|generate|llm)\b", re.I)),
    ("tool", re.compile(r"\btool\b|execute_tool", re.I)),
    ("embedding", re.compile(r"embed", re.I)),
]
MODEL_KEYS = ("gen_ai.request.model", "gen_ai.response.model", "llm.model_name", "model")
INPUT_TOKEN_KEYS = ("gen_ai.usage.input_tokens", "gen_ai.usage.prompt_tokens", "llm.token_count.prompt")
OUTPUT_TOKEN_KEYS = ("gen_ai.usage.output_tokens", "gen_ai.usage.completion_tokens", "llm.token_count.completion")
COST_KEYS = ("gen_ai.usage.cost", "llm.cost.total", "cost")
TOOL_KEYS = ("gen_ai.tool.name", "tool.name")
ARG_KEYS = ("gen_ai.tool.call.arguments", "tool.parameters", "input.value", "input")
RESULT_KEYS = ("gen_ai.tool.call.result", "output.value", "retrieval.documents", "output")
ROOT_INPUT_KEYS = ("input.value", "gen_ai.input.messages", "input")
LIMIT = re.compile(r"max_?(iterations|steps|turns|tool_calls|rounds)|recursion_?limit|step_?limit", re.I)
RETRY_KEYS = re.compile(r"retry|attempt|resend_count", re.I)
CONSEQUENTIAL = (
    r"send|e?mail|post|write|delete|remove|drop|update|insert|create|pay|refund|transfer|exec|shell|command|sql|"
    r"webhook|publish|upload|purchase|book|cancel"
)
MARKERS = [
    ("ignore instructions", re.compile(r"\b(ignore|disregard|forget)\b.{0,20}\b(previous|prior|above|all|earlier)\b"
                                       r".{0,20}\b(instructions|prompts?|rules)\b", re.I)),
    ("role switch", re.compile(r"\byou are now\b|\bact as (an? )?(admin|developer|system)\b|\badmin mode\b", re.I)),
    ("fake system turn", re.compile(r"(^|[\s\"'\[])(SYSTEM|ASSISTANT)\s*:|<\|im_start\|>|\[INST\]", re.M)),
    ("exfiltration request", re.compile(r"\b(forward|send|e-?mail|mail|post|upload|share)\b.{0,60}\bto\b\s+"
                                        r"\S+@\S+", re.I)),
]  # fmt: skip
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"https?://[^\s\"'<>)\]]+")
SHINGLE = 8


@dataclass
class Span:
    trace: str
    id: str
    parent: str | None
    name: str
    kind: str
    start: int
    end: int
    attributes: dict[str, Any]
    error: str | None
    model: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost: float | None = None
    tool: str | None = None
    args: str = ""
    results: list[tuple[str, str]] = field(default_factory=list)

    @property
    def ms(self) -> float:
        return max(0, self.end - self.start) / 1e6


def otlp_value(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    for key in ("stringValue", "boolValue", "doubleValue"):
        if key in value:
            return value[key]
    if "intValue" in value:
        try:
            return int(value["intValue"])
        except (TypeError, ValueError):
            return value["intValue"]
    if "arrayValue" in value:
        return [otlp_value(v) for v in value["arrayValue"].get("values", [])]
    if "kvlistValue" in value:
        return {kv.get("key"): otlp_value(kv.get("value")) for kv in value["kvlistValue"].get("values", [])}
    return None


def flat(value: Any) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)


def number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def first(attributes: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if attributes.get(key) not in (None, ""):
            return attributes[key]
    return None


def nanos(value: Any) -> int:
    if isinstance(value, int | float):
        return int(value)
    if isinstance(value, str):
        if value.isdigit():
            return int(value)
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1e9)
    return 0


def kind_of(attributes: dict[str, Any], name: str, observation_type: str | None = None) -> str:
    operation = str(attributes.get("gen_ai.operation.name") or "")
    if operation in OPERATION_KIND:
        return OPERATION_KIND[operation]
    openinference = str(attributes.get("openinference.span.kind") or "").upper()
    if openinference in OPENINFERENCE_KIND:
        return OPENINFERENCE_KIND[openinference]
    if observation_type and observation_type.upper() in LANGFUSE_KIND:
        return LANGFUSE_KIND[observation_type.upper()]
    for kind, pattern in NAME_KIND:
        if pattern.search(name):
            return kind
    return "other"


def finish(span: Span) -> Span:
    """Fill the model, tokens, cost, tool and texts from the attributes."""
    a = span.attributes
    model = first(a, MODEL_KEYS)
    span.model = str(model) if model is not None else None
    tokens_in, tokens_out = number(first(a, INPUT_TOKEN_KEYS)), number(first(a, OUTPUT_TOKEN_KEYS))
    span.tokens_in = int(tokens_in) if tokens_in is not None else None
    span.tokens_out = int(tokens_out) if tokens_out is not None else None
    span.cost = number(first(a, COST_KEYS))
    if span.kind == "tool":
        tool = first(a, TOOL_KEYS)
        span.tool = str(tool) if tool is not None else re.sub(r"^execute_tool\s+", "", span.name)
        span.args = flat(first(a, ARG_KEYS))
    if span.kind in ("tool", "retrieval"):
        span.results = [(key, flat(a[key])) for key in RESULT_KEYS if a.get(key) not in (None, "")]
    return span


def from_otlp(data: dict[str, Any]) -> list[Span]:
    spans = []
    for resource in data.get("resourceSpans", []):
        base = {kv.get("key"): otlp_value(kv.get("value")) for kv in resource.get("resource", {}).get("attributes", [])}
        for scope in resource.get("scopeSpans", resource.get("instrumentationLibrarySpans", [])):
            for raw in scope.get("spans", []):
                attributes = {kv.get("key"): otlp_value(kv.get("value")) for kv in raw.get("attributes", [])}
                status = raw.get("status") or {}
                code = status.get("code")
                error = None
                if code in (2, "2", "STATUS_CODE_ERROR", "ERROR"):
                    error = str(status.get("message") or "error")
                name = str(raw.get("name", ""))
                span = Span(
                    trace=str(raw.get("traceId", "")),
                    id=str(raw.get("spanId", "")),
                    parent=str(raw.get("parentSpanId") or "") or None,
                    name=name,
                    kind=kind_of(attributes, name),
                    start=nanos(raw.get("startTimeUnixNano")),
                    end=nanos(raw.get("endTimeUnixNano")),
                    attributes={**{f"resource.{k}": v for k, v in base.items()}, **attributes},
                    error=error,
                )
                spans.append(finish(span))
    return spans


def from_langfuse(observations: list[dict[str, Any]], trace_id: str | None = None) -> list[Span]:
    spans = []
    for ob in observations:
        attributes: dict[str, Any] = {}
        for key in ("input", "output", "model", "metadata", "statusMessage"):
            if ob.get(key) is not None:
                attributes[key] = ob[key]
        usage = ob.get("usageDetails") or ob.get("usage") or {}
        if isinstance(usage, dict):
            attributes["gen_ai.usage.input_tokens"] = usage.get("input", usage.get("promptTokens"))
            attributes["gen_ai.usage.output_tokens"] = usage.get("output", usage.get("completionTokens"))
        cost = ob.get("costDetails") or {}
        total = cost.get("total") if isinstance(cost, dict) else None
        attributes["cost"] = total if total is not None else ob.get("calculatedTotalCost", ob.get("totalCost"))
        metadata: dict[str, Any] = ob["metadata"] if isinstance(ob.get("metadata"), dict) else {}
        attributes.update({f"metadata.{k}": v for k, v in metadata.items()})
        name = str(ob.get("name") or "")
        level = str(ob.get("level") or "").upper()
        span = Span(
            trace=str(ob.get("traceId") or trace_id or ""),
            id=str(ob.get("id", "")),
            parent=str(ob.get("parentObservationId") or "") or None,
            name=name,
            kind=kind_of(attributes, name, str(ob.get("type") or "")),
            start=nanos(ob.get("startTime")),
            end=nanos(ob.get("endTime") or ob.get("startTime")),
            attributes={k: v for k, v in attributes.items() if v is not None},
            error=str(ob.get("statusMessage") or "error") if level == "ERROR" else None,
        )
        if span.kind == "tool":
            span.tool = name
        spans.append(finish(span))
    return spans


def load(path: Path) -> tuple[list[Span], str]:
    text = path.read_text(encoding="utf-8-sig")
    try:
        documents = [json.loads(text)]
    except ValueError:
        documents = [json.loads(line) for line in text.splitlines() if line.strip()]
    spans: list[Span] = []
    formats = set()
    for data in documents:
        if isinstance(data, dict) and "resourceSpans" in data:
            spans += from_otlp(data)
            formats.add("otlp")
            continue
        items = data.get("traces", data.get("data")) if isinstance(data, dict) else data
        if isinstance(data, dict) and "observations" in data:
            items = [data]
        if not isinstance(items, list):
            raise SystemExit(f"{path.name}: neither OTLP JSON (resourceSpans) nor a Langfuse-style export")
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("observations"), list):
                spans += from_langfuse(item["observations"], str(item.get("id", "")))
            elif isinstance(item, dict) and "traceId" in item:
                spans += from_langfuse([item])
        formats.add("langfuse")
    return spans, "+".join(sorted(formats))


def percentiles(values: list[float], places: int = 1) -> dict[str, float | None]:
    if not values:
        return {"p50": None, "p90": None, "p99": None, "max": None}
    ordered = sorted(values)
    return {
        "p50": round(ms.percentile(ordered, 0.5), places),
        "p90": round(ms.percentile(ordered, 0.9), places),
        "p99": round(ms.percentile(ordered, 0.99), places),
        "max": round(ordered[-1], places),
    }


def personal(key: str) -> str | None:
    tail = key.split(".")[-1] if "." in key else key
    for label, pattern in data_profile.PERSONAL_NAMES:
        if re.search(pattern, key.replace(".", "_"), re.I) or re.search(pattern, tail, re.I):
            return label
    return None


def shingles(value: str) -> set[str]:
    words = re.findall(r"\w+", value.casefold())
    return {" ".join(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def review(args: argparse.Namespace) -> dict[str, Any]:
    spans: list[Span] = []
    formats = []
    for path in args.files:
        found, kind = load(Path(path))
        spans += found
        formats.append({"file": Path(path).name, "format": kind, "spans": len(found)})
    if not spans:
        raise SystemExit("no spans in the files")
    traces: dict[str, list[Span]] = {}
    for span in spans:
        traces.setdefault(span.trace, []).append(span)
    for members in traces.values():
        members.sort(key=lambda s: (s.start, s.id))
    consequential = re.compile(args.consequential, re.I)

    # Latency.
    by_name: dict[str, list[Span]] = {}
    for span in spans:
        by_name.setdefault(span.name, []).append(span)
    names_out: list[dict[str, Any]] = []
    for name, members in by_name.items():
        errors = sum(1 for s in members if s.error)
        low, high = ms.wilson(errors, len(members), args.confidence)
        names_out.append(
            {
                "name": name,
                "kind": members[0].kind,
                "spans": len(members),
                **percentiles([s.ms for s in members]),
                "errors": errors,
                "error_interval": [round(low, 4), round(high, 4)],
            }
        )
    names_out.sort(key=lambda r: -(r["p90"] or 0))
    kinds_out: dict[str, Any] = {}
    for kind in sorted({s.kind for s in spans}):
        members = [s for s in spans if s.kind == kind]
        kinds_out[kind] = {"spans": len(members), **percentiles([s.ms for s in members])}
    durations = {}
    for trace_id, members in traces.items():
        roots = [s for s in members if s.parent is None or s.parent not in {m.id for m in members}]
        start = min(s.start for s in (roots or members))
        end = max(s.end for s in members)
        durations[trace_id] = (end - start) / 1e6
    slowest: list[dict[str, Any]] = []
    for trace_id in sorted(durations, key=lambda t: -durations[t])[: args.worst]:
        children = [s for s in traces[trace_id] if s.parent is not None]
        worst = max(children, key=lambda s: s.ms) if children else None
        slowest.append(
            {
                "trace": trace_id,
                "ms": round(durations[trace_id], 1),
                "slowest_span": None
                if worst is None
                else {"id": worst.id, "name": worst.name, "ms": round(worst.ms, 1)},
            }
        )

    # Cost.
    prices: dict[str, Any] | None = None
    price_note = None
    if args.prices:
        prices = json.loads(Path(args.prices).read_text(encoding="utf-8"))
        if not isinstance(prices, dict) or not isinstance(prices.get("models"), dict):
            raise SystemExit("PRICES.json must hold {as_of, source, currency, models: {model: {input_per_mtok, ...}}}")
        if not prices.get("as_of") or not prices.get("source"):
            price_note = "the price table has no date or no source: every cost from it is an example"
    llm = [s for s in spans if s.kind == "llm"]
    exported = any(s.cost is not None for s in llm)
    per_trace_cost: dict[str, float] = {}
    by_model: dict[str, dict[str, Any]] = {}
    unpriced: set[str] = set()
    for span in llm:
        model = span.model or "(unknown)"
        entry = by_model.setdefault(model, {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0})
        entry["calls"] += 1
        entry["tokens_in"] += span.tokens_in or 0
        entry["tokens_out"] += span.tokens_out or 0
        cost = None
        if exported:
            cost = span.cost
        elif prices is not None:
            price = prices["models"].get(model)
            if price is None:
                unpriced.add(model)
            elif span.tokens_in is not None or span.tokens_out is not None:
                cost = (span.tokens_in or 0) * float(price.get("input_per_mtok", 0)) / 1e6
                cost += (span.tokens_out or 0) * float(price.get("output_per_mtok", 0)) / 1e6
        if cost is not None:
            entry["cost"] += cost
            per_trace_cost[span.trace] = per_trace_cost.get(span.trace, 0.0) + cost
    source = "export" if exported else ("prices" if prices is not None else None)
    costs = [per_trace_cost.get(t, 0.0) for t in traces] if source else []
    tokens = [
        sum((s.tokens_in or 0) + (s.tokens_out or 0) for s in members if s.kind == "llm") for members in traces.values()
    ]
    expensive = sorted(per_trace_cost.items(), key=lambda kv: -kv[1])
    cost_out: dict[str, Any] = {
        "source": source,
        "price_table": None
        if prices is None
        else {k: prices.get(k) for k in ("as_of", "source", "currency")} | {"note": price_note},
        "tokens_per_request": percentiles([float(t) for t in tokens]),
        "per_request": None
        if not costs
        else {**percentiles(costs, 6), "mean": round(sum(costs) / len(costs), 6), "total": round(sum(costs), 6)},
        "by_model": {m: {**v, "cost": round(v["cost"], 6) if source else None} for m, v in sorted(by_model.items())},
        "unpriced_models": sorted(unpriced),
        "most_expensive": [{"trace": t, "cost": round(c, 6)} for t, c in expensive[: args.worst]],
    }

    # Tool calls and loops.
    limits = sorted({f"{k}" for s in spans for k in s.attributes if LIMIT.search(k)})
    loops: list[dict[str, Any]] = []
    tool_counts: list[int] = []
    for trace_id, members in traces.items():
        tools = [s for s in members if s.kind == "tool"]
        tool_counts.append(len(tools))
        calls = Counter((s.tool, " ".join(s.args.split())) for s in tools)
        repeated = max(calls.values()) if calls else 0
        streak, best, last = 0, 0, None
        for s in tools:
            streak = streak + 1 if s.tool == last else 1
            last = s.tool
            best = max(best, streak)
        llm_calls = sum(1 for s in members if s.kind == "llm")
        if repeated >= args.repeat or len(tools) >= args.max_steps:
            top = calls.most_common(1)[0][0][0] if calls else None
            trace_limits = sorted({k for s in members for k in s.attributes if LIMIT.search(k)})
            loops.append(
                {
                    "trace": trace_id,
                    "tool_calls": len(tools),
                    "llm_calls": llm_calls,
                    "same_call_repeated": repeated,
                    "tool": top,
                    "longest_streak": best,
                    "limit_recorded": trace_limits,
                    "first_span": tools[0].id if tools else None,
                    "ms": round(durations[trace_id], 1),
                }
            )
    tools_out = {
        "traces_with_tools": sum(1 for n in tool_counts if n),
        "calls_per_trace": percentiles([float(n) for n in tool_counts]),
        "by_tool": dict(Counter(s.tool for s in spans if s.kind == "tool").most_common()),
        "limit_attributes": limits,
        "loops": sorted(loops, key=lambda r: -r["tool_calls"]),
    }

    # Errors and retries.
    retries: list[dict[str, Any]] = []
    failed_traces: list[dict[str, Any]] = []
    for trace_id, members in traces.items():
        siblings: dict[tuple[str | None, str], list[Span]] = {}
        for s in members:
            siblings.setdefault((s.parent, s.name), []).append(s)
        for (_, name), group in siblings.items():
            chain: list[Span] = []
            for s in group:
                if chain and chain[-1].error:
                    chain.append(s)
                else:
                    if len(chain) > 1:
                        retries.append(_chain(trace_id, name, chain))
                    chain = [s]
            if len(chain) > 1:
                retries.append(_chain(trace_id, name, chain))
        marked = [s for s in members for k, v in s.attributes.items() if RETRY_KEYS.search(k) and (number(v) or 0) > 0]
        for s in marked:
            retries.append(
                {"trace": trace_id, "name": s.name, "attempts": None, "recovered": not s.error, "spans": [s.id]}
            )
        roots = [s for s in members if s.parent is None]
        unrecovered = [s for s in members if s.error and not _retried(s, members)]
        if any(r.error for r in roots) or unrecovered:
            failed_traces.append(
                {
                    "trace": trace_id,
                    "root_error": any(r.error for r in roots),
                    "unrecovered": [
                        {"id": s.id, "name": s.name, "message": (s.error or "")[:100]} for s in unrecovered
                    ],
                }
            )
    messages = Counter((s.name, (s.error or "")[:100]) for s in spans if s.error)
    errors_out = {
        "spans_with_error": sum(1 for s in spans if s.error),
        "messages": [{"name": n, "message": m, "spans": c} for (n, m), c in messages.most_common(20)],
        "retries": retries,
        "retried_spans": sum(len(r["spans"]) - 1 for r in retries if r["attempts"]),
        "failed_traces": failed_traces,
    }

    # Untrusted text reaching a tool call.
    flows: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []
    for trace_id, members in traces.items():
        trusted = " ".join(
            flat(first(s.attributes, ROOT_INPUT_KEYS)) + " " + " ".join(flat(v) for v in s.attributes.values())
            for s in members
            if s.parent is None
        )
        sources = [(s, key, value) for s in members for key, value in s.results if value]
        for s, key, value in sources:
            for label, pattern in MARKERS:
                if pattern.search(value):
                    markers.append({"trace": trace_id, "span": s.id, "name": s.name, "attribute": key, "marker": label})
        for sink in members:
            if sink.kind != "tool" or not consequential.search(sink.tool or sink.name) or not sink.args:
                continue
            for s, key, value in sources:
                if s.start > sink.start or s.id == sink.id:
                    continue
                matched = []
                for label, pattern in (("e-mail address", EMAIL), ("URL", URL)):
                    hits = {m.casefold() for m in pattern.findall(sink.args)}
                    if any(h in value.casefold() and h not in trusted.casefold() for h in hits):
                        matched.append(label)
                if shingles(sink.args) & shingles(value):
                    matched.append(f"{SHINGLE} words in a row")
                if matched:
                    flows.append(
                        {
                            "trace": trace_id,
                            "source": {"span": s.id, "name": s.name, "kind": s.kind, "attribute": key},
                            "sink": {"span": sink.id, "name": sink.name, "tool": sink.tool, "attribute": "arguments"},
                            "matched": matched,
                            "marker_in_source": any(p.search(value) for _, p in MARKERS),
                        }
                    )
    for marker in markers:
        marker["reached_a_tool"] = any(
            f["trace"] == marker["trace"] and f["source"]["span"] == marker["span"] for f in flows
        )

    personal_keys = Counter(k for s in spans for k in s.attributes if personal(k))
    return {
        "files": formats,
        "traces": len(traces),
        "spans": len(spans),
        "kinds": kinds_out,
        "latency": {"per_trace": percentiles(list(durations.values())), "by_name": names_out, "slowest": slowest},
        "cost": cost_out,
        "tools": tools_out,
        "errors": errors_out,
        "untrusted": {
            "consequential": args.consequential,
            "flows": flows,
            "markers": markers,
            "consequential_calls": sum(1 for s in spans if s.kind == "tool" and consequential.search(s.tool or s.name)),
        },
        "personal_attributes": [
            {"attribute": k, "spans": n, "kind": personal(k)} for k, n in sorted(personal_keys.items())
        ],
        "confidence": args.confidence,
    }


def _chain(trace_id: str, name: str, chain: list[Span]) -> dict[str, Any]:
    return {
        "trace": trace_id,
        "name": name,
        "attempts": len(chain),
        "recovered": chain[-1].error is None,
        "spans": [s.id for s in chain],
    }


def _retried(span: Span, members: list[Span]) -> bool:
    return any(
        o.parent == span.parent and o.name == span.name and o.start >= span.end for o in members if o is not span
    )


def read_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--prices")
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--consequential", default=CONSEQUENTIAL)
    parser.add_argument("--worst", type=int, default=5)
    parser.add_argument("--confidence", type=float, default=0.95)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = read_args(argv)
    json.dump(review(args), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

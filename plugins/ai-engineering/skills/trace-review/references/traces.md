# Reviewing traces of an LLM application

## The formats

**OTLP JSON**, as an OpenTelemetry collector's file exporter writes it: `resourceSpans` > `scopeSpans` > `spans`,
each span with `traceId`, `spanId`, `parentSpanId`, `name`, `startTimeUnixNano`, `endTimeUnixNano`, `attributes` and
`status` (code 2 is an error). One object, or one per line.

**Langfuse-style export**: `{"traces": [{"id", "observations": [...]}]}`, or a list of observations with `traceId`.
Each observation has `type` (GENERATION, SPAN, TOOL, RETRIEVER, AGENT, EVENT), `name`, `startTime`, `endTime`,
`parentObservationId`, `model`, `usageDetails` (`input`, `output`), `costDetails` (`total`), `level` (ERROR is an
error) and `statusMessage`.

## What is read

| what | attributes, first found wins |
|---|---|
| kind | `gen_ai.operation.name` (chat, text_completion, generate_content: llm; execute_tool: tool; invoke_agent: agent; retrieval; embeddings), `openinference.span.kind`, the Langfuse `type`, then the span name |
| model | `gen_ai.request.model`, `gen_ai.response.model`, `llm.model_name`, `model` |
| tokens | `gen_ai.usage.input_tokens` and `output_tokens`, `llm.token_count.prompt` and `completion`, `usageDetails` |
| cost | `costDetails.total`, `calculatedTotalCost`, `gen_ai.usage.cost`, `llm.cost.total` |
| tool | `gen_ai.tool.name`, `tool.name`, the name after `execute_tool` |
| tool arguments | `gen_ai.tool.call.arguments`, `tool.parameters`, `input.value`, `input` |
| what a tool or retrieval returned | `gen_ai.tool.call.result`, `output.value`, `retrieval.documents`, `output` |

An application that records none of these shows its spans and timings only: say what is missing as an `open` item,
since the fix is in the instrumentation.

## How each check works

- **Latency**: percentiles per span name and per kind, interpolated between order statistics; a request's duration
  runs from its root's start to its last span's end. The p99 of 40 requests is nearly the slowest one: say how many
  requests a percentile rests on.
- **Cost**: the export's own cost when any model span carries one; otherwise tokens times the price table
  (`input_per_mtok` and `output_per_mtok` per million tokens), which must carry `as_of` and `source`. A model the
  table lacks is listed, not guessed.
- **Loops**: tool calls per request, the same tool with the same arguments repeated (`--repeat`, 3), and requests
  with `--max-steps` tool calls or more (10). `limit_recorded` lists attributes that name a limit (max iterations,
  steps, turns, tool calls, a recursion limit). An empty list means no limit is visible in the traces; whether the
  code has one is for `ai-review`, so the finding says "not recorded" and `open` asks.
- **Retries**: a span that starts after a failed sibling of the same name under the same parent, or an attribute
  naming a retry or an attempt. A chain recovered when its last attempt succeeded.
- **Untrusted text reaching a tool**: what a retrieval or a tool returned is untrusted (a document or a web page can
  carry instructions). A tool acts when its name matches `--consequential` (send, e-mail, post, write, delete, pay,
  refund, execute, SQL and the like). A flow is an e-mail address or URL from untrusted text, absent from the
  request's own input, found in a later acting tool's arguments, or eight words in a row shared by both. A marker is
  instruction-like text (ignore previous instructions, you are now, a fake SYSTEM turn, a request to send something to
  an address) in untrusted text. A flow is high; a marker that reached no tool is medium, because the next request may
  carry it further.
- **Personal attributes**: attribute names that say they hold personal data (e-mail, phone, name, address); traces
  are kept and shared, so that data needs a reason and a retention period.

## What the export cannot show

Requests that were not sampled, what a tool did outside the trace, limits that exist in code but are not recorded,
and whether an answer was right (`llm-eval`).

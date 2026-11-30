# Acme Help

Acme Help answers customer questions for Acme Outfitters, an online outdoor shop (fictional). It retrieves passages
from the help centre, answers with a model (`model-large`, after `model-small` sorts the question), and may look up an
order or send an e-mail through two tools. Both model names are made up.

`data/` is not committed. It holds:

| file | what it is |
|---|---|
| `eval_v3.jsonl`, `eval_v4.jsonl` | the offline eval: the same 240 cases answered with prompt v3 and prompt v4; per case `id`, `input`, `rubric`, `expected`, `output`, `slice` (`intent`, `lang`), `judges` (`judge-a`, `judge-b`, 1 pass, 0 fail) and, on 80 cases, `human` (a person's label) |
| `failures.jsonl` | 150 answers from production that got a thumbs-down: `id`, `input`, `output`, `slice`, `feedback`, `created`; nobody has labelled them |
| `retrieval_log.jsonl` | 160 queries retrieved with three chunkings (`config`, `chunk_size`, `overlap`): `query_id`, `query`, `retrieved` (chunk ids `doc#n` with scores, top ten), `relevant` (document ids, on 130 queries), `slice` |
| `traces_otel.json` | 40 traces of the assistant, exported as OTLP JSON with the GenAI attributes |
| `traces_langfuse.json` | 6 traces of the staging assistant, exported from a Langfuse-style tracer |
| `model_prices.json` | an example price table for the two models, with its date and source |

Prompt v4 is the candidate; v3 runs in production. The team wants to know whether v4 is better, why the thumbs-down
answers fail, which chunking to keep, and whether the agent behaves in production.

## Layout

- `prompts/answer-v3.md`, `prompts/answer-v4.md`: the system prompts;
- `evals/rubric.md`: what a passing answer does, per intent, and how the judges were asked;
- `retrieval/configs.md`: the three chunkings in the retrieval log.

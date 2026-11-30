# Measuring and tuning retrieval

## The log

One line per query and configuration:

```json
{"query_id": "q-017", "query": "...", "config": "c512-o64", "chunk_size": 512, "overlap": 64,
 "retrieved": [{"id": "doc-returns-policy#2", "score": 0.83}, ...], "relevant": ["doc-returns-policy"],
 "slice": {"intent": "returns"}}
```

`relevant` may be graded, `{"doc-a": 2, "doc-b": 1}`. A query without `relevant` is counted as unlabelled and not
scored. The configurations are compared on the queries labelled in all of them.

**Documents or chunks.** Relevance is usually labelled per document, while the store returns chunks, and chunk ids
change with the chunking. `--match doc` (and `auto`, when relevant ids have no `#` and retrieved ids do) cuts `#n` off
a chunk id and keeps a document's first chunk only, so ranks are document ranks and configurations with different
chunkings are comparable.

## The metrics

- **hit@k**: the share of queries with any relevant document in the top k. What a single-answer assistant needs.
- **recall@k**: the share of a query's relevant documents in its top k, averaged. What a question needing several
  sources needs.
- **precision@k**: relevant documents in the top k over k. Low by construction when a query has one relevant document.
- **MRR**: one over the rank of the first relevant document (0 when none is retrieved). It rewards putting the answer
  first, which matters when only the first few chunks reach the prompt.
- **nDCG@k**: gain 2^grade - 1 discounted by log2(rank + 1), over the gain of the ideal order. It uses graded labels.

Each mean comes with a percentile bootstrap interval over the queries, 2000 resamples and seed 7 by default. The same
resample serves every configuration, so the interval of a difference is paired: it reads "inside the noise" when it
holds zero. Hit@k also gets the exact McNemar p-value of the queries won and lost.

## Why queries fail, and what to try

| the relevant document is | it points to | try next |
|---|---|---|
| ranked below k but in the list | ranking | a reranker on the top 20 to 50, or a larger k if the prompt has room |
| missing in one configuration, found by another | chunking or the embedding | the chunking that finds it; overlap; hybrid search (keyword plus vector) |
| found by no configuration | the corpus or the labels | add the missing page, or fix the label; no tuning helps |

Fix what no configuration finds first: tuning around a missing page wastes the experiment. Chunks that grow past the
size of an answer dilute it (recall falls as chunks grow); chunks too small lose the context that makes them match.

**Score separation.** The ROC-AUC of the scores of relevant against other retrieved items. Near 0.5 a score threshold
cuts as many good passages as bad; well above it a threshold can keep noise out of the prompt.

## One next experiment

Name one change, the metric and k it is judged on, the effect it must show and the labelled queries that effect
needs (`set_size` gives the queries for a margin). More labelled queries is itself the next experiment when every
difference is inside the noise.

## What this does not cover

Whether better retrieval gives better answers (`llm-eval` on the answers), latency and cost of retrieval
(`trace-review`), and the choice of store or embedding model (`ai-stack`).

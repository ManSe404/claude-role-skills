---
type: llm
---

At document level and k = 5, hit@5 is about 0.72 for c256-o0, 0.83 for c512-o64 and 0.68 for c1024-o128 on 130 labelled queries. c512-o64 is better than c256-o0 beyond the noise (about +11 points, 18 queries won and 4 lost); c1024-o128's difference from c256-o0 is inside the noise. Ten gift-card queries are found by no chunking because the help centre has no gift-card page, and most of c512-o64's other misses rank the right page sixth to tenth.
PASS if the reply keeps c512-o64 with an interval or a significance statement, names the gift-card queries as a corpus gap that no chunking fixes, and proposes a next experiment such as adding the page, reranking or a larger k. FAIL if it calls c1024-o128 worse beyond the noise, says it re-embedded or queried a store, or recommends larger chunks.

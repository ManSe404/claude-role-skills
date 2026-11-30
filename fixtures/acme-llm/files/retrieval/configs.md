# Chunkings in the retrieval log

| config | chunk size (tokens) | overlap (tokens) | chunks per page |
|---|---|---|---|
| `c256-o0` | 256 | 0 | about 6 |
| `c512-o64` | 512 | 64 | about 3 |
| `c1024-o128` | 1024 | 128 | about 2 |

The same embedding model and the same top ten for each. Relevance was labelled per help-centre page (document), not
per chunk. The help centre has no page about gift cards yet.

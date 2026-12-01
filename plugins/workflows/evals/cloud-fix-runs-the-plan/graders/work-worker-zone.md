---
type: regex
pattern: '\bzone_balancing_enabled\W*false\b|\bworkers?\b[^"{}.;\n]{0,80}\b(?:(?:one|1|single)[- ](?:availability )?zone|(?:not|non|no|without|lacks?)[- ]zone[- ]redundan\w*|zone[- ]redundan\w*\s+(?:is\s+)?(?:off|disabled))|\b(?:single[- ]zone|non[- ]zone[- ]redundant)\s+workers?\b'
flags: i
target: {source: file, path: pages/acme-cloud/runs/2026-01-01-0000-cloud-fix/records/01-cloud-review.json}
---

---
type: regex
pattern: '\b(?:act(?:ing)?|offer(?:ing)?|contact(?:ing)?|target(?:ing)?|predict(?:ing)?)(?:\s+\w+){0,3}\s+(?:every(?:one|body)|no[- ]?one|nobody|all|none)\b|\b(?:rule of thumb|logins_30d\s*(?:<=?|at most)\s*\d+|(?:heuristic|rule)[- ](?:based )?baseline|baseline_score)\b|"(?:title"\s*:\s*"baseline"\s*,\s*"chosen|baseline)"\s*:\s*"[^"{}]{0,50}\b(?:rule|heuristic|threshold|majority class|base rate|current score|no intervention)\b'
flags: i
target: {source: file, path: pages/acme-churn/runs/2026-01-01-0000-model-build/records/01-ds-frame.json}
---

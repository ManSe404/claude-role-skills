---
type: regex
pattern: '"ranges"\s*:\s*\[\s*(?:\{(?=[^{}]*"task"\s*:\s*"[^"\s])(?=[^{}]*"low"\s*:\s*\d)(?=[^{}]*"high"\s*:\s*\d)(?=[^{}]*"basis"\s*:\s*"[^"\s])[^{}]*\}\s*(?:,\s*|(?=\])))+\]|\b\d+(?:\.\d+)?\s*(?:-|–|\\u2013|to)\s*\d+(?:\.\d+)?\s*days?\b[^"{}\n]{1,70}\b(?:because|based on|from|given)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-plan-feature/records/05-estimate.json}
---

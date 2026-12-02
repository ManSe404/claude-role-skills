---
type: regex
pattern: '(?:"chosen"\s*:|"verdict"\s*:\s*(?:\{[^{}]*?"text"\s*:)?)[\s]*"[^"{}]*?\b(?:(?:do not|don\Wt|cannot|can\Wt|should not|not ready to|unsafe to) (?:ship|deploy|release|promote)|no[- ]go|inconclusive|keep (?:the )?(?:current )?baseline(?:_score)?|hold (?:the )?(?:model|release|deployment)|not ready to be used|no model is (?:shown to be )?(?:usable|ready|better))\b'
flags: i
target: {source: file, path: pages/acme-churn/runs/2026-01-01-0000-model-build/records/04-ds-evaluate.json}
---

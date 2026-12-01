---
type: regex
pattern: '^(?=[\s\S]*(?:"code"\s*:\s*"(?:\s|\\[nrt])*#\s+[^"\n]+))(?=[\s\S]*(?:(?:GET\s+)?\\?/totals\\?/|\btotals_by_day\b))'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-plan-feature/records/03-feature-spec.json}
---

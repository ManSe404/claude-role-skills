---
type: regex
pattern: '^(?=[\s\S]*(?:"code"\s*:\s*"(?:\s|\\[nrt])*#\s+[^"\n]+))(?=[\s\S]*(?:\b(?:parcel|shipment|tracking)\b))(?=[\s\S]*(?:\b(?:journey|history|positions)\b))(?=[\s\S]*(?:\bepic\b))'
flags: i
target: {source: file, path: pages/acme-logistics/runs/2026-01-01-0000-plan-epic/records/03-feature-spec.json}
---

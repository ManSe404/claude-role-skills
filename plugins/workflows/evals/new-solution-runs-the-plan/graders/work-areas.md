---
type: regex
pattern: '^(?=[\s\S]*(?:\b(?:AI|ai-pattern)\b))(?=[\s\S]*(?:\b(?:data|data-platform)\b))(?=[\s\S]*(?:\b(?:software|arch-style)\b))(?=[\s\S]*(?:\b(?:cloud|hosting)\b))(?=[\s\S]*(?:\bclaims?\b))'
flags: i
target: {source: file, path: pages/acme-solution/runs/2026-01-01-0000-new-solution/records/01-solution-brief.json}
---

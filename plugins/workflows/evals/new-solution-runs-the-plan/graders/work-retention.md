---
type: regex
pattern: '\b(?:seven|7)[- ]years?\b[^"{}.;\n]{0,80}\b(?:record|retain|retention|audit|draft|decision)\w*|\b(?:draft|decision|retain|retention|audit)\w*\b[^"{}.;\n]{0,80}\b(?:seven|7)[- ]years?\b'
flags: i
target: {source: file, path: pages/acme-solution/runs/2026-01-01-0000-new-solution/records/07-solution-blueprint.json}
---

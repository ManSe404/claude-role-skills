---
type: regex
pattern: '\bwave(?:\\?"\s*:|[\s#_-])*\s*\\?"?(?:1|one)\b|\bfirst[- ]wave\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-dependency-upgrade/records/02-upgrade-deps.json}
---

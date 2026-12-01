---
type: regex
pattern: '\brequests\b[^{};\n]{0,55}\b2\.19\.1\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-dependency-upgrade/records/01-dependency-audit.json}
---

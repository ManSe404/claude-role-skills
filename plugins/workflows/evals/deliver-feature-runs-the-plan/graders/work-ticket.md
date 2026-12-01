---
type: regex
pattern: '\btotals-route\b|\bGET\s+\\?/totals\\?/(?:<day>|\{day\}|:day\b)'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-deliver-feature/records/01-implement.json}
---

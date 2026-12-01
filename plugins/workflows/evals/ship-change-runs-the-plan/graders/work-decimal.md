---
type: regex
pattern: '\b(?:decimal[- ]commas?|comma[- ](?:decimals?|separated amounts?)|comma as (?:a |the )?decimal separator|12,50)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-ship-change/records/02-change-review.json}
---

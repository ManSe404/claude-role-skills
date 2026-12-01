---
type: regex
pattern: '\bimporter\.py\W*(?:(?:at\s+)?line|L)?\W*28\b|\bline\W*28\W+(?:(?:of|in|file)\W+)?(?:[\w.-]+[/\\]+)*importer\.py\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-ship-change/records/02-change-review.json}
---

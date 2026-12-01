---
type: regex
pattern: '\borders\.sql\W*(?:(?:at\s+)?line|L)?\W*18\b|\bline\W*18\W+(?:(?:of|in|file)\W+)?(?:[\w.-]+[/\\]+)*orders\.sql\b'
flags: i
target: {source: file, path: pages/acme-pipeline/runs/2026-01-01-0000-data-incident/records/01-pipeline-incident.json}
---

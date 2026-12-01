---
type: regex
pattern: '^(?=[\s\S]*(?:"code"\s*:\s*"(?:\s|\\[nrt])*#\s+[^"\n]+))(?=[\s\S]*(?:\bdocs\\?/(?:architecture|reference|guides|operations)\\?/[\w./-]+\.md\b))'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/03-docs-draft.json}
---

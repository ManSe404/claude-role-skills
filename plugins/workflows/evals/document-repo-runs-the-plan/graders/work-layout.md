---
type: regex
pattern: '^(?=[\s\S]*"code"\s*:\s*"(?:\s|\\[nrt])*---\\n)(?=[\s\S]*\bdocs\\?/product\\?/vision\.md\b)(?=[\s\S]*\bdocs\\?/architecture\\?/components\\?/[\w.-]+\.md\b)'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/03-docs-draft.json}
---

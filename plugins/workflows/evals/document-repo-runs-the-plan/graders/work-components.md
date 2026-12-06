---
type: regex
pattern: '\bdocs\\?/architecture\\?/components\\?/[\w.-]+\.md\b[\s\S]{0,400}?"code"\s*:\s*"(?:[^"\\]|\\.)*?\\n(?:links|veze):(?:\\n|\s)+-\s*\{?\s*(?:to|ka):'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/03-docs-draft.json}
---

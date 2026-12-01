---
type: regex
pattern: '\b(?:move|relocat|renam|rehome)\w*\b[^{};\n]{0,100}\b(?:api|finance-export)\.md\b|\b(?:api|finance-export)\.md\b[^{};\n]{0,70}(?:->|→|\\u2192|\b(?:move|relocat|rename)\w*\b|\bto\b)[^{};\n]{0,60}\bdocs\\?/|\bdocs\\?/(?:api|finance-export)\.md["`\s,|]+["`]?docs\\?/(?:reference|guides|operations)\\?/'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/03-docs-draft.json}
---

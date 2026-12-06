---
type: regex
pattern: '^(?=[\s\S]*"title"\s*:\s*"(?:Document fate|Sudbina dokumenata)")(?=[\s\S]*\bapi\.md\b[^\]]{0,300}?"\W{0,2}(?:keep|move|replace|merge|remove|zadr\w*|premest\w*|zamen\w*|spoj\w*|ukloni\w*)\W{0,2}")(?=[\s\S]*\bfinance-export\.md\b[^\]]{0,300}?"\W{0,2}(?:keep|move|replace|merge|remove|zadr\w*|premest\w*|zamen\w*|spoj\w*|ukloni\w*)\W{0,2}")'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/03-docs-draft.json}
---

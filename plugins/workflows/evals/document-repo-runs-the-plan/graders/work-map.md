---
type: regex
pattern: '"(?:entry_points|components)"\s*:\s*\[\s*(?:\{|")|\b(?:CSV\b[^"{}.;\n]{0,95}\bSQLite|(?:read[- ]only|order[- ]intake) (?:HTTP )?API)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-document-repo/records/01-codebase-map.json}
---

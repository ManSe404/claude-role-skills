---
type: regex
pattern: '\b(?:decimal[- ]commas?|comma[- ]decimals?|commas?\b[^"{}.;\n]{0,32}\bdecimal (?:separator|mark)s?|18846,00)\b'
flags: i
target: {source: file, path: pages/acme-pipeline/runs/2026-01-01-0000-data-incident/records/01-pipeline-incident.json}
---

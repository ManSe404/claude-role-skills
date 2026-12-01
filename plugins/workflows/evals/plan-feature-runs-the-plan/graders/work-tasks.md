---
type: regex
pattern: '^(?=[\s\S]*(?:\b(?:each|every|per(?:[- ]task)?)\b[^"{}.;\n]{0,60}\b(?:one|single|1) (?:PR|pull request)\b|\b(?:one|single|1) (?:PR|pull request)\b[^"{}.;\n]{0,35}\b(?:per|each)\b|\b(?:PR|pull request)[- ]sized\b|\b(?:merge|land)\w* (?:on (?:its|their) own|independently)\b))(?=[\s\S]*(?:\\?"items\\?"\s*:\s*\[\s*(?:\\n\s*)?\{|"work_items"\s*:\s*"[^"]*work-items\.json\b))'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-plan-feature/records/04-ticket-split.json}
---

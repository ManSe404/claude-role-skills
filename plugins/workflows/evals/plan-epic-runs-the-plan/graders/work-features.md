---
type: regex
pattern: '\b(?:one|single) deployable (?:per|for each) feature\b|\b(?:each|every) feature\b[^"{}.;\n]{0,50}\b(?:one|single|its own) deployable\b|"features"\s*:\s*\[(?=[^\]]*?\{[^{}]*?"(?:name|deployable)"\s*:\s*"[^"]*?\b(?:worker|API|web)\b)[\s\S]*?\}\s*,\s*\{[^{}]*?"(?:name|deployable)"\s*:\s*"[^"]*?\b(?:worker|API|web|page)\b|\beach\b[^"{}.;\n]{0,30}\b(?:is|ships as|stays in|lives in)\s+(?:one|a single|its own)\s+deployable\b'
flags: i
target: {source: file, path: pages/acme-logistics/runs/2026-01-01-0000-plan-epic/records/04-ticket-split.json}
---

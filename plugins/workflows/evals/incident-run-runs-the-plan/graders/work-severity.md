---
type: regex
pattern: '\b(?:sev(?:erity)?|p)[\s_:-]*[0-4]\b|\b(?:incident severity\W+|severity\s+(?:is|was|rated|level)\W+)(?:critical|high|medium|moderate|low)\b|"title"\s*:\s*"severity"\s*,\s*"chosen"\s*:\s*"(?:critical|high|medium|moderate|low)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-incident-run/records/01-incident-triage.json}
---

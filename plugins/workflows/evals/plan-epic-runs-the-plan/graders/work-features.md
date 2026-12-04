---
type: regex
pattern: '"split_check"\s*:\s*\{(?=[^{}]*"ok"\s*:\s*true)(?=[^{}]*"mode"\s*:\s*"epic")(?=[^{}]*"features"\s*:\s*(?:[2-9]|[1-9]\d+)\b)[^{}]*\}'
flags: i
target: {source: file, path: pages/acme-logistics/runs/2026-01-01-0000-plan-epic/records/04-ticket-split.json}
---

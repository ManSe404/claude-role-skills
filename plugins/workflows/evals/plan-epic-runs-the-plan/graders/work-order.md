---
type: regex
pattern: '(?:\bAPI\b[^"{};\n]{0,30}\bhistory\b|\bhistory\b[^"{};\n]{0,30}\bAPI\b)[^{};\n]{0,90}\b(?:before|precedes?|first|unblocks?)\b[^{};]{0,80}(?:\b(?:web|page|UI|front[- ]?end)\b)|(?:\b(?:web|page|UI|front[- ]?end)\b)[^{};]{0,100}\b(?:after|depends?[- _]on|reads?|consumes?|waits? for)\b[^{};]{0,80}(?:\bAPI\b[^"{};\n]{0,30}\bhistory\b|\bhistory\b[^"{};\n]{0,30}\bAPI\b)|\{[^{}]*counter-journey[^{}]*"after"\s*:\s*\[[^\]]*history-route|"from"\s*:\s*"acme-web"\s*,\s*"to"\s*:\s*"Acme\.Api\"'
flags: i
target: {source: file, path: pages/acme-logistics/runs/2026-01-01-0000-plan-epic/records/04-ticket-split.json}
---

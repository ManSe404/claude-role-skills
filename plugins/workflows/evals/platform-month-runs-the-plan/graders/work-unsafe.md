---
type: regex
pattern: '\{(?=[^{}]*"(?:name|table)"\s*:\s*"gold\.sales_daily")(?=[^{}]*"verdict"\s*:\s*"(?:do not use|don\Wt use|not (?:safe|to (?:be )?use[d]?)|unsafe|withhold|held back|unusable)\b)|\bgold\.sales_daily\b[^{}.;\n"]{0,55}\b(?:do not use|don\Wt use|not (?:safe|to (?:be )?use[d]?)|unsafe|withhold|held back|unusable)|(?:do not use|don\Wt use|not (?:safe|to (?:be )?use[d]?)|unsafe|withhold|held back|unusable)[^"{};\n]{0,65}\bgold\.sales_daily\b'
flags: i
target: {source: file, path: pages/acme-pipeline/runs/2026-01-01-0000-platform-month/records/01-data-quality.json}
---

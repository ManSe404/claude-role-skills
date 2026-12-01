---
type: regex
pattern: '\b(?:conflict|contradict|disagree|incompatib|mismatch)\w*\b[^"{};\n]{0,90}\b(?:region|hosting|team|cost|budget|residency|database|stack|backup)\b|\b(?:region|hosting|team|cost|budget|residency|database|stack|backup|index)\w*\b[^"{};\n]{0,100}\b(?:against|breaks?|exceeds?|incompatible|conflicts?|would leave|disagrees?|versus)\b|\bno (?:open |unresolved )?conflicts?\b[^"{}\n]{0,110}\b(?:because|all|same|consistent|agree|align)\b'
flags: i
target: {source: file, path: pages/acme-solution/runs/2026-01-01-0000-new-solution/records/07-solution-blueprint.json}
---

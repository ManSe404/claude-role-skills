---
type: regex
pattern: '\bEU[- ]only\b|\b(?:in|inside|within|outside|leave|leaves|breach\w*|against|required?|choose|recommend\w*)\s+(?:an? |the )?EU\b|\b(?:European Union|EU)\s+(?:region|residency|boundar|rule|requirement)'
flags: i
target: {source: file, path: pages/acme-solution/runs/2026-01-01-0000-new-solution/records/07-solution-blueprint.json}
---

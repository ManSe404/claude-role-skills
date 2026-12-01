---
type: regex
pattern: '"criteria"\s*:\s*\[\s*(?:\{(?=[^{}]*"criterion"\s*:\s*"[^"\s])(?=[^{}]*"test"\s*:\s*"[^"\s])[^{}]*\}\s*(?:,\s*|(?=\])))+\]|\b(?:each|every) (?:acceptance )?criteri(?:on|a)\b[^"{}.;\n]{0,50}\b(?:has|names?|maps? to|covered by|paired with)\b[^"{}.;\n]{0,20}\btest\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-plan-feature/records/03-feature-spec.json}
---

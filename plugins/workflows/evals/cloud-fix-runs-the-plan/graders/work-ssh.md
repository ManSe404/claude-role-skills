---
type: regex
pattern: '\b(?:ssh|tcp(?:\\?/|[ -])22|port\s+22|22(?:\\?/|[ -])tcp)\b[^{}.;\n]{0,80}(?:\b(?:any(?:one|where| (?:source|address|IP|host)\w*)|(?:to|from)\s+(?:any|all)|all (?:sources|addresses|IPs)|internet|world|unrestricted|0\.0\.0\.0\\?/0)\b|(?:from|source(?:_address_prefix)?)\W*\*)|\b(?:world|internet|public|unrestricted|any (?:source|address)|0\.0\.0\.0\\?/0)\b[^{}.;\n]{0,60}\bssh\b'
flags: i
target: {source: file, path: pages/acme-cloud/runs/2026-01-01-0000-cloud-fix/records/01-cloud-review.json}
---

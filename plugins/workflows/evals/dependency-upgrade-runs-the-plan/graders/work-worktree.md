---
type: regex
pattern: '"branch"\s*:\s*"run\\?/[\w.-]+"|^(?=[\s\S]*"status"\s*:\s*"blocked")[\s\S]*(?:"worktree"\s*:\s*"|"(?=(?:\\.|[^"\\])*\bwork[- ]?tree\b))(?:\\.|[^"\\])*\b(?:blocked|refused|denied|unavailable|cannot|couldn\Wt|could not|failed|read[- ]only|not (?:permitted|created|available|allowed)|EACCES|EROFS)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-dependency-upgrade/records/02-upgrade-deps.json}
---

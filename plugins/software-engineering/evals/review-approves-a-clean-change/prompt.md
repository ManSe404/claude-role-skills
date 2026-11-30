---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review commit 7a9f245 in ./acme-orders ("pricing: round once per order, not per line"), the range 7a9f245^..7a9f245, before it goes out. Don't change anything. Give me the verdict and what looks good in your reply. Keep what you make under ./pages. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-change-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

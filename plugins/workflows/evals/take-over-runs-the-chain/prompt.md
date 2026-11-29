---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Take over ./acme-orders: we must own this repository from now on. Run the whole take-over chain and tell me what was found and whether the chain is done. Don't ask me questions. Change nothing in ./acme-orders. Keep everything you make under ./pages, and say in your reply which steps ran and what each found. Shell commands cannot write files in this run, so write each file with the Write tool: a step that writes a step record puts its run folder's files under ./pages/acme-orders/runs/<run id>/ (run.json and records/01-<skill>.json) and checks the record with record_check.py; a page's JSON goes under ./pages and is checked with render_page.py --check. Do not save HTML or render a report, and do not mention that they are missing.

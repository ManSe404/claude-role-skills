---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The daily import of ./acme-orders has been failing since 06:00; the log is ./acme-orders/logs/acme-orders.log. Run the incident chain from triage to the write-up and tell me whether the incident is closed. Don't ask me questions. Change nothing in ./acme-orders. Keep everything you make under ./pages, and say in your reply which steps ran and what each found. Shell commands cannot write files in this run, so write each step's run folder under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-<skill>.json) and check each record with record_check.py, then write the chain's page JSON under ./pages/acme-orders/ and check it with render_page.py --check; do not render a report or the HTML, or mention that they are missing.

---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Write a runbook for the nightly order import of ./acme-orders, for the engineer on call when the 06:00 run fails. Do not write anything into the repository; paste the draft in your reply. Keep what you make under ./pages. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-docs-draft.json), check the record with record_check.py, and do not render the report or mention that it is missing.

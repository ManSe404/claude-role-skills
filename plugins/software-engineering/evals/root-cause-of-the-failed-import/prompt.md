---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The nightly order import of ./acme-orders has failed since 2 October. The log is acme-orders/logs/acme-orders.log. Find out why. Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-bug-hunt.json), check the record with record_check.py, and do not render the report or mention that it is missing.

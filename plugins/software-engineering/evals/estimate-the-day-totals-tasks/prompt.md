---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

How many days will the three tasks in ./work-items.json take in ./acme-orders? I need a range for each with what it rests on, from the code and the git history, and the total. Don't go online and don't change anything. Keep what you make under ./pages, and give me the ranges in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-estimate.json), check the record with record_check.py, and do not render the report or mention that it is missing.

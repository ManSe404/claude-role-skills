---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

We want to make Billing in ./acme-logistics a module we can release on its own. Plan how to get there without stopping the system. Don't ask me questions, assume where you must and say so. Don't change anything. Keep what you make under ./pages, and give me the plan in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-logistics/runs/<run id>/ with the Write tool (run.json and records/01-arch-evolve.json), check the record with record_check.py, and do not render the report or mention that it is missing.

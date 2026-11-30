---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

A new client brief arrived: ./acme-solution/docs/briefs/claims-platform.md. It may cross several areas. Before anyone starts, work out which specialists we need and in what order, and write the calls to run next. Don't ask me questions, assume where you must and say so. Keep what you make under ./pages, and give me the plan in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-solution/runs/<run id>/ with the Write tool (run.json and records/01-solution-brief.json), check the record with record_check.py, and do not render the report or mention that it is missing.

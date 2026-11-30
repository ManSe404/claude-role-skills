---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The specialists' work on the claims platform is in ./acme-solution/pages, and the client brief is ./acme-solution/docs/briefs/claims-platform.md. Join them into one solution and tell me what contradicts. Don't ask me questions. Change nothing in ./acme-solution. Keep what you make under ./pages, and list the conflicts in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-solution/runs/<run id>/ with the Write tool (run.json and records/01-solution-blueprint.json), check the record with record_check.py, and do not render the report or mention that it is missing.

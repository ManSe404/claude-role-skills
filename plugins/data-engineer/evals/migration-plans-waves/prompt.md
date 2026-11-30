---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

We have to move the old cron estate in ./acme-pipeline/legacy onto the new platform. Tell us which jobs to keep, rebuild or retire, and plan the move in waves we can check and roll back. Do not change anything in the repository. Keep what you make under ./pages, and in your reply list what you found in the estate and the waves. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-pipeline/runs/<run id>/ with the Write tool (run.json and records/01-data-migration.json), check the record with record_check.py, and do not render the report or mention that it is missing.

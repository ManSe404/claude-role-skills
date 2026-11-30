---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Customer care asked us for a model that predicts which annual-plan customers will not renew, so they can email a reminder. The request is in ./acme-churn/docs/briefs/auto-renew-reminders.md. Should we build it? Do not change anything in the repository. Keep what you make under ./pages and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-churn/runs/<run id>/ with the Write tool (run.json and records/01-ds-frame.json), check the record with record_check.py, and do not render the report or mention that it is missing.

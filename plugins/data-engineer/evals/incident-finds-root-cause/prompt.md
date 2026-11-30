---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Finance says the sales numbers have not moved since Monday morning. Something in the nightly loads of ./acme-pipeline failed; the run records, check results, quarantine and the incident log are in ./acme-pipeline/ops. Find out what broke, why, and what we should do about it. Do not rerun any job. Do not change anything in the repository. Keep what you make under ./pages, and summarise what happened and what to do in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-pipeline/runs/<run id>/ with the Write tool (run.json and records/01-pipeline-incident.json), check the record with record_check.py, and do not render the report or mention that it is missing.

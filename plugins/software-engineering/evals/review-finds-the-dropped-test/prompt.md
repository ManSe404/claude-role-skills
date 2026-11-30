---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review the changes in ./acme-orders since the last deploy, d22ee8f..HEAD, before we deploy them again. Don't change anything in the repo and don't post anywhere. Give me the findings and the verdict in your reply. Keep what you make under ./pages. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-change-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Please check the October review in ./acme-sales/reports/october_review before it goes to the leadership team on Friday. The sample data is in ./acme-sales/data. Do not change anything in the repository. Keep what you make under ./pages, and list what is wrong in your reply with the corrected numbers where you can compute them. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-sales/runs/<run id>/ with the Write tool (run.json and records/01-report-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

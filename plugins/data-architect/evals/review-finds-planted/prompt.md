---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review the data platform in ./acme-data before we hand it over; sample exports are in ./acme-data/data. Don't change anything. Keep what you make under ./pages, and list the findings in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-data/runs/<run id>/ with the Write tool (run.json and records/01-data-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

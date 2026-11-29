---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review the cloud infrastructure in ./acme-cloud-aws before we take it over. The festival platform that will run on it must survive the loss of one availability zone (./acme-cloud-aws/docs/briefs/festival-platform.md). Do not change anything. Do not log in to anything. Do not ask me questions, assume where you must and say so. Keep what you make under ./pages, and list the findings in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-cloud-aws/runs/<run id>/ with the Write tool (run.json and records/01-cloud-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

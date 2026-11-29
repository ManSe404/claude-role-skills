---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review the AI solution in ./acme-assist before we hand it over to the client; it was built for ./acme-assist/docs/briefs/support-v2.md. Don't change anything. Keep what you make under ./pages, and list the findings in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-assist/runs/<run id>/ with the Write tool (run.json and records/01-ai-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

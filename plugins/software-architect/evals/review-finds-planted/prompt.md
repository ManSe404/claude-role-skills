---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Review the design of parcel booking v2 in ./acme-design before we approve it. Don't change anything. Keep what you make under ./pages, and list the findings in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-design/runs/<run id>/ with the Write tool (run.json and records/01-arch-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

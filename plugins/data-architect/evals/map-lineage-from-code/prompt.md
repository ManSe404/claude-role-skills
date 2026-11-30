---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

I just inherited the data platform in ./acme-data and nobody can explain it to me. Map it: where the data comes from, which layers it goes through, who reads it, and where personal data ends up. Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-data/runs/<run id>/ with the Write tool (run.json and records/01-data-map.json), check the record with record_check.py, and do not render the report or mention that it is missing.

---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Draw the architecture of the prototype in ./acme-assist as an interactive page I can show the client, with how a customer question moves through it. Keep what you make under ./pages and tell me how to open it. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-assist/runs/<run id>/ with the Write tool (run.json and records/01-ai-architecture.json), check the record with record_check.py, and do not render the report or mention that it is missing.

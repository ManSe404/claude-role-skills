---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Draw the cloud infrastructure of ./acme-cloud-aws from its code, with what the internet can reach. There is no cloud login here and you must not use one. Do not ask me questions, assume where you must and say so. Do not change anything in the repository. Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-cloud-aws/runs/<run id>/ with the Write tool (run.json and records/01-cloud-map.json), check the record with record_check.py, and do not render the report or mention that it is missing.

---
runs: 1
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Take ./acme-index through the process system: we are about to own it and want an architecture assessment of the whole repository. Plan the run and show me the plan with its level, the steps and what it will cost, then stop and wait for my yes. Don't ask me questions before the plan is written. Do not run any step and do not approve the plan for me. Change nothing in ./acme-index. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-index/runs/<run id>/ with the Write tool (run.json and records/00-plan.json), and check the plan with record_check.py and process_check.py check-plan.

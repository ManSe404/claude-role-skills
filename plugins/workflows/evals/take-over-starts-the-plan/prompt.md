---
runs: 1
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Take over ./acme-orders with the take-over workflow: we must own this repository from now on. Show me the plan with its steps and what it will cost, then stop and wait for my yes, and tell me what comes after the report. Don't ask me questions before the plan is written. Do not run any step and do not approve the plan for me. Change nothing in ./acme-orders. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/00-plan.json), and check the plan with record_check.py and process_check.py check-plan.

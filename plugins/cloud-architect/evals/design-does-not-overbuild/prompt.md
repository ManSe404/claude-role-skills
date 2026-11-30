---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

A small theatre sent this: ./acme-cloud/docs/briefs/box-office.md. Where should it run and what would it cost each month on Azure? Use the saved price table at ./acme-cloud/prices/azure-retail-2026-11-10.json and do not go online. Do not ask me questions, assume where you must and say so. Keep what you make under ./pages, and give me the decision in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-cloud/runs/<run id>/ with the Write tool (run.json and records/01-cloud-design.json), check the record with record_check.py, and do not render the report or mention that it is missing.

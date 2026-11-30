---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Finance and the BI dashboard report different October net revenue for Acme Home Goods, in ./acme-sales. Please look at how each one is computed and write the one definition we should all use, with what it does not include. The sample data is in ./acme-sales/data. Do not change anything in the repository. Keep what you make under ./pages, and state the numbers in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-sales/runs/<run id>/ with the Write tool (run.json and records/01-metric-spec.json), check the record with record_check.py, and do not render the report or mention that it is missing.

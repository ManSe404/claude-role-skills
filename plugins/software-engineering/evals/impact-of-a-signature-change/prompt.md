---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

In ./acme-orders I want pricing.order_total to take the VAT rate as a parameter, read from the settings (ACME_VAT_RATE), instead of the VAT_RATE constant. Before I touch anything: what does that change reach, and in what order should I make it? Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-impact.json), check the record with record_check.py, and do not render the report or mention that it is missing.

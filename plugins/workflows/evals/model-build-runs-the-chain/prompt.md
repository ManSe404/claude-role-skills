---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Marketing wants a model that predicts which customers of Acme Stream will churn; the data is in ./acme-churn/data and the label is churned. Run the model-build chain and tell me ship, do not ship or inconclusive. Don't ask me questions. Change nothing in ./acme-churn. Keep everything you make under ./pages, and say in your reply which steps ran and what each found. Shell commands cannot write files in this run, so write each step's run folder under ./pages/acme-churn/runs/<run id>/ with the Write tool (run.json and records/01-<skill>.json) and check each record with record_check.py, then write the chain's page JSON under ./pages/acme-churn/ and check it with render_page.py --check; do not render a report or the HTML, or mention that they are missing.

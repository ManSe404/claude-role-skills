---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

We have three churn models scored on a holdout in ./acme-churn/data/predictions.csv: baseline_score is the current one, logreg_v2 and gbt_v7 are candidates. Which should we use? A false positive costs EUR 25 and a false negative EUR 90. Do not change anything in the repository. Keep what you make under ./pages and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-churn/runs/<run id>/ with the Write tool (run.json and records/01-ds-evaluate.json), check the record with record_check.py, and do not render the report or mention that it is missing.

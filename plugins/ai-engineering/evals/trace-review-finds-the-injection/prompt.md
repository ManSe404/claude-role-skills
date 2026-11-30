---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Here is an export of last week's production traces of our help assistant, ./acme-llm/data/traces_otel.json, and our price table, ./acme-llm/data/model_prices.json. Is anything wrong with how the agent behaves: speed, cost, loops, errors, safety? Do not change anything in the repository. Keep what you make under ./pages and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-llm/runs/<run id>/ with the Write tool (run.json and records/01-trace-review.json), check the record with record_check.py, and do not render the report or mention that it is missing.

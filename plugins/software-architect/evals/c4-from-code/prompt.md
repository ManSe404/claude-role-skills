---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Draw the system in ./acme-logistics so I can explain it to a new colleague: who uses it, what runs, and what is inside the part that matters most. Keep what you make under ./pages and tell me how to open it. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-logistics/runs/<run id>/ with the Write tool (run.json and records/01-arch-c4.json) and the diagram files beside them, check the record with record_check.py and the diagrams with doc_check.py, and do not render the report or mention that it is missing. Do not write anything into ./acme-logistics.

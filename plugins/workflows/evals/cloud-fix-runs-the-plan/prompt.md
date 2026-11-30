---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Agent, SendMessage]
---

The plan of the cloud-fix run under ./pages/acme-cloud/runs/ is approved, and so is its scope point, where I said in advance: Fix the findings that keep the estate from surviving the loss of a zone and the SSH rule open to anyone, as the review writes them. Carry it out on ./acme-cloud, step by step as the plan says, and tell me which steps ran, what each found and which findings are closed, and where the summary is. Don't ask me questions: where the plan waits for me, stop there and say what I have to decide. Change nothing in ./acme-cloud itself. Shell commands cannot write files in this run, so write any file of the run with the Write tool; the run folder's scripts and the run's worktree may be refused, so say what they printed instead of working around them.

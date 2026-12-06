# Data analyst

For data analysts. The skills write the one definition of a metric, explain why a number changed in effects that add up exactly, account for the whole gap between two numbers, and check a report's counting before it goes out. Install it as `data-analyst@claude-role-skills`; the skills are called as `/data-analyst:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [metric-spec](../../../plugins/data-analyst/skills/metric-spec/SKILL.md) | two teams or reports show different numbers for what should be one metric | where it is defined today, how far those definitions differ on sample data, step by step, and one definition: grain, filters, formula, window, currency, owner, what it leaves out |
| [number-moved](../../../plugins/data-analyst/skills/number-moved/SKILL.md) | a reported number changed between two periods and someone asks why | checks that the data did not fake the change, then volume, mix and rate effects that add up exactly, ranked, with what is left unexplained and what the data cannot show |
| [number-reconcile](../../../plugins/data-analyst/skills/number-reconcile/SKILL.md) | two numbers that should agree do not | the whole gap accounted for row by row (only in one, filters, duplicates, time zones, timing, rounding), adding up exactly, or the exact amount left unexplained |
| [report-review](../../../plugins/data-analyst/skills/report-review/SKILL.md) | before a report with its SQL or notebook goes out | the counting checked against its data: double counting, wrong denominators, dropped rows, partial periods, averages of averages, small samples, a Simpson's reversal, misleading charts, each with file:line and the corrected number |

Every skill of the pack writes a step record, not a page ([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md)):
what the table above lists is its section, with the errors in `findings`, the choices (each field of a definition,
the segment kept) in `decisions` and what the data cannot settle in `open`. In a process the skill adds its record to
the run. Run alone, it hands back the record and `summary.md`. A requested report is Markdown, with HTML on request.
`metric-spec` runs at the feature level because one definition every report reads is a contract. `number-moved`,
`number-reconcile` and `report-review` each address one number, one gap or one report at the task level
([ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md), [ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md);
[record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)). No process template uses them yet.

These skills do the repeated jobs that need the counting done by a script and a report someone can trust; general
questions, exploring a table and dashboards are left to the Anthropic `data` plugin. Sums are exact and read-only: a
personal value never reaches the output.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#data-analyst).
- [roadmap/data-analyst.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-analyst.md): the plan of the pack.

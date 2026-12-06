# AI engineer

For AI engineers who run an LLM feature. The skills read an evaluation from files of cases and outputs so a gain inside the noise is called noise and a lenient judge is caught, name the kinds of failure in failed outputs with counts and examples, score a retrieval log per chunking with the queries that fail and the next experiment, and review exported traces for latency, cost, tool loops, errors and untrusted text reaching a tool call. Install it as `ai-engineering@claude-role-skills`; the skills are called as `/ai-engineering:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [llm-eval](../../../plugins/ai-engineering/skills/llm-eval/SKILL.md) | a prompt, model or feature change must be judged from files of eval cases and outputs | each run's pass rate with a Wilson interval, per slice (a slice too small is named, not ranked); which verdict decided (the harness's field, the judge that agrees best with people, all judges, an exact match); each pair of judges and each judge against people's labels (kappa, false passes); the cases fixed and broken against the baseline, the paired difference with an Agresti-Min interval and an exact McNemar p-value, per slice with Holm's correction; how many cases a margin or a difference needs; a judge prompt drafted from the rubric when one is missing, never run |
| [error-analysis](../../../plugins/ai-engineering/skills/error-analysis/SKILL.md) | outputs failed an eval or got bad feedback, and the question is why | a seeded, proportionally stratified sample read and coded in plain words (open coding) until a batch adds no code, the codes grouped into categories a fix could remove (axial coding), and each category's count, share with interval, estimate for the whole file, examples by id and line, the signals a script can see (refusal, cut off, no citation, wrong language, repeated answer), slices and co-occurrence, with the fix it points to |
| [retrieval-tune](../../../plugins/ai-engineering/skills/retrieval-tune/SKILL.md) | the retrieval of a RAG system must be measured or tuned from a log of queries and retrieved ids | recall@k, hit@k, precision@k, nDCG@k and MRR per configuration with seeded bootstrap intervals, matched as documents when relevance is labelled per document; the paired difference to the baseline that calls noise noise; the failing queries split into ranked below k, not retrieved, and found by no configuration (a corpus or label gap); the metrics per chunk size and overlap; score separation; the next experiment with its size |
| [trace-review](../../../plugins/ai-engineering/skills/trace-review/SKILL.md) | exported traces of an LLM application or agent are at hand as files (OTLP JSON or a Langfuse-style export) | latency per span name and kind and per request with the slowest requests; tokens and cost per request from the export or a dated price table, per model; tool loops and whether any attribute records a limit; error rates with intervals, retry chains and failed requests; text a retrieval or a tool returned that reaches a later tool that acts, and injection markers, each at its trace and span; attributes that keep personal data |

Every skill of the pack is born on the step record ([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md)):
what the table lists is its section (`decision` for `llm-eval` and `retrieval-tune`, `review` for `error-analysis`
and `trace-review`), with the problems in `findings`, the choices in `decisions` and what is still open in `open`. In
a process the skill adds its record to the run. Run alone, it hands back the record and `summary.md`. A requested
report is Markdown, with HTML on request. The work is feature-level because it feeds a decision about one LLM feature
([ADR 0011](../../adr/0011-two-axes-family-and-level.md), [ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md);
[record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)). No process template uses them yet;
the report's AI section counts their records when an architecture run holds one.

Each skill reads files only: none calls a model, a judge, a vector store, a tracing service or the application, and
each runs its guard with `personal`, because eval cases, logs and traces carry what customers wrote. The scripts print
ids, counts and rates; `failure_codes.py sample` prints the rows the coding needs, cut short, and
`retrieval_eval.py --show-failing` the few queries no configuration finds. The statistics reuse `model_stats.py` of
the data-scientist pack and are checked in the tests against values worked out by hand. The fictional fixture is
`acme-llm`, a shop's help assistant with an eval of two prompts, thumbs-down answers, a retrieval log over three
chunkings and two trace exports, each with planted problems.

Where a request goes instead: comparing trained predictive models from predictions is `ds-evaluate`; the code of an
LLM solution (untrusted text reaching actions, loops without limits in code, no evals) is `ai-review`; choosing a
model, a store or a tracer is `ai-stack`; a live outage is `incident-triage`.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#ai-engineering).
- The pack was named in the [ai-architect plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md)
  and the [architect packs plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md)
  as the place for evals, error analysis, retrieval tuning and trace review; it was not planned in more detail.

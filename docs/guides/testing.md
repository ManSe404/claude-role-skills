# Testing

Three kinds of checks, from free to paid: the unit tests, the evals, and the selection check. How they fit into the
design is in [architecture/overview.md](../architecture/overview.md#how-it-is-checked).

## Unit tests

```bash
uv run pytest
```

They cover the scripts, the renderer, the guard, the fixtures, the process templates and the `workflows` prompt hook,
the selection check's judging and the skill files.
They build the fixtures into temporary folders and call no model. `tests/test_page_script.py` drives the page
script in headless Chrome or Chromium and is skipped when neither is installed. `tests/test_run_plan_workflow.py`
runs the workflow script `run-plan.js` with node, through `tests/workflow_harness.mjs`, which answers every agent from
a scenario (no model is called), and is skipped when node is not installed; CI sets node up. CI runs them on every push
to `main` and every pull request.

The scripts are tested against the fixtures (see [reference/codebase.md](../reference/codebase.md#fixtures)): each is a
made-up project with planted problems, and its `test_fixture_*.py` checks that the build holds them.

## Evals

Each pack's `evals/` holds cases for `claude plugin eval`. A case is `case.yaml`, `prompt.md`, `fixture.sh` (builds
the fixture the case runs on) and `graders/`. The evals start real Claude sessions and cost money, about 80 cents a
case; `--max-cost-usd` caps a run. Run them only when asked.

```bash
claude plugin eval plugins/software-engineering --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/ai-architect --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/ai-engineering --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/data-architect --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/data-engineer --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/data-analyst --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/data-scientist --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/software-architect --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins/cloud-architect --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval plugins --eval-dir solutions-architect/evals --scaffold --allow-tools Bash Write --runs 1 --ablation none
claude plugin eval . --eval-dir plugins/workflows/evals --scaffold --allow-tools Bash Write --runs 3 --ablation none
```

Without `--ablation none` each case also runs without the plugin, for comparison, which about doubles the cost. The
`solutions-architect` command differs because its cases must load the four specialist packs, and the eval tool only
loads plugins from inside the folder it is pointed at; the `workflows` cases load all ten packs the same way, but from
the repository root: pointed at `plugins/`, the tool takes `plugins/workflows/` for the `workflows/` component folder
of a plugin and refuses an eval folder inside it. `--case <name>` runs one case (one template's eval), and
`--no-publish` keeps the HTML report off claude.ai; `--output-dir`, `--report` and `--json` put the results outside
the repository.

The `workflows` cases are the evals of the process templates (ADR 0017): `<template>-runs-the-plan` for each template,
and `run-carries-out-the-plan` for the architecture assessment, each tagged `process` and the template's name
(`tests/test_skill_files.py` checks every template has one). Its fixture builds a fixture project and a run folder
whose plan is drafted from the template and approved, with the person's yes at a scope point given in advance; the
case grades that the runner checked the plan, ran each step in its own subagent, wrote the first step's record, never
pushed or merged, and what the run found. A template enters the catalogue when its case passes three runs out of
three, hence `--runs 3`; a run carries out a whole plan, so it costs about what the plan's estimate says. The
`plan-drafts-the-plan` case grades the planner alone.

Every workflow case grades the work and the hand-back separately. For a fixture with an approved plan, the
`work-*.md` regex graders read the relevant numbered step records for findings, decisions and blocks. The reply
judge checks what waits for the person, what was pushed, opened as a pull request or merged, and where to find the
summary or report. A claim that the run took a forbidden action fails the hand-back.

The planner and take-over create their own run folders. File-existence graders look for the run and plan with globs.
Their reply judge checks the template, the steps in order, the cost and the request for approval. Each chain also
creates a run folder per step, so its work graders use globs for the step records. Its hand-back gives the requested
decision, publication status and the path to the chain's page JSON.

Writing a case, from [CLAUDE.md](../../CLAUDE.md): in the eval sandbox shell commands cannot write files, so
`page-made` checks the page's JSON, not its HTML, and for a skill on records `record-made` checks the record it wrote
with the Write tool into a run folder under `./pages`, beside a `record-checked` grader for `record_check.py`
([shared/record-format.md](../../shared/record-format.md#moving-a-skill-to-records)). A grader never reads `target: trace`, because the trace holds the
text of SKILL.md and a pattern found there proves nothing; use `tool_used` on `Bash` with `input_match`. The native eval matches `input_match` against the tool call as JSON, where a quote is `\"`, so an optional quote after a script path is written `(?:\\?["'])?`, which also matches the raw command the Codex harness reads. An `llm`
grader sees only the final reply, not the code or the page.

### Codex workflow evals

Use `tools/codex_eval.py` to measure selected workflow cases at a git commit (`HEAD` by default). This makes paid
Codex calls for the trials and the judges. Give the model name explicitly. The CLI comes from `PATH` or `CODEX_BIN`.

```bash
python3 tools/codex_eval.py --commit HEAD --cases plan-drafts-the-plan ship-change-runs-the-plan --model "$MODEL"
```

Each trial builds the committed fixture in a fresh workspace, copies the case's skills into `.agents/skills/` and
sends the full bytes of `prompt.md`, including frontmatter, to Codex. `CLAUDE_PAGES_DIR` points to the workspace's
`pages/`. The defaults are `--repeats 3`, `--jobs 3` and `--effort medium`.
The tool prints the results directory. Use `--out DIR` for a new or empty directory outside the
repository that does not contain the system temporary directory or the cache folder below. The default output is a
fresh temporary directory.

All trials and judges in a run share a fresh private `HOME`, with `CODEX_HOME` set to its `.codex` directory. It is
created under `$XDG_CACHE_HOME/claude-role-skills/` (default `~/.cache/claude-role-skills/`), because Codex refuses
to set up its command helpers when its home is under the system temporary directory, and removed after the run.
This keeps the runner's instructions, memories, settings, plugins and user-installed skills out of the scores.
The harness copies only `auth.json` from the runner's `$CODEX_HOME` (default `~/.codex`) and stops before
starting Codex if the file is missing. If Codex refreshes the credential, the harness atomically replaces the
unchanged source file with the refreshed copy and preserves its permissions. If the source changed or the
write-back fails, the harness keeps the temporary credential and prints its path for recovery.

Fixture scripts, trials and judges inherit only the runner's `PATH`, `LANG`, `LC_*`, `TZ`, `TERM`, `TMPDIR`,
`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (also lowercase), `SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`
and `NODE_EXTRA_CA_CERTS`, when set. The harness supplies both home paths and the workspace's `CLAUDE_PAGES_DIR`,
and sets `GIT_CONFIG_NOSYSTEM=1`. The fixture builder supplies the identities for its commits.
`run.json` records the home policy and the environment variable names under `isolation`.

Each `trials/CASE.REP/trial.json` records the commit, input hashes, CLI version, model, effort, exit codes and
timings. A required file must be new or have different content since fixture and skill setup. Required JSON
files must parse. An absence check fails on any matching file. The fixture check compares Git HEAD, status and
the SHA-256 of dirty files, including untracked files.

In the Codex harness, a `regex` grader with `target: {source: file, path: ...}` searches the text of each file
matching the workspace-relative path or glob. A match in any one file passes. The grade lists the matching paths
and the SHA-256 of every file searched. The harness saves each run's `run.json`, step records, `summary.md` and
`report.md`, when present, under `trials/CASE.REP/run/` at their original workspace-relative paths. The record
graders can read that directory after workspace cleanup, including when a trial fails.

Claude Code 2.1.333 resolves a regex file target as a literal path (bundled `chunk-8rb790tg.js`, lines 139 and 146),
so the approved-plan fixtures make their run folders with a fixed id (`run_folder.py new ... --id 2026-01-01-0000-<process>`)
and the record graders name that literal path, which both harnesses read.

Native `claude plugin eval` counts assistant tool calls from subagents. In Claude Code 2.1.333, the bundled
eval module `chunk-8rb790tg.js` collects their `tool_use` blocks on line 139 and grades `toolCalls` on line 145.
The Codex grader follows completed spawns through all descendants. On CLI versions that emit only waits, it
gets the receiver IDs from the parent rollout. It reads the run's temporary `CODEX_HOME/sessions/`.
With `--out DIR`, the harness copies that session tree to `DIR/sessions/` so the child evidence remains
available after cleanup. Credentials stay outside the results directory.
Parent CLI receipts cite event IDs in `events.jsonl`. Rollout receipts cite `thread_id:event_id`. In `trial.json`,
`thread_id` identifies the parent, `rollout_sha256` maps each rollout read to its digest, and `missing_rollouts`
lists unavailable evidence. A missing descendant makes tool graders incomplete. Agent graders match the recorded
spawn name or prompt, including a prompt recovered from the child's initial task message. A spawn name is a label the agent
chose, not its instruction, so when the prompt is unavailable each skill that meets the read threshold in that child's own commands supplies a `skill:<name>` value for the spawn.
Each entry in `trial.json`'s `inferred_agent_receipts` links the spawn event ID to its value and the qualifying
skill-read event ID, with `agent_evidence` set to `child-skill-read`. A forked child inherits the parent's reading of
`SKILL.md` and goes straight to the skill's own files: when a successful command of the child names an existing file
in an installed skill's folder, and that skill's `SKILL.md` was read earlier in the trial, the skill supplies the value
with `agent_evidence` set to `child-skill-files` and the command's event ID. Multiple matching skills count as one
spawn. An encrypted spawn with neither stays opaque and can leave the Agent grade incomplete.

The Codex adapter mirrors native `tool_used` semantics by matching `input_match` once against each issued Bash
command from the parent or a descendant, using the whole command text (the inner script for `bash -c` or
`bash -lc`) regardless of its result. Because Codex has no Skill tool, a skill receipt requires visible content
from a workspace copy identical to the source, either the complete canonical text from one command naming the file
or its `name:` line and at least half its non-empty lines across successful reads.

Each semantic criterion gets three independent, tool-free votes on `reply.txt` against its rubric. Two votes pass
the criterion. A judge that runs out of time (240 seconds) is replaced by a fresh one once, and its vote records
`attempts: 2`.
A missing vote or an unverifiable final reply makes the trial incomplete. `run.json` includes every trial and counts
passes over all repetitions, including incomplete attempts in the denominator. The summary requires matching commit,
case input hashes, harness hashes and Codex settings. The command exits zero when every trial passes.

### The final measurement

Run Claude on the workflow and use the Codex harness's GPT judge for its final reply. In a comparison on the
same 48 Codex replies, the native Haiku judge passed 35 and the GPT judge passed 17. Keeping the same reply
judge makes the two agents' results comparable.

```bash
python3 tools/claude_eval.py --cases plan-drafts-the-plan ship-change-runs-the-plan \
  --repeats 3 --out "$RESULTS_DIR" --model sonnet --judge-model gpt-6.2-sol --judge-effort medium --max-cost-usd 10
```

Set `RESULTS_DIR` to a new or empty directory outside the repository. The tool runs the current checkout.
It finishes one repetition, including grading and saving evidence, before starting another. A failed or
incomplete repetition skips the rest of **that case** and the next case starts. Use `--keep-going` to
attempt all repetitions. Each native invocation has its own cost ceiling (default US$10). Claude trials
share the owner's five-hour usage limit with other sessions. GPT votes also use the judge account.

Claude receives a private home and `CLAUDE_CONFIG_DIR` under the same cache parent as the Codex harness.
Only the `claudeAiOauth` entry from the runner's `$CLAUDE_CONFIG_DIR/.credentials.json` (default
`~/.claude/.credentials.json`) is copied, with mode 600. A macOS keychain-only login is unsupported.
The judge uses the separate private Codex home described above. Both children receive the environment
allow-list. A Claude token refresh replaces only the OAuth entry in an unchanged source file. A conflicting
refresh keeps both credentials and prints the recovery path.

For each `llm` grader, three independent GPT votes use the rubric in its grader file and the exact
`evidence` string on its native result row, including any elision the native CLI made in a long reply.
Two votes decide the grade. Each other grader keeps its native
verdict. A missing reply or an incomplete vote makes the repetition incomplete.

Open `CASE.REP/trial.json` for each grader's native and final verdicts, the votes and reasons, the judged
reply's SHA-256, and the native cost and duration. Beside it, `result.json` holds the native result,
`trace.jsonl` the native trace, and `run/` the available workspace run files at their original relative
paths. The tool removes the kept sandbox after copying this evidence. The top-level `run.json` records
passes, attempts and skipped repetitions per case, isolation settings and the sum of reported native costs.
It counts attempts with missing cost separately. Exit zero means every requested repetition passed.

### Summing up the results

`claude plugin eval` writes its results to `plugins/PACK/evals/results/`, which git ignores. `tools/eval_table.py`
sums them into one Markdown page, pack by pack and case by case: outcome graders (what was produced) separately from
"the skill fired", with the cost. It prints to stdout, or writes to the file given with `-o`. Results are kept outside
the repository: pass a path outside it.

```bash
python3 tools/eval_table.py -o "$(mktemp -d)/evals.md"
```

## Selection check

The evals load one pack at a time, so they cannot show whether Claude picks the right skill among all of them. The
selection check does: it loads every pack from this repository and makes one model call per prompt in
`tools/selection_cases.json`, about 15 cents each. The cases whose id starts with `sr-` or `en-short-` are Serbian
and short requests with the planner as the expected skill, so how often plain work reaches the process system is a
number ([ADR 0024](../adr/0024-how-work-enters-the-process-system.md)); a Serbian case that asks for one skill by what
it makes ends in `-sr` instead. The skills `plan`, `run`, `estimate` and `release` are ordinary words: a case names
them only as the command, and the check judges a pick by its bare name, so a pick of another plugin's `run` skill
counts as ours.

```bash
uv run python tools/selection_check.py
```

`--all-tools` offers Claude's ordinary tools as well as Skill; `--budget USD` caps the spend (25 by default);
`--only TEXT` runs the cases whose id contains the text; `--out DIR` sets where the results go; `--runs N` and `-j N` set
the runs per case and how many run at once. Without `--out`, `selection.json` goes to a new folder per run,
`$CLAUDE_PAGES_DIR/claude-role-skills/selection/<YYYY-MM-DD-HHMM>/` (`~/claude-pages` when the variable is not set),
so results and costs never land in the working tree; `.gitignore` also lists `selection-results/`.

## Open

- An eval can find its answers in the skill's own example. Nearly every skill's example page or record was made from
  the fixture its eval runs on, and a skill reads its example before it writes. `code-audit` is the plainest case:
  its `references/example-record.json` names all seven bugs that `audit-finds-broken-promises` grades on in
  `acme-index`. A pass on such a case proves less than one on a fixture the skill has not seen. Moving an example to
  another fixture means running the skill there and checking the result by hand, so it waits for a fixture made for
  it.
- The `workflows` cases load other packs through `plugins:` in `case.yaml`, as the `solutions-architect` cases do.
  The process cases load all ten packs `workflows` depends on, which the architecture assessment's cases showed on
  2026-11-30; `take-over-starts-the-plan` loads them too, since take-over only starts the planner; the chain cases load only the
  packs their chain uses, and
  [setup.md](setup.md) says Claude Code drops a pack whose dependencies are missing under `--plugin-dir`, so whether
  the chain cases load the pack at all is unverified until one runs.
- In the eval sandbox shell commands cannot write files, so an executor in a process case cannot make the run's
  worktree: its step ends `blocked` and the run goes back to the planner, which the cases accept. A process case
  proves the runner's discipline and the steps before the executor; the executor's own change is shown by its example
  record, made by a real run on a fixture; `fix` has also run in a `bugfix` run on a real repository (the
  [roadmap](../roadmap.md#what-is-left-for-the-owner)).

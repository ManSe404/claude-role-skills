# Data model

There is no database. The data this repository defines is a handful of file formats, each defined once, as a schema
where one exists, with its prose beside it and a check that holds files to it. Where each file lives on a machine is
in [architecture/data.md](../architecture/data.md).

| Shape | Defined in | Described in | Checked by | Written by | Read by |
|---|---|---|---|---|---|
| Page JSON | `shared/page-schema.json` (JSON Schema, Draft 2020-12, unknown fields refused) and `shared/page-archetypes.json` (what a page of each archetype must and should hold) | [shared/page-format.md](../../shared/page-format.md) | `render_page.py --check` | Claude, in every skill | `render_page.py`, `chain_status.py`, `solution-blueprint`'s `join_facts.py` (the `facts`) |
| Step record | `shared/record-schema.json`, its root; a section's stats and blocks are referenced from `page-schema.json` | [shared/record-format.md](../../shared/record-format.md) | `record_check.py`, again by `run_folder.py add` | no skill yet (phase 2) | `run_folder.py status`, `chain_status.py --run`, `report.py`, the planned runner |
| Plan | `shared/record-schema.json`, `$defs/plan` | the same | `record_check.py --kind plan` | the planned planner | `report.py`, the planned runner |
| `run.json` | `shared/record-schema.json`, `$defs/run`; its profile settings are referenced from `profile-schema.json` | the same | `record_check.py --kind run` | `run_folder.py` (`new`, `add`, `close`) | `run_folder.py`, `gates.py --profile-json`, `report.py`, the folder index (`render_page.py --index`), the planned runner |
| `gates.json` | `shared/gates.py`: each gate's consecutive failures | the docstring of `shared/gates.py` | none; an unreadable file stops `gates.py` with exit 2 | `gates.py run --run FOLDER` | `gates.py`, `report.py` (gate results, a gate at its limit, a gate result another record contradicts) |
| Report templates | `shared/report-templates.json`: `bases` (per family), `levels`, `chapters` (per archetype), `skills` (each skill's archetype), `legend` | [shared/record-format.md](../../shared/record-format.md#the-report), [design/page-design.md](../design/page-design.md#the-report-of-a-run) | `tests/test_report.py` (every base opens with the problem and closes with the records; `skills` agrees with every `SKILL.md`) | the maintainer | `report.py` |
| Repository profile | `shared/profile-schema.json` (unknown keys refused) | `shared/profile-default.toml` (a comment per field), [guides/setup.md](../guides/setup.md#writing-a-profile) | `profile.py --check` | the person | `profile.py`, `worktree.py` (the target branch), `gates.py` (the gate commands) |
| Document templates | `shared/templates/*.md`: headings in order, with `{sr: ...}`, `{optional}` and `{title}` | [guides/development.md](../guides/development.md#changing-a-template-of-the-repository-standard) | `doc_check.py` | the maintainer | `doc_check.py`, the skills that draft an ADR, a postmortem or a docs set |
| Cloud provider file | `shared/cloud/PROVIDER.json`: resource types, placement, exposure rules, review checks, price endpoints | `shared/cloud/PROVIDER.md` | the tests that run the cloud scripts on the cloud fixtures | the maintainer | `cloud_inventory.py`, `cloud_prices.py` |
| Selection cases | `tools/selection_cases.json`: `id`, `prompt`, `expect` (the skills that are a right answer; empty when none should fire) | the docstring of `tools/selection_check.py` | `tests/test_selection_check.py` | the maintainer | `tools/selection_check.py` |
| Marketplace and pack manifests | Claude Code's plugin format: `.claude-plugin/marketplace.json`, `plugins/PACK/.claude-plugin/plugin.json` | [architecture/building-blocks.md](../architecture/building-blocks.md) | `claude plugin validate .`; `tests/test_skill_files.py` checks names, versions and that each description names every skill | the maintainer | Claude Code |
| Skill frontmatter | Claude Code's skill format, narrowed by the rules in [CLAUDE.md](../../CLAUDE.md) | [CLAUDE.md](../../CLAUDE.md#rules-for-a-skill) | `tests/test_skill_files.py` | the maintainer | Claude Code |
| Eval case | `claude plugin eval`'s `case.yaml` (`schema_version: "1.1"`), `prompt.md`, `fixture.sh`, `graders/` | [guides/testing.md](../guides/testing.md#evals) | `tests/test_skill_files.py` | the maintainer | `claude plugin eval` |

A change to a shape changes its schema, its prose, its examples and its check in one commit; a field of the profile
needs an ADR first ([guides/development.md](../guides/development.md#changing-the-repository-profile)).

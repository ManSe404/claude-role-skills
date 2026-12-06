# claude-role-skills: containers

## Question

Which parts make up the repository, how does a pack reach Claude Code, how do the shared files reach each skill, and
which folders outside the repository do they write?

## Diagram

```mermaid
flowchart LR
  usr_person["Person using Claude Code"]
  usr_maintainer["Maintainer"]
  ext_claude_code["Claude Code<br/>CLI or desktop app"]
  subgraph repo["claude-role-skills repository, git"]
    svc_marketplace[".claude-plugin/marketplace.json<br/>JSON, one entry per pack"]
    subgraph pack["plugins/PACK/, one per role, installed on its own"]
      svc_manifest[".claude-plugin/plugin.json<br/>name, version, dependencies"]
      svc_skill["skills/SKILL/<br/>SKILL.md, scripts/, references/, assets/fonts/"]
      job_evals["evals/CASE/<br/>case.yaml, prompt.md, fixture.sh, graders/"]
      st_processes["processes/NAME.toml<br/>TOML, workflows only"]
      svc_hooks["hooks/hooks.json<br/>Stop in software-engineering and workflows, UserPromptSubmit in workflows"]
      job_run_plan["workflows/run-plan.js<br/>Claude Code workflow script, workflows only"]
    end
    st_shared["shared/<br/>renderer, guard, scripts, schemas, templates, cloud/"]
    job_sync["tools/sync_shared.py<br/>Python"]
    job_tools["tools/selection_check.py, eval_table.py<br/>Python"]
    st_fixtures["fixtures/acme-*/<br/>build_fixture.py"]
    job_checks["tests/ and CI<br/>make: ruff, mypy, pytest"]
    st_roles["roles/<br/>CLAUDE.md starters"]
  end
  subgraph outside["The person's machine, outside every repository"]
    st_pages[("Pages folder<br/>CLAUDE_PAGES_DIR")]
    st_runs[("Run folder<br/>CLAUDE_PAGES_DIR/REPO/runs/")]
    st_worktrees[("Run worktrees<br/>CLAUDE_WORKTREES_DIR")]
    st_config[("Process configuration<br/>CLAUDE_PROCESS_DIR")]
    ext_mission_control["Mission Control<br/>local checker of missions"]
  end
  usr_person -->|"asks, terminal or app"| ext_claude_code
  ext_claude_code -->|"adds the marketplace, git"| svc_marketplace
  svc_marketplace -->|"lists the packs, JSON"| svc_manifest
  svc_manifest -->|"installs the folder as it is in git"| svc_skill
  ext_claude_code -->|"picks by description, loads the body and hooks, runs scripts"| svc_skill
  svc_skill -->|"writes pages and notes, files"| st_pages
  svc_skill -->|"skills on records write their step record, JSON"| st_runs
  svc_skill -->|"plan and run write the plan, summary, Markdown report and any requested HTML"| st_runs
  ext_claude_code -->|"runs on Stop or on a prompt, python3"| svc_hooks
  svc_hooks -->|"workflows Stop reads status and checks the summary"| st_runs
  ext_claude_code -->|"runs in the background, one agent per step"| job_run_plan
  job_run_plan -->|"its agents run the run skill's scripts, python3"| st_runs
  st_shared -.->|"mission_from_plan.py writes mission.toml, TOML"| st_runs
  ext_mission_control -.->|"runs the mission's checks once the run has ended, bash"| st_runs
  st_processes -->|"read by, files"| job_sync
  st_shared -->|"read by, files"| job_sync
  job_sync -->|"copies into every skill that names a file"| svc_skill
  st_shared -.->|"profile.py reads, TOML"| st_config
  st_shared -.->|"worktree.py creates and removes, git"| st_worktrees
  svc_skill -.->|"an executor (fix, implement, write-tests) changes and commits on run/RUN-ID, git"| st_worktrees
  st_shared -.->|"run_folder.py and gates.py write, JSON"| st_runs
  st_fixtures -->|"fixture.sh builds the project, git"| job_evals
  job_checks -->|"tests, pytest"| st_shared
  job_checks -->|"builds and tests, pytest"| st_fixtures
  job_tools -->|"loads every pack, claude CLI"| ext_claude_code
  usr_maintainer -->|"runs make check, shell"| job_checks
  usr_person -.->|"copies into a project"| st_roles
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
  class svc_marketplace,svc_manifest,svc_skill,job_evals,st_shared,job_sync,job_tools,st_fixtures,job_checks,st_roles,st_pages,svc_hooks shipped
  class st_config,st_worktrees,st_runs,st_processes,job_run_plan,ext_mission_control partial
```

## Notes

- Every box inside the repository is a folder or a file in it; Claude Code and the folders outside are on the
  person's machine.
- The three stores of the process system are partial: `shared/profile.py`, `shared/worktree.py`, `shared/run_folder.py`
  and `shared/gates.py` exist and are tested; the planner and the runner (`plan`, `run` in `workflows`) write the plan
  and the summary into the run folder, and the skills moved to records (the ten steps of the architecture
  assessment, the five of the model build, the seven of the data-engineer pack and the rest of the AI, data,
  software, cloud and solutions architect packs so far) write their step record there
  ([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)), and the executor skills, `fix`, `implement`,
  `write-tests`, `write-docs`, `upgrade-deps` and `iac-change`, change the repository only in a run's worktree, on its branch
  ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
  The process templates (fourteen) are copied into the `plan` and `run` skills by the sync; the prompt hook ships with the `workflows` plugin
  ([ADR 0024](../adr/0024-how-work-enters-the-process-system.md)).
- Two more ways carry out the same plan ([guides/running-a-process.md](../guides/running-a-process.md)): the workflow
  script `run-plan.js`, which Claude Code runs in the background, and a Mission Control mission that
  `mission_from_plan.py` writes into the run folder and Mission Control checks once the run has ended. Both are
  partial: each has run on real runs, but way 2 leaves each step's tokens at 0 and a mission cannot watch a run while
  it works, because Mission Control checks a commit once, so the mission's arrows are dotted.
- What each part does is in [architecture/building-blocks.md](../architecture/building-blocks.md); the people and
  outside systems are in the [context view](context.md).

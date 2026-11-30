# The process model

## Question

How do processes move down the levels, from a decision at one level to the plans of the next, and how does one run go
from the task to the report?

## Diagram

Built, and partial until the templates pass their evals: the planner, the run folder, the runner, the gates and the
report renderer exist, with fourteen process templates: the architecture assessment, the platform month, the model
build, the new solution, plan an epic, plan a feature, document a repository, ship a change, the bug fix, the incident
run, deliver a feature, the dependency upgrade, the cloud fix and the data incident; the steps of all fourteen write
records ([flow-skill-run.md](flow-skill-run.md)), the six executor skills write on the run's branch (`fix` a bug's fix
in the bug fix and the incident run, `implement` a task ticket in deliver a feature, `upgrade-deps` one upgrade wave in
the dependency upgrade, `write-docs` the documents a step drafted in document a repository, plan a feature and plan an
epic, `iac-change` infrastructure code in the cloud fix, and `write-tests` the first tests of a test-gap record, run
alone), and the `workflows` pack also runs fixed chains
([flow-workflow-chain.md](flow-workflow-chain.md)). The words are defined in the
[glossary](../product/glossary.md); the decisions are ADRs 0010 to 0026 in [adr/](../adr/).

### Levels and families

A process is one family at one level. Every level has the same skeleton; a decision at one level, once approved,
becomes the children of the level below. Code changes only at the task level. Research brings a missing fact to a
decision at any level.

```mermaid
flowchart TB
  subgraph ARCH["Architecture"]
    job_arch_assess["Assessment<br/>services, development, security, data, cloud, AI"] -->|"findings"| job_arch_decide["Decision and plan<br/>ADR, then epics"]
    job_arch_decide -->|"the decision"| job_arch_docs["Documentation<br/>architecture, C4, ADR"]
  end
  subgraph EPIC["Epic"]
    job_epic_assess["Assessment<br/>risks, dependencies"] -->|"findings"| job_epic_decide["Decision and plan<br/>approach, then features"]
    job_epic_decide -->|"the decision"| job_epic_docs["Documentation<br/>a line in the roadmap"]
  end
  subgraph FEAT["Feature"]
    job_feat_assess["Assessment<br/>impact"] -->|"findings"| job_feat_decide["Decision and plan<br/>design, then tasks"]
    job_feat_decide -->|"the decision"| job_feat_docs["Documentation<br/>the feature's file"]
  end
  subgraph TASK["Task"]
    job_task_assess["Assessment<br/>bug-hunt, test-gap"] -->|"findings"| job_task_decide["Decision and plan<br/>steps of the change"]
    job_task_decide -->|"the approved steps"| job_task_change["Execution<br/>run branch, then pull request"]
    job_task_change -->|"the change"| job_task_docs["Documentation<br/>docs kept true, changelog"]
  end
  job_research["Research, a side track<br/>data analysis, spike, proof of concept"]
  job_arch_decide -->|"approved plan: epics"| job_epic_assess
  job_epic_decide -->|"approved plan: features"| job_feat_assess
  job_feat_decide -->|"approved plan: tasks"| job_task_assess
  job_research -.->|"a missing fact"| job_arch_decide
  job_research -.->|"a missing fact"| job_epic_decide
  job_research -.->|"a missing fact"| job_feat_decide
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
  class job_arch_assess,job_arch_decide,job_arch_docs,job_epic_assess,job_epic_decide,job_epic_docs,job_feat_assess,job_feat_decide,job_feat_docs,job_task_assess,job_task_decide,job_task_change,job_task_docs,job_research partial
```

### One run

The planner proposes, the person approves, the runner starts each step in its own subagent, the steps write records,
the gates decide, and a script renders the report from the records. The runner reads only the records. Every
participant exists; the boxes mark levels where the scope can include work beyond the available templates. The [process table](../roadmap.md#the-process-templates) lists the qualified templates.

```mermaid
sequenceDiagram
  actor P as Person
  participant PL as Planner
  participant RF as Run folder
  participant R as Runner
  participant S as Analysis skills
  participant X as Executor skills (six, built)
  participant G as Gates
  participant RP as Report renderer

  P->>PL: the task
  PL->>PL: classify the level by the rules, pick a template, note deviations
  PL->>RF: plan record
  PL-->>P: the plan: process, level and the rule that set it, steps, why
  P->>RF: approve the plan (run_folder.py approve)
  R->>RF: read the approved plan
  loop each analysis step, in its own subagent
    R->>S: the skill, its input, the records it reads
    S->>RF: step record (facts, findings, verdict, next)
  end
  opt something unplanned
    R-->>PL: a blocked step or gate goes back to the planner
    PL-->>P: a new plan or a change of scope waits for approval
  end
  opt a task that changes code
    R->>X: the step, the records it reads and the run's worktree
    X->>G: gates.py on the unchanged base
    X->>X: the regression test, the smallest change, a commit on run/<run-id>
    X->>G: gates.py, the profile's commands
    G-->>X: red: back to the change, at most three rounds, then blocked and taken back
    X->>RF: step record with the work: branch, commit, files, tests, the pull request it wrote
    R->>G: the gates again, then change-review's verdict
    P->>RF: approve the merge (run_folder.py approve --point merge)
    R->>R: push run/<run-id> and open the pull request (work.publish)
    R->>RF: the pull request's address in the executor's record (run_folder.py published)
  end
  RP->>RF: read the run's records
  RP-->>P: one report: Markdown, HTML, a line in the person's notes
  P->>P: merge the pull request (task level)
```

## Notes

The steps of one run in words, with the ADR behind each, are in
[architecture/runtime.md](../architecture/runtime.md#a-run-of-the-process-system).

The Runner above is any of the three ways of carrying out the plan: the `run` skill in the session, the workflow
script `/workflows:run-plan`, which stops at each approval and continues when run again, or either of them under a
Mission Control mission, whose checks, run outside the session, decide that the run is done
([guides/running-a-process.md](../guides/running-a-process.md)).

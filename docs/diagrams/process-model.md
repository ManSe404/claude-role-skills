# The process model

How processes are organised and how one run goes. Planned: today the `workflows` pack runs fixed chains of analysis
skills ([workflow-chain.md](workflow-chain.md)) and each skill writes its own page ([skill-run.md](skill-run.md)).
The words are defined in the [glossary](../product/glossary.md); the decisions are ADRs 0010 to 0024 in
[adr/](../adr/).

## Levels and families

A process is one family at one level. Every level has the same skeleton; a decision at one level, once approved,
becomes the children of the level below. Code changes only at the task level. Research brings a missing fact to a
decision at any level.

```mermaid
flowchart TB
  subgraph ARCH["Architecture"]
    A1["Assessment<br/>services, development, security, data, cloud, AI"] --> A2["Decision and plan<br/>ADR, then epics"]
    A2 --> A4["Documentation<br/>architecture, C4, ADR"]
  end
  subgraph EPIC["Epic"]
    E1["Assessment<br/>risks, dependencies"] --> E2["Decision and plan<br/>approach, then features"]
    E2 --> E4["Documentation<br/>a line in the roadmap"]
  end
  subgraph FEAT["Feature"]
    F1["Assessment<br/>impact"] --> F2["Decision and plan<br/>design, then tasks"]
    F2 --> F4["Documentation<br/>the feature's file"]
  end
  subgraph TASK["Task"]
    T1["Assessment<br/>bug-hunt, test-gap"] --> T2["Decision and plan<br/>steps of the change"]
    T2 --> T3["Execution<br/>run branch, then pull request"]
    T3 --> T4["Documentation<br/>docs kept true, changelog"]
  end
  R["Research, a side track<br/>data analysis, spike, proof of concept"]
  A2 -->|"approved plan: epics"| E1
  E2 -->|"approved plan: features"| F1
  F2 -->|"approved plan: tasks"| T1
  R -.->|"a missing fact"| A2
  R -.->|"a missing fact"| E2
  R -.->|"a missing fact"| F2
```

## One run

The planner proposes, the person approves, the steps write records, the gates decide, and a script renders the
report from the records. Every participant marked "planned" does not exist yet.

```mermaid
sequenceDiagram
  actor P as Person
  participant PL as Planner (planned)
  participant RF as Run folder (planned)
  participant S as Analysis skills
  participant X as Executor skills (planned)
  participant G as Gates
  participant RP as Report renderer (planned)

  P->>PL: the task
  PL->>PL: classify the level by the rules, pick a template, note deviations
  PL->>RF: plan record
  PL-->>P: the plan: process, level and the rule that set it, steps, why
  P->>PL: approve the plan
  loop each analysis step
    S->>RF: step record (facts, findings, verdict, next)
  end
  opt something unplanned
    PL->>RF: an inserted analysis step, recorded with its reason
    PL-->>P: a change of scope waits for approval
  end
  opt task level
    X->>X: change code on the run's branch, in a worktree
    X->>G: make lint typecheck test, then change-review
    G-->>X: red: back to the change, at most three rounds, then stop and ask
    X->>RF: step record with the work: branch, commit, files, tests
  end
  RP->>RF: read the run's records
  RP-->>P: one report: Markdown, HTML, a line in the person's notes
  P->>P: merge the pull request (task level)
```

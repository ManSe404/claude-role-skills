# A skill run

## Question

What does a skill hand back, when does it render a report, and where does the guard hook act?

## Diagram

```mermaid
sequenceDiagram
  actor U as Person
  participant CC as Claude Code
  participant R as Process runner
  participant G as scripts/guard.py (hook)
  participant S as the skill's scripts
  participant RF as scripts/run_folder.py
  participant RP as scripts/report.py
  participant P as Run folder

  U->>CC: a request, or /PACK:SKILL
  CC->>CC: pick the skill by its description and when_to_use, load SKILL.md, register its hooks
  loop every tool call in the turn that invoked the skill
    CC->>G: PreToolUse (Skill, Read, Write, Edit, Bash, WebFetch, WebSearch, ...)
    G-->>CC: nothing, ask the person, or deny
    CC->>S: python3 scripts/NAME.py ...
    S-->>CC: JSON on stdout: the counts
    opt skills with the personal guard
      CC->>G: PostToolUse (Bash, Read)
      G-->>CC: the output with e-mail addresses, IBANs and JMBGs removed
    end
  end
  alt standalone skill
    CC->>RF: new REPO SKILL --level L --git REPO
    RF->>P: run.json with the repository's commit
  else process step
    R->>CC: run folder and step number
  end
  CC->>P: records/NN-SKILL.json, checked with record_check.py
  CC->>RF: add FOLDER RECORD.json
  alt standalone skill
    CC->>P: Write summary.md
    CC->>RF: close FOLDER --status done
    opt person requested a report
      CC->>RP: FOLDER --summary FOLDER/summary.md
      RP->>P: report.md, and report.html by level or request
    end
    CC-->>U: verdict, first action, record and summary paths, and any requested report path
  else process step
    CC-->>R: record path
  end
  U->>CC: next message: the guard steps aside, normal permissions apply
```

## Notes

The guard runs on every tool call during the turn that invoked the skill. The data skills (guard called with
`personal`) also pass Bash and Read output through the guard after the call; an executor's guard runs in `executor`
mode, which lets a change through only in the run's worktree. The steps in words are in
[architecture/runtime.md](../architecture/runtime.md#a-skill-run-today). Every skill of the ten role packs runs this
way ([shared/record-format.md](../../shared/record-format.md#moving-a-skill-to-records)); in a process the runner
makes the run folder, and the step only writes and adds its record. The three chains left still end in a page, drawn by
`render_page.py` into the pages folder ([flow-workflow-chain.md](flow-workflow-chain.md)).

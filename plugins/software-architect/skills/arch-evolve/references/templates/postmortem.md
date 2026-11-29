# {{Service}}: {{what failed, in a few words}} {title}

<!-- guide: Blameless: roles, never names. Every statement carries its source; a guess is marked as one. The file is docs/operations/postmortems/YYYY-MM-DD-<title>.md and is never edited after it is written. -->

## Incident

| Service | Severity | Started | Ended | Duration | Status |
|---|---|---|---|---|---|
| {{Service}} | {{Severity}} | {{YYYY-MM-DD HH:MM}} | {{YYYY-MM-DD HH:MM}} | {{Duration}} | {{resolved, monitoring}} |

## Problem and approach {sr: Problem i pristup}

<!-- guide: What went wrong for whom, in two sentences, and how this document was made (from which records, what it could not see). -->
{{Problem and approach}}

## What happened {sr: Šta se desilo}

<!-- guide: The timeline from the last change before the first error to the resolution; a gap nobody can source is written as a gap. -->
| Time | Event | Source |
|---|---|---|
| {{HH:MM}} | {{Event}} | {{log line, page, commit, a person's statement marked as such}} |

## Impact {sr: Uticaj}

<!-- guide: Who was affected, how many, for how long, and what they could not do. Counts, never personal values. -->
{{Impact}}

## Cause {sr: Uzrok}

### Root cause {sr: Korenski uzrok}

<!-- guide: One sentence with its evidence, taken from the bug-hunt record; without it, say so and name the call to run. -->
{{Root cause}}

### Contributing factors {sr: Doprinoseći faktori}

| Factor | Evidence | Fact or guess |
|---|---|---|
| {{What let the cause reach production or stay there}} | {{Evidence}} | {{fact, guess}} |

### Why chain {sr: Lanac „zašto“}

<!-- guide: From the symptom down; stop at the first link that would be a guess and say what evidence would extend it. -->
| Why | Answer | Evidence | Fact or guess |
|---|---|---|---|
| {{Why}} | {{Answer}} | {{Evidence}} | {{fact, guess}} |

## How we fixed it {sr: Kako smo otklonili}

### Workaround {sr: Privremeno rešenje}

{{What stopped the damage, when, and who (as a role)}}

### Lasting change {sr: Trajna izmena}

<!-- guide: The pull request, the commit and the tests that keep the cause from coming back. -->
{{Pull request, commit, tests}}

### What helped and what slowed us {sr: Šta je pomoglo, a šta usporilo}

- {{What helped}}
- {{What slowed us}}

## What we changed so it does not recur {sr: Šta smo promenili da se ne ponovi}

<!-- guide: Actions are tracker items, decisions are ADRs. Each action ties to a factor and has the check that shows it is done. -->
| Action | Factor | Owner (role) | Check | Tracker or ADR |
|---|---|---|---|---|
| {{Action}} | {{Factor}} | {{Role}} | {{Check}} | {{Link}} |

## The same weakness elsewhere {sr: Isto slabo mesto drugde}

<!-- guide: Other places in the code or the platform with the same pattern, each with where it is and whether it is fixed. "None found" with what was searched is a valid answer. -->
- {{Place}}: {{status}}

## Records {sr: Zapisi}

<!-- guide: Every record, page, log and commit this document was made from. -->
- {{Record}}

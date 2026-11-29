# What a postmortem must hold

The document has the nine sections of the repository standard, in this order, started from
`doc_check.py --skeleton postmortem --lang LANG` and finished when `doc_check.py FILE --template postmortem`
reports no problem. The headings are in the language of the repository's documents. Roles, never names;
counts, never personal values; what nobody can source is written as open or as a gap, never left as a
placeholder.

## 1. Incident

The header table: the service, the severity (SEV1 to SEV4, or the team's own scale, named), the start (the first
error, not the detection), the end (resolved, not mitigated), the duration between them and the status
(resolved, monitoring). Times are in one zone, named once in the timeline.

## 2. Problem and approach

Two sentences on what went wrong and for whom, then how the document was made: the pages, logs and history it
read, and what they could not show (a log that ends early, a time only a person gave).

## 3. What happened

Every entry names its source: a log line (`acme-orders.log:10`), a page (`incident-triage 2026-10-03,
facts`), a commit (`c376ea1`), a deploy record, or a person's statement marked as such ("the lead says the
rollback ran at 10:02; no log line"). An entry with no source is a gap, written as a gap.

The entries that must be there, when the facts give them: the last change before the first error, the first
error, detection (who or what noticed), the first status update, each mitigation step, the moment it worked
again, resolution, and every point where the picture changed (a second signature, a wrong hypothesis
dropped).

| Measure | Read against | What a bad number means |
|---|---|---|
| minutes to detect | errors before detection | nobody or nothing watched; an alert on the signature is the action |
| minutes to mitigate | the moves available at the time | the move was unknown, unsafe or needed someone absent; a runbook or a flag is the action |
| minutes to resolve | the size of the fix | the fix needed knowledge that was not written down |
| errors after mitigation | zero expected | the move did not stop it, or a second cause |

## 4. Impact

Who could not do what, how many (orders, users, runs, rows) and for how long; what was lost and what was only
late. Counts only.

## 5. Cause

**Root cause:** one sentence from the bug-hunt page, with its evidence. Without that page the section says so and
names the call to run.

**Contributing factors:** what let the cause reach production and stay there, each with evidence and marked fact
or guess:

- a test removed or never written (the diff, the test file)
- no alert on the signature (the alert rules, or the time to detect)
- a deploy with no check after it (the deploy record, the first error minutes after)
- a format, a dependency or a contract nobody documented (the documents, or their absence)
- a runbook or a flag that did not exist (the time to mitigate)
- a second system that depended on the first in a way nobody knew (the timeline of the second failure)

**The why chain:** each link is a question, an answer, the evidence and a tag. The evidence is a log line, a
commit, a test, a line of code or a page; "it is likely" is not evidence. The chain stops at the first link that
would be a [guess], and says what evidence would extend it (a metric nobody kept, a conversation nobody wrote
down). Five whys is not a target; three sourced links beat five invented ones. A link that names a person ("the
engineer did not run the tests") is rewritten to the system ("the pipeline does not run the tests of that
package", with where). The question is what let it happen, not who.

## 6. How we fixed it

**Workaround:** what stopped the damage, when and by which role (a rollback, a flag, a re-run).
**Lasting change:** the pull request, the commit and the tests that keep the cause from coming back; a part not
merged yet is written as open.
**What helped and what slowed us:** from the facts, not from feeling: detection in N minutes against M errors
before it; a rollback that worked in N minutes; an alert that did not fire; a status update that went out on
time; a runbook that was missing. Each line with its number or its source.

## 7. What we changed so it does not recur

An action is real when it has a factor it answers, a role that owns it, a check that shows it is done, and the
tracker item it becomes (or "to open" until the person files it). A decision is an ADR to write.

| Action | Check |
|---|---|
| a regression test | the test exists in the repository and fails on the old code |
| an alert on the error signature | the alert rule exists and fires on a replay of the log |
| a deploy check | the pipeline runs it and a deploy without it is refused |
| a runbook or a flag | the document or the flag exists and was tried once |
| a document | the document exists and names the format, the contract or the dependency |

An action with no check, no role or no factor is not listed; "be more careful" is not an action.

## 8. The same weakness elsewhere

The other places with the same pattern: from the bug-hunt page when it lists them, each with where it is and
whether it is fixed. Without that list, say what was searched (the pattern, the folders) and what turned up;
"none found" is an answer only with the search beside it.

## 9. Records

Every page, log, commit and statement the document was made from, one line each, so a reader can check any
sentence.

## The file

`docs/operations/postmortems/YYYY-MM-DD-<title>.md`, dated by the first error, written once after the person's yes
and never edited afterwards: a later finding goes into a new record, as an accepted ADR is superseded, not
changed.

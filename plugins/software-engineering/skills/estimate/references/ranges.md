# Ranges and their basis

An estimate here is a range of days with the reason for each end. It is how long one person needs to take a task from
its first commit to its merge, waiting excluded. A range is never a promise or a date, and a single number or a
point scale hides the part that matters: how sure anyone can be.

## Where a range comes from

`estimate_facts.py` takes the first of these that the data supports:

1. **History.** Earlier changes in this repository that touched the same files, else the same folders, and how long
   each took from its first commit to its merge. With three or more known durations, the range is their middle half
   (the 25th to the 75th percentile), in days. A duration is known for:
   - a merge commit: its branch's first author date to the merge;
   - a commit whose author date and commit date differ: a rebase or cherry-pick keeps the author date;
   - a merged pull request in a saved export (`--prs`): its first commit, or its opening, to its merge.
   A commit whose two dates are the same says what it changed, not how long it took.
2. **The size table**, when the history holds fewer than three known durations. It is a rule of thumb, not a
   measurement of this repository, and the basis says so.

| What the task changes | Range in days |
|---|---|
| documents only | 0.25 to 0.5 |
| tests only | 0.5 to 1 |
| one or two code files, with their tests and documents | 1 to 2 |
| three to five code files | 2 to 4 |
| six or more code files | 4 to 8, and a sign the task should be split |

A path the ticket marks "read, not changed" counts for context, not for size.

## Unknowns

Each unknown raises the high end by half of it, rounded up to half a day; the low end stays:

- a changed code file no test names: the task also builds the test that proves it;
- a new code file: no history says how it will go;
- a contract surface in a changed code file (a route, a command, a message, a schema): callers depend on its shape;
- a changed module that three or more modules import: the change ripples.

An unknown the script cannot see (an outside system, a team that must agree, a data migration) is added by hand, with
its reason in the basis.

## What the data cannot say

`cannot_say` lists it, and the record puts it in `open`, never in a number: how long a change took when no duration
is known; who does the work and how well they know the code; waiting for a review, a decision or another team; pull
requests, when no export was read.

## Writing it

Per task: `1 to 4 days`, then one sentence of basis, such as "the size table, one or two code files: a rule of thumb,
not measured in this repository; the high end widened by half for each of two unknowns (no test names server.py, it
holds two routes)". The total is the sum of the tasks one after the other; tasks on separate files can overlap, and
the record says which.

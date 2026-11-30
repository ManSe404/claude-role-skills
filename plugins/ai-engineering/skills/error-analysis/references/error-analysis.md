# Error analysis of LLM outputs

## Why read before counting

A pass rate says how often an LLM feature fails, not why. Generic metrics (helpfulness, toxicity) rarely name what is
wrong with one product. Reading failures and naming what went wrong, then counting, finds the few kinds of failure
that make up most of them, and each kind points to its own fix.

## Open coding

Read each sampled row: the question, the answer, and the rubric or expected answer when there is one. Write one to
three codes per row.

- A code says what is wrong in the output, in plain words a product person understands: "states a 60-day return
  window", "asks for the order number the customer already gave", "answers in English to a Serbian question".
- Not a cause ("the prompt lacks the policy") and not a grade ("bad answer"): a cause is checked later, a grade says
  nothing.
- Reuse a code when it fits; split one only when the fix would differ.
- Note the first failure in the chain when several follow from it (a wrong document retrieved, then a wrong answer).
- Keep them in CODES.json in your scratchpad, in the order you coded them: `{"fb-0017": ["states a 60-day return
  window"]}`. A row read and found fine gets an empty list.

**How many rows.** Code in batches of ten from the seeded sample (`--start` continues it) until a batch adds no new
code (`saturated` in `count`), usually 40 to 100 rows. Stratify by the slice that matters (intent, language) so a
small slice is read at all.

## Axial coding

Group the codes into four to eight categories, each one a fix could remove: grounding (facts not in the sources),
retrieval (the right passage never reached the model), instructions not followed, tool use, refusals, format,
language. A code belongs to one category. Name a category by what fails, not by a component.

## The counts

`failure_codes.py count` gives each category's rows among the coded, its share with a Wilson interval, and the same
share scaled to every failure in the file (`in_file`, a range). Report the range, not a single number: with 60 coded
rows a share of 30% is known to about plus or minus 12 points. `together` shows categories that co-occur (a fix for
one may remove the other); `by_slice` shows where a category concentrates.

## The signals

`profile` marks what a script can see without judging: an empty answer, a refusal phrase, an answer cut off
mid-sentence, a missing citation where most answers cite, an answer in another language than the question's slice,
the same answer to three or more different questions, an echo of the question, invalid JSON where JSON was expected.
A signal supports a category ("all 18 over-refusals carry the refusal signal"); it is never a category by itself,
and its absence proves nothing: an invented policy looks like any good answer to a script.

## From a category to work

For each category: the fix it points to, and the eval case that would catch it again, written as a case of the eval
file (`input`, `rubric`, `expected`) so `llm-eval` measures the fix. Order by share times harm: a rare answer that
promises a refund costs more than a frequent missing citation.

## What this does not cover

Rows that passed but should not have (that needs a judge check, `llm-eval`), failures nobody flagged, and the cause
inside the system (`trace-review` for the run, `ai-review` for the code).

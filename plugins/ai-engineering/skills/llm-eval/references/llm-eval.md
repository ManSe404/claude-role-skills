# Reading an LLM evaluation

## The files

One JSON Lines file per run, one case per line. The cases of two runs are paired by `id`.

```json
{"id": "case-017", "input": "...", "rubric": "...", "expected": "...", "output": "...",
 "slice": {"intent": "returns", "lang": "en"}, "judges": {"judge-a": 1, "judge-b": 0}, "human": 0}
```

- `pass` (or `passed`): the harness's own verdict, true or false.
- `judges`: one score per LLM judge. 0, 1, true, false, "pass" and "fail" are verdicts; a score on a scale (1 to 5)
  needs `--judge-threshold`, the lowest score that passes. A flat `score` is read as a judge named `score`.
- `human`: a person's label, on some or all cases. It is the reference the judges are checked against.
- `slice`: the keys to break the rates down by (intent, language, customer tier). A key that names personal data is
  dropped.
- A case whose id repeats inside one file was sampled several times: it passes when more than half its samples do,
  and the cases whose samples disagree are listed as unstable. Repeats of one prompt are how nondeterminism shows.

## Where the verdict comes from

`--verdict auto` takes the first that exists: the `pass` field on every case; the one judge; of several judges, the
one with the highest kappa against the human labels (at least 20 labelled cases); every judge passing; an exact match
of `output` and `expected`. Say which one decided. `human` makes the people's labels the verdict, on the cases they
labelled only. Exact match is right for short closed answers (a label, a number), wrong for free text.

## The numbers

- **Pass rate and Wilson interval.** The interval behaves at 0 and 1 and with few cases, unlike rate plus or minus
  1.96 standard errors. Its half-width is how precisely the rate is known: with 240 cases at 70%, about 6 points.
- **Paired difference.** Two runs on the same cases are compared case by case: `fixed` failed in the baseline and
  passes now, `broken` the other way round. The difference is (fixed minus broken) over the cases, its interval is
  Agresti-Min (a half added to each cell of the two-by-two table, then the Wald interval of a paired difference), and
  the p-value is the exact McNemar test on the discordant cases. It reads "better" or "worse" only when the interval
  leaves out zero and the p-value is under 1 - confidence; otherwise "inside the noise".
- **Slices.** The same comparison per slice value, the ranked values of one key corrected together with Holm's
  method, because four intents give four chances of a fluke. A slice under `--min-slice` cases (30 by default) is
  listed and never ranked. A change that wins overall and loses a slice is the most common finding.
- **Cohen's kappa.** Agreement corrected for chance: 0.8 and up strong, 0.6 substantial, 0.4 moderate, under 0.4
  weak. Two judges that agree 87% of the time can still have a kappa of 0.65 when most cases pass.
- **False pass rate.** Of the cases people failed, the share a judge passed. It is what inflates a pass rate: a judge
  with a false pass rate of 40% reports failures as passes four times in ten.
- **Set size.** `cases_for_margin` is the cases a rate needs to be known within the margin; `detectable_difference`
  is the paired difference this set detects four times in five at the confidence; `cases_to_detect` the cases that
  `--detect` needs, from the share of discordant cases seen today. A set that cannot detect the change it is asked
  about is a finding, not a footnote.

## Drafting a judge prompt

Only when the files carry no judge, or the judge disagrees with the people. Write it for the person to run; never run
it here. One criterion per judge; a pass or fail answer with a one-sentence reason first, not a score on a scale; the
rubric line and, where it exists, the expected answer; two short examples, one pass and one fail, taken from cases a
person labelled; and the instruction to fail an answer that invents a fact not in the rubric or the expected answer.

```
You check one answer of a customer assistant against one rule.
Rule: <the rubric line>
Reference answer: <expected>
Customer question: <input>
Assistant answer: <output>
First write one sentence on whether the answer follows the rule, then on its own line PASS or FAIL.
Fail the answer if it states a fact that neither the rule nor the reference answer holds.
```

Before its verdicts are used, the person labels 50 to 100 cases and this skill is run again to measure the judge.

## What this does not cover

Whether the cases represent production traffic (compare their slices with the traffic), whether the rubric is right,
the cost or latency of the feature (`trace-review`), and why the failures fail (`error-analysis`).

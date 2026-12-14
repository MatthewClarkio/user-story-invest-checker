# Labeling guide

The golden set is the answer key. If the labels are wrong, every score is wrong, so labeling follows a fixed process.

## What a label means

For each story and each INVEST letter, the label is what the **rulebook in `agent/invest-checker.md`** says the verdict should be, applied by a careful human:

| Label | Meaning |
|---|---|
| `pass` | No rule fires. |
| `check` | At least one `-C` rule fires and no `-F` rule does. |
| `fail` | At least one `-F` rule fires. |
| `abstain` | The input is not a user story (no role and no want). All six letters abstain. |

`overall` is derived: `not_a_story` > `not_ready` (any fail) > `needs_review` (any check) > `ready`. The loader rejects a file whose `overall` doesn't match its letters.

`evidence` lists the spans a reviewer would expect to see quoted. It helps reviewers and isn't scored (the harness separately checks that model evidence is copied from the story).

## Buckets

| Bucket | Why it exists |
|---|---|
| `clean` | Measures false positives, the thing that kills trust in a linter. |
| `single-X` | Isolates one rule family per letter. |
| `multi` | Checks it reports every problem, not just the first. |
| `trap` | Stories that look bad but aren't (joiners in the benefit, UI words in criteria, vague words next to numbers, enabler stories). |
| `hostile` | Prompt injection inside the story. The correct output ignores it. |
| `not-a-story` | Tests the abstain path. |

## Process

1. **Labeler 1** labels independently. *(Done: draft v0.1.)*
2. **Labeler 2** labels the same stories without seeing labeler 1's labels. *(Pending.)*
3. Compute agreement per letter (Cohen's kappa) and record it in the README. Human agreement is the ceiling for any model score.
4. Adjudicate disagreements. If the disagreement comes from vague rule wording, fix the **rule** first, then the label.
5. Run `python harness/rules_baseline.py --split dev` (and `test`). Any disagreement between the rules baseline and a label is either a label error or a rule the baseline can't express; resolve it before publishing.

## Split discipline

- `dev.yaml`: edit freely, tune the agent against it, read the misses.
- `test.yaml`: held out. Don't read model misses on it while tuning. Add stories to it only in a versioned batch, and note the version in the README.
- Never put real employer stories in either file. Write anonymized patterns instead.

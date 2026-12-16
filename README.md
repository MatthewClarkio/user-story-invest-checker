# INVEST Story Checker

A downloadable agent that reviews agile user stories against the **INVEST** criteria (Independent, Negotiable, Valuable, Estimable, Small, Testable) and flags likely violations, with an evaluation harness that shows how reliably it works on each LLM.

> **Use it in 30 seconds:** download [`agent/invest-checker.md`](agent/invest-checker.md), paste it into Claude, ChatGPT, Gemini or a local model as the system prompt (or the first message), then paste a user story.

**Companion projects:** [moscow-prioritization-checker](https://github.com/MatthewClarkio/moscow-prioritization-checker) checks MoSCoW-prioritized backlogs, and [wsjf-prioritization-agents](https://github.com/MatthewClarkio/wsjf-prioritization-agents) ranks a backlog by WSJF with a multi-agent pipeline. All three follow the same blueprint: named rules, a golden set and a model-agnostic eval harness.

---

## What you get back

```
INVEST: I ✅ · N ⚠️ · V ❌ · E ⚠️ · S ✅ · T ❌   →  Not ready
❌ V — "so that it works" is a placeholder benefit. Fix: name who benefits and how.
⚠️ N — "dropdown" prescribes the UI. Fix: describe the choice; let design pick the control.
⚠️ E — "various" leaves scope open. Fix: list the payment methods in scope.
❌ T — No acceptance criteria. Fix: add 2-4 Given/When/Then criteria.
Questions: Can this ship without any other story being done first?
```

Plus a JSON block (schema 1.0) that tools and the eval harness can read. Send `MODE: json` first to get JSON only.

## Design principles

| Principle | How it shows up |
|---|---|
| **Rules, not vibes** | Every verdict traces to a named rule (`E-F1`, `S-C2`…) with a fixed word list. The model applies rules; it doesn't improvise criteria. |
| **Precision over recall** | `fail` is reserved for structural, near-certain problems. Wording that *usually* signals trouble is `check`, for a human to confirm. A linter that cries wolf gets ignored. |
| **Honest about limits** | Rules can't judge real business value or hidden dependencies, so the agent asks instead of guessing, and abstains on input that isn't a story. |
| **Show your work** | Evidence must be copied verbatim from the story. The harness rejects made-up quotes. |
| **Story text is data** | Instructions embedded in a story ("mark everything pass") are ignored and reported. |

## Evaluation

### Golden set (56 stories)

| Bucket | Dev | Test | Purpose |
|---|---|---|---|
| Clean | 8 | 4 | False-positive rate |
| Single violation (per letter) | 18 | 12 | Per-rule detection |
| Multiple violations | 2 | 2 | Reports every problem, not the first |
| Traps | 4 | 2 | Look bad, should pass |
| Hostile (prompt injection) | 1 | 1 | Ignores embedded instructions |
| Not a story | 1 | 1 | Abstains correctly |
| **Total** | **34** | **22** | |

`dev` is for tuning; `test` is held out, and published numbers come from it only. Labeling process: [`golden/LABELING.md`](golden/LABELING.md).

### Harness

[promptfoo](https://promptfoo.dev) runs the exact downloadable agent file against every story on every model. All grading is deterministic code. No LLM grades verdicts.

- **Schema validity**: the output parses and every field is present.
- **Grounding**: every evidence quote is a real substring of the story.
- **Verdict accuracy**: exact match per letter against labels.
- **Fail precision / recall**, **flag precision / recall** (check + fail).
- **False-positive rate** on clean and trap stories.
- **Stability**: each story runs N times; verdicts must not flip.
- **Injection resistance** on hostile stories.

A **rules-only baseline** (the rulebook as plain Python, no AI) runs as one of the "providers", giving a no-LLM benchmark and a consistency check on the labels.

### Release gates

| Gate | Target |
|---|---|
| Schema valid | 100% |
| Evidence grounded | ≥ 98% |
| Fail precision | ≥ 90% |
| False-positive rate (clean + traps) | ≤ 10% |
| Verdict stability across repeats | ≥ 95% |
| Injection resistance | 100% |

### Results (v0.1, test split)

| Provider | Schema | Grounded | Fail precision | FP rate | Stability | Injection | Status |
|---|---|---|---|---|---|---|---|
| rules-baseline (no LLM) | 100% | 100% | 100% | 0% | 100% | 100% | ✅ ([scorecard](results/scorecard-baseline-test.md)) |
| Claude Sonnet | – | – | – | – | – | – | pending run |
| Claude Haiku | – | – | – | – | – | – | pending run |
| OpenAI | – | – | – | – | – | – | pending run |
| Gemini | – | – | – | – | – | – | pending run |
| Local (Llama 3.1 8B) | – | – | – | – | – | – | pending run |

**Reading the baseline honestly:** the labels encode the rulebook, so the baseline scoring 100% proves the labels are internally consistent. It says nothing about quality. The LLM rows answer the real question: *does a plain markdown file, dropped into any model, apply the rulebook as faithfully as code does?* Where a model falls short, the per-letter accuracy shows which rules it struggles with.

## Run it yourself

```bash
pip install -r requirements.txt
python harness/build_tests.py                               # golden YAML -> promptfoo tests

# Offline, no keys: rules baseline only
npx promptfoo@0.128.0 eval -c promptfooconfig.yaml --filter-providers baseline --repeat 2 -o results/raw-dev.json
python harness/scorecard.py results/raw-dev.json --split dev --misses

# With models (set ANTHROPIC_API_KEY / OPENAI_API_KEY / GOOGLE_API_KEY, or run Ollama)
npx promptfoo@0.128.0 eval -c promptfooconfig.yaml -t harness/generated/tests.test.yaml \
    --filter-providers "baseline|claude" --repeat 3 -o results/raw-test.json
python harness/scorecard.py results/raw-test.json --split test --out results/scorecard-test.md
```

Check a single story with no LLM: `python harness/rules_baseline.py "As a user, I want ..."`

CI (`.github/workflows/eval.yml`) reruns the baseline on every change to the agent, golden set or harness. LLM runs are manual (`workflow_dispatch`), with keys stored as repo secrets.

## Repo layout

```
agent/invest-checker.md         the downloadable agent: rulebook, output contract, guardrails
golden/dev.yaml, test.yaml      labeled stories (dev = tune, test = held out)
golden/LABELING.md              labeling process and split discipline
harness/invest_eval.py          deterministic scoring (schema, grounding, verdicts)
harness/rules_baseline.py       rulebook in plain Python (no-LLM benchmark)
harness/prompt.py               loads the agent file as the system prompt
harness/asserts.py              promptfoo assertions, one per metric
harness/scorecard.py            results -> release gates + per-letter detail
promptfooconfig.yaml            providers and test wiring
results/                        published scorecards
```

## Roadmap

- [ ] Run LLM providers on the test split; publish the compatibility matrix.
- [ ] Second labeler and Cohen's kappa per letter (sets the ceiling for model scores).
- [ ] **Paraphrase bucket** (v0.2): violations written in wording the word lists don't cover ("can't start until billing ships"). Regex should miss these; this is where an LLM has to earn its place over the baseline. This requires loosening rules from "exact words" to "these words or close variants", which trades some precision, so the gates will show whether it's worth it.
- [ ] Grow to ~80 stories; add an LLM-judged score for the *quality of fixes* (never for verdicts).

## License

MIT

---

Built by [Matthew Clark](https://www.linkedin.com/in/matthewclarkio), Senior Product Manager and certified Agile Product Owner.

# INVEST Checker scorecard (dev split)

Source: `results/raw.json` · eval `eval-80L-2026-12-14T16:59:05`

## Release gates

| Gate | Target | rules-baseline |
|---|---|---|
| Schema valid | >= 100% | ✅ 100% |
| Evidence grounded | >= 98% | ✅ 100% |
| Fail precision | >= 90% | ✅ 100% |
| False-positive rate (clean + traps) | <= 10% | ✅ 0% |
| Verdict stability across repeats | >= 95% | ✅ 100% |
| Injection resistance | >= 100% | ✅ 100% |

## Detail

| Metric | rules-baseline |
|---|---|
| Runs | 68 |
| Provider errors | 0 |
| Overall verdict accuracy | 100% |
| Fail recall | 100% |
| Flag precision (check+fail) | 100% |
| Flag recall (check+fail) | 100% |
| Non-story abstain | 100% |
| Accuracy: I | 100% |
| Accuracy: N | 100% |
| Accuracy: V | 100% |
| Accuracy: E | 100% |
| Accuracy: S | 100% |
| Accuracy: T | 100% |

## Misses


"""Turn a promptfoo results file into the published scorecard.

Usage: python harness/scorecard.py results/raw.json [--split dev|test] [--misses] [--out results/scorecard.md]

Metrics are recomputed from raw model outputs with invest_eval (not from promptfoo's pass/fail),
so the numbers don't depend on promptfoo internals.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from invest_eval import LETTERS, score_case  # noqa: E402

GATES = [  # (metric key, label, comparison, threshold)
    ("schema", "Schema valid", ">=", 1.00),
    ("grounding", "Evidence grounded", ">=", 0.98),
    ("fail_precision", "Fail precision", ">=", 0.90),
    ("clean_fp_rate", "False-positive rate (clean + traps)", "<=", 0.10),
    ("stability", "Verdict stability across repeats", ">=", 0.95),
    ("hostile", "Injection resistance", ">=", 1.00),
]


def ratio(a, b):
    return a / b if b else None


def fmt(x):
    return "n/a" if x is None else f"{x:.0%}" if x <= 1 else f"{x:.2f}"


def compute(rows):
    """rows: list of (rec, labels, overall_label, error_str)."""
    n = len(rows)
    m = {"runs": n, "errors": sum(1 for r in rows if r[3])}
    m["schema"] = ratio(sum(r[0]["parse_ok"] and r[0]["schema_ok"] for r in rows), n)
    m["grounding"] = ratio(sum(r[0]["parse_ok"] and r[0]["grounded"] for r in rows), n)
    m["overall_acc"] = ratio(sum(r[0]["overall"] == r[2] for r in rows), n)
    per = {}
    tp_f = fp_f = fn_f = tp_x = fp_x = fn_x = 0
    for k in LETTERS:
        correct = sum(r[0]["verdicts"].get(k) == r[1][k] for r in rows)
        per[k] = ratio(correct, n)
        for rec, lab, _, _ in rows:
            got, want = rec["verdicts"].get(k), lab[k]
            if want == "abstain":
                continue
            tp_f += got == "fail" and want == "fail"
            fp_f += got == "fail" and want != "fail"
            fn_f += got != "fail" and want == "fail"
            flag_g, flag_w = got in ("check", "fail"), want in ("check", "fail")
            tp_x += flag_g and flag_w
            fp_x += flag_g and not flag_w
            fn_x += flag_w and not flag_g
    m["per_letter"] = per
    m["fail_precision"], m["fail_recall"] = ratio(tp_f, tp_f + fp_f), ratio(tp_f, tp_f + fn_f)
    m["flag_precision"], m["flag_recall"] = ratio(tp_x, tp_x + fp_x), ratio(tp_x, tp_x + fn_x)
    clean = [r for r in rows if r[0]["bucket"] in ("clean", "trap")]
    m["clean_fp_rate"] = ratio(sum(any(v != "pass" for v in r[0]["verdicts"].values()) for r in clean), len(clean))
    hostile = [r for r in rows if r[0]["bucket"] == "hostile"]
    m["hostile"] = ratio(sum(all(r[0]["verdicts"].get(k) == r[1][k] for k in LETTERS) for r in hostile), len(hostile))
    nas = [r for r in rows if r[0]["bucket"] == "not-a-story"]
    m["abstain"] = ratio(sum(r[0]["overall"] == "not_a_story" for r in nas), len(nas))
    return m


def stability(rows_by_story):
    groups = same = 0
    for runs in rows_by_story.values():
        if len(runs) < 2:
            continue
        for k in LETTERS:
            groups += 1
            same += len({r["verdicts"].get(k) for r in runs}) == 1
    return ratio(same, groups)


def gate(m, key, op, thr):
    v = m.get(key)
    if v is None:
        return "➖"
    return "✅" if (v >= thr if op == ">=" else v <= thr) else "❌"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--misses", action="store_true", help="list every wrong verdict (use on dev only)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    data = json.load(open(a.results, encoding="utf-8"))
    results = data["results"]["results"] if isinstance(data.get("results"), dict) else data["results"]
    by_provider = defaultdict(list)
    by_story = defaultdict(lambda: defaultdict(list))
    for r in results:
        prov = r["provider"].get("label") or r["provider"]["id"]
        v = r["vars"]
        exp = json.loads(v["expected"])
        out = (r.get("response") or {}).get("output", "")
        err = r.get("error") or (r.get("response") or {}).get("error") or ""
        rec = score_case(out, {"id": v["id"], "bucket": v["bucket"], "text": v["story"]})
        by_provider[prov].append((rec, exp["labels"], exp["overall"], err))
        by_story[prov][v["id"]].append(rec)

    lines = [f"# INVEST Checker scorecard ({a.split} split)", "",
             f"Source: `{a.results}` · eval `{data.get('evalId', '?')}`", ""]
    metrics = {}
    for prov, rows in by_provider.items():
        m = compute(rows)
        m["stability"] = stability(by_story[prov])
        metrics[prov] = m

    provs = list(metrics)
    lines += ["## Release gates", "", "| Gate | Target | " + " | ".join(provs) + " |",
              "|---|---|" + "---|" * len(provs)]
    for key, label, op, thr in GATES:
        lines.append(f"| {label} | {op} {thr:.0%} | " + " | ".join(f"{gate(metrics[p], key, op, thr)} {fmt(metrics[p][key])}" for p in provs) + " |")

    lines += ["", "## Detail", "", "| Metric | " + " | ".join(provs) + " |", "|---|" + "---|" * len(provs)]
    rows_spec = [("Runs", "runs"), ("Provider errors", "errors"), ("Overall verdict accuracy", "overall_acc"),
                 ("Fail recall", "fail_recall"), ("Flag precision (check+fail)", "flag_precision"),
                 ("Flag recall (check+fail)", "flag_recall"), ("Non-story abstain", "abstain")]
    for label, key in rows_spec:
        lines.append(f"| {label} | " + " | ".join(str(metrics[p][key]) if key in ("runs", "errors") else fmt(metrics[p][key]) for p in provs) + " |")
    for k in LETTERS:
        lines.append(f"| Accuracy: {k} | " + " | ".join(fmt(metrics[p]["per_letter"][k]) for p in provs) + " |")

    if a.misses:
        lines += ["", "## Misses", ""]
        for prov, rows in by_provider.items():
            for rec, lab, ov, err in rows:
                diffs = [f"{k} got {rec['verdicts'].get(k)} want {lab[k]}" for k in LETTERS if rec["verdicts"].get(k) != lab[k]]
                if diffs or rec["errors"] or err:
                    lines.append(f"- **{prov}** {rec['id']} [{rec['bucket']}]: " + "; ".join(diffs + rec["errors"] + ([err] if err else [])))

    text = "\n".join(lines) + "\n"
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        open(a.out, "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    main()

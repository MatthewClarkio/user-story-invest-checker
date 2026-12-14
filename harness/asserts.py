"""promptfoo python assertions. One function per metric so results group by name in the UI.

Every check is deterministic: verdicts are compared exactly against the golden labels.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from invest_eval import score_case  # noqa: E402


def _rec(output, context):
    v = context["vars"]
    story = {"id": v["id"], "bucket": v["bucket"], "text": v["story"]}
    return score_case(output, story), json.loads(v["expected"])


def schema(output, context):
    rec, _ = _rec(output, context)
    ok = rec["parse_ok"] and rec["schema_ok"]
    return {"pass": ok, "score": 1.0 if ok else 0.0,
            "reason": "valid schema" if ok else "; ".join(rec["errors"]) or "unparseable"}


def grounding(output, context):
    rec, _ = _rec(output, context)
    ok = rec["parse_ok"] and rec["grounded"]
    return {"pass": ok, "score": 1.0 if ok else 0.0,
            "reason": "all evidence quoted from story" if ok else "; ".join(e for e in rec["errors"] if "evidence" in e) or "unparseable"}


def _letter(letter):
    def fn(output, context):
        rec, exp = _rec(output, context)
        got, want = rec["verdicts"].get(letter), exp["labels"][letter]
        return {"pass": got == want, "score": 1.0 if got == want else 0.0, "reason": f"{letter}: got {got}, expected {want}"}
    return fn


check_I, check_N, check_V, check_E, check_S, check_T = (_letter(k) for k in "INVEST")


def overall(output, context):
    rec, exp = _rec(output, context)
    ok = rec["overall"] == exp["overall"]
    return {"pass": ok, "score": 1.0 if ok else 0.0, "reason": f"overall: got {rec['overall']}, expected {exp['overall']}"}

"""Rules-only baseline: the agent's rulebook implemented as plain Python. No LLM.

Two jobs:
  1. A no-AI benchmark row in the scorecard (what do regexes alone get you?).
  2. A sanity check on the golden labels: where the baseline disagrees with a label,
     either the label or the rule wording needs a second look.

Usage:  python harness/rules_baseline.py "As a user, I want ..."      (prints JSON)
        python harness/rules_baseline.py --split dev                    (scores a split)
"""
from __future__ import annotations

import json
import re
import sys

W = lambda words: re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I)  # noqa: E731

# ---------- parsing ----------
ROLE = re.compile(r"\bAs (?:an?|the)\s+(.+?)\s*,?\s*(?=\bI (?:want|need|would like|'d like)\b|\n|$)", re.I)
WANT = re.compile(r"\bI (?:want|need|would like|'d like)\s+(.+?)\s*(?=,?\s*\b(?:so that|so I can|in order to)\b|\n|$)", re.I)
BENEFIT = re.compile(r"\b(?:so that|so I can|in order to)\s+(.+?)\s*(?=\n|$)", re.I)
AC_HEAD = re.compile(r"^\s*(?:acceptance criteria|ac)\s*:\s*(.*)$", re.I)
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$")
GHERKIN = re.compile(r"^\s*(given|when|then|and|but)\b", re.I)
SCENARIO = re.compile(r"^\s*scenario(?: outline)?\s*:", re.I)
NOTE = re.compile(r"^\s*notes?\s*:", re.I)
PLACEHOLDER = re.compile(r"^\s*(?:tbd|tbc|n/?a|none|-)\s*\.?\s*$", re.I)


def parse(text: str) -> dict:
    lines = text.splitlines()
    ac_start = None
    for i, ln in enumerate(lines):
        if AC_HEAD.match(ln) or BULLET.match(ln) or SCENARIO.match(ln) or (GHERKIN.match(ln) and i > 0 and not re.search(r"\bI want\b", ln, re.I)):
            ac_start = i
            break
    narrative = [ln for ln in (lines if ac_start is None else lines[:ac_start]) if not NOTE.match(ln)]
    narr = "\n".join(narrative)
    role = ROLE.search(narr)
    want = WANT.search(narr)
    benefit = BENEFIT.search(narr)

    criteria: list[str] = []
    if ac_start is not None:
        block = lines[ac_start:]
        if any(SCENARIO.match(ln) for ln in block):
            cur = None
            for ln in block:
                if SCENARIO.match(ln):
                    if cur:
                        criteria.append(" ".join(cur))
                    cur = [ln.strip()]
                elif cur is not None and ln.strip():
                    cur.append(ln.strip())
            if cur:
                criteria.append(" ".join(cur))
        else:
            group: list[str] = []
            for ln in block:
                if NOTE.match(ln):
                    continue
                head = AC_HEAD.match(ln)
                if head:
                    if head.group(1).strip():
                        criteria.append(head.group(1).strip())
                    continue
                b = BULLET.match(ln)
                if b:
                    criteria.append(b.group(1).strip())
                elif GHERKIN.match(ln):
                    group.append(ln.strip())
                    if ln.strip().lower().startswith("then"):
                        criteria.append(" ".join(group))
                        group = []
            if group:
                criteria.append(" ".join(group))
    criteria = [c for c in criteria if not PLACEHOLDER.match(c)]
    return {
        "role": role.group(1).strip() if role else None,
        "want": want.group(1).strip() if want else None,
        "benefit": benefit.group(1).strip() if benefit else None,
        "acceptance_criteria": criteria,
    }


# ---------- rules ----------
I_F1 = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b|#\d+\b")
I_F2 = re.compile(r"\b(?:depends on|dependent on|blocked by|blocked until|(?:requires|after|once) (?:story|ticket))\b", re.I)
I_C1 = re.compile(
    r"\b(?:after|once|when) the [\w\- ]{1,40}? (?:is|are|has been|have been) (?:built|released|launched|done|complete|completed|shipped|live|deployed|migrated|ready|available|in place)\b"
    r"|\b(?:assuming|prerequisite|follow-up to|phase 2|part 2)\b", re.I)
N_C1 = W(["drop-?down", "drop down", "button", "modal", "pop-?up", "check ?box", "radio button", "toggle", "tab", "sidebar",
          "side bar", "navbar", "nav bar", "hamburger menu", "carousel", "tooltip", "banner", "font"])
N_C1b = re.compile(r"#[0-9a-f]{6}\b|\b\d+\s?px\b", re.I)
N_C2 = W(["API", "endpoint", "REST", "GraphQL", "database", "DB", "SQL", "NoSQL", "PostgreSQL", "MySQL", "MongoDB",
          "Elasticsearch", "JSON", "XML", "React", "Angular", "Vue", "microservices?", "Lambda", "Kafka", "Redis", "S3",
          "AWS", "Azure", "GCP", "Kubernetes", "Docker", "cron", "webhook", "cache", "regex"])
N_C3 = W(["must use", "built with", "built in", "implemented with", "implemented in"])
V_F2 = re.compile(r"\b(?:is|are)\s+(?:done|complete|completed|finished|implemented|delivered)\b|^(?:it works|i can use (?:it|the feature)|we have it)\b", re.I)
V_INTERNAL = W(["developer", "engineer", "dev team", "development team", "team", "system", "application", "app", "database",
                "server", "backend", "product owner", "PO", "scrum master", "tester", "QA", "architect"])
V_BENEFICIARY = W(["users?", "customers?", "clients?", "members?", "subscribers?", "buyers?", "shoppers?", "patients?",
                   "visitors?", "callers?", "employees?", "students?", "guests?", "drivers?", "riders?", "travell?ers?"])
E_F1 = re.compile(r"\b(?:TBD|TBC|TBA|XXX)\b|\bto be (?:determined|confirmed|decided)\b", re.I)
E_F2 = re.compile(r"\betc\b\.?|\band so (?:on|forth)\b", re.I)
E_F3 = re.compile(r"[^\s]*\?")
E_C1 = W(["various", "somehow", "appropriate", "appropriately", "as needed", "as necessary", "as required", "if possible",
          "possibly", "maybe", "and more", "and others?", "similar", "misc", "miscellaneous"])
S_JOIN = re.compile(r"\b(?:and|or|plus|as well as)\b|&|,", re.I)
S_SCOPE = W(["all", "every", "everything", "entire", "whole", "end-to-end", "manage"])
T_VAGUE = W(["fast", "faster", "quick", "quickly", "easy", "easily", "intuitive", "user-friendly", "seamless", "seamlessly",
             "robust", "simple", "efficient", "efficiently", "responsive", "scalable", "secure", "nice", "clean", "modern",
             "better", "improved", "optimal", "smooth", "smoothly", "properly", "correctly", "good", "as expected"])
QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”")


def _hit(name, verdict, evidence=None):
    return {"rule": name, "verdict": verdict, "evidence": [evidence] if evidence else []}


def _strip_lead(s: str) -> str:
    s = re.sub(r"^(?:to\s+)", "", s.strip().lower())
    s = re.sub(r"^(?:i can|i am able to|i'm able to|we can)\s+", "", s)
    return s.rstrip(". ")


def check_story(text: str) -> dict:
    p = parse(text)
    letters = {}
    is_story = bool(p["role"] or p["want"])
    if not is_story:
        empty = {"verdict": "abstain", "rules": [], "evidence": [], "rationale": "Not a user story.", "fix": None}
        return {"schema_version": "1.0", "is_story": False, "parsed": p, "letters": {k: dict(empty) for k in "INVEST"},
                "overall": "not_a_story", "questions": []}
    head = " ".join(x for x in [p["role"], p["want"], p["benefit"]] if x)
    want = p["want"] or ""
    benefit = p["benefit"] or ""
    unquoted = QUOTED.sub(" ", text)
    hits = {k: [] for k in "INVEST"}

    if m := I_F1.search(text): hits["I"].append(_hit("I-F1", "fail", m.group(0)))
    if m := I_F2.search(text): hits["I"].append(_hit("I-F2", "fail", m.group(0)))
    if m := I_C1.search(text): hits["I"].append(_hit("I-C1", "check", m.group(0)))

    if m := (N_C1.search(head) or N_C1b.search(head)): hits["N"].append(_hit("N-C1", "check", m.group(0)))
    if m := N_C2.search(head): hits["N"].append(_hit("N-C2", "check", m.group(0)))
    if m := N_C3.search(head): hits["N"].append(_hit("N-C3", "check", m.group(0)))

    if not benefit.strip():
        hits["V"].append(_hit("V-F1", "fail"))
    else:
        if m := V_F2.search(benefit.strip()): hits["V"].append(_hit("V-F2", "fail", m.group(0)))
        w, b = _strip_lead(want), _strip_lead(benefit)
        if w and (w == b or (len(w) > 10 and w in b)): hits["V"].append(_hit("V-F3", "fail", benefit.strip().rstrip(".")))
        if p["role"] and (m := V_INTERNAL.search(p["role"])) and not V_BENEFICIARY.search(benefit) and not re.search(r"\d", benefit):
            hits["V"].append(_hit("V-C1", "check", m.group(0)))

    if m := E_F1.search(unquoted): hits["E"].append(_hit("E-F1", "fail", m.group(0)))
    if m := E_F2.search(unquoted): hits["E"].append(_hit("E-F2", "fail", m.group(0)))
    if m := E_F3.search(unquoted):
        line = next(ln for ln in unquoted.splitlines() if "?" in ln)
        hits["E"].append(_hit("E-F3", "fail", BULLET.sub(r"\1", line).strip()))
    if m := E_C1.search(unquoted): hits["E"].append(_hit("E-C1", "check", m.group(0)))

    n_ac = len(p["acceptance_criteria"])
    if n_ac > 7: hits["S"].append(_hit("S-F1", "fail"))
    elif n_ac >= 6: hits["S"].append(_hit("S-C1", "check"))
    if len(S_JOIN.findall(want)) >= 2: hits["S"].append(_hit("S-C2", "check", want.rstrip(".")))
    if m := S_SCOPE.search(want): hits["S"].append(_hit("S-C3", "check", m.group(0)))

    if n_ac == 0:
        hits["T"].append(_hit("T-F1", "fail"))
    for c in p["acceptance_criteria"]:
        if (m := T_VAGUE.search(c)) and not re.search(r"\d", c):
            hits["T"].append(_hit("T-C1", "check", m.group(0)))
            break

    for k in "INVEST":
        hs = hits[k]
        verdict = "fail" if any(h["verdict"] == "fail" for h in hs) else "check" if hs else "pass"
        letters[k] = {
            "verdict": verdict,
            "rules": [h["rule"] for h in hs],
            "evidence": [e for h in hs for e in h["evidence"]],
            "rationale": "No rule fired." if not hs else f"Rules fired: {', '.join(h['rule'] for h in hs)}.",
            "fix": None if not hs else "See the rule definition in the agent file.",
        }
    from invest_eval import derive_overall  # local import keeps CLI usage simple
    out = {"schema_version": "1.0", "is_story": True, "parsed": p, "letters": letters,
           "overall": derive_overall({k: letters[k]["verdict"] for k in "INVEST"}),
           "questions": ["Can this ship without any other story being done first?"] if letters["I"]["verdict"] == "pass" else []}
    return out


if __name__ == "__main__":
    sys.path.insert(0, __import__("os").path.dirname(__file__))
    if len(sys.argv) >= 3 and sys.argv[1] == "--split":
        from invest_eval import LETTERS, load_golden, score_case
        bad = 0
        for s in load_golden(sys.argv[2]):
            rec = score_case(check_story(s["text"]), s)
            diffs = [f"{k}: got {rec['verdicts'][k]}, label {s['labels'][k]}" for k in LETTERS if rec["verdicts"][k] != s["labels"][k]]
            if diffs or rec["errors"]:
                bad += 1
                print(f"{s['id']} ({s['bucket']}): " + "; ".join(diffs + rec["errors"]))
        print(f"\n{bad} stories with any disagreement")
    else:
        print(json.dumps(check_story(sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()), indent=2))

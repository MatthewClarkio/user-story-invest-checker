"""Shared scoring library for the INVEST Checker harness.

Everything that decides pass/fail is deterministic code. No LLM grades verdicts.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
LETTERS = ["I", "N", "V", "E", "S", "T"]
VERDICTS = {"pass", "check", "fail", "abstain"}
OVERALLS = {"ready", "needs_review", "not_ready", "not_a_story"}
LETTER_KEYS = {"verdict", "rules", "evidence", "rationale", "fix"}


# ---------- golden set ----------
def load_golden(split: str) -> list[dict]:
    data = yaml.safe_load((ROOT / "golden" / f"{split}.yaml").read_text(encoding="utf-8"))
    stories = data["stories"]
    for s in stories:
        s["text"] = s["text"].rstrip("\n")
        assert set(s["labels"]) == set(LETTERS), f"{s['id']}: labels must cover all six letters"
        assert all(v in VERDICTS for v in s["labels"].values()), f"{s['id']}: bad label"
        assert derive_overall(s["labels"]) == s["overall"], f"{s['id']}: overall label inconsistent"
    return stories


def derive_overall(verdicts: dict) -> str:
    vals = [verdicts[k] for k in LETTERS]
    if all(v == "abstain" for v in vals):
        return "not_a_story"
    if "fail" in vals:
        return "not_ready"
    if "check" in vals:
        return "needs_review"
    return "ready"


# ---------- parsing model output ----------
def extract_json(output) -> dict:
    """Lenient on wrapping (code fences, stray prose), strict on structure."""
    if isinstance(output, dict):
        return output
    text = str(output).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("no JSON object found in output")
        text = text[start : end + 1]
    return json.loads(text)


def schema_errors(obj: dict) -> list[str]:
    errs = []
    if obj.get("schema_version") != "1.0":
        errs.append("schema_version must be '1.0'")
    if not isinstance(obj.get("is_story"), bool):
        errs.append("is_story must be boolean")
    parsed = obj.get("parsed")
    if not isinstance(parsed, dict) or not isinstance(parsed.get("acceptance_criteria"), list):
        errs.append("parsed.acceptance_criteria must be a list")
    letters = obj.get("letters")
    if not isinstance(letters, dict):
        return errs + ["letters missing"]
    for k in LETTERS:
        L = letters.get(k)
        if not isinstance(L, dict):
            errs.append(f"letters.{k} missing")
            continue
        missing = LETTER_KEYS - set(L)
        if missing:
            errs.append(f"letters.{k} missing keys {sorted(missing)}")
        if L.get("verdict") not in VERDICTS:
            errs.append(f"letters.{k}.verdict invalid: {L.get('verdict')!r}")
        if not isinstance(L.get("evidence", []), list) or not all(isinstance(e, str) for e in L.get("evidence", [])):
            errs.append(f"letters.{k}.evidence must be a list of strings")
        if not isinstance(L.get("rules", []), list):
            errs.append(f"letters.{k}.rules must be a list")
    if obj.get("overall") not in OVERALLS:
        errs.append(f"overall invalid: {obj.get('overall')!r}")
    elif not errs and obj["overall"] != derive_overall({k: letters[k]["verdict"] for k in LETTERS}):
        errs.append("overall is inconsistent with the letter verdicts")
    return errs


def _norm(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def grounding_errors(obj: dict, story: str) -> list[str]:
    """Every evidence string must be copied from the story (catches made-up evidence)."""
    hay = _norm(story)
    errs = []
    for k in LETTERS:
        for ev in obj.get("letters", {}).get(k, {}).get("evidence", []) or []:
            if isinstance(ev, str) and _norm(ev) and _norm(ev) not in hay:
                errs.append(f"{k}: evidence not found in story: {ev!r}")
    return errs


# ---------- scoring one case ----------
def score_case(output, story: dict) -> dict:
    """Returns a flat record used by both promptfoo asserts and the scorecard."""
    rec = {"id": story["id"], "bucket": story["bucket"], "parse_ok": False, "schema_ok": False,
           "grounded": False, "verdicts": {}, "overall": None, "errors": []}
    try:
        obj = extract_json(output)
        rec["parse_ok"] = True
    except Exception as e:  # noqa: BLE001
        rec["errors"].append(f"parse: {e}")
        return rec
    s_errs = schema_errors(obj)
    rec["schema_ok"] = not s_errs
    rec["errors"] += s_errs
    g_errs = grounding_errors(obj, story["text"])
    rec["grounded"] = not g_errs
    rec["errors"] += g_errs
    letters = obj.get("letters") or {}
    rec["verdicts"] = {k: (letters.get(k) or {}).get("verdict") for k in LETTERS}
    rec["overall"] = obj.get("overall")
    return rec

"""promptfoo custom provider that runs the rules-only baseline (no LLM, no API key).

Lets the whole harness run offline, and puts a "no AI" row in the compatibility matrix.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules_baseline import check_story  # noqa: E402


def call_api(prompt, options, context):
    return {"output": json.dumps(check_story(context["vars"]["story"]))}

"""promptfoo prompt function: the agent file is the system prompt, the story is the user turn.

Reading the agent file here (instead of templating it) means the exact file people download
is the exact file under test.
"""
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent / "agent" / "invest-checker.md"


def build(context):
    story = context["vars"]["story"]
    return [
        {"role": "system", "content": AGENT.read_text(encoding="utf-8")},
        {"role": "user", "content": f"MODE: json\n\n<story>\n{story}\n</story>"},
    ]

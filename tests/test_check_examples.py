"""The answer checks in test-studio/ against real answers whose verdict a person
decided (test-studio/check-examples.json).

An answer check is a regex, and a check that fails a correct answer gets
widened. Nothing pushed back the other way: a widened check could start
passing wrong answers and the gate would never show it. Each example is a saved
agent answer with the verdict it must get:
  "pass"                     every check passes
  "cites", "says", "never"   at least one check of that kind fails
So a change to a check must keep every verdict, with no API calls.
"""
import json
from pathlib import Path

import pytest

from studio_agent.eval import check_answer

STUDIO = Path(__file__).parent.parent / "test-studio"
QUESTIONS = {q["id"]: q for name in ("questions.json", "holdout.json")
             for q in json.loads((STUDIO / name).read_text())}
EXAMPLES = json.loads((STUDIO / "check-examples.json").read_text())


@pytest.mark.parametrize("example", EXAMPLES, ids=[f"{e['id']}-{e['expect']}-{i}" for i, e in enumerate(EXAMPLES)])
def test_a_check_gives_the_verdict_a_person_decided(example):
    failed = [check for check, ok in check_answer(example["answer"], QUESTIONS[example["id"]]) if not ok]
    if example["expect"] == "pass":
        assert failed == [], example["why"]
    else:
        assert any(check.startswith(example["expect"]) for check in failed), example["why"]

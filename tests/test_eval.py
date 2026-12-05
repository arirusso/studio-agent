"""The eval's answer checks: reading citations, and the cites / says / never checks.

The checks are plain functions, so most tests give them a written answer. The
last runs `eval --agent` with a scripted model, to check the report.
"""
import json

import pytest

from studio_agent import ask_agentic as agent
from studio_agent import cli
from studio_agent.eval import check_answer, citations

from fakes import ScriptedModel, connections_call, message, search_call


@pytest.mark.parametrize("answer, expected", [
    ("Turn Clock In on [SR-16 p49].", {"SR-16 p49"}),
    ("See [SR-16 p49, p61].", {"SR-16 p49", "SR-16 p61"}),  # a bare page takes the device before it
    ("[Fireface 802 p23; Fireface 802 p33]", {"Fireface 802 p23", "Fireface 802 p33"}),
    ("[MIDIHub clock] and [BeatStep Pro p49]", {"MIDIHub clock", "BeatStep Pro p49"}),
    ("[XR10 p65–66]", {"XR10 p65", "XR10 p66"}),  # a range, with an en dash
    ("[SR-16 p49-50, p61]", {"SR-16 p49", "SR-16 p50", "SR-16 p61"}),  # the device's own hyphen is no range
    ("A bare [p3] names no device.", set()),
    ("Keyboard to Anushri [connections].", {"connections"}),  # the connection list
    ("[connections; Anushri advanced-topics]", {"connections", "Anushri advanced-topics"}),
    ("No citations at all.", set()),
])
def test_citations(answer, expected):
    assert citations(answer) == expected


QUESTION = {
    "id": "bsp-sr16-clock",
    "needs": [["BeatStep Pro p49"], ["SR-16 p49", "SR-16 p61"]],
    "checks": {"says": [r"clock in.{0,40}\bon\b"],
               "never": [r"5-pin (DIN )?MIDI out(?!.{0,80}adapter)"]},
}


def failed(answer):
    return [check for check, ok in check_answer(answer, QUESTION) if not ok]


def test_a_good_answer_passes_every_check():
    answer = ("Set the BeatStep Pro to INT; it sends clock from MIDI out [BeatStep Pro p49]. "
              "On the SR-16, turn CLOCK IN on [SR-16 p49].")
    assert failed(answer) == []
    assert len(check_answer(answer, QUESTION)) == 4  # 2 needs + 1 says + 1 never


def test_each_need_must_be_cited():
    answer = "Turn CLOCK IN on [SR-16 p61]."  # cites the SR-16, not the BeatStep Pro
    assert failed(answer) == ["cites one of BeatStep Pro p49"]


def test_says_must_match():
    answer = "Use the BeatStep Pro [BeatStep Pro p49] and the SR-16 [SR-16 p49]."
    assert failed(answer) == [r"says /clock in.{0,40}\bon\b/"]


def test_never_catches_the_wrong_claim_but_not_the_adapter():
    good = "[BeatStep Pro p49] [SR-16 p49] Clock In on. The 5-pin MIDI out comes via the supplied adapter."
    bad = "[BeatStep Pro p49] [SR-16 p49] Clock In on. Use the 5-pin MIDI Out on the back."
    assert failed(good) == []
    assert failed(bad) == [r"never /5-pin (DIN )?MIDI out(?!.{0,80}adapter)/"]


def test_a_curly_apostrophe_matches_a_straight_one():
    q = {"needs": [], "checks": {"says": ["doesn't say"]}}
    assert check_answer("The manual doesn’t say.", q) == [("says /doesn't say/", True)]


def test_a_minus_sign_matches_a_hyphen():
    # Found in the test studio's eval: "−10 dBV" (U+2212) slipped past never /-10 ?dBV/.
    q = {"needs": [], "checks": {"never": ["-10 ?dBV"]}}
    assert check_answer("The aux send is −10 dBV.", q) == [("never /-10 ?dBV/", False)]


def test_markdown_bold_does_not_get_in_the_way():
    q = {"needs": [], "checks": {"says": ["main left out"]}}
    assert check_answer("Connect the **Main Left** output.", q) == [("says /main left out/", True)]


@pytest.mark.parametrize("cite", ["[MIDIpal debugging-apps]", "[MIDIpal Debugging apps]",
                                  "[MIDIpal *Debugging apps: MIDI monitor*]"])
def test_a_page_cited_by_its_heading_counts(cite):
    q = {"needs": [["MIDIpal debugging-apps"]]}
    assert check_answer(f"It passes MIDI through {cite}.", q) == [("cites one of MIDIpal debugging-apps", True)]


def test_a_cited_page_must_still_be_the_right_one():
    q = {"needs": [["MIDIpal debugging-apps"]]}
    assert check_answer("[MIDIpal overview] [MIDIpal debugging]", q)[0][1] is False


def test_no_answer_fails_its_checks_and_is_reported_apart_from_never():
    # None means the loop hit its turn cap. No claim was made, so no "never"
    # check fails, but "answered" does, or it would score as a pass.
    checks = check_answer(None, QUESTION)
    assert all(not ok for _, ok in checks)
    assert not any(check.startswith("never") for check, _ in checks)
    assert checks[-1][0].startswith("answered")


def test_agent_eval_reports_the_answer_checks(sample_index, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agent, "OpenAI", lambda: ScriptedModel(
        [search_call("CLOCK OUT pulses per quarter note", "TT-1")],
        [message("CLOCK OUT sends 24 pulses per quarter note.")],  # right, but cites nothing
    ))
    questions = [{"id": "tt1-clock", "kind": "single", "question": "What does CLOCK OUT send?",
                  "needs": [["TT-1 p3"]], "checks": {"says": ["24 pulses"]}}]
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(questions))

    cli.main(["eval", str(path), "--agent"])
    out = capsys.readouterr().out
    assert "(1 searches, 0 lookups, $" in out  # connections calls are counted too
    assert "answer 1/2" in out
    assert "failed: cites one of TT-1 p3" in out
    assert "| CLOCK OUT sends 24 pulses per quarter note." in out  # the answer, to judge the check by
    assert "kind        n    hit  recall  answer" in out
    assert "all         1   100%    100%     50%" in out


def test_a_connections_need_is_met_by_a_lookup_and_cited_as_connections(
        sample_index, wired, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agent, "OpenAI", lambda: ScriptedModel(
        [connections_call("TT-1")],
        [message("The TT-1's CLOCK OUT goes to the synth [connections].")],
    ))
    questions = [{"id": "tt1-wiring", "kind": "wiring", "question": "What does the TT-1 clock?",
                  "needs": [["connections"]], "checks": {}}]
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(questions))

    cli.main(["eval", str(path), "--agent"])
    out = capsys.readouterr().out
    assert "ok    wiring    tt1-wiring" in out
    assert "search number of each need: c  (0 searches, 1 lookups" in out
    assert "answer 1/1" in out


def test_plain_search_always_misses_a_connections_need(sample_index, tmp_path, capsys):
    questions = [{"id": "tt1-wiring", "kind": "wiring", "question": "What does the TT-1 clock?",
                  "needs": [["connections"]]}]
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(questions))

    cli.main(["eval", str(path)])
    assert "MISS  wiring    tt1-wiring" in capsys.readouterr().out

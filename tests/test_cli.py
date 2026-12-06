"""The studio-agent command: arguments reach the right code, and output makes sense.

The handlers are thin; what they call is tested elsewhere. These tests run
main() with an argument list, the way the installed script does.
"""
import json
import os
import subprocess
import sys

import openai
import pytest

from studio_agent import cli

from fakes import FakeOpenAI


def test_help_works_without_an_api_key():
    env = {k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"}
    out = subprocess.run([sys.executable, "-m", "studio_agent", "--help"],
                         env=env, check=True, capture_output=True, text=True).stdout
    for command in ["status", "index", "ask", "web", "eval"]:
        assert command in out


def test_a_command_is_required(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 2  # argparse's exit code for a usage error


@pytest.mark.parametrize("argv, handler", [
    (["status"], cli.status),
    (["index", "--full"], cli.index),
    (["ask", "a question", "--plain"], cli.ask),
    (["web"], cli.web),
    (["eval", "q.json", "--agent", "--kind", "cross"], cli.eval_),
])
def test_each_command_reaches_its_handler(argv, handler):
    args = cli.parser().parse_args(argv)
    assert args.run is handler


def test_ask_with_nothing_to_answer_from_says_what_to_do():
    with pytest.raises(SystemExit) as e:
        cli.main(["ask", "anything"])
    assert e.value.code.startswith("Nothing to answer from yet. Put your manuals in")
    assert "connections.yaml" in e.value.code  # the other way in, offered as an equal


def test_ask_with_only_a_connection_list_runs_the_agent(tmp_studio, wired, monkeypatch, capsys):
    # tmp_studio has manuals but no index; the connection list is enough.
    import studio_agent.ask_agentic as agent
    monkeypatch.setattr(agent, "ask_agentic", lambda question, model, log: {
        "answer": "The TT-1 clocks the Drum Machine. [connections]",
        "tokens_in": 0, "tokens_out": 0, "cost": 0.0})
    cli.main(["ask", "What does the TT-1 clock?"])
    out = capsys.readouterr().out
    assert "answering from the connection list" in out
    assert "The TT-1 clocks the Drum Machine. [connections]" in out


def test_ask_plain_still_needs_manuals(tmp_studio, wired):
    with pytest.raises(SystemExit) as e:
        cli.main(["ask", "anything", "--plain"])
    assert e.value.code == "No index yet. Run: studio-agent index"


def test_status_reports_the_connection_list(tmp_studio, wired, capsys):
    cli.main(["status"])
    assert "Connection list: 4 devices, 3 cables." in capsys.readouterr().out


def test_studio_option_picks_the_folder(tmp_path, capsys):
    cli.main(["status", "--studio", str(tmp_path / "Test Studio")])
    assert f"Studio folder:  {tmp_path / 'Test Studio'}" in capsys.readouterr().out


def test_index_then_status(tmp_studio, monkeypatch, capsys):
    manuals, index_dir = tmp_studio
    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)  # cli.index() imports OpenAI when it runs

    cli.main(["index"])
    out = capsys.readouterr().out
    assert "named 2 new manuals in manual-names.yaml" in out  # names first, then indexes
    assert "kept 0, indexed 2, removed 0" in out

    cli.main(["status"])
    out = capsys.readouterr().out
    assert "2 manuals:" in out and "TT-1 docs" in out
    assert "The index is up to date." in out
    assert "No connection list yet." in out


def test_eval_scores_a_questions_file(sample_index, tmp_path, capsys):
    questions = [{"id": "tt1-channel", "kind": "single",
                  "question": "How do I set the MIDI channel? Hold SHIFT and tap a pad",
                  "needs": [["TT-1 p4"]]}]
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(questions))
    cli.main(["eval", str(path)])
    out = capsys.readouterr().out
    assert out.startswith("ok  ")
    assert "all         1   100%    100%" in out


def test_status_reports_a_name_for_no_manual(tmp_studio, capsys):
    manuals, _ = tmp_studio
    (manuals.parent / "manual-names.yaml").write_text('"TT-1.pdf": "Tiny Tempo"\n"tt2.pdf": "TT-2"\n')
    cli.main(["status"])
    out = capsys.readouterr().out
    assert "Tiny Tempo           TT-1.pdf" in out
    assert "(no such manual)     tt2.pdf, named in manual-names.yaml" in out


def test_status_reports_devices_without_manuals_and_uncabled_manuals(tmp_studio, wired, capsys):
    cli.main(["status"])
    out = capsys.readouterr().out
    assert "  No manual yet for:\n    Synth\n    Drum Machine\n    Mixer\n" in out
    assert "  Manuals for gear not in the list:\n    TT-1 docs\n" in out

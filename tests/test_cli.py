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

from studio_agent import cli, config, search
from studio_agent.config import MANIFEST_FILE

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


def test_ask_with_no_index_says_what_to_do(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "MANIFEST_FILE", tmp_path / "missing.json")
    with pytest.raises(SystemExit) as e:
        cli.main(["ask", "anything"])
    assert e.value.code == "No index yet. Run: studio-agent index"


def test_index_then_status(tmp_studio, monkeypatch, capsys):
    manuals, index_dir = tmp_studio
    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)  # cli.index() imports OpenAI when it runs
    monkeypatch.setattr(config, "INDEX_DIR", index_dir)
    monkeypatch.setattr(search, "MANIFEST_FILE", index_dir / MANIFEST_FILE.name)

    cli.main(["index"])
    assert "kept 0, indexed 2, removed 0" in capsys.readouterr().out

    cli.main(["status"])
    out = capsys.readouterr().out
    assert "2 manuals:" in out and "TT-1 docs" in out
    assert out.rstrip().endswith("The index is up to date.")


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

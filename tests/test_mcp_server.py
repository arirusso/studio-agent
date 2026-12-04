"""mcp_server.py: the tools and prompt a chat app sees, called the way it calls them.

mcp's Client connects to the server in-process here, so these run the real
protocol handling without a subprocess; the last test starts `studio-agent mcp`
for real, as a chat app would. Search uses the fake index (sample_index).
"""
import asyncio
import os
import sys

import pytest
from mcp import Client, StdioServerParameters

from studio_agent import mcp_server

UP_TO_DATE = {"added": [], "changed": [], "removed": []}


def run(coro_fn, server):
    """Connect a client to the server and run coro_fn(client); asyncio.run drives the async code."""
    async def main():
        async with Client(server) as client:
            return await coro_fn(client)
    return asyncio.run(main())


def call(server, tool, **args):
    result = run(lambda c: c.call_tool(tool, args), server)
    return result.is_error, result.content[0].text


@pytest.fixture
def indexed(sample_index, monkeypatch):
    """The server, over the sample index, with the index reported up to date."""
    monkeypatch.setattr(mcp_server, "index_status", lambda: UP_TO_DATE)
    return mcp_server.server()


def test_the_rules_and_the_devices_reach_the_app(indexed):
    result = run(lambda c: c.list_tools(), indexed)
    assert {t.name for t in result.tools} == {"search_manuals", "list_devices", "connections"}
    instructions = indexed.instructions
    assert "trust them over your own training" in instructions
    assert "Indexed devices: TT-1, TT-1 docs." in instructions


def test_search_returns_labelled_excerpts_and_logs_the_call(indexed, capsys):
    error, text = call(indexed, "search_manuals", query="set the MIDI channel", device="TT-1")
    assert not error
    assert text.startswith("[TT-1 p4]\n")  # labels the model can cite
    out, err = capsys.readouterr()
    assert out == ""  # stdout is the protocol channel
    assert "studio-agent: search_manuals(query='set the MIDI channel', device='TT-1') -> TT-1 p4" in err


def test_device_is_a_plain_string_and_empty_means_all(indexed):
    # anyOf [string, null] reached Claude Desktop's chat as an untyped parameter,
    # and the device never arrived; a plain string type did.
    tools = run(lambda c: c.list_tools(), indexed).tools
    device = next(t for t in tools if t.name == "search_manuals").input_schema["properties"]["device"]
    assert device["type"] == "string"
    assert device["enum"] == ["TT-1", "TT-1 docs", ""]  # the valid names, where the model fills in the call
    _, text = call(indexed, "search_manuals", query="set the MIDI channel", device="")
    assert "[TT-1 docs " in text and "[TT-1 p" in text  # both manuals searched


def test_an_unknown_device_is_an_error_naming_the_real_ones(indexed):
    error, text = call(indexed, "search_manuals", query="clock", device="TT-2")
    assert error and "Known devices: TT-1, TT-1 docs" in text


def test_list_devices_warns_when_the_index_is_out_of_date(sample_index, monkeypatch):
    monkeypatch.setattr(mcp_server, "index_status", lambda: {**UP_TO_DATE, "added": ["SR-16"]})
    error, text = call(mcp_server.server(), "list_devices")
    assert not error and text.startswith("Manuals (search_manuals):\n  TT-1\n  TT-1 docs\n")
    assert "out of date (added: SR-16)" in text
    assert "No connection list yet." in text


def test_list_devices_includes_the_connection_list(sample_index, wired, monkeypatch):
    monkeypatch.setattr(mcp_server, "index_status", lambda: UP_TO_DATE)
    server = mcp_server.server()
    assert "Devices in the connection list: TT-1, Synth, Drum Machine, Mixer." in server.instructions
    error, text = call(server, "list_devices")
    assert not error
    assert 'Connection list (connections):\n  TT-1: manual "TT-1"\n  Synth: no manual' in text


def test_with_no_index_the_server_starts_and_says_what_to_do(monkeypatch):
    monkeypatch.setattr(mcp_server, "index_status", lambda: None)
    server = mcp_server.server()
    assert "No manuals are indexed yet." in server.instructions
    assert "No connection list yet" in server.instructions
    error, text = call(server, "search_manuals", query="clock")
    assert error and text.endswith("No index yet. Run: studio-agent index")


def test_the_prompt_carries_the_rules_and_the_question(indexed):
    result = run(lambda c: c.get_prompt("ask_the_studio", {"question": "Can the TT-1 send clock?"}), indexed)
    text = result.messages[0].content.text
    assert "Cite every claim" in text and text.endswith("Question: Can the TT-1 send clock?")


def test_the_command_speaks_only_mcp_on_stdout(tmp_path):
    # A chat app starts `studio-agent mcp` and reads stdout as protocol
    # messages, one JSON object per line. The SDK's client skips a line that
    # isn't one and hands the parse error to message_handler, so collect those:
    # there must be none. HOME points at an empty folder: no studio, no index,
    # and no API key needed to list tools.
    errors = []

    async def message_handler(message):
        if isinstance(message, Exception):
            errors.append(message)

    env = {**os.environ, "HOME": str(tmp_path)}
    params = StdioServerParameters(command=sys.executable, args=["-m", "studio_agent", "mcp"], env=env)

    async def main():
        async with Client(params, message_handler=message_handler) as client:
            return await client.list_tools()

    result = asyncio.run(main())
    assert {t.name for t in result.tools} == {"search_manuals", "list_devices", "connections"}
    assert errors == []


NAMES = ["BeatStep Pro", "SR-16", "Jupiter-6", "MiCO", "TT-1", "TT-1 docs"]


@pytest.mark.parametrize("query, named", [
    ("Jupiter-6 MIDI channel", "Jupiter-6"),
    ("sr-16 clock in", "SR-16"),                     # any case
    ("(SR-16) clock", "SR-16"),                      # punctuation around the name
    ("MIDI receive channel", None),                  # no device named
    ("Can the BeatStep Pro drive the SR-16?", None), # two devices: no guess
    ("TT-1 docs clock", "TT-1 docs"),                # "TT-1" is part of the longer name
    ("TT-1 clock", "TT-1"),
    ("microphone input", None),                      # "MiCO" isn't a word here
    ("SR-160 sampler", None),                        # nor "SR-16" here
])
def test_device_named_in(query, named):
    assert mcp_server.device_named_in(query, NAMES) == named


def test_a_query_naming_one_device_searches_only_its_manual(indexed, capsys):
    # Models leave out `device` and say they passed it; the query names it anyway.
    error, text = call(indexed, "search_manuals", query="TT-1 docs tap tempo")
    assert not error
    assert text.startswith("(Searched only the TT-1 docs manual")
    assert "[TT-1 p" not in text
    assert "filtered to 'TT-1 docs'" in capsys.readouterr().err


def test_a_device_argument_wins_over_the_query(indexed):
    _, text = call(indexed, "search_manuals", query="TT-1 docs tap tempo", device="TT-1")
    assert not text.startswith("(Searched only") and "[TT-1 docs " not in text


def test_a_search_of_all_manuals_suggests_the_device_argument(indexed):
    # Nothing named, nothing passed: the result nudges the model towards `device`.
    _, text = call(indexed, "search_manuals", query="set the MIDI channel")
    assert text.startswith('(Searched all manuals. To search one device\'s manual, pass its name '
                           'as device, for example device="TT-1".)')
    _, text = call(indexed, "search_manuals", query="set the MIDI channel", device="TT-1")
    assert text.startswith("[TT-1 p")  # no note when the model passed a device


def test_connections_lists_the_cables_of_one_device(sample_index, wired, monkeypatch, capsys):
    monkeypatch.setattr(mcp_server, "index_status", lambda: UP_TO_DATE)
    server = mcp_server.server()
    error, text = call(server, "connections", device="TT-1")
    assert not error
    assert "TT-1 CLOCK OUT → Drum Machine CLOCK IN" in text
    assert "Mixer" not in text  # not cabled to the TT-1
    assert "connections(device='TT-1')" in capsys.readouterr().err

    # The device parameter offers exactly the devices in the list, plus "" for all.
    tools = run(lambda c: c.list_tools(), server).tools
    [tool] = [t for t in tools if t.name == "connections"]
    assert tool.input_schema["properties"]["device"]["enum"] == ["TT-1", "Synth", "Drum Machine", "Mixer", ""]


def test_connections_with_an_unknown_device_is_an_error(sample_index, wired, monkeypatch):
    monkeypatch.setattr(mcp_server, "index_status", lambda: UP_TO_DATE)
    error, text = call(mcp_server.server(), "connections", device="TR-808")
    assert error
    assert "Unknown device 'TR-808'" in text and "Drum Machine" in text

"""Pipeline step 5, agentic: the loop around the model.

The model is scripted (ScriptedModel in fakes.py), so these tests decide what
it "asks for" and check what the loop does in reply: runs the search, sends
the results back, stops on a plain answer, adds up tokens, stops at the cap.
They can't check whether a real model would search well or answer well; the
eval with --agent does that, for money.

The searches are real, over the sample manuals with fake embeddings
(the sample_index fixture in conftest.py).
"""
import pytest

from studio_agent import ask_agentic as agent
from studio_agent.config import PRICES

from fakes import ScriptedModel, connections_call, message, search_call


@pytest.fixture
def use_model(sample_index, monkeypatch):
    """Make ask_agentic() talk to the given ScriptedModel instead of OpenAI."""
    def use(model):
        # ask_agentic() calls OpenAI() each time it runs, and Python looks the
        # name up in the module when it does, so replacing it here takes effect.
        monkeypatch.setattr(agent, "OpenAI", lambda: model)
        return model
    return use


def outputs(history):
    """The function_call_output items in a history: what the loop sent back."""
    return [item for item in history if isinstance(item, dict) and item.get("type") == "function_call_output"]


def test_runs_the_search_sends_results_back_then_stops_on_an_answer(use_model):
    model = use_model(ScriptedModel(
        [search_call("CLOCK OUT jack volt pulses per quarter note", "TT-1")],
        [message("CLOCK OUT sends 24 pulses per quarter note [TT-1 p3].")],
    ))
    result = agent.ask_agentic("What does the TT-1 clock output send?")

    assert result["answer"] == "CLOCK OUT sends 24 pulses per quarter note [TT-1 p3]."
    assert len(model.inputs) == 2  # one call that searched, one that answered

    [s] = result["searches"]
    assert (s["query"], s["device"]) == ("CLOCK OUT jack volt pulses per quarter note", "TT-1")
    assert s["results"][0]["page"] == 3

    # The second call resends everything: the question, the model's own request,
    # and the search results, matched to the request by call_id.
    question, request, [sent] = model.inputs[1][0], model.inputs[1][1], outputs(model.inputs[1])
    assert question == {"role": "user", "content": "What does the TT-1 clock output send?"}
    assert request.type == "function_call"
    assert sent["call_id"] == request.call_id
    assert sent["output"].startswith("[TT-1 p3]\n")  # the label the model cites


def test_runs_every_search_in_one_reply(use_model):
    model = use_model(ScriptedModel(
        [search_call("MIDI channel", "TT-1", call_id="a"), search_call("tap tempo", "TT-1 docs", call_id="b")],
        [message("Done.")],
    ))
    result = agent.ask_agentic("Two things at once")

    assert [s["device"] for s in result["searches"]] == ["TT-1", "TT-1 docs"]
    assert [o["call_id"] for o in outputs(model.inputs[1])] == ["a", "b"]


def test_an_unknown_device_goes_back_to_the_model_as_an_error(use_model):
    model = use_model(ScriptedModel(
        [search_call("clock", "TR-808")],
        [message("I couldn't find that device.")],
    ))
    result = agent.ask_agentic("Does the TR-808 have a clock input?")

    [sent] = outputs(model.inputs[1])
    assert sent["output"].startswith("Error: Unknown device 'TR-808'")
    assert result["searches"][0]["results"] == []
    assert result["answer"] == "I couldn't find that device."


def test_adds_up_tokens_and_cost_across_turns(use_model):
    use_model(ScriptedModel(
        [search_call("clock", "TT-1")],
        [message("Answer.")],
        tokens_in=1_000, tokens_out=50,  # per call, so twice that over two calls
    ))
    result = agent.ask_agentic("q", model="gpt-6-luna")

    assert (result["tokens_in"], result["tokens_out"]) == (2_000, 100)
    price_in, price_out = PRICES["gpt-6-luna"]
    assert result["cost"] == pytest.approx((2_000 * price_in + 100 * price_out) / 1_000_000)


def test_stops_at_the_turn_cap_without_an_answer(use_model):
    model = use_model(ScriptedModel([search_call("clock", "TT-1")]))  # searches forever
    result = agent.ask_agentic("q")

    assert len(model.inputs) == agent.MAX_TURNS
    assert len(result["searches"]) == agent.MAX_TURNS
    assert result["answer"] is None


def test_history_grows_every_turn(use_model):
    # Each call is stateless and resends the whole history, so input (and cost)
    # grows: question, then 2 more items (request + results) per search.
    model = use_model(ScriptedModel(
        [search_call("clock", "TT-1")], [search_call("channel", "TT-1")], [message("Answer.")],
    ))
    agent.ask_agentic("q")

    assert [len(i) for i in model.inputs] == [1, 3, 5]


def test_a_connections_call_gets_the_cable_list(use_model, wired):
    model = use_model(ScriptedModel(
        [connections_call("TT-1")],
        [search_call("TT-1 CLOCK OUT pulses", "TT-1", call_id="call_2")],
        [message("Yes [connections], 24 pulses per quarter note [TT-1 p3].")],
    ))
    result = agent.ask_agentic("What does the TT-1's clock drive?")

    [sent] = outputs(model.inputs[1])
    assert "TT-1 CLOCK OUT → Drum Machine CLOCK IN" in sent["output"]
    assert result["lookups"] == ["TT-1"]
    assert [s["device"] for s in result["searches"]] == ["TT-1"]  # searches stay separate


def test_with_no_index_search_is_still_offered_and_says_what_to_do():
    # A studio with only a connection list: the agent still starts, and a
    # search tells the model (and so the user) how to add manuals.
    assert "No manuals are indexed yet." in agent.search_tool()["description"]
    assert agent.run_search({"query": "clock", "device": None}) == ("No index yet. Run: studio-agent index", [])


def test_the_connections_tool_offers_the_devices_in_the_list(wired):
    tool = agent.connections_tool()
    assert tool["parameters"]["properties"]["device"]["enum"] == ["TT-1", "Synth", "Drum Machine", "Mixer", None]

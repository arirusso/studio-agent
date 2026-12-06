"""Agentic RAG: the model decides what to search for, in a loop.

It has two tools: search (retrieval over the manuals) and connections (a
lookup in the studio's connection list, connections.py).

Each turn:
  1. model call: question + everything so far  -> model replies
  2. if the reply asks for search(...) or connections(...), our code runs it
     and adds the result to the history, then goes back to 1
  3. if the reply is plain text, that's the answer: stop
Capped at MAX_TURNS model calls.

Run:
  studio-agent ask "Can the BeatStep Pro drive the SR-16's tempo?"
  studio-agent ask "..." --model gpt-6.1-sol
"""
import json

from openai import OpenAI

from studio_agent.ask import format_excerpts
from studio_agent.citation import location
from studio_agent.config import DEFAULT_CHAT_MODEL, PRICES
from studio_agent.connections import connections, load as load_connections
from studio_agent.search import has_index, indexed_devices, search, status_message

MAX_TURNS = 10

INSTRUCTIONS = """\
You answer questions about the user's music and audio gear (synths, drum machines, samplers, mixers, effects, audio interfaces and MIDI gear)
from two sources: its manuals (the search tool) and the list of how it's cabled (the
connections tool). Use either or both, as many times as you need.

- Every claim about a specific device or cable must come from a source. You may use
  general background knowledge (what MIDI clock is, for example) only to understand them.
- Cite each claim: an excerpt's label, for example [SR-16 p49], or [connections].
- Before saying how a device behaves or must be set, find the excerpt that describes
  that behaviour or setting and cite it. An excerpt that only names a feature (an
  overview, a feature list) doesn't support a claim about how it works.
- The connection list shows cables only, not a patchbay's normals or routing inside a
  device, so don't claim more than it shows.
- A lookup for one device shows only the cables touching it. To follow a signal or MIDI
  path through several devices, or to find why one doesn't arrive, look up each device
  along the way, both ends included, or every cable (null). A good cable at one end
  doesn't rule out a problem at the other.
- Don't answer that a signal can't get somewhere, or that a jack goes nowhere, from
  lookups of other devices: a device's own lookup, or every cable, is the only proof
  of what it's cabled to. Follow each cable out of the starting device first.
- When a signal or MIDI path runs through a device (an effect in an insert, a filter, a
  MIDI processor), search that device's manual for what it does to what comes in:
  whether it passes it on, and when.
- Before recommending a device for a role, such as master clock, search each
  candidate's manual for whether it can do it: what it sends from its outputs, not
  only its settings (a tempo setting doesn't show that it sends clock). Give the
  reason for your pick, with its citation.
- If the sources don't contain the answer, or contain only part of it, say so plainly
  and say what information is missing. Do not fill gaps from memory.
"""

# The tool as the model sees it. The device list comes from the index, so the
# model can only pass a name that exists (testing showed it will
# otherwise invent one). Strict mode needs every field in "required"; an
# optional field is expressed as "a value or null". A function rather than a
# constant, so the index is read when a question is asked, not on import.
def tools():
    return [search_tool(), connections_tool()]


def search_tool():
    # Offered even with no index (a studio with only a connection list): the
    # call then returns what to do, so the model can tell the user.
    names = indexed_devices()
    return {
        "type": "function",
        "name": "search",
        "description": (
            "Search the manuals for the user's music and audio gear. Returns the 5 most "
            "relevant excerpts, each labelled with its device and page. "
            + (f"Indexed devices: {', '.join(names)}." if names else "No manuals are indexed yet.")
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for."},
                "device": {
                    "type": ["string", "null"],
                    "enum": names + [None],
                    "description": "Search only this device's manual, or null for all.",
                },
            },
            "required": ["query", "device"],
            "additionalProperties": False,
        },
    }


def connections_tool():
    # The same enum trick as search: the model can only name a device that's
    # in the connection list (when there is one).
    loaded = load_connections()
    device = {"type": ["string", "null"],
              "description": "A device from the connection list, or null for every cable."}
    if loaded:
        device["enum"] = list(loaded[0]) + [None]
    return {
        "type": "function",
        "name": "connections",
        "description": (
            "Look up how the user's studio is cabled: the cables touching a device (or all "
            "cables, with null), each as sending jack → receiving jack, and which manual to "
            "search for each device. From the user's connection list, not from a manual. "
            "One device's lookup shows only its own cables: to follow a path through "
            "several devices, look up each one along it, or every cable."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"device": device},
            "required": ["device"],
            "additionalProperties": False,
        },
    }


def run_connections(args):
    """Run one connections lookup the model asked for. Returns the text for the model."""
    try:
        return connections(args["device"])
    except ValueError as e:
        return f"Error: {e}"  # sent back to the model, as with search


def run_search(args):
    """Run one search the model asked for. Returns (text for the model, chunks)."""
    if not has_index():
        return status_message(None), []  # "No index yet. Run: studio-agent index"
    try:
        chunks = search(args["query"], args["device"])
    except ValueError as e:
        return f"Error: {e}", []  # sent back to the model, so it can correct itself
    return format_excerpts(chunks), chunks


def cost(model, tokens_in, tokens_out):
    """Approximate dollars for a run, from the prices in config.py."""
    price_in, price_out = PRICES[model]
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


# log=lambda line: None is a do-nothing function, like ->(line) {} in Ruby.
# The CLI passes print instead, to show progress as it happens.
def ask_agentic(question, model=DEFAULT_CHAT_MODEL, log=lambda line: None):
    """Run the loop. Returns a dict, so the CLI and the web page can each show it:
      answer      the final text, or None if the loop hit MAX_TURNS
      searches    every search the model made, in order: query, device, results
      lookups     the device of every connections call, in order (None: all)
      tokens_in, tokens_out, cost
    """
    client = OpenAI()
    tool_list = tools()
    history = [{"role": "user", "content": question}]  # resent in full every turn
    searches, lookups = [], []
    tokens_in = tokens_out = 0
    answer = None

    for turn in range(1, MAX_TURNS + 1):
        response = client.responses.create(
            model=model, instructions=INSTRUCTIONS, tools=tool_list, input=history
        )
        u = response.usage
        tokens_in += u.input_tokens
        tokens_out += u.output_tokens
        log(f"turn {turn}: {u.input_tokens:,} in, {u.output_tokens:,} out")

        history += response.output  # keep the model's own output, tool requests included
        calls = [item for item in response.output if item.type == "function_call"]

        if not calls:  # plain text reply: the model has decided it's done
            answer = response.output_text
            break

        for call in calls:
            args = json.loads(call.arguments)  # arguments arrive as a JSON string
            if call.name == "connections":
                text = run_connections(args)
                lookups.append(args["device"])
                cables = sum(" → " in line or " ↔ " in line for line in text.splitlines())
                log(f"  connections({call.arguments}) -> {cables} cables")
            else:
                text, chunks = run_search(args)
                searches.append({"query": args["query"], "device": args["device"], "results": chunks})
                pages = ", ".join(f"{c['device']} {location(c)}" for c in chunks) or text
                log(f"  search({call.arguments}) -> {pages}")
            history.append({"type": "function_call_output", "call_id": call.call_id, "output": text})

    return {
        "answer": answer,
        "searches": searches,
        "lookups": lookups,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost": cost(model, tokens_in, tokens_out),
    }

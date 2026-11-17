"""Agentic RAG: the model decides what to search for, in a loop.

Each turn:
  1. model call: question + everything so far  -> model replies
  2. if the reply asks for search(...), our code runs it and adds the results
     to the history, then goes back to 1
  3. if the reply is plain text, that's the answer: stop
Capped at MAX_TURNS model calls.

Run:
  .venv/bin/python ask_agentic.py "Can the BeatStep Pro drive the SR-16's tempo?"
  .venv/bin/python ask_agentic.py "..." --model gpt-6.1-sol
"""
import argparse
import json

from openai import OpenAI

from ask import format_excerpts
from citation import location
from config import CHAT_MODELS, DEFAULT_CHAT_MODEL, PRICES
from search import DEVICES, search

MAX_TURNS = 10

INSTRUCTIONS = """\
You answer questions about music equipment using excerpts from the equipment manuals.
Use the search tool to find excerpts. You can search as many times as you need.

- Every claim about a specific device must come from an excerpt. You may use general
  background knowledge (what MIDI clock is, for example) only to understand the excerpts.
- Cite each claim with the excerpt's label, for example [SR-16 p49].
- If the manuals don't contain the answer, or contain only part of it, say so plainly
  and say what information is missing. Do not fill gaps from memory.
"""

# The tool as the model sees it. The device list comes from the index, so the
# model can only pass a name that exists (testing showed it will
# otherwise invent one). Strict mode needs every field in "required"; an
# optional field is expressed as "a value or null".
TOOLS = [
    {
        "type": "function",
        "name": "search",
        "description": (
            "Search the indexed equipment manuals. Returns the 5 most relevant excerpts, "
            "each labelled with its device and page. "
            f"Indexed devices: {', '.join(DEVICES)}."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for."},
                "device": {
                    "type": ["string", "null"],
                    "enum": DEVICES + [None],
                    "description": "Search only this device's manual, or null for all.",
                },
            },
            "required": ["query", "device"],
            "additionalProperties": False,
        },
    }
]


def run_search(call):
    """Run one search the model asked for. Returns (text for the model, chunks)."""
    args = json.loads(call.arguments)  # arguments arrive as a JSON string
    try:
        chunks = search(args["query"], args["device"])
    except ValueError as e:
        return f"Error: {e}", []  # sent back to the model, so it can correct itself
    return format_excerpts(chunks), chunks


def ask_agentic(question, model=DEFAULT_CHAT_MODEL):
    client = OpenAI()
    history = [{"role": "user", "content": question}]  # resent in full every turn
    tokens_in = tokens_out = 0

    for turn in range(1, MAX_TURNS + 1):
        response = client.responses.create(
            model=model, instructions=INSTRUCTIONS, tools=TOOLS, input=history
        )
        u = response.usage
        tokens_in += u.input_tokens
        tokens_out += u.output_tokens
        print(f"turn {turn}: {u.input_tokens:,} in, {u.output_tokens:,} out")

        history += response.output  # keep the model's own output, tool requests included
        calls = [item for item in response.output if item.type == "function_call"]

        if not calls:  # plain text reply: the model has decided it's done
            return response.output_text, tokens_in, tokens_out

        for call in calls:
            text, chunks = run_search(call)
            pages = ", ".join(f"{c['device']} {location(c)}" for c in chunks) or text
            print(f"  search({call.arguments}) -> {pages}")
            history.append({"type": "function_call_output", "call_id": call.call_id, "output": text})

    return None, tokens_in, tokens_out  # hit the cap without a final answer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Answer a question from the manuals (agentic RAG).")
    parser.add_argument("question")
    parser.add_argument("--model", choices=CHAT_MODELS, default=DEFAULT_CHAT_MODEL)
    args = parser.parse_args()

    answer, tokens_in, tokens_out = ask_agentic(args.question, args.model)

    if answer is None:
        print(f"\nStopped after {MAX_TURNS} turns without a final answer.")
    else:
        print(f"\n{answer}")

    price_in, price_out = PRICES[args.model]
    cost = (tokens_in * price_in + tokens_out * price_out) / 1_000_000
    print(f"\n[{args.model}: {tokens_in:,} in, {tokens_out:,} out in total, about ${cost:.4f}]")

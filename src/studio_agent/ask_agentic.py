"""Agentic RAG: the model decides what to search for, in a loop.

Each turn:
  1. model call: question + everything so far  -> model replies
  2. if the reply asks for search(...), our code runs it and adds the results
     to the history, then goes back to 1
  3. if the reply is plain text, that's the answer: stop
Capped at MAX_TURNS model calls.

Run:
  .venv/bin/python -m studio_agent.ask_agentic "Can the BeatStep Pro drive the SR-16's tempo?"
  .venv/bin/python -m studio_agent.ask_agentic "..." --model gpt-6.1-sol
"""
import argparse
import json
import sys

from openai import OpenAI

from studio_agent.ask import format_excerpts
from studio_agent.citation import location
from studio_agent.config import CHAT_MODELS, DEFAULT_CHAT_MODEL, PRICES
from studio_agent.search import devices, index_status, search, status_message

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
# optional field is expressed as "a value or null". A function rather than a
# constant, so the index is read when a question is asked, not on import.
def tools():
    return [{
        "type": "function",
        "name": "search",
        "description": (
            "Search the indexed equipment manuals. Returns the 5 most relevant excerpts, "
            "each labelled with its device and page. "
            f"Indexed devices: {', '.join(devices())}."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for."},
                "device": {
                    "type": ["string", "null"],
                    "enum": devices() + [None],
                    "description": "Search only this device's manual, or null for all.",
                },
            },
            "required": ["query", "device"],
            "additionalProperties": False,
        },
    }]


def run_search(args):
    """Run one search the model asked for. Returns (text for the model, chunks)."""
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
      tokens_in, tokens_out, cost
    """
    client = OpenAI()
    tool_list = tools()
    history = [{"role": "user", "content": question}]  # resent in full every turn
    searches = []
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
            text, chunks = run_search(args)
            searches.append({"query": args["query"], "device": args["device"], "results": chunks})
            pages = ", ".join(f"{c['device']} {location(c)}" for c in chunks) or text
            log(f"  search({call.arguments}) -> {pages}")
            history.append({"type": "function_call_output", "call_id": call.call_id, "output": text})

    return {
        "answer": answer,
        "searches": searches,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost": cost(model, tokens_in, tokens_out),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Answer a question from the manuals (agentic RAG).")
    parser.add_argument("question")
    parser.add_argument("--model", choices=CHAT_MODELS, default=DEFAULT_CHAT_MODEL)
    args = parser.parse_args()

    status = index_status()
    if status is None:
        sys.exit(status_message(status))  # sys.exit with a string prints it and exits with status 1
    if warning := status_message(status):  # := assigns and tests in one go
        print(f"{warning}\n")

    result = ask_agentic(args.question, args.model, log=print)

    if result["answer"] is None:
        print(f"\nStopped after {MAX_TURNS} turns without a final answer.")
    else:
        print(f"\n{result['answer']}")

    print(f"\n[{args.model}: {result['tokens_in']:,} in, {result['tokens_out']:,} out in total, "
          f"about ${result['cost']:.4f}]")

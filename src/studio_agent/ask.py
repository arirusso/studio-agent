"""Plain RAG: one search, chosen by our code, then one chat call.

  question -> search() -> top 5 chunks -> chat model reads question + chunk text -> answer

Run:
  .venv/bin/python -m studio_agent.ask "How do I make the SR-16 follow an external MIDI clock?"
  .venv/bin/python -m studio_agent.ask "..." --model gpt-6.1-sol
"""
import argparse
import sys

from openai import OpenAI

from studio_agent.citation import location
from studio_agent.config import CHAT_MODELS, DEFAULT_CHAT_MODEL, PRICES
from studio_agent.search import index_status, search, status_message

# Sent as the "instructions" (the system prompt): rules for every question.
INSTRUCTIONS = """\
You answer questions about music equipment using only the manual excerpts provided.

- Every claim about a specific device must come from an excerpt. You may use general
  background knowledge (what MIDI clock is, for example) only to understand the excerpts.
- Cite each claim with the excerpt's label, for example [SR-16 p49].
- If the excerpts don't contain the answer, or contain only part of it, say so plainly
  and say what information is missing. Do not fill gaps from memory.
"""


def format_excerpts(chunks):
    """The chunks as the model sees them: a label line, then the text."""
    return "\n\n".join(f"[{c['device']} {location(c)}]\n{c['text']}" for c in chunks)


def ask(question, model=DEFAULT_CHAT_MODEL):
    """Returns (chunks used, model response)."""
    chunks = search(question)  # our code decides what to retrieve: the question, as is
    prompt = f"Excerpts:\n\n{format_excerpts(chunks)}\n\nQuestion: {question}"
    response = OpenAI().responses.create(model=model, instructions=INSTRUCTIONS, input=prompt)
    return chunks, response


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Answer a question from the manuals (plain RAG).")
    parser.add_argument("question")
    parser.add_argument("--model", choices=CHAT_MODELS, default=DEFAULT_CHAT_MODEL)
    args = parser.parse_args()

    status = index_status()
    if status is None:
        sys.exit(status_message(status))
    if warning := status_message(status):
        print(f"{warning}\n")

    chunks, response = ask(args.question, args.model)

    print("Retrieved:")
    for c in chunks:
        print(f"  {c['score']:.3f}  {c['device']} {location(c)}")

    print(f"\n{response.output_text}\n")

    u = response.usage
    price_in, price_out = PRICES[args.model]
    cost = (u.input_tokens * price_in + u.output_tokens * price_out) / 1_000_000
    print(f"[{args.model}: {u.input_tokens:,} in, {u.output_tokens:,} out "
          f"({u.output_tokens_details.reasoning_tokens} reasoning), about ${cost:.4f}]")

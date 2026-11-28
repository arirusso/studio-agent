"""Plain RAG: one search, chosen by our code, then one chat call.

  question -> search() -> top 5 chunks -> chat model reads question + chunk text -> answer

Kept for comparison with the agent. Run:
  studio-agent ask --plain "How do I make the SR-16 follow an external MIDI clock?"
"""
from openai import OpenAI

from studio_agent.citation import location
from studio_agent.config import DEFAULT_CHAT_MODEL
from studio_agent.search import search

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

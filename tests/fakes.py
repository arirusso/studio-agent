"""Stand-ins for the OpenAI client, so tests need no API key and cost nothing."""
import hashlib
import json
import math
import re
from types import SimpleNamespace

DIMS = 256


def fake_embedding(text):
    """A toy embedding: each word adds 1 to one of 256 slots, then scale to length 1.

    Texts that share words get similar vectors, so a search finds the page that
    uses the query's words. A real embedding model goes further: it matches
    meaning ("tempo" and "BPM"), which this can't. That's what the eval measures.
    """
    vector = [0.0] * DIMS
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        # hashlib, not Python's hash(): hash() of a string changes from run to run.
        slot = int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMS
        vector[slot] += 1
    length = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / length for x in vector]


class FakeOpenAI:
    """Answers embeddings.create() like OpenAI() does, using fake_embedding,
    and responses.create() as naming.py asks it: every file name is fine."""

    def __init__(self):
        self.embeddings = SimpleNamespace(create=self._create)
        self.responses = SimpleNamespace(create=self._respond)
        self.calls = 0

    def _respond(self, **kwargs):
        text = json.dumps({"devices": [], "name": "", "file_name_is_fine": True})
        return SimpleNamespace(output_text=text, usage=SimpleNamespace(input_tokens=100, output_tokens=10))

    def _create(self, model, input):
        self.calls += 1
        texts = [input] if isinstance(input, str) else input  # one text, or a batch
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=fake_embedding(t)) for t in texts],
            usage=SimpleNamespace(total_tokens=sum(len(t.split()) for t in texts)),
        )


class ScriptedModel:
    """Answers responses.create() like OpenAI() does, with replies written in advance.

    Each reply is a list of output items, made with search_call() and message().
    A reply with a search_call in it asks the loop to run a search; a reply
    with only a message is a final answer. Once the script runs out, the last
    reply is repeated (useful for a model that never stops searching).
    """

    def __init__(self, *replies, tokens_in=100, tokens_out=10):
        self.replies = list(replies)
        self.usage = SimpleNamespace(input_tokens=tokens_in, output_tokens=tokens_out)
        self.inputs = []  # what each call sent: one list of history items per call
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, model, instructions, tools, input):
        # list(input) copies it: the loop keeps adding to the same history list,
        # so storing the list itself would show only its final state.
        self.inputs.append(list(input))
        output = self.replies[min(len(self.inputs), len(self.replies)) - 1]
        # output_text is the SDK's shortcut: all the message text joined together.
        text = "".join(part.text for item in output if item.type == "message" for part in item.content)
        return SimpleNamespace(output=output, output_text=text, usage=self.usage)


def search_call(query, device=None, call_id="call_1"):
    """An output item asking for search(query, device). Arguments arrive as a JSON string."""
    return SimpleNamespace(type="function_call", name="search", call_id=call_id,
                           arguments=json.dumps({"query": query, "device": device}))


def message(text):
    """An output item with plain text: the model's answer."""
    return SimpleNamespace(type="message", role="assistant",
                           content=[SimpleNamespace(type="output_text", text=text)])


def connections_call(device=None, call_id="call_1"):
    """An output item asking for connections(device)."""
    return SimpleNamespace(type="function_call", name="connections", call_id=call_id,
                           arguments=json.dumps({"device": device}))


class NamingModel:
    """Answers naming.py's question with a reply written in advance for each
    file name, and records each prompt."""

    def __init__(self, replies):
        self.replies = replies  # {file name: {"devices": [...], "name": ..., "file_name_is_fine": ...}}
        self.prompts = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, model, instructions, input, text):
        self.prompts.append(input)
        file_name = input.splitlines()[0].removeprefix("File name: ")
        return SimpleNamespace(output_text=json.dumps(self.replies[file_name]),
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=20))


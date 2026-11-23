"""Stand-ins for the OpenAI client, so tests need no API key and cost nothing."""
import hashlib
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
    """Answers embeddings.create() like OpenAI() does, using fake_embedding."""

    def __init__(self):
        self.embeddings = SimpleNamespace(create=self._create)
        self.calls = 0

    def _create(self, model, input):
        self.calls += 1
        texts = [input] if isinstance(input, str) else input  # one text, or a batch
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=fake_embedding(t)) for t in texts],
            usage=SimpleNamespace(total_tokens=sum(len(t.split()) for t in texts)),
        )

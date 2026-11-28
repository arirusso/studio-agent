import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from studio_agent import ask_agentic
from studio_agent import search

REPO = Path(__file__).parent.parent

# A tiny index: three chunks with 3-dimensional unit vectors instead of 1536.
CHUNKS = [
    {"device": "SR-16", "page": 1, "text": "clock"},
    {"device": "MX822", "page": 2, "text": "master level"},
    {"device": "SR-16", "page": 3, "text": "pads"},
]
VECTORS = np.array([[1, 0, 0], [0.6, 0.8, 0], [0, 1, 0]], dtype=np.float32)


def fake_client(query_vector):
    """Stands in for OpenAI(): every embedding request returns query_vector."""
    response = SimpleNamespace(data=[SimpleNamespace(embedding=query_vector)])
    embeddings = SimpleNamespace(create=lambda model, input: response)
    return SimpleNamespace(embeddings=embeddings)


@pytest.fixture
def fake_index(monkeypatch):
    # monkeypatch undoes each setattr when the test ends.
    monkeypatch.setattr(search, "index", lambda: (VECTORS, CHUNKS))


def use_query_vector(monkeypatch, vector):
    monkeypatch.setattr(search, "client", lambda: fake_client(vector))


def test_importing_loads_nothing_and_needs_no_key():
    env = {k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"}
    code = "from studio_agent import search, ask_agentic, web; assert search.index.cache_info().currsize == 0"
    subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, check=True)


def test_results_come_best_first_with_scores(fake_index, monkeypatch):
    use_query_vector(monkeypatch, [1, 0, 0])
    results = search.search("anything")
    assert [(r["device"], r["page"]) for r in results] == [("SR-16", 1), ("MX822", 2), ("SR-16", 3)]
    assert [round(r["score"], 3) for r in results] == [1.0, 0.6, 0.0]


def test_k_limits_the_number_of_results(fake_index, monkeypatch):
    use_query_vector(monkeypatch, [1, 0, 0])
    assert len(search.search("anything", k=2)) == 2


def test_device_filter_puts_that_device_first(fake_index, monkeypatch):
    use_query_vector(monkeypatch, [0.6, 0.8, 0])  # closest to the MX822 chunk, then the others
    results = search.search("anything", device="SR-16", k=2)
    assert [(r["device"], r["page"]) for r in results] == [("SR-16", 3), ("SR-16", 1)]


def test_device_filter_never_pads_with_other_devices(fake_index, monkeypatch):
    # SR-16 has 2 chunks and k is 5: only those 2 may come back. (Before the fix,
    # the MX822 chunk filled a slot with a score of -inf.)
    use_query_vector(monkeypatch, [0.6, 0.8, 0])
    results = search.search("anything", device="SR-16")
    assert [(r["device"], r["page"]) for r in results] == [("SR-16", 3), ("SR-16", 1)]


def test_unknown_device_is_an_error_naming_the_known_ones(fake_index):
    with pytest.raises(ValueError, match="MX822, SR-16"):
        search.search("anything", device="Jupiter-8")


def test_tool_offers_exactly_the_indexed_devices(fake_index):
    [tool] = ask_agentic.tools()
    assert tool["parameters"]["properties"]["device"]["enum"] == ["MX822", "SR-16", None]

"""Steps 1-4 end to end on the sample manuals: extract, chunk, embed, search.

The embeddings are fake (see fakes.py): they match words, not meaning. So these
tests check that the pieces fit together and every result keeps its page; they
don't check how good retrieval is, which is the eval's job.
"""
import numpy as np
import pytest

import search
from chunk import chunk
from citation import location
from extract import extract
from index import embed, embedding_text

from fakes import FakeOpenAI
from fixtures.sample_manual import DEVICE


@pytest.fixture
def sample_index(sample_pdf, sample_markdown, monkeypatch):
    """Index both sample manuals with fake embeddings, and point search() at the result."""
    client = FakeOpenAI()
    chunks = chunk(extract(sample_pdf, DEVICE) + extract(sample_markdown, "TT-1 docs"))
    vectors, tokens = embed(client, [embedding_text(c) for c in chunks])
    monkeypatch.setattr(search, "index", lambda: (np.array(vectors, dtype=np.float32), chunks))
    monkeypatch.setattr(search, "client", lambda: client)
    return chunks, tokens


def top(query, device=None):
    r = search.search(query, device)[0]
    return f"{r['device']} {location(r)}"


def test_long_page_is_split_and_every_part_keeps_its_page(sample_index):
    chunks, _ = sample_index
    page5 = [c for c in chunks if c["device"] == DEVICE and c["page"] == 5]
    assert len(page5) > 1


def test_embed_counts_the_tokens_billed(sample_index):
    _, tokens = sample_index
    assert tokens > 0


def test_search_finds_the_page_that_answers(sample_index):
    assert top("How do I set the MIDI channel? Hold SHIFT and tap a pad") == "TT-1 p4"
    assert top("CLOCK OUT jack volt pulses per quarter note") == "TT-1 p3"


def test_search_finds_a_markdown_page_by_name(sample_index):
    assert top("tap tempo: press TAP four times") == "TT-1 docs clock"


def test_device_filter_keeps_results_to_one_manual(sample_index):
    results = search.search("channel", device="TT-1 docs")
    assert {r["device"] for r in results} == {"TT-1 docs"}
    assert {location(r) for r in results} == {"clock", "midi/channels"}

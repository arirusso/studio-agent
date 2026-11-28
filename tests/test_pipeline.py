"""Steps 1-4 end to end on the sample manuals: extract, chunk, embed, search.

The embeddings are fake (see fakes.py): they match words, not meaning. So these
tests check that the pieces fit together and every result keeps its page; they
don't check how good retrieval is, which is the eval's job.
"""
from studio_agent import search
from studio_agent.citation import location

from fixtures.sample_manual import DEVICE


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

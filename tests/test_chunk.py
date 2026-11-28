from studio_agent.chunk import CHUNK_CHARS, chunk, chunk_page


def page(text, page=7):
    return {"device": "SR-16", "page": page, "text": text}


def long_text(lines=200):
    # Numbered lines, so the tests can check order and overlap.
    return "\n".join(f"line {i:03} of a long page about MIDI clock" for i in range(lines))


def test_short_page_stays_whole_and_drops_blank_lines():
    chunks = chunk_page(page("  Tempo  \n\n\nClock source\n"))
    assert chunks == [{"device": "SR-16", "page": 7, "text": "Tempo\nClock source"}]


def test_long_page_splits_into_chunks_under_the_limit():
    chunks = chunk_page(page(long_text()))
    assert len(chunks) > 1
    assert all(len(c["text"]) <= CHUNK_CHARS for c in chunks)


def test_every_chunk_cites_the_same_page():
    chunks = chunk_page(page(long_text(), page=41))
    assert {(c["device"], c["page"]) for c in chunks} == {("SR-16", 41)}


def test_each_chunk_starts_with_the_end_of_the_one_before():
    chunks = [c["text"].splitlines() for c in chunk_page(page(long_text()))]
    for before, after in zip(chunks, chunks[1:]):
        assert after[0] in before  # the overlap repeats lines from the previous chunk


def test_no_line_is_lost():
    text = long_text()
    chunks = chunk_page(page(text))
    seen = {line for c in chunks for line in c["text"].splitlines()}
    assert seen == set(text.splitlines())


def test_chunk_flattens_several_pages_in_order():
    chunks = chunk([page("first", page=1), page("second", page=2)])
    assert [(c["page"], c["text"]) for c in chunks] == [(1, "first"), (2, "second")]

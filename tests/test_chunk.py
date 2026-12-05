from studio_agent.chunk import CHUNK_CHARS, MIN_CHARS, chunk, chunk_page, non_blank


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


def markdown(text):
    return {"device": "MIDIHub", "page": "transform", "text": text}  # a name, not a number: Markdown


def table(name, rows):
    return "\n".join([f"| {name} | Description |", "| --- | --- |"]
                     + [f"| {name} {i:03} | a parameter of the pipe |" for i in range(rows)])


def test_markdown_packs_short_blocks_into_one_chunk():
    chunks = chunk_page(markdown("# Transform\n\nConverts messages.\n\n- Note On\n- Program Change"))
    assert [c["text"] for c in chunks] == ["# Transform\nConverts messages.\n- Note On\n- Program Change"]


def test_markdown_starts_a_chunk_at_a_block_that_does_not_fit():
    # The Transform case: an intro and a short table, then a long table that won't fit beside them.
    intro = "# Transform\n\nIt can convert between these message types:\n\n" + table("Type", 5)
    params = table("Parameter", 40)  # about 1,800 characters: fits a chunk on its own
    assert len(params) < CHUNK_CHARS < len(intro) + len(params)
    chunks = chunk_page(markdown(intro + "\n\n" + params))
    assert [c["text"] for c in chunks] == ["\n".join(non_blank(intro)), params]


def test_markdown_splits_a_block_too_long_for_one_chunk_by_length():
    intro = "The parameters of the pipe, one per row, with what each one does. " * 4
    chunks = chunk_page(markdown(intro + "\n\n" + table("Parameter", 120)))
    assert chunks[0]["text"] == intro.strip()
    assert len(chunks) > 2 and all(len(c["text"]) <= CHUNK_CHARS for c in chunks)


def test_markdown_merges_a_very_short_chunk_into_its_neighbour():
    # The closing link would be a chunk of its own, since the table fills one.
    params = table("Parameter", 44)
    link = "[List of Pipes](quick-links.md)"
    assert len("# Transform\n" + params) <= CHUNK_CHARS < len("# Transform\n" + params + "\n" + link)
    chunks = chunk_page(markdown("# Transform\n\n" + params + "\n\n" + link))
    assert [c["text"].splitlines()[-1] for c in chunks] == ["[List of Pipes](quick-links.md)"]


def test_markdown_merges_a_very_short_first_chunk_into_the_next():
    chunks = chunk_page(markdown("Intro.\n\n" + table("Parameter", 120)))
    assert chunks[0]["text"].startswith("Intro.\n| Parameter | Description |")


def test_markdown_starts_a_chunk_at_a_heading():
    # The Shruthi case: a section's end ran on into the next section's start,
    # and the mix kept a one-line fact out of the top 5. Headings in a row
    # stay together with the text under them.
    connectors = "## Rear panel\n\n" + "\n".join(f"- **{n}**: a connector, described at some length." for n in range(1, 6))
    controls = "### Controls\n\n#### Pages\n\n" + "The parameters are edited by blocks of four, one per knob. " * 4
    chunks = chunk_page(markdown(connectors + "\n\n" + controls))
    assert [c["text"].splitlines()[0] for c in chunks] == ["## Rear panel", "### Controls"]
    assert chunks[1]["text"].splitlines()[1] == "#### Pages"


def test_markdown_starts_a_chunk_at_a_list_item():
    # The Shruthi case: one item of a connector list held the fact, and the
    # rest of the list (power-supply polarity) drowned it out.
    power = "-   **1**: DC power jack. " + "Mind the polarity of the supply. " * 6
    audio = ("-   **5**: Audio input. External audio goes through the filter and the VCA, "
             "so you hear nothing until a note or a sequence played by the synth opens the VCA. "
             "Use it to run a drum machine through the filter.")
    assert len(audio) > MIN_CHARS
    chunks = chunk_page(markdown("## Rear panel\n\n" + power + "\n" + audio))
    assert [c["text"].splitlines()[0] for c in chunks] == ["## Rear panel", audio]


def test_markdown_merges_a_short_list_item_into_the_one_before():
    # Under MIN_CHARS, an item joins the one before, as any short chunk does.
    power = "-   **1**: DC power jack. " + "Mind the polarity of the supply. " * 6
    chunks = chunk_page(markdown("## Rear panel\n\n" + power + "\n-   **4**: Audio output."))
    assert len(chunks) == 1

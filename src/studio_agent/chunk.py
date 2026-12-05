"""Pipeline step 2: split page records into chunks of about 500 tokens.

Chunks never cross a page boundary, so every chunk cites exactly one page.
A page short enough stays whole; a longer PDF page is split into equal parts,
each repeating the last few lines of the part before it (the overlap), so a
sentence cut at a split still appears whole in one of the two chunks. A
Markdown file is split where its structure changes instead (markdown_parts).

Run on its own to inspect the output:
  .venv/bin/python -m studio_agent.chunk
"""
import math
import re

LIST_ITEM = re.compile(r"\s*([-*+]|\d+\.)\s")  # "-   **5**: Line-level..." or "2. Press"
HEADING_LINE = re.compile(r"#{1,6}\s")  # a Markdown heading, "## Setup"
CHUNK_CHARS = 2000   # about 500 tokens, at roughly 4 characters per token
OVERLAP_CHARS = 300  # about 75 tokens carried over from the previous part
MIN_CHARS = 200      # a Markdown chunk shorter than this joins a neighbour


def chunk_page(record):
    """Split one page record into chunk records with the same device and page."""
    if isinstance(record["page"], str):  # a Markdown file (PDF pages are numbers)
        chunks = markdown_parts(record["text"])
    else:
        # Strip each line and drop blank ones: PyMuPDF leaves a lot of stray whitespace.
        chunks = split_lines(non_blank(record["text"]))
    return [
        {"device": record["device"], "page": record["page"], "text": "\n".join(c)}
        for c in chunks
    ]


def non_blank(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def size(lines):
    return len("\n".join(lines))


def split_lines(lines):
    """Lines as one part if they fit in a chunk, else equal parts with overlap."""
    if size(lines) <= CHUNK_CHARS:
        return [lines]
    # Each part holds its share of new text plus the overlap it repeats, so the
    # share is at most CHUNK_CHARS - OVERLAP_CHARS. Equal shares mean a 2,100-
    # character page becomes two similar parts, not one big part and a scrap.
    parts = math.ceil(size(lines) / (CHUNK_CHARS - OVERLAP_CHARS))
    share = size(lines) / parts

    chunks, current, new_chars = [], [], 0
    for line in lines:
        if new_chars >= share:
            chunks.append(current)
            current, new_chars = overlap(current), 0
        current.append(line)
        new_chars += len(line) + 1  # +1 for the newline
    chunks.append(current)
    return chunks


def markdown_parts(text):
    """A Markdown file's chunks, cut only between blocks, never inside one.

    The file is cut into blocks at blank lines (a paragraph, a list, a table).
    Blocks are packed into a chunk while they fit, and a block that doesn't fit
    starts the next chunk. A block too long for one chunk is split by length,
    as a PDF page is.

    Why: split by length alone, the MIDIHub's Transform page put its table of
    message types (Program Change among them) in one chunk with half of an
    unrelated parameter table, and the mix kept that chunk out of the top 5
    for a program-change question; on its own it made the top 5 (Dec 1, 2026).
    A heading also starts a chunk, so a chunk never runs on into the next
    section: the Shruthi's rear-panel list, followed by the start of
    "Controls and navigation" in one chunk, put its audio input's one line
    ("you won't hear anything until a note ... opens the VCA") in the top 5
    for only 4 of 33 of the agent's own queries; cut at the heading, 29 of 33
    (simulated, Dec 5, 2026); measured on a full reindex, 15 of 33, since every
    other chunk got sharper too. Tried before without the merge below (Dec 1):
    it made many tiny chunks (a "See Also" link, a heading and one line).

    A list item starts a chunk too: the line was one item of that list, and the
    other items (mostly power-supply polarity) still drowned it out. With
    that, 33 of 33. An item under MIN_CHARS joins the one before, so a list
    of short items still makes one chunk.
    """
    chunks, current = [], []
    for lines in blocks(text):
        # A heading or a list item starts a new chunk, unless the chunk so far
        # is only headings (keep "### Controls" with the "#### Pages" under it).
        starts = HEADING_LINE.match(lines[0]) or LIST_ITEM.match(lines[0])
        at_start = starts and not all(HEADING_LINE.match(l) for l in current)
        if current and (at_start or size(current + lines) > CHUNK_CHARS):
            chunks.append(current)
            current = []
        if size(lines) > CHUNK_CHARS:
            chunks += split_lines(lines)
        else:
            current += lines
    if current:
        chunks.append(current)

    # A chunk of a line or two (a closing "[List of Pipes](...)" link) has a
    # vector made almost only of its "MIDIHub section ..." header, so it
    # matches any MIDIHub query and wastes a slot. Merge it into a neighbour,
    # even if that goes a little past CHUNK_CHARS.
    merged = []
    for part in chunks:
        if merged and size(part) < MIN_CHARS:
            merged[-1] = merged[-1] + part
        elif merged and size(merged[-1]) < MIN_CHARS:  # a short first chunk joins the next
            merged[-1] = merged[-1] + part
        else:
            merged.append(part)
    return merged


def blocks(text):
    """A Markdown file's blocks, as lists of non-blank lines: the text between
    blank lines, with a list further split into its items."""
    for block in re.split(r"\n\s*\n", text):  # one or more blank lines
        item = []
        for line in non_blank(block):
            if LIST_ITEM.match(line) and item:
                yield item
                item = []
            item.append(line)
        if item:
            yield item


def overlap(lines):
    """The last lines of a part, up to OVERLAP_CHARS, to start the next part with."""
    tail = []
    for line in reversed(lines):
        if len("\n".join([line] + tail)) > OVERLAP_CHARS:
            break
        tail.insert(0, line)
    return tail


def chunk(records):
    return [c for record in records for c in chunk_page(record)]
    # ^ a nested comprehension: for each record, for each of its chunks. Like flat_map in Ruby.


if __name__ == "__main__":
    from extract import extract_all

    records = extract_all()
    chunks = chunk(records)

    sizes = sorted(len(c["text"]) for c in chunks)
    n = len(sizes)
    print(f"{len(records)} pages -> {n} chunks")
    print(f"chars per chunk: min {sizes[0]}, median {sizes[n // 2]}, max {sizes[-1]}")
    print(f"tiny chunks (under 200 chars): {sum(s < 200 for s in sizes)}")

    # Show one split page, with the start of each part, so the overlap is visible.
    split = [r for r in records if len(chunk_page(r)) > 1]
    sample = next(r for r in split if r["device"] == "SR-16")
    print(f"\n{len(split)} pages were split. Example: {sample['device']} page {sample['page']}")
    for i, c in enumerate(chunk_page(sample), 1):
        first = c["text"].splitlines()[:3]
        print(f"\n  part {i} ({len(c['text'])} chars) starts:")
        for line in first:
            print(f"    | {line}")

"""Pipeline step 1: pull text out of the manuals, one record per page.

Each record is a dict: {"device": ..., "page": ..., "text": ...}.
Chunking (step 2) takes these records; nothing after this step reads the sources.

The manuals are whatever is in the studio folder (studio.py): each PDF or
Markdown folder in ~/Studio Agent/Manuals, named after its device. A manual is
either:
  - a PDF: one record per PDF page, "page" is the page number (an int).
    Scans (needs_ocr() in ocr.py decides) are read from an OCR'd copy, or
    from their own text, with a warning, if OCR isn't installed. A ruled
    table is rebuilt as rows, one line per row (page_text(), below).
  - a folder of Markdown files (a docs site's source): one record per file,
    "page" is the file's path without ".md", for example "clock" (a str).
    A long file (a whole manual in one file) is split at its headings, one
    record per section, named file/heading: "clock/tap-tempo" (sections(),
    below). When the folder holds only that one file, a section is named by
    its heading alone, "oscillator-1": the file's name says nothing there.

Run on its own to inspect the output:
  .venv/bin/python -m studio_agent.extract                 # summary per device
  .venv/bin/python -m studio_agent.extract "SR-16" 41      # print one page in full
  .venv/bin/python -m studio_agent.extract MIDIHub clock   # a Markdown page, by name
"""
import re
import sys

import pymupdf

from studio_agent.ocr import OCRUnavailable, needs_ocr, ocr_pdf
from studio_agent.studio import manuals

# A Markdown file longer than this is split at its headings (sections()).
# About 5 chunks: every MIDIHub page is shorter, so the MIDIHub is unchanged;
# a Mutable Instruments manual (one file of up to 70,000 characters) is not.
SPLIT_CHARS = 10_000
# A section shorter than this joins the one before it, so a one-line
# "##### saw: Sawtooth" never becomes a page of its own.
MIN_SECTION_CHARS = 500

# A Markdown heading: "### Oscillator 1" gives ("###", "Oscillator 1").
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$", re.M)
# The other way to write a heading, underlined: "Reference" over "---------"
# is a level-2 heading, over "=========" level 1. Only after a blank line, so a
# rule under a paragraph isn't taken for one.
UNDERLINED = re.compile(r"(\A|\n\n)([^\n]*\S[^\n]*)\n(=+|-+)[ \t]*$", re.M)


def extract_pdf(path, device):
    """Return one record per PDF page that has any text."""
    records = []
    # "with" closes the file at the end of the block, like File.open with a block in Ruby.
    with pymupdf.open(path) as doc:
        for page in doc:
            text = page_text(page).strip()
            if text:
                # page.number counts from 0; +1 gives the PDF page number Preview shows.
                records.append({"device": device, "page": page.number + 1, "text": text})
    return records


def page_text(page):
    """A PDF page's text, with each ruled table rebuilt as rows.

    Plain get_text() reads a table in the order its cells were written, often a
    column at a time, so which value belongs to which row is lost; a blank cell
    shifts every value below it. find_tables() finds the table from its ruling
    lines, and each cell's words are read from inside its own box (the table's
    own extract() drops spaces), one line per row: "Aux send | 150 Ohm | +4 dBu".
    A blank cell stays blank, between two "|".
      1. skip the search on a page with no drawn lines: no ruling, no table
         to find, and find_tables() is slow
      2. if the page's text runs sideways (the SR-16's troubleshooting chart,
         printed landscape), turn the page so it reads left to right first;
         find_tables() garbles a sideways table
      3. walk the page's lines in reading order; a line inside a table is
         replaced by the whole table, once, where its first line was
    A page without tables is read exactly as before. Unruled tables (the
    SR-16's MIDI note lists) aren't found and stay as they were.
    """
    if not page.get_drawings():
        return page.get_text()
    original = page.rotation
    page.set_rotation((original + TURN.get(main_direction(page), 0)) % 360)
    try:
        tables = [t for t in page.find_tables().tables if t.col_count >= 2]
        return with_tables(page, tables) if tables else page.get_text()
    finally:
        page.set_rotation(original)  # the document is only open for reading, but leave it as found


# How far to turn a page (clockwise, in degrees) so text running in this
# direction reads left to right. A direction is a unit vector, y pointing down:
# (0, -1) is text running up the page.
TURN = {(0, -1): 90, (-1, 0): 180, (0, 1): 270}


def main_direction(page):
    """The direction most of the page's lines of text run in, (1, 0) for left to right."""
    directions = [tuple(round(d) for d in line["dir"])
                  for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]
    return max(set(directions), key=directions.count) if directions else (1, 0)


def with_tables(page, tables):
    """The page's text, each table's lines replaced by its rows.

    Goes line by line, not block by block: a block can run from inside a table
    to well below it (Fireface 802 p21). A line inside a table's box whose words
    aren't all in the table (a caption or heading inside the ruling) is kept.
    """
    # Tables are found on the page as shown (turned, if it was); text positions
    # are on the page as stored. The derotation matrix maps one to the other
    # (it does nothing on an unturned page).
    boxes = [pymupdf.Rect(t.bbox) * page.derotation_matrix for t in tables]
    rows = [table_rows(page, t) for t in tables]
    in_rows = [set(words(r)) for r in rows]
    out, placed = [], set()
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):  # an image block has no lines
            text = "".join(span["text"] for span in line["spans"])
            x0, y0, x1, y1 = line["bbox"]
            centre = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
            inside = next((i for i, box in enumerate(boxes) if centre in box), None)
            if inside is None or not set(words(text)) <= in_rows[inside]:
                out.append(text)
            elif inside not in placed:
                out.append(rows[inside])
                placed.add(inside)
    # A table with no line inside it (unlikely) goes at the end.
    out += [rows[i] for i in range(len(tables)) if i not in placed]
    return "\n".join(out)


def words(text):
    return re.findall(r"\w+", text)


def table_rows(page, table):
    """A table as text, one line per row, cells joined by " | ". A cell holds
    the words whose centre is inside its box, in reading order: clipping the
    text to the box instead lets a letter from the next cell in (MiCO p9)."""
    page_words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, n), in reading order
    def cell(box):
        if not box:
            return ""
        box = pymupdf.Rect(box) * page.derotation_matrix  # see with_tables()
        return " ".join(w[4] for w in page_words
                        if pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) in box)
    rows = [" | ".join(cell(box) for box in row.cells) for row in table.rows]
    return "\n".join(row for row in rows if row.replace("|", "").strip())  # drop empty rows


def extract_markdown(folder, device):
    """Return one record per Markdown file in the folder, at any depth, or per
    section of a long one."""
    records = []
    # rglob: recursive glob, like Dir.glob("**/*.md"). README.md is the repo's
    # own readme, not part of the manual.
    paths = [p for p in sorted(folder.rglob("*.md")) if p.name != "README.md"]
    for path in paths:
        text = path.read_text()
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # drop images: ![alt](url)
        text = re.sub(r"<[^>]+>", "", text)                 # drop inline HTML tags
        text = text.strip()
        if text:
            # with_suffix("") strips ".md"; as_posix() gives "a/b" style paths.
            page = path.relative_to(folder).with_suffix("").as_posix()
            page = page.removeprefix("docs/")  # MkDocs keeps pages in a docs/ folder
            records += [{"device": device, "page": name, "text": part}
                        for name, part in sections(text, page, prefix=len(paths) > 1)]
    return records


def slug(heading):
    """A heading as a citation-friendly name: "**Oscillator 1**" gives "oscillator-1"."""
    words = re.sub(r"[^a-z0-9]+", "-", heading.lower())  # anything but letters and digits: "-"
    return words.strip("-") or "section"


def sections(text, page, prefix=True):
    """One file's text as [(page name, text)]: the file whole if it's short,
    else one entry per section, named page/heading, or heading alone without
    the prefix (a manual that is one file: "oscillator-1", not "manual/oscillator-1").
    Citations show the name, and the model shortened "manual/advanced-topics"
    to "advanced-topics" anyway.

    Split at the file's top heading level; a section still over SPLIT_CHARS
    splits again at the next level, and so on. Text before the first heading
    keeps the file's own name. Short sections join the one before.
    """
    if len(text) <= SPLIT_CHARS:
        return [(page, text)]
    # Rewrite underlined headings as "## Reference", so there's one kind to split at.
    text = UNDERLINED.sub(lambda m: f"{m[1]}{'#' if m[3][0] == '=' else '##'} {m[2]}", text)
    levels = sorted({len(m[1]) for m in HEADING.finditer(text)})  # e.g. [2, 3, 4, 5] for ##, ###, ####, #####
    parts = split_at_headings(text, levels, title=None)

    joined = []
    for title, part in parts:
        if joined and len(part) < MIN_SECTION_CHARS:
            joined[-1] = (joined[-1][0], joined[-1][1] + "\n\n" + part)
        else:
            joined.append((title, part))

    named, seen = [], {}
    for title, part in joined:
        name = (f"{page}/{slug(title)}" if prefix else slug(title)) if title else page
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name += f"-{seen[name]}"  # a repeated heading: "overview-2"
        named.append((name, part))
    return named


def split_at_headings(text, levels, title):
    """[(heading or None, text)], cut before each heading of levels[0];
    a part still over SPLIT_CHARS is cut again at the next level.

    The text before the first cut (a section's own heading and intro, before
    its subsections) goes with the first subsection if it's short, so a bare
    "## Reference" doesn't end up on its own or at the end of the section before.
    """
    if not levels or len(text) <= SPLIT_CHARS:
        return [(title, text)]
    level, deeper = levels[0], levels[1:]
    # (?m)^ matches at each line start; (?=...) cuts before the heading and keeps it.
    pieces = re.split(rf"(?m)^(?=#{{{level}}}[ \t])", text)
    parts = []
    for piece in pieces:
        piece = piece.strip()
        if not piece:
            continue
        m = HEADING.match(piece)
        heading = m[2].replace("*", "").replace("`", "").strip() if m and len(m[1]) == level else title
        parts += split_at_headings(piece, deeper, heading)
    if len(parts) > 1 and parts[0][0] == title and len(parts[0][1]) < MIN_SECTION_CHARS:
        (_, intro), (first, rest) = parts[0], parts[1]
        parts[:2] = [(first, intro + "\n\n" + rest)]
    return parts


def extract(path, device):
    """Dispatch on the kind of source: a folder is Markdown, a file is a PDF."""
    if path.is_dir():
        return extract_markdown(path, device)
    return extract_pdf(path, device)


def extract_manual(device, path):
    """One manual's page records, read from an OCR'd copy if it's a scan."""
    if path.is_file() and needs_ocr(path):
        try:
            path = ocr_pdf(path)  # cached after the first run
        except OCRUnavailable as e:
            # Index what text the scan has rather than stop. The index won't
            # notice when OCR is installed later (the PDF hasn't changed), so
            # the warning says to rebuild.
            print(f"Warning: {device} looks like a scan, but OCR can't run: {e}.\n"
                  "  Indexing its own text, which may be poor. Once OCR works, "
                  "run: studio-agent index --full", file=sys.stderr)
    return extract(path, device)


def extract_all():
    """Every manual in the studio folder, as page records."""
    return [r for device, path in manuals().items() for r in extract_manual(device, path)]


if __name__ == "__main__":  # true only when run directly, not when imported
    records = extract_all()

    if len(sys.argv) == 3:
        device, page = sys.argv[1], sys.argv[2]
        page = int(page) if page.isdigit() else page  # PDF pages are ints, Markdown pages names
        match = [r for r in records if r["device"] == device and r["page"] == page]
        print(match[0]["text"] if match else f"No text for {device} page {page}")
        sys.exit()

    for device in manuals():
        mine = [r for r in records if r["device"] == device]
        chars = sum(len(r["text"]) for r in mine)
        # About 4 characters per token for English text: a rough estimate, not a count.
        print(f"{device:13} {len(mine):3} pages  {chars:7,} chars  ~{chars // 4:6,} tokens")
    total = sum(len(r["text"]) for r in records)
    print(f"{'total':13} {len(records):3} pages  {total:7,} chars  ~{total // 4:6,} tokens")

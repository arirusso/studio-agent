"""Pipeline step 1: pull text out of the manuals, one record per page.

Each record is a dict: {"device": ..., "page": ..., "text": ...}.
Chunking (step 2) takes these records; nothing after this step reads the sources.

The manuals are whatever is in the studio folder (studio.py): each PDF or
Markdown folder in ~/Studio Agent/Manuals, named after its device. A manual is
either:
  - a PDF: one record per PDF page, "page" is the page number (an int).
    Scans (needs_ocr() in ocr.py decides) are read from an OCR'd copy, or
    from their own text, with a warning, if OCR isn't installed.
  - a folder of Markdown files (a docs site's source): one record per file,
    "page" is the file's path without ".md", for example "clock" (a str).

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


def extract_pdf(path, device):
    """Return one record per PDF page that has any text."""
    records = []
    # "with" closes the file at the end of the block, like File.open with a block in Ruby.
    with pymupdf.open(path) as doc:
        for page in doc:
            text = page.get_text().strip()
            if text:
                # page.number counts from 0; +1 gives the PDF page number Preview shows.
                records.append({"device": device, "page": page.number + 1, "text": text})
    return records


def extract_markdown(folder, device):
    """Return one record per Markdown file in the folder, at any depth."""
    records = []
    for path in sorted(folder.rglob("*.md")):  # rglob: recursive glob, like Dir.glob("**/*.md")
        if path.name == "README.md":  # the repo's own readme, not part of the manual
            continue
        text = path.read_text()
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # drop images: ![alt](url)
        text = re.sub(r"<[^>]+>", "", text)                 # drop inline HTML tags
        text = text.strip()
        if text:
            # with_suffix("") strips ".md"; as_posix() gives "a/b" style paths.
            page = path.relative_to(folder).with_suffix("").as_posix()
            page = page.removeprefix("docs/")  # MkDocs keeps pages in a docs/ folder
            records.append({"device": device, "page": page, "text": text})
    return records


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

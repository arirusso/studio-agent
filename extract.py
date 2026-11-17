"""Pipeline step 1: pull text out of the manuals, one record per page.

Each record is a dict: {"device": ..., "page": ..., "text": ...}.
Chunking (step 2) takes these records; nothing after this step reads the sources.

A manual is either:
  - a PDF: one record per PDF page, "page" is the page number (an int).
    Scans (listed in NEEDS_OCR) are read from an OCR'd copy made by ocr.py.
  - a folder of Markdown files (a docs site's source): one record per file,
    "page" is the file's path without ".md", for example "clock" (a str).

Run on its own to inspect the output:
  .venv/bin/python extract.py                 # summary per device
  .venv/bin/python extract.py "SR-16" 41      # print one page in full
  .venv/bin/python extract.py MIDIHub clock   # a Markdown page, by name
"""
import re
import sys
from pathlib import Path

import pymupdf

from ocr import ocr_pdf

DOCS_DIR = Path(__file__).parent / "docs"

# Which file is which device. These names are what citations show and what
# the agent will pass as search(device=...), so keep them short and stable.
MANUALS = {
    "BeatStepPro_Manual_1_0_0_EN.pdf": "BeatStep Pro",
    "SR16 Reference Rev C.pdf": "SR-16",
    "MX822_UsersManual 8-1-17.pdf": "MX822",
    "845MG06.PDF": "MG06X",
    "DOD_Rubberneck_Owners_Manual.pdf": "Rubberneck",
    "Weber-MicroMASS.pdf": "MicroMASS",
    "_home_httpd_data_media-data_3_MarshallClass5AmplifierHeadManual-.pdf": "Class5",
    "fface_802_e.pdf": "Fireface 802",
    "heritage-OST-8.pdf": "OST-8",
    "knas-moisturizer.pdf": "Moisturizer",
    "mesa-cabclone.pdf": "CabClone",
    "mico_manual.pdf": "MiCO",
    "Roland Jupiter-6 Owner's Manual.pdf": "Jupiter-6",
    "QuadraVerb_owners_manual.pdf": "QuadraVerb",
    "akai-xr10-manual.pdf": "XR10",
    "midihub-docs": "MIDIHub",  # a git clone of github.com/BlokasLabs/midihub-docs
}

# Scans with no usable text layer. These are read from an OCR'd copy instead
# of the original. A file can have a text layer that is garbage (the QuadraVerb
# does), so this is a list we keep by hand rather than something we detect.
NEEDS_OCR = {  # {...} with no colons is a set, not a dict
    "Roland Jupiter-6 Owner's Manual.pdf",
    "QuadraVerb_owners_manual.pdf",
    "akai-xr10-manual.pdf",
}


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


def extract_all():
    records = []
    for filename, device in MANUALS.items():
        path = DOCS_DIR / filename
        if filename in NEEDS_OCR:
            path = ocr_pdf(path)  # cached after the first run
        records += extract(path, device)
    return records


if __name__ == "__main__":  # true only when run directly, not when imported
    records = extract_all()

    if len(sys.argv) == 3:
        device, page = sys.argv[1], sys.argv[2]
        page = int(page) if page.isdigit() else page  # PDF pages are ints, Markdown pages names
        match = [r for r in records if r["device"] == device and r["page"] == page]
        print(match[0]["text"] if match else f"No text for {device} page {page}")
        sys.exit()

    for device in MANUALS.values():
        mine = [r for r in records if r["device"] == device]
        chars = sum(len(r["text"]) for r in mine)
        # About 4 characters per token for English text: a rough estimate, not a count.
        print(f"{device:13} {len(mine):3} pages  {chars:7,} chars  ~{chars // 4:6,} tokens")
    total = sum(len(r["text"]) for r in records)
    print(f"{'total':13} {len(records):3} pages  {total:7,} chars  ~{total // 4:6,} tokens")

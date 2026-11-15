"""Pipeline step 1: pull text out of the manual PDFs, one record per page.

Each record is a dict: {"device": ..., "page": ..., "text": ...}.
Chunking (step 2) takes these records; nothing after this step reads PDFs.

Run on its own to inspect the output:
  .venv/bin/python extract.py                 # summary per device
  .venv/bin/python extract.py "SR-16" 41      # print one page in full
"""
import sys
from pathlib import Path

import pymupdf

DOCS_DIR = Path(__file__).parent / "docs"

# Which file is which device. These names are what citations show and what
# the agent will pass as search(device=...), so keep them short and stable.
MANUALS = {
    "BeatStepPro_Manual_1_0_0_EN.pdf": "BeatStep Pro",
    "SR16 Reference Rev C.pdf": "SR-16",
    "MX822_UsersManual 8-1-17.pdf": "MX822",
}


def extract(path, device):
    """Return one record per page that has any text."""
    records = []
    # "with" closes the file at the end of the block, like File.open with a block in Ruby.
    with pymupdf.open(path) as doc:
        for page in doc:
            text = page.get_text().strip()
            if text:
                # page.number counts from 0; +1 gives the PDF page number Preview shows.
                records.append({"device": device, "page": page.number + 1, "text": text})
    return records


def extract_all():
    records = []
    for filename, device in MANUALS.items():
        records += extract(DOCS_DIR / filename, device)
    return records


if __name__ == "__main__":  # true only when run directly, not when imported
    records = extract_all()

    if len(sys.argv) == 3:
        device, page = sys.argv[1], int(sys.argv[2])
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

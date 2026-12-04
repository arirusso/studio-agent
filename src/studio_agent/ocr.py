"""Pipeline step 0, for scanned manuals only: OCR a PDF so extract.py can read it.

needs_ocr() decides which PDFs are scans; ocr_pdf() makes the OCR'd copy.
extract.py calls ocr_pdf() for every PDF that needs_ocr() picks. The OCR'd
copy is cached in the app-state folder (studio.py), because OCR takes minutes
per manual and its result only changes when the scan does.

This is the one function the rest of the pipeline sees, so another OCR method
(a vision model, say) could replace it without changes elsewhere.

OCR is optional: ocrmypdf is the package's `ocr` extra, and it runs two
programs pip can't install (Tesseract and Ghostscript). If any of them is
missing, ocr_pdf() raises OCRUnavailable, and extract.py falls back to the
scan's own text.

Run on its own to OCR one file:
  .venv/bin/python -m studio_agent.ocr ~/"Studio Agent/Manuals/Jupiter-6.pdf"
Or to see the decision for some files, without OCR'ing anything:
  .venv/bin/python -m studio_agent.ocr --check ~/"Studio Agent/Manuals/"*.pdf
"""
import re
import sys
from functools import cache
from pathlib import Path

import pymupdf

from studio_agent.studio import state_dir


# The OCR decision. A good text layer has plenty of real words on a typical
# page; a scan has none, or a few stray ones, or a garbage layer from bad OCR
# (the QuadraVerb's: mostly symbols and fragments). Measured on 15 manuals
# (Nov 24, 2026): digital ones had 68 or more dictionary words per sampled
# page, the three scans 3 or fewer. The share of words that are real can't
# tell them apart: the XR10's few words are real, so its share (73%) looked
# like a digital manual's (78-89%).
SAMPLE_PAGES = 10        # spread through the document; enough to judge, quick to read
MIN_WORDS_PER_PAGE = 20  # dictionary words per sampled page, on average
WORDS_FILE = Path("/usr/share/dict/words")  # ships with macOS; other systems: see BACKLOG.md


class OCRUnavailable(Exception):
    """OCR can't run here: ocrmypdf, Tesseract or Ghostscript is missing."""


@cache
def dictionary():
    """The set of English words, lowercased, read once."""
    return {w.lower() for w in WORDS_FILE.read_text().split()}


def needs_ocr(path, words=None):
    """True if the PDF's text layer is missing or garbage, so it should be OCR'd.

    words is the set of real words to count against; tests pass a small one.
    """
    words = dictionary() if words is None else words
    with pymupdf.open(path) as doc:
        n = len(doc)
        if n == 0:
            return False
        k = min(n, SAMPLE_PAGES)
        # Page numbers spread evenly: for 91 pages, 0, 9, 18, ... 81.
        sample = sorted({i * n // k for i in range(k)})
        text = " ".join(doc[i].get_text() for i in sample)
    # Words of 3 letters or more: shorter ones match the dictionary by chance.
    found = sum(w.lower() in words for w in re.findall(r"[A-Za-z]{3,}", text))
    return found / len(sample) < MIN_WORDS_PER_PAGE


def ocr_dir():
    """The current studio's OCR cache (see studio.py)."""
    return state_dir() / "ocr"


def ocr_pdf(src):
    """Return the path of an OCR'd copy of src, making it if missing or out of date.

    Raises OCRUnavailable if a copy is needed and OCR can't run.
    """
    src = Path(src)
    out = ocr_dir() / src.name

    # Reuse the cached copy unless the original was modified after it was made.
    # st_mtime is the file's modification time, in seconds since 1970.
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out

    # Imported here, not at the top, so everything else works without the extra.
    try:
        import ocrmypdf
    except ImportError:
        raise OCRUnavailable("ocrmypdf isn't installed (in the checkout: pip install -e '.[ocr]')") from None

    ocr_dir().mkdir(parents=True, exist_ok=True)
    try:
        ocrmypdf.ocr(
            src,
            out,
            language="eng",
            # By default ocrmypdf refuses pages that already have any text. Some scans
            # do (the QuadraVerb's is garbage; the Jupiter-6 has a few stray marks), so
            # force_ocr throws that text away and OCRs every page from its image.
            force_ocr=True,
            deskew=True,        # straighten pages scanned at a slight angle
            rotate_pages=True,  # turn pages scanned sideways or upside down
            output_type="pdf",  # plain PDF; the default (PDF/A, for archiving) is slower
            progress_bar=False,
        )
    except ocrmypdf.exceptions.MissingDependencyError as e:  # Tesseract or Ghostscript
        raise OCRUnavailable(f"{e} (brew install ocrmypdf installs both programs it needs)") from None
    return out


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        for name in sys.argv[2:]:
            print(f"{'OCR ' if needs_ocr(name) else 'text'}  {name}")
    else:
        print(ocr_pdf(sys.argv[1]))

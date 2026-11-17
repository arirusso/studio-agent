"""Pipeline step 0, for scanned manuals only: OCR a PDF so extract.py can read it.

extract.py calls ocr_pdf() for manuals marked as scans in MANUALS. The OCR'd
copy is cached in ocr/ (git-ignored), because OCR takes minutes per manual and
its result only changes when the scan does.

This is the one function the rest of the pipeline sees, so another OCR method
(a vision model, say) could replace it without changes elsewhere.

Run on its own to OCR one file:
  .venv/bin/python ocr.py "docs/Roland Jupiter-6 Owner's Manual.pdf"
"""
import sys
from pathlib import Path

import ocrmypdf

OCR_DIR = Path(__file__).parent / "ocr"


def ocr_pdf(src):
    """Return the path of an OCR'd copy of src, making it if missing or out of date."""
    src = Path(src)
    out = OCR_DIR / src.name

    # Reuse the cached copy unless the original was modified after it was made.
    # st_mtime is the file's modification time, in seconds since 1970.
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out

    OCR_DIR.mkdir(exist_ok=True)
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
    return out


if __name__ == "__main__":
    print(ocr_pdf(sys.argv[1]))

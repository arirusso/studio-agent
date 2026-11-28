"""ocr.needs_ocr(): telling a scan from a PDF with a usable text layer.

Each test builds a small PDF and passes its own word list, so nothing depends
on the system's dictionary file. Whether the threshold suits real manuals was
checked on the real corpus (see the PR); these tests check the counting.
"""
import re

import pymupdf

from studio_agent.ocr import SAMPLE_PAGES, needs_ocr

from fixtures.sample_manual import PAGES

# Every word in the sample manual counts as real, plus nothing else.
WORDS = {w.lower() for page in PAGES for w in re.findall(r"[A-Za-z]+", page)}


def make_pdf(path, pages):
    """A PDF with one page per string; an empty string gives a page with no text."""
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_textbox(pymupdf.Rect(72, 72, 523, 770), text, fontsize=10)
        doc.save(path)
    return path


def test_a_manual_with_a_text_layer_needs_no_ocr(sample_pdf):
    assert not needs_ocr(sample_pdf, words=WORDS)


def test_pages_with_no_text_need_ocr(tmp_path):
    assert needs_ocr(make_pdf(tmp_path / "scan.pdf", [""] * 12), words=WORDS)


def test_a_garbage_text_layer_needs_ocr(tmp_path):
    garbage = "~:: lI1 ;;rn %T% _ii_ .,,. #0 c! ^^ tl] ' '' ~~~ " * 20  # plenty of text, no words
    assert needs_ocr(make_pdf(tmp_path / "garbage.pdf", [garbage] * 12), words=WORDS)


def test_a_few_real_words_per_page_still_need_ocr(tmp_path):
    # Like the XR10: what text there is is real, but there is almost none.
    pages = ["TT-1 Owner's Manual page"] * 12
    assert needs_ocr(make_pdf(tmp_path / "sparse.pdf", pages), words=WORDS)


def test_only_sampled_pages_are_read(tmp_path):
    # Text on pages the sample skips doesn't count. With 30 pages the sample
    # of 10 is pages 0, 3, 6, ... 27: text on exactly those passes, text on
    # 1, 4, 7, ... instead (just as much of it) doesn't.
    good = PAGES[4]  # the long troubleshooting page
    pages = [good if i % 3 == 0 else "" for i in range(30)]
    assert len({i * 30 // SAMPLE_PAGES for i in range(SAMPLE_PAGES)}) == SAMPLE_PAGES
    assert not needs_ocr(make_pdf(tmp_path / "sampled.pdf", pages), words=WORDS)
    pages = [good if i % 3 == 1 else "" for i in range(30)]
    assert needs_ocr(make_pdf(tmp_path / "unsampled.pdf", pages), words=WORDS)


def test_a_short_pdf_samples_every_page(tmp_path):
    # Two pages: both read, not page 1 twice.
    assert not needs_ocr(make_pdf(tmp_path / "short.pdf", ["", PAGES[4]]), words=WORDS)

from studio_agent import extract as extract_module
from studio_agent.extract import extract, extract_manual, extract_markdown, extract_pdf
from studio_agent.ocr import OCRUnavailable

from fixtures.sample_manual import DEVICE


def test_pdf_gives_one_record_per_page_with_text(sample_pdf):
    records = extract_pdf(sample_pdf, DEVICE)
    assert [r["page"] for r in records] == [1, 3, 4, 5]  # page 2 is blank, so skipped
    assert {r["device"] for r in records} == {DEVICE}


def test_pdf_page_numbers_match_the_pdf(sample_pdf):
    by_page = {r["page"]: r["text"] for r in extract_pdf(sample_pdf, DEVICE)}
    assert "Setting the MIDI channel" in by_page[4]
    assert "CLOCK OUT" in by_page[3]


def test_markdown_gives_one_record_per_file_named_by_path(sample_markdown):
    records = extract_markdown(sample_markdown, "TT-1 docs")
    # README.md is skipped; the docs/ prefix is dropped; subfolders stay in the name.
    assert [r["page"] for r in records] == ["clock", "midi/channels"]


def test_markdown_drops_images_and_html_tags_but_keeps_their_text(sample_markdown):
    clock = extract_markdown(sample_markdown, "TT-1 docs")[0]["text"]
    assert "clock-screen.png" not in clock
    assert "<b>" not in clock
    assert "clock source" in clock


def test_extract_picks_the_reader_from_the_kind_of_source(sample_pdf, sample_markdown):
    assert isinstance(extract(sample_pdf, DEVICE)[0]["page"], int)
    assert isinstance(extract(sample_markdown, "TT-1 docs")[0]["page"], str)


def test_a_scan_without_ocr_is_read_as_it_is_with_a_warning(sample_pdf, monkeypatch, capsys):
    def unavailable(path):
        raise OCRUnavailable("ocrmypdf isn't installed")

    monkeypatch.setattr(extract_module, "needs_ocr", lambda path: True)
    monkeypatch.setattr(extract_module, "ocr_pdf", unavailable)
    assert extract_manual(DEVICE, sample_pdf) == extract_pdf(sample_pdf, DEVICE)
    err = capsys.readouterr().err
    assert f"{DEVICE} looks like a scan" in err and "index --full" in err

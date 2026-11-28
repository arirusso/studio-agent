"""search.index_status(): does the index match the studio folder? Size and time only."""
import os
import shutil

import pytest

from studio_agent import search
from studio_agent import studio
from studio_agent.config import MANIFEST_FILE
from studio_agent.index import update_index

from fakes import FakeOpenAI


@pytest.fixture
def indexed(tmp_studio, monkeypatch):
    """The temporary studio, indexed, with index_status() reading its manifest."""
    manuals, index_dir = tmp_studio
    update_index(studio.manuals(), index_dir, FakeOpenAI())
    monkeypatch.setattr(search, "MANIFEST_FILE", index_dir / MANIFEST_FILE.name)
    return manuals


def test_up_to_date_after_indexing(indexed):
    assert search.index_status() == {"added": [], "changed": [], "removed": []}
    assert search.status_message(search.index_status()) is None


def test_added_changed_and_removed_manuals_are_reported(indexed, sample_pdf):
    shutil.copy(sample_pdf, indexed / "New Box.pdf")
    page = indexed / "TT-1 docs" / "docs" / "clock.md"
    page.write_text(page.read_text() + "\nOne more line.\n")
    (indexed / "TT-1.pdf").unlink()
    status = search.index_status()
    assert status == {"added": ["New Box"], "changed": ["TT-1 docs"], "removed": ["TT-1"]}
    assert search.status_message(status) == (
        "The index is out of date (added: New Box; changed: TT-1 docs; removed: TT-1). "
        "Run: .venv/bin/python -m studio_agent.index")


def test_a_touched_file_looks_changed_until_index_runs(indexed, tmp_studio):
    # The check doesn't read file contents, so it can't tell a touch from an edit.
    pdf = indexed / "TT-1.pdf"
    os.utime(pdf, (pdf.stat().st_atime, pdf.stat().st_mtime + 60))
    assert search.index_status()["changed"] == ["TT-1"]
    summary = update_index(studio.manuals(), tmp_studio[1], FakeOpenAI())
    assert summary["indexed"] == []  # index.py hashes it: same bytes, nothing to embed
    assert search.index_status()["changed"] == []  # and it recorded the new time


def test_no_index_yet(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "MANIFEST_FILE", tmp_path / "missing.json")
    assert search.index_status() is None
    assert search.status_message(None) == "No index yet. Run: .venv/bin/python -m studio_agent.index"

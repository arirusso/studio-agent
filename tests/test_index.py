"""index.update_index(): redo only the manuals that changed.

A temporary studio holds the two sample manuals; embeddings are fake, and
FakeOpenAI counts its calls, so a test can tell whether anything was embedded.
"""
import json
import os
import shutil

import numpy as np
import pytest

import extract
import studio
from config import CHUNKS_FILE, MANIFEST_FILE, VECTORS_FILE
from index import update_index

from fakes import FakeOpenAI


@pytest.fixture
def tmp_studio(tmp_path, sample_pdf, sample_markdown, monkeypatch):
    """A studio with both sample manuals, an empty index folder, and no OCR check.

    needs_ocr() reads the system's word list, which CI may not have; the
    sample PDF has a text layer anyway (test_ocr.py covers the check).
    """
    manuals = tmp_path / "Manuals"
    manuals.mkdir()
    shutil.copy(sample_pdf, manuals / "TT-1.pdf")
    shutil.copytree(sample_markdown, manuals / "TT-1 docs")
    monkeypatch.setattr(studio, "home", lambda: tmp_path)
    monkeypatch.setattr(extract, "needs_ocr", lambda path: False)
    return manuals, tmp_path / "index"


def run(tmp_studio, full=False):
    """One index.py run. Returns (summary, embedding calls made)."""
    client = FakeOpenAI()
    summary = update_index(studio.manuals(), tmp_studio[1], client, full=full)
    return summary, client.calls


def saved(tmp_studio):
    _, index_dir = tmp_studio
    vectors = np.load(index_dir / VECTORS_FILE.name)
    chunks = json.loads((index_dir / CHUNKS_FILE.name).read_text())
    manifest = json.loads((index_dir / MANIFEST_FILE.name).read_text())
    return vectors, chunks, manifest


def rows_of(tmp_studio, device):
    vectors, chunks, _ = saved(tmp_studio)
    return [(c["page"], c["text"], tuple(vectors[i])) for i, c in enumerate(chunks) if c["device"] == device]


def test_the_first_run_indexes_everything(tmp_studio):
    summary, calls = run(tmp_studio)
    assert summary["indexed"] == ["TT-1", "TT-1 docs"]
    assert calls > 0 and summary["tokens"] > 0
    vectors, chunks, manifest = saved(tmp_studio)
    assert len(vectors) == len(chunks) == summary["chunks"]
    assert set(manifest["manuals"]) == {"TT-1", "TT-1 docs"}


def test_nothing_changed_means_nothing_embedded_or_written(tmp_studio):
    run(tmp_studio)
    before = (tmp_studio[1] / CHUNKS_FILE.name).stat().st_mtime_ns
    summary, calls = run(tmp_studio)
    assert (summary["indexed"], summary["removed"], calls) == ([], [], 0)
    assert (tmp_studio[1] / CHUNKS_FILE.name).stat().st_mtime_ns == before


def test_a_touched_file_with_the_same_bytes_is_not_embedded_again(tmp_studio):
    run(tmp_studio)
    pdf = tmp_studio[0] / "TT-1.pdf"
    os.utime(pdf, (pdf.stat().st_atime, pdf.stat().st_mtime + 60))  # like `touch`
    summary, calls = run(tmp_studio)
    assert (summary["indexed"], calls) == ([], 0)
    assert saved(tmp_studio)[2]["manuals"]["TT-1"]["mtime"] == pdf.stat().st_mtime  # new time recorded


def test_only_the_changed_manual_is_embedded_again(tmp_studio):
    run(tmp_studio)
    pdf_rows = rows_of(tmp_studio, "TT-1")
    page = tmp_studio[0] / "TT-1 docs" / "docs" / "clock.md"
    page.write_text(page.read_text() + "\nHold TAP to reset the tempo to 120 BPM.\n")
    summary, calls = run(tmp_studio)
    assert summary["indexed"] == ["TT-1 docs"] and summary["kept"] == ["TT-1"]
    assert rows_of(tmp_studio, "TT-1") == pdf_rows  # the PDF's rows were kept as they were
    assert any("120 BPM" in text for _, text, _ in rows_of(tmp_studio, "TT-1 docs"))


def test_a_removed_manual_loses_its_rows(tmp_studio):
    run(tmp_studio)
    shutil.rmtree(tmp_studio[0] / "TT-1 docs")
    summary, calls = run(tmp_studio)
    assert (summary["removed"], calls) == (["TT-1 docs"], 0)
    assert {c["device"] for c in saved(tmp_studio)[1]} == {"TT-1"}
    assert "TT-1 docs" not in saved(tmp_studio)[2]["manuals"]


def test_a_renamed_manual_is_indexed_under_its_new_name(tmp_studio):
    run(tmp_studio)
    (tmp_studio[0] / "TT-1.pdf").rename(tmp_studio[0] / "Tiny Tempo.pdf")
    summary, _ = run(tmp_studio)
    assert (summary["indexed"], summary["removed"]) == (["Tiny Tempo"], ["TT-1"])
    assert {c["device"] for c in saved(tmp_studio)[1]} == {"Tiny Tempo", "TT-1 docs"}


def test_full_rebuilds_everything(tmp_studio):
    run(tmp_studio)
    summary, calls = run(tmp_studio, full=True)
    assert summary["indexed"] == ["TT-1", "TT-1 docs"] and calls > 0


@pytest.mark.parametrize("damage", ["model", "rows", "swapped", "missing"])
def test_an_unusable_index_is_rebuilt(tmp_studio, damage):
    run(tmp_studio)
    index_dir = tmp_studio[1]
    if damage == "model":  # made with another embedding model: vectors not comparable
        meta = json.loads((index_dir / MANIFEST_FILE.name).read_text())
        (index_dir / MANIFEST_FILE.name).write_text(json.dumps({**meta, "embed_model": "other"}))
    elif damage == "rows":  # a run died between writing the vectors and the chunks
        vectors = np.load(index_dir / VECTORS_FILE.name)
        np.save(index_dir / VECTORS_FILE.name, vectors[:-1])
    elif damage == "swapped":  # same number of rows, but vectors and chunks don't pair up
        vectors = np.load(index_dir / VECTORS_FILE.name)
        np.save(index_dir / VECTORS_FILE.name, vectors[::-1])
    else:
        (index_dir / MANIFEST_FILE.name).unlink()
    summary, _ = run(tmp_studio)
    assert summary["indexed"] == ["TT-1", "TT-1 docs"]
    vectors, chunks, _ = saved(tmp_studio)
    assert len(vectors) == len(chunks)

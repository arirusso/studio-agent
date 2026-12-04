# pytest loads this file before the tests in this folder; fixtures defined here
# are available to every test by naming them as a parameter.
import shutil
from pathlib import Path

import numpy as np
import pytest

from studio_agent import connections
from studio_agent.config import index_dir
from studio_agent import extract as extract_module
from studio_agent import search
from studio_agent import studio
from studio_agent.chunk import chunk
from studio_agent.extract import extract
from studio_agent.index import embed, embedding_text

from fakes import FakeOpenAI
from fixtures.sample_manual import DEVICE, build_pdf

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)  # autouse: applies to every test without being named
def no_real_studio(tmp_path, monkeypatch):
    """Never touch the real ~/Studio Agent (its manuals, index, OCR cache or
    connection list): every test starts in an empty studio folder. Tests that
    want a studio use `tmp_studio`; a connection list, `wired`."""
    monkeypatch.setenv(studio.ENV_VAR, str(tmp_path / "empty studio"))
    monkeypatch.setattr(studio, "_chosen", None)  # and undo any --studio after the test


@pytest.fixture
def wired(tmp_studio, monkeypatch):
    """A studio with the sample manuals and the sample connection list."""
    monkeypatch.setattr(connections, "path", lambda: FIXTURES / "connections.yaml")
    return FIXTURES / "connections.yaml"


@pytest.fixture(scope="session")  # built once per test run, shared by all tests
def sample_pdf(tmp_path_factory):
    return build_pdf(tmp_path_factory.mktemp("manuals") / "TT-1.pdf")


@pytest.fixture
def sample_markdown():
    return FIXTURES / "sample-markdown"


@pytest.fixture
def sample_index(sample_pdf, sample_markdown, monkeypatch):
    """Index both sample manuals with fake embeddings, and point search() at the result."""
    client = FakeOpenAI()
    chunks = chunk(extract(sample_pdf, DEVICE) + extract(sample_markdown, "TT-1 docs"))
    vectors, tokens = embed(client, [embedding_text(c) for c in chunks])
    monkeypatch.setattr(search, "index", lambda: (np.array(vectors, dtype=np.float32), chunks))
    monkeypatch.setattr(search, "client", lambda: client)
    monkeypatch.setattr(search, "index_status", lambda: {"added": [], "changed": [], "removed": []})
    return chunks, tokens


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
    monkeypatch.setenv(studio.ENV_VAR, str(tmp_path))
    monkeypatch.setattr(extract_module, "needs_ocr", lambda path: False)
    return manuals, index_dir()

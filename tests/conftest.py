# pytest loads this file before the tests in this folder; fixtures defined here
# are available to every test by naming them as a parameter.
from pathlib import Path

import numpy as np
import pytest

import search
from chunk import chunk
from extract import extract
from index import embed, embedding_text

from fakes import FakeOpenAI
from fixtures.sample_manual import DEVICE, build_pdf

FIXTURES = Path(__file__).parent / "fixtures"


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
    return chunks, tokens

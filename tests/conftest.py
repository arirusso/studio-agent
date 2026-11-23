# pytest loads this file before the tests in this folder; fixtures defined here
# are available to every test by naming them as a parameter.
from pathlib import Path

import pytest

from fixtures.sample_manual import build_pdf

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")  # built once per test run, shared by all tests
def sample_pdf(tmp_path_factory):
    return build_pdf(tmp_path_factory.mktemp("manuals") / "TT-1.pdf")


@pytest.fixture
def sample_markdown():
    return FIXTURES / "sample-markdown"

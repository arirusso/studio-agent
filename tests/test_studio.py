"""studio.py: finding the studio folder and the manuals in it.

The PDFs here are empty files: scan() goes by names and never opens them.
"""
import unicodedata

import pytest

from studio_agent import studio


@pytest.fixture
def studio_home(tmp_path, monkeypatch):
    """An empty studio in a temporary folder, with a Manuals/ folder."""
    monkeypatch.setattr(studio, "home", lambda: tmp_path)
    (tmp_path / "Manuals").mkdir()
    return tmp_path


def add(home, *names):
    """Create files under Manuals/; a name with a "/" creates its folder too."""
    for name in names:
        path = home / "Manuals" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")


def test_the_studio_is_studio_agent_in_the_home_folder(monkeypatch, tmp_path):
    monkeypatch.delenv(studio.ENV_VAR)  # set by the autouse fixture in conftest.py
    monkeypatch.setenv("HOME", str(tmp_path))  # Path.home() reads $HOME
    assert studio.home() == tmp_path / "Studio Agent"
    assert studio.manuals_dir() == tmp_path / "Studio Agent" / "Manuals"


def test_the_variable_picks_another_studio(monkeypatch, tmp_path):
    monkeypatch.setenv(studio.ENV_VAR, str(tmp_path / "Test Studio"))
    assert studio.manuals_dir() == tmp_path / "Test Studio" / "Manuals"


def test_each_studio_keeps_its_own_index(monkeypatch, tmp_path):
    from studio_agent.config import index_dir

    dirs = []
    for name in ("Studio A", "Studio B"):
        monkeypatch.setenv(studio.ENV_VAR, str(tmp_path / name))
        dirs.append(index_dir())
    assert dirs == [tmp_path / "Studio A" / ".studio-agent" / "index",
                    tmp_path / "Studio B" / ".studio-agent" / "index"]


def test_the_state_folder_is_not_a_manual(studio_home):
    (studio_home / ".studio-agent" / "index").mkdir(parents=True)
    assert studio.scan() == ({}, [])  # hidden: neither a manual nor reported as ignored


def test_pdf_file_name_is_the_device_name(studio_home):
    add(studio_home, "SR-16.pdf", "845MG06.PDF")
    assert list(studio.manuals()) == ["845MG06", "SR-16"]  # sorted; .PDF counts


def test_a_folder_of_markdown_is_a_manual(studio_home):
    add(studio_home, "MIDIHub/docs/clock.md")
    assert studio.manuals() == {"MIDIHub": studio_home / "Manuals" / "MIDIHub"}


def test_other_things_are_ignored_and_reported(studio_home):
    add(studio_home, "SR-16.pdf", "notes.txt", ".DS_Store", "Pedals/photo.jpg")
    manuals, ignored = studio.scan()
    assert list(manuals) == ["SR-16"]
    assert sorted(p.name for p in ignored) == ["Pedals", "notes.txt"]  # hidden files: silently


def test_a_linked_manual_counts_and_a_broken_link_is_ignored(studio_home, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    (elsewhere / "MX822.pdf").write_text("")
    (studio_home / "Manuals" / "MX822.pdf").symlink_to(elsewhere / "MX822.pdf")
    (studio_home / "Manuals" / "Gone.pdf").symlink_to(elsewhere / "missing.pdf")
    manuals, ignored = studio.scan()
    assert list(manuals) == ["MX822"]
    assert [p.name for p in ignored] == ["Gone.pdf"]


def test_two_manuals_for_one_device_is_an_error(studio_home):
    add(studio_home, "SR-16.pdf", "SR-16/index.md")
    with pytest.raises(ValueError, match="Two manuals for 'SR-16'"):
        studio.manuals()


def test_device_names_are_composed_unicode(studio_home):
    decomposed = unicodedata.normalize("NFD", "Café Racer.pdf")  # how macOS may store it
    add(studio_home, decomposed)
    assert list(studio.manuals()) == ["Café Racer"]  # as typed: composed (NFC)


def test_no_manuals_folder_means_no_manuals(monkeypatch, tmp_path):
    monkeypatch.setattr(studio, "home", lambda: tmp_path / "nowhere")
    assert studio.scan() == ({}, [])

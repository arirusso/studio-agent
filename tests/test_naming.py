"""naming.py: `index` names each new manual in manual-names.yaml.

The model is a NamingModel with a reply written in advance for each file, so
these tests check what the code does with an answer: which name it picks,
what it keeps, what it writes. Whether the real model identifies manuals well
was checked by hand on the test studio and a copy of the maintainer's studio.
"""
import pytest
import yaml

from studio_agent import connections, naming, studio

from fakes import NamingModel


def reply(name, fine=False, devices=()):
    return {"devices": list(devices), "name": name, "file_name_is_fine": fine}


def names_file():
    return yaml.safe_load(studio.names_path().read_text())


@pytest.fixture
def cabling(tmp_path, monkeypatch):
    """Point the connection list at a file written by the test."""
    def write(text):
        path = tmp_path / "cabling.yaml"
        path.write_text(text)
        monkeypatch.setattr(connections, "path", lambda: path)
    return write


def test_a_poor_file_name_gets_the_device_s_name(tmp_studio):
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "tt1_manual_v3.pdf")
    model = NamingModel({"tt1_manual_v3.pdf": reply("TT-1"), "TT-1 docs": reply("TT-1 docs", fine=True)})
    result = naming.name_new_manuals(model, log=lambda line: None)
    assert names_file() == {"TT-1 docs": "TT-1 docs", "tt1_manual_v3.pdf": "TT-1"}  # a line for every manual
    assert sorted(studio.manuals()) == ["TT-1", "TT-1 docs"]
    assert result["cost"] > 0


def test_the_model_reads_the_first_pages_and_the_studio_s_devices(tmp_studio, wired):
    model = NamingModel({"TT-1.pdf": reply("TT-1", fine=True, devices=["TT-1"]),
                         "TT-1 docs": reply("TT-1", fine=True, devices=["TT-1"])})
    naming.name_new_manuals(model, log=lambda line: None)
    prompt = next(p for p in model.prompts if p.startswith("File name: TT-1.pdf"))
    assert "- TT-1 (Tiny Tempo TT-1)" in prompt and "- Synth" in prompt
    assert "Tiny Tempo" in prompt.split("First pages:")[1]  # the manual's own text


def test_a_cabled_device_s_name_wins_over_the_model_s_wording(tmp_studio, wired):
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "tiny_tempo.pdf")
    model = NamingModel({"tiny_tempo.pdf": reply("Tiny Tempo TT-1", devices=["TT-1"]),
                         "TT-1 docs": reply("TT-1 docs", fine=True)})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file()["tiny_tempo.pdf"] == "TT-1"
    devices, _ = connections.load()
    assert connections.manual_for("TT-1", devices["TT-1"], studio.manuals()) == "TT-1"


def test_a_fine_file_name_that_would_not_link_is_replaced(tmp_studio, wired):
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "Tiny Tempo.pdf")  # reads well, matches nothing
    model = NamingModel({"Tiny Tempo.pdf": reply("Tiny Tempo", fine=True, devices=["TT-1"]),
                         "TT-1 docs": reply("TT-1 docs", fine=True)})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file()["Tiny Tempo.pdf"] == "TT-1"


def test_a_fine_file_name_is_kept(tmp_studio, wired):
    model = NamingModel({"TT-1.pdf": reply("TT-1", fine=True, devices=["TT-1"]),
                         "TT-1 docs": reply("TT-1", fine=True, devices=["TT-1"])})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file() == {"TT-1 docs": "TT-1 docs", "TT-1.pdf": "TT-1"}  # citations don't change


def test_units_of_one_model_share_a_brand_and_model_name(tmp_studio, cabling):
    cabling('devices:\n'
            '  "525 Drums": { brand: "Symetrix", model: "525" }\n'
            '  "525 Bus":   { brand: "Symetrix", model: "525" }\n'
            'connections: []\n')
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "525_manual.pdf")
    model = NamingModel({"525_manual.pdf": reply("525", devices=["525 Drums", "525 Bus"]),
                         "TT-1 docs": reply("TT-1 docs", fine=True)})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file()["525_manual.pdf"] == "Symetrix 525"
    devices, _ = connections.load()
    found = studio.manuals()
    assert [connections.manual_for(k, f, found) for k, f in devices.items()] == ["Symetrix 525"] * 2


def test_a_device_the_list_does_not_have_is_ignored(tmp_studio, wired):
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "tempo_manual.pdf")
    model = NamingModel({"tempo_manual.pdf": reply("TT-1", devices=["TT-2"]),  # made up by the model
                         "TT-1 docs": reply("TT-1 docs", fine=True)})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file()["tempo_manual.pdf"] == "TT-1"


def test_written_lines_are_kept_and_lines_for_gone_manuals_dropped(tmp_studio):
    studio.names_path().write_text('"TT-1.pdf": "My TT"\n"old.pdf": "Old"\n')  # a person's fix, and a stale line
    model = NamingModel({"TT-1 docs": reply("TT-1 docs", fine=True)})  # only the unnamed one is asked about
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file() == {"TT-1 docs": "TT-1 docs", "TT-1.pdf": "My TT"}
    assert len(model.prompts) == 1


def test_nothing_new_means_no_model_call_and_no_write(tmp_studio):
    studio.names_path().write_text('"TT-1.pdf": "TT-1"\n"TT-1 docs": "TT-1 docs"\n')
    before = studio.names_path().read_text()
    model = NamingModel({})
    assert naming.name_new_manuals(model, log=lambda line: None)["named"] == {}
    assert model.prompts == [] and studio.names_path().read_text() == before


def test_a_name_another_manual_has_keeps_the_file_name(tmp_studio):
    model = NamingModel({"TT-1.pdf": reply("TT-1", fine=True),
                         "TT-1 docs": reply("TT-1")})  # the docs are about the TT-1 too
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file() == {"TT-1 docs": "TT-1 docs", "TT-1.pdf": "TT-1"}
    assert sorted(studio.manuals()) == ["TT-1", "TT-1 docs"]  # no clash error


def test_a_file_name_inside_the_device_s_name_is_kept_whatever_the_model_says(tmp_studio):
    """Found on a real studio: "OST-8" was judged not fine against its cover's
    "OST-8 ADAT" in one run of three. Every word of the file name is in the
    device's name, so it's kept without asking the model's opinion."""
    model = NamingModel({"TT-1.pdf": reply("TT-1 Tempo Clock", fine=False),
                         "TT-1 docs": reply("TT-1 docs", fine=True)})
    naming.name_new_manuals(model, log=lambda line: None)
    assert names_file()["TT-1.pdf"] == "TT-1"


@pytest.mark.parametrize("file_name, name, kept", [
    ("OST-8", "OST-8 ADAT", True),
    ("SR16", "SR-16", True),               # hyphens don't count
    ("tt1", "TT-1", True),                 # nor case: an existing name isn't churned by the model's spelling
    ("sr16_v2", "SR-16", False),           # underscores split words: "v2" isn't in the name
    ("fface_802_e", "Fireface 802", False),
    ("Class5", "Class5H", False),          # a whole word, not a prefix
])
def test_which_file_names_count_as_inside_the_device_s_name(file_name, name, kept):
    assert (naming.words(file_name) <= naming.words(name)) == kept

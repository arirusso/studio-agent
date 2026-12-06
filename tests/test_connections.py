"""connections.py: reading the connection list and describing it for the model.

Most tests use the sample list (tests/fixtures/connections.yaml, through the
`wired` fixture): the TT-1, which has a manual, cabled to three devices that don't.
"""
import pytest

from studio_agent import connections as c
from studio_agent import studio


def test_everything_when_no_device_is_named(wired):
    assert c.connections() == "\n".join([
        "Devices, with their fields as listed and the manual to search for each:",
        '  TT-1 (brand: Tiny Tempo, model: TT-1): manual "TT-1"',
        "  Synth: no manual",
        "  Drum Machine: no manual",
        "  Mixer: no manual",
        "Cables (→ points from the sending jack to the receiving jack):",
        "  TT-1 MIDI OUT → Synth MIDI IN",
        "  TT-1 CLOCK OUT → Drum Machine CLOCK IN",
        "  Synth OUT → Mixer IN 1",
    ])


def test_one_device_shows_its_cables_and_what_they_reach(wired):
    text = c.connections("Synth")
    assert "  TT-1 MIDI OUT → Synth MIDI IN" in text
    assert "  Synth OUT → Mixer IN 1" in text
    assert "CLOCK" not in text        # a TT-1 cable, but not the Synth's
    assert "Drum Machine" not in text  # so the Drum Machine isn't listed
    assert '  TT-1 (brand: Tiny Tempo, model: TT-1): manual "TT-1"' in text  # the model can search it next


def test_an_unknown_device_names_the_real_ones(wired):
    with pytest.raises(ValueError, match="Unknown device 'TR-808'.*Drum Machine"):
        c.connections("TR-808")


def test_no_file_says_where_it_goes():
    # The autouse fixture in conftest.py points at a file that doesn't exist.
    assert c.connections().startswith("There is no connection list yet.")


def write(tmp_path, monkeypatch, text):
    path = tmp_path / "connections.yaml"
    path.write_text(text)
    monkeypatch.setattr(c, "path", lambda: path)


def test_a_patchbays_fields_are_shown(tmp_path, monkeypatch):
    # Found in the test studio's eval: without its normalling, the model
    # couldn't tell the patchbay routes anything inside itself.
    write(tmp_path, monkeypatch, """
devices:
  Patchbay: { type: patchbay, points: 24, normalling: half, overrides: { 7: thru } }
  Mixer: {}
connections:
  - from: { device: Patchbay, jack: REAR TOP 1 }
    to:   { device: Mixer, jack: IN 1 }
""")
    text = c.connections("Mixer")
    assert "  Patchbay (type: patchbay, points: 24, normalling: half, overrides: {7: thru}): no manual" in text
    assert "  Mixer: no manual" in text  # no fields, no brackets
    assert "    Each point's REAR TOP and REAR BOTTOM jacks are joined inside the unit" in text
    assert "Points in its overrides may differ." in text
    assert c.LOOK_IT_UP in text  # tells the model where the other side is
    assert text.count("front-panel") == 1  # under the patchbay only


def test_the_note_says_whether_front_cords_are_listed(tmp_path, monkeypatch):
    # Not in the list: say so (true, and measured to help). Some listed, as in
    # the owner's studio: "listed or not", since "not in this list" would be false.
    write(tmp_path, monkeypatch, """
devices:
  Patchbay: { type: patchbay, normalling: half }
  Synth: {}
connections:
  - from: { device: Synth, jack: OUT }
    to:   { device: Patchbay, jack: FRONT TOP 3 }
""")
    assert "A front-panel patch cord, listed or not," in c.connections("Patchbay")
    assert "A front-panel patch cord, not in this list," in c.patchbay_note({"normalling": "half"})


@pytest.mark.parametrize("fields, says", [
    ({"normalling": "full"}, "in either of the point's front jacks breaks the normal"),
    ({"normalling": "half"}, "in the other it takes a copy and leaves the normal intact"),
    ({"normalling": "thru"}, "never breaks the normal"),
    ({"normalling": "open"}, "are not joined inside the unit"),
    ({"normalling": "mystery"}, "How its points are joined inside isn't in this list"),
    ({}, "How its points are joined inside isn't in this list"),  # no mode given
])
def test_the_patchbay_note_depends_on_its_normalling(fields, says):
    note = c.patchbay_note({"type": "patchbay", **fields})  # **: merge, like Ruby's **
    assert says in note
    assert "overrides" not in note


def test_unquoted_names_are_read_as_strings(tmp_path, monkeypatch):
    # YAML reads an unquoted 1 as a number and On as true.
    write(tmp_path, monkeypatch, """
devices:
  1: {}
  Amp: {}
connections:
  - from: { device: 1, jack: On }
    to:   { device: Amp, jack: 2 }
""")
    assert "  1 True → Amp 2" in c.connections("1")


def test_other_cable_types(tmp_path, monkeypatch):
    write(tmp_path, monkeypatch, """
devices: { Computer: {}, Hub: {}, Comp: {}, Mixer: {}, Snake: {} }
connections:
  - type: usb
    host:       { device: Computer, jack: USB 1 }
    peripheral: { device: Hub, jack: USB }
  - type: custom                   # a Y cable: one output into two inputs
    nets:
      - ends:
          - { device: Comp, jack: OUT, role: out }
          - { device: Mixer, jack: IN 4, role: in }
          - { device: Snake, jack: "1", role: in }
""")
    text = c.connections()
    assert "  Computer USB 1 ↔ Hub USB (usb)" in text
    assert "  Comp OUT → Mixer IN 4, Snake 1" in text


def test_an_unknown_cable_type_is_an_error(tmp_path, monkeypatch):
    write(tmp_path, monkeypatch, """
devices: { A: {}, B: {} }
connections:
  - type: snake
    a: { device: A, jack: X }
""")
    with pytest.raises(ValueError, match="Unknown cable type 'snake'"):
        c.connections()


@pytest.mark.parametrize("key, fields, expected", [
    ("SR-16", {}, "SR-16"),                                     # the key itself
    ("beatstep pro", {}, "BeatStep Pro"),                       # ignoring case and spaces
    ("SR16", {}, "SR-16"),                                      # and hyphens
    ("525 Drums", {"brand": "Symetrix", "model": "525"}, "Symetrix 525"),  # brand + model
    ("Drum Machine", {"brand": "Alesis", "model": "SR-16"}, "SR-16"),      # the model alone
    ("Mixer", {}, None),
])
def test_manual_for(key, fields, expected):
    manuals = ["BeatStep Pro", "SR-16", "Symetrix 525"]
    assert c.manual_for(key, fields, manuals) == expected


def test_a_patchbay_lists_what_each_point_s_normal_joins(tmp_path, monkeypatch):
    # Shown even in the mixer's lookup, where gpt-6-luna used to stop at the
    # patchbay's jack; a point with one rear jack cabled gets no line.
    write(tmp_path, monkeypatch, """
devices:
  Patchbay: { type: patchbay, normalling: half }
  Synth: {}
  Mixer: {}
connections:
  - from: { device: Synth, jack: OUT }
    to:   { device: Patchbay, jack: REAR BOTTOM 1 }
  - from: { device: Patchbay, jack: REAR TOP 1 }
    to:   { device: Mixer, jack: IN 3 }
  - from: { device: Patchbay, jack: REAR TOP 2 }
    to:   { device: Mixer, jack: IN 4 }
""")
    text = c.connections("Mixer")
    assert ("Point 1's normal joins Synth OUT (REAR BOTTOM 1) to Mixer IN 3 (REAR TOP 1), "
            "unless a front-panel cord changes it.") in text
    assert "Point 2" not in text
    assert "This list has one in this point." not in text


def test_a_route_line_says_when_a_front_cord_is_listed_in_its_point(tmp_path, monkeypatch):
    write(tmp_path, monkeypatch, """
devices:
  Patchbay: { type: patchbay, normalling: half }
  Synth: {}
  Mixer: {}
  Drum: {}
connections:
  - from: { device: Synth, jack: OUT }
    to:   { device: Patchbay, jack: REAR BOTTOM 1 }
  - from: { device: Patchbay, jack: REAR TOP 1 }
    to:   { device: Mixer, jack: IN 3 }
  - from: { device: Drum, jack: OUT }
    to:   { device: Patchbay, jack: FRONT BOTTOM 1 }
""")
    assert "unless a front-panel cord changes it. This list has one in this point." in c.connections("Mixer")


def test_an_open_patchbay_lists_no_normals(tmp_path, monkeypatch):
    write(tmp_path, monkeypatch, """
devices:
  Patchbay: { type: patchbay, normalling: open }
  Synth: {}
  Mixer: {}
connections:
  - from: { device: Synth, jack: OUT }
    to:   { device: Patchbay, jack: REAR BOTTOM 1 }
  - from: { device: Patchbay, jack: REAR TOP 1 }
    to:   { device: Mixer, jack: IN 3 }
""")
    assert "normal joins" not in c.connections("Mixer")


def test_one_device_s_lookup_names_the_devices_to_look_up_next(wired):
    text = c.connections("Synth")
    assert text.endswith("Only cables touching Synth are shown. A path through TT-1 or Mixer "
                         "goes on in that device's lookup: look it up to follow it.")
    assert "Only cables touching" not in c.connections()  # everything is already shown


def test_a_manual_named_in_the_names_file_goes_with_its_device(tmp_studio, wired):
    """A manual whose file name matches nothing still links to its device,
    once manual-names.yaml gives it the device's name."""
    manuals, _ = tmp_studio
    (manuals / "TT-1.pdf").rename(manuals / "tt1_manual_v3.pdf")
    devices, _ = c.load()
    assert c.manual_for("TT-1", devices["TT-1"], studio.manuals()) is None
    (manuals.parent / studio.NAMES_FILE).write_text('"tt1_manual_v3.pdf": "TT-1"\n')
    assert c.manual_for("TT-1", devices["TT-1"], studio.manuals()) == "TT-1"


def test_coverage_says_which_devices_lack_a_manual_and_which_manuals_are_uncabled():
    devices = {
        "SR-16": {"brand": "Alesis", "model": "SR-16"},
        "525 Drums": {"brand": "Symetrix", "model": "525"},
        "525 Bus": {"brand": "Symetrix", "model": "525"},
        "Polen": {"brand": "Copilot FX", "model": "Polen"},
        "Patchbay": {"type": "patchbay", "brand": "Neutrik"},
    }
    no_manual, uncabled = c.coverage(devices, ["SR-16", "Jupiter-6"])
    assert no_manual == ["Symetrix 525 (525 Drums, 525 Bus)",  # units of one model together
                         "Polen"]                               # one unit: its own name; no patchbay
    assert uncabled == ["Jupiter-6"]

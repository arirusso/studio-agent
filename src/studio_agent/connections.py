"""The connection list: what is cabled to what in the studio.

The cabling lives in ~/Studio Agent/connections.yaml, in the patchlist format
(arirusso/patchlist): `devices`, a mapping, and `connections`, a list of
cables. The agent's `connections` tool reads it. This is a lookup, not
retrieval:
  1. read the YAML file
  2. keep the cables that touch the device asked about (an exact name match),
     or all of them
  3. return them as lines of text, with each device's fields as written
     (brand, model, a patchbay's type and normalling...) and its manual name,
     so the model can go on to search that manual
No embeddings: the file is small and structured, so code finds the answer
exactly, and only when the model asks (the file isn't pasted into every prompt).

Not done yet: following a signal through a patchbay's normals or inside a
device as a route; patchlist has no normaliser for that so far. Instead each
patchbay gets a note on what the list can't show (patchbay_note()), and a line
per point whose two rear jacks are both cabled, saying what its normal joins
unless a front-panel cord changes it (normal_routes()). And YAML comments
("# unverified") are dropped when the file is read, so the model never sees them.

Run on its own to see what the model would get:
  .venv/bin/python -m studio_agent.connections            # everything
  .venv/bin/python -m studio_agent.connections "TT-1"     # one device
"""
import re
import sys

import yaml

from studio_agent import studio

FILE_NAME = "connections.yaml"

# For each patchlist cable type: its ends, and each end's role ("out" sends,
# "in" receives, None for a two-way end such as USB). A "custom" cable lists
# its nets itself, each end with its own role.
CABLE_ENDS = {
    "simple": [("from", "out"), ("to", "in")],
    "usb":    [("host", None), ("peripheral", None)],
    "link":   [("a", None), ("b", None)],
}


def path():
    return studio.home() / FILE_NAME


def load():
    """Read the file. Returns (devices, nets), or None if there's no file.

      devices  {device key: its fields, e.g. {"brand": ..., "model": ...}}
      nets     one entry per net (a set of jacks joined by a cable), each
               {"type": cable type, "ends": [(device, jack, role), ...]}
    """
    if not path().exists():
        return None
    data = yaml.safe_load(path().read_text()) or {}
    # str(): YAML reads an unquoted 1 as a number and On as true. patchlist
    # says device keys and jack names are always strings.
    devices = {str(key): fields or {} for key, fields in (data.get("devices") or {}).items()}
    nets = [net for cable in data.get("connections") or [] for net in nets_of(cable)]
    return devices, nets


def nets_of(cable):
    """A cable as a list of nets (most cables are one net; an insert cable is two)."""
    kind = cable.get("type", "simple")
    end = lambda e, role: (str(e["device"]), str(e["jack"]), role)
    if kind == "custom":
        return [{"type": kind, "ends": [end(e, e.get("role")) for e in net["ends"]]}
                for net in cable["nets"]]
    if kind not in CABLE_ENDS:
        raise ValueError(f"Unknown cable type {kind!r} in {FILE_NAME}. "
                         f"Known types: {', '.join(CABLE_ENDS)}, custom")
    return [{"type": kind, "ends": [end(cable[name], role) for name, role in CABLE_ENDS[kind]]}]


def describe(net):
    """One net as a line of text: senders → receivers, two-way ends joined by ↔."""
    names = lambda role: [f"{d} {j}" for d, j, r in net["ends"] if r == role]
    outs, ins, both = names("out"), names("in"), names(None)
    text = f"{', '.join(outs)} → {', '.join(ins)}" if outs or ins else ""
    text = " ↔ ".join(filter(None, [text] + both))  # filter(None, ...) drops the empty ""
    return text + (f" ({net['type']})" if net["type"] in ("usb", "link") else "")


# What a front-panel patch cord does in each normalling mode. patchlist hasn't
# settled the vocabulary yet; a mode not listed here gets the general note.
# Half stays neutral on direction: which front jack breaks the normal depends
# on which row is the source, also undecided in patchlist. "{cords}" says
# whether the list has front cords for this patchbay (patchbay_note()).
JOINED = "Each point's REAR TOP and REAR BOTTOM jacks are joined inside the unit (its normal). "
NORMALLING = {
    "full": JOINED + "A front-panel patch cord, {cords}, in either of the point's "
                     "front jacks breaks the normal.",
    "half": JOINED + "A front-panel patch cord, {cords}, in one of the point's front "
                     "jacks breaks the normal; in the other it takes a copy and leaves the normal "
                     "intact. Which is which depends on how the unit is wired.",
    "thru": JOINED + "A front-panel patch cord, {cords}, never breaks the normal: it "
                     "takes a copy of the signal, or adds a second one.",
    "open": "Each point's REAR TOP and REAR BOTTOM jacks are not joined inside the unit: only "
            "front-panel patch cords, {cords}, connect them.",
}
# An instruction to act, at the end of every patchbay note. Measured (Dec 5,
# 2026): from another device's lookup (the mixer's), gpt-6-luna stopped at
# "Patchbay REAR TOP 1" in 10 of 15 runs and said the list doesn't show what
# feeds it; the patchbay's own lookup does. An instruction to pass on the
# note's caveat made no difference: once it looked the patchbay up, it gave the
# caveat anyway (5 of 5).
LOOK_IT_UP = " To see what's cabled to its other jacks, look it up."


def patchbay_note(fields, front_cords_listed=False):
    """The line printed under a patchbay. Measured (Dec 4, 2026): with only the
    fields, the model stated a path through a normal as fact, ignoring the
    prompt's "the list doesn't show normals"; with a note saying only what's
    missing ("not in this list: where its normals lead"), it stopped at the
    patchbay instead of following the normal. So the note says what the normal
    joins, then why that's not certain, then to look the patchbay up (LOOK_IT_UP):
    from another device's lookup, the model otherwise stopped at the patchbay's
    jack. Next to the data it's harder to miss, and it reaches a chat app's
    model too, which never sees our prompt.

    Front cords: "not in this list" when the list has none for this patchbay
    (true then, and measured: it found the source 29 of 30 times, against about
    17 of 30 with no claim and 2 of 15 with "this list may not show them all",
    Dec 5, 2026); "listed or not" when it has some, as the owner's studio does.
    The second is unmeasured."""
    note = NORMALLING.get(fields.get("normalling"))
    cords = "listed or not" if front_cords_listed else "not in this list"
    if note is None:
        note = ("How its points are joined inside isn't in this list, and front-panel "
                "patch cords, {cords}, can change the route.")
    note = note.format(cords=cords)
    if fields.get("overrides"):
        note += " Points in its overrides may differ."
    return "    " + note + LOOK_IT_UP


def fields_text(fields):
    """A device's fields as written, for example "type: patchbay, points: 8,
    normalling: half"; a nested mapping (a patchbay's overrides) in braces."""
    show = lambda v: "{" + fields_text(v) + "}" if isinstance(v, dict) else str(v)
    return ", ".join(f"{key}: {show(value)}" for key, value in fields.items())


def simplify(name):
    return re.sub(r"[\s-]", "", name).lower()  # ignore case, spaces and hyphens


def manual_for(key, fields, manuals):
    """The manual that goes with a device, by plain name matching, or None.

    Tried in turn: the device key ("SR-16"), then brand + model, so two units
    of one model ("525 Drums", "525 Bus") share its manual ("Symetrix 525"),
    then the model alone. A mapping file ("Manual mapping file" in BACKLOG.md) can come
    when a real studio has a name this can't match.
    """
    by_name = {simplify(m): m for m in manuals}
    brand, model = str(fields.get("brand", "")), str(fields.get("model", ""))
    for name in (key, f"{brand} {model}", model):
        if name.strip() and simplify(name) in by_name:
            return by_name[simplify(name)]
    return None



def coverage(devices, manuals):
    """What the manuals and the connection list don't share, for status.
    Returns (no_manual, uncabled):

      no_manual  devices with no manual, units of one model together:
                 ["Polen", "Symetrix 525 (Symetrix 525 Drums, Symetrix 525 Bus)"].
                 Patchbays are left out: they have no manual to add.
      uncabled   manuals that no device in the list goes with
    """
    groups, used = {}, set()
    for key, fields in devices.items():
        if manual := manual_for(key, fields, manuals):
            used.add(manual)
        elif fields.get("type") != "patchbay":
            brand, model = fields.get("brand"), fields.get("model")
            # setdefault: the list for this group, made empty the first time, like ||= in Ruby
            groups.setdefault(f"{brand} {model}" if brand and model else key, []).append(key)
    no_manual = [units[0] if len(units) == 1 else f"{name} ({', '.join(units)})"
                 for name, units in groups.items()]
    return no_manual, [m for m in manuals if m not in used]


def normal_routes(patchbay, fields, nets):
    """A line per point whose REAR TOP and REAR BOTTOM jacks are both cabled,
    saying what its normal joins, for the modes that join them. Measured
    (Dec 5, 2026): with only the general note, gpt-6-luna stated the route
    through point 1 as fact, or stopped at the mixer's "Patchbay REAR TOP 1";
    the route next to the data, with its condition, is harder to miss. Shown
    wherever the patchbay is listed, the mixer's lookup included."""
    if fields.get("normalling") not in ("full", "half", "thru"):
        return []
    def others(jack):  # what's cabled to one of the patchbay's jacks
        return [f"{d} {j}" for net in nets if (patchbay, jack) in [(e[0], e[1]) for e in net["ends"]]
                for d, j, _ in net["ends"] if (d, j) != (patchbay, jack)]
    rear, front = {}, set()  # point number -> {"TOP": jack, "BOTTOM": jack}; points with a front cord
    for net in nets:
        for d, jack, _ in net["ends"]:
            if d == patchbay and (m := re.fullmatch(r"(REAR|FRONT) (TOP|BOTTOM) (\d+)", jack.upper())):
                if m[1] == "REAR":
                    rear.setdefault(int(m[3]), {})[m[2]] = jack
                else:
                    front.add(int(m[3]))
    return [f"    Point {n}'s normal joins {', '.join(others(j['BOTTOM']))} ({j['BOTTOM']}) "
            f"to {', '.join(others(j['TOP']))} ({j['TOP']}), unless a front-panel cord changes it."
            + (" This list has one in this point." if n in front else "")
            for n, j in sorted(rear.items()) if len(j) == 2]


def follow_on(device, shown, devices):
    """The last line of one device's lookup: the devices it's cabled to, to
    look up in turn. The lookup shows only cables touching the device asked
    about, so a path through another device (Anushri → MIDIpal → ...) goes on
    in that device's lookup. Patchbays are left out: their note already says
    to look them up. An action next to the data, as LOOK_IT_UP: gpt-6-luna
    sometimes looked up only the two ends of a chain and said no cable joins
    them (clock-shruthi, about 1 run in 20)."""
    others = [d for d in shown if d != device and devices[d].get("type") != "patchbay"]
    if not others:
        return []
    return [f"Only cables touching {device} are shown. A path through "
            f"{' or '.join(others)} goes on in that device's lookup: look it up to follow it."]


def connections(device=None):
    """The cables touching one device (or all of them), as text for the model.
    Raises ValueError for a device that isn't in the list."""
    loaded = load()
    if loaded is None:
        return f"There is no connection list yet. It goes in {path()} (patchlist format)."
    devices, nets = loaded
    if device is not None and device not in devices:
        raise ValueError(f"Unknown device {device!r}. Devices in the connection list: "
                         f"{', '.join(devices)}")

    kept = [net for net in nets if device is None or any(d == device for d, _, _ in net["ends"])]
    # The devices to report: every one when listing all, else the device and
    # whatever it's cabled to, in the file's order.
    shown = [d for d in devices
             if device is None or d == device or any(d == e[0] for net in kept for e in net["ends"])]
    manuals = studio.manuals()

    lines = ["Devices, with their fields as listed and the manual to search for each:"]
    for d in shown:
        manual = manual_for(d, devices[d], manuals)
        fields = f" ({fields_text(devices[d])})" if devices[d] else ""
        lines.append(f"  {d}{fields}: " + (f'manual "{manual}"' if manual else "no manual"))
        if devices[d].get("type") == "patchbay":
            front = any(dev == d and jack.upper().startswith("FRONT")
                        for net in nets for dev, jack, _ in net["ends"])
            lines.append(patchbay_note(devices[d], front_cords_listed=front))
            lines += normal_routes(d, devices[d], nets)
    lines.append("Cables (→ points from the sending jack to the receiving jack):")
    lines += [f"  {describe(net)}" for net in kept] or [f"  none touch {device}"]
    if device is not None:
        lines += follow_on(device, shown, devices)
    return "\n".join(lines)


if __name__ == "__main__":
    print(connections(sys.argv[1] if len(sys.argv) > 1 else None))

"""Before indexing: give each new manual a name, in manual-names.yaml.

A downloaded manual's file name is often poor (fface_802_e.pdf), and a
manual's name is what citations show and how it's matched to a device in the
connection list (connections.manual_for()). So `index` names each manual it
hasn't named before:
  1. read its first pages (after OCR, for a scan; the OCR'd copy is cached,
     so indexing doesn't redo it)
  2. ask the model which device it's for, offering the devices in the
     connection list, and whether the file name already names it well
  3. pick the name in code, not the model's own wording, so it links up:
       one device in the list        its name there ("SR-16")
       several units of one model    brand and model ("Symetrix 525"),
                                     which manual_for() matches for each unit
       none                          the model's short name for the device
     A file name that already names the device well (the model says so, or
     every word of it is in the device's name) and links, if the device is in
     the connection list, is kept, so existing citations don't change.
  4. write a line for it in manual-names.yaml
Lines are never changed once written, so a person can fix a wrong name by
editing its line. Lines for manuals that are gone are removed.

This is the indexing side: it reads manuals (extract.py); the query side
only reads the names, through studio.scan().
"""
import json
import re

import yaml

from studio_agent import connections, studio
from studio_agent.config import DEFAULT_CHAT_MODEL, PRICES
from studio_agent.extract import extract_manual

FIRST_PAGES = 3      # page records read from each manual
MAX_CHARS = 4000     # of their text, about 1,000 tokens: enough for a cover and contents

INSTRUCTIONS = """You identify which music-studio device a manual is for, from its file name \
and its first pages.

Answer with:
- devices: the names, exactly as listed, of the devices in the user's studio this manual is \
for. Empty if none of them; several only if they are units of the same model.
- name: the device's usual short name, as a musician would say it, without the brand \
unless the model number alone is unclear ("SR-16", "BeatStep Pro", "Fireface 802").
- file_name_is_fine: true if the file name, without its extension, already reads as \
that short name (case, spaces and hyphens aside); false for names like \
"fface_802_e" or "manual_v2"."""

SCHEMA = {
    "type": "object",
    "properties": {
        "devices": {"type": "array", "items": {"type": "string"}},
        "name": {"type": "string"},
        "file_name_is_fine": {"type": "boolean"},
    },
    "required": ["devices", "name", "file_name_is_fine"],
    "additionalProperties": False,
}

HEADER = """\
# The name of each manual in Manuals/, written by `studio-agent index` when it
# first reads a manual. It's what citations show and how a manual is matched to
# a device in connections.yaml. To fix a wrong name, edit its line and run
# `studio-agent index`: a line is never changed once written.
"""


def name_new_manuals(client, model=DEFAULT_CHAT_MODEL, log=print):
    """Name every manual that manual-names.yaml doesn't list yet, and drop
    lines for manuals that are gone. Returns {"named": {file: name}, "cost": dollars}."""
    names = studio.manual_names()
    gone = set(studio.unknown_names())
    found, _ = studio.scan(named=False)  # {name from the file: path}
    devices = cabled_devices()

    def done(file_name, path):  # named before (a key may leave out .pdf)
        return studio.nfc(path.name) in names or file_name in names

    # Names already in use, so a new one can't clash with them (two manuals
    # with one name is an error in scan()).
    taken = {names.get(studio.nfc(p.name), names.get(f, f)) for f, p in found.items() if done(f, p)}
    named, tokens_in, tokens_out = {}, 0, 0
    for file_name, path in found.items():
        if done(file_name, path):
            continue
        answer, usage = identify(client, model, path, file_name, devices)
        tokens_in += usage.input_tokens
        tokens_out += usage.output_tokens
        name = pick_name(file_name, answer, devices)
        if name in taken:
            log(f"  {path.name} looks like {name!r}, but another manual has that name: keeping {file_name!r}")
            name = file_name
        taken.add(name)
        named[studio.nfc(path.name)] = name
        log(f"  named {path.name}: {name!r}")

    if named or gone:
        keep = {k: v for k, v in names.items() if k not in gone}
        write_names({**keep, **named})  # {**a, **b}: merge, like a.merge(b) in Ruby
    for key in sorted(gone):
        log(f"  forgot {key}: no such manual")
    price_in, price_out = PRICES[model]
    return {"named": named, "cost": (tokens_in * price_in + tokens_out * price_out) / 1_000_000}


def cabled_devices():
    """{device key: fields} from the connection list, or {} without one (or
    one that can't be read: status says why; naming goes on without it)."""
    try:
        loaded = connections.load()
    except (ValueError, yaml.YAMLError):
        return {}
    return loaded[0] if loaded else {}


def identify(client, model, path, file_name, devices):
    """Ask the model which device a manual is for. Returns (answer dict, usage)."""
    records = extract_manual(file_name, path)[:FIRST_PAGES]
    text = "\n\n".join(r["text"] for r in records)[:MAX_CHARS]
    listed = "\n".join(f"- {key}" + (f" ({describe(fields)})" if describe(fields) else "")
                       for key, fields in devices.items()) or "(no devices listed)"
    prompt = (f"File name: {path.name}\n\nDevices in the studio:\n{listed}\n\n"
              f"First pages:\n{text}")
    response = client.responses.create(
        model=model, instructions=INSTRUCTIONS, input=prompt,
        # Structured output: the reply is JSON matching SCHEMA, so no parsing of prose.
        text={"format": {"type": "json_schema", "name": "manual", "schema": SCHEMA, "strict": True}},
    )
    return json.loads(response.output_text), response.usage


def describe(fields):
    return " ".join(str(fields[f]) for f in ("brand", "model") if fields.get(f))


def pick_name(file_name, answer, devices):
    """The name for a manual, from the model's answer (see the module docstring, step 3)."""
    keys = [k for k in answer["devices"] if k in devices]  # ignore any name not in the list
    if len(keys) == 1:
        wanted = keys[0]
    elif keys:
        fields = devices[keys[0]]
        wanted = describe(fields) or answer["name"]
    else:
        wanted = answer["name"].strip() or file_name

    # Keep a good file name, unless it wouldn't link to the device it's for.
    # Good: the model says so, or every word of it is in the device's name.
    # The model's judgement varies from run to run ("OST-8" passed twice, then
    # failed once against its cover's "OST-8 ADAT"); the word check doesn't.
    good = answer["file_name_is_fine"] or words(file_name) <= words(answer["name"]) | words(wanted)
    links = all(connections.manual_for(k, devices[k], [file_name]) for k in keys)
    return file_name if good and links else wanted


def words(name):
    """A name's words, ignoring case and hyphens: "OST-8 ADAT" is {"ost8", "adat"}.
    Underscores split words, so "sr16_v2" is {"sr16", "v2"}, not in "SR-16"."""
    return set(re.findall(r"[a-z0-9]+", name.lower().replace("-", "")))


def write_names(names):
    body = yaml.safe_dump(dict(sorted(names.items())), allow_unicode=True,
                          sort_keys=False, default_flow_style=False, width=1000)
    studio.names_path().write_text(HEADER + "\n" + body)

# Test studio

A small studio for building and measuring studio-agent against, committed so anyone can rerun its eval. Use it with `--studio`:

```bash
.venv/bin/studio-agent index --studio test-studio
.venv/bin/studio-agent ask --studio test-studio "Can the MIDIpal's arpeggiator play the Shruthi?"
```

Its index goes in `test-studio/.studio-agent/`, which git ignores. Its `manual-names.yaml` is committed, so every checkout uses the same manual names and the eval's page labels hold. Its eval questions are in `questions.json`:

```bash
.venv/bin/studio-agent eval test-studio/questions.json --studio test-studio
.venv/bin/studio-agent eval test-studio/questions.json --studio test-studio --agent
```

`holdout.json` holds more questions of the same kind, held out: never tune on them. Choose and test a change on `questions.json`; run `holdout.json` only to judge it:

```bash
.venv/bin/studio-agent eval test-studio/holdout.json --studio test-studio --agent
```

`check-examples.json` holds real agent answers with the verdict a person gave each: `pass`, or the kind of check that must fail it (`cites`, `says`, `never`). `tests/test_check_examples.py` scores them with the current checks, so no API calls. When you change a check, add the answer that prompted the change, and an answer the check must still reject. A check that's only ever widened will end up passing wrong answers, and the gate won't show it.

## The manuals

`Manuals/` holds five manuals: a made-up mixer's, and those of four discontinued Mutable Instruments desktop devices.

| Folder | Device | Source file |
|---|---|---|
| `Shruthi` | Shruthi, a mono synth | `docs/shruthi/manual.md` |
| `Ambika` | Ambika, a 6-voice synth | `docs/ambika/manual.md` |
| `Anushri` | Anushri, a mono synth and drum machine | `docs/anushri/manual.md` |
| `MIDIpal` | MIDIpal, a MIDI processor | `docs/midipal/manual.md` |

**Credit and licence.** These manuals are by Mutable Instruments, from the [Mutable Instruments DIY archive](https://github.com/pichenettes/mutable-instruments-diy-archive), commit [`a274c13`](https://github.com/pichenettes/mutable-instruments-diy-archive/tree/a274c13a903f7db250cdb3be2e2a7208eae3f06b), and are licensed under [Creative Commons Attribution-ShareAlike 3.0](https://creativecommons.org/licenses/by-sa/3.0/) (CC BY-SA 3.0). They are copied unchanged, and stay under that licence, not the AGPL that covers the rest of this repository. Mutable Instruments is a registered trademark of its owner; its use here only credits the source, and implies no endorsement.

## The made-up mixer

`Manuals/LM-62.pdf` is the manual of the Sumwell LM-62, a six-channel line mixer that doesn't exist, from a company that doesn't either. It was written for this project, so the test studio has an audio mixer and a PDF, with a table, among its Markdown manuals. Its text and the script that builds the PDF are in `sources/LM-62.py`; after changing the text, rebuild it with:

```bash
.venv/bin/python test-studio/sources/LM-62.py
```

The manual is meant to be funny, but only around the edges: every fact about the signal path (jacks, levels, routing, normals) is plain, since the eval checks those facts. Unlike the Mutable manuals, it's covered by this repository's AGPL licence.

## The cabling

`connections.yaml` lists how the test studio is cabled, in the patchlist format, with each device's jack names taken from its manual:

- **MIDI:** a chain, keyboard → Anushri → MIDIpal → Ambika → Shruthi. Whether a note gets through depends on each device's settings (the Anushri's MIDI out filter, the MIDIpal's app, the Ambika's MIDI out mode), which only the manuals tell.
- **Audio:** the Ambika's mix on LM-62 channel 1, through the Shruthi's filter on that channel's insert; the Anushri and one Ambika voice to channels 3 and 4 through a half-normalled patchbay; the LM-62's main outputs to a pair of monitors.

The keyboard, the patchbay and the monitors have no manuals, on purpose.

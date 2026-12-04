# Test studio

A small studio for building and measuring studio-agent against, committed so anyone can rerun its eval. Use it with `--studio`:

```bash
.venv/bin/studio-agent index --studio test-studio
.venv/bin/studio-agent ask --studio test-studio "Can the MIDIpal's arpeggiator play the Shruthi?"
```

Its index goes in `test-studio/.studio-agent/`, which git ignores. See "Test studio" in [`BACKLOG.md`](../BACKLOG.md) for what's still to come: a made-up mixer, a connection list and eval questions.

## The manuals

`Manuals/` holds the user manuals of four discontinued Mutable Instruments desktop devices:

| Folder | Device | Source file |
|---|---|---|
| `Shruthi` | Shruthi, a mono synth | `docs/shruthi/manual.md` |
| `Ambika` | Ambika, a 6-voice synth | `docs/ambika/manual.md` |
| `Anushri` | Anushri, a mono synth and drum machine | `docs/anushri/manual.md` |
| `MIDIpal` | MIDIpal, a MIDI processor | `docs/midipal/manual.md` |

**Credit and licence.** These manuals are by Mutable Instruments, from the [Mutable Instruments DIY archive](https://github.com/pichenettes/mutable-instruments-diy-archive), commit [`a274c13`](https://github.com/pichenettes/mutable-instruments-diy-archive/tree/a274c13a903f7db250cdb3be2e2a7208eae3f06b), and are licensed under [Creative Commons Attribution-ShareAlike 3.0](https://creativecommons.org/licenses/by-sa/3.0/) (CC BY-SA 3.0). They are copied unchanged, and stay under that licence, not the AGPL that covers the rest of this repository. Mutable Instruments is a registered trademark of its owner; its use here only credits the source, and implies no endorsement.

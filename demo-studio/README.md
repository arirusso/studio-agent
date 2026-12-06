# Demo studio

The studio behind the examples in the [README](../README.md): five well-known devices, so readers recognise the gear. Its connection list and manual names are committed; its manuals aren't, since they're copyrighted.

## The manuals

Download each maker's English PDF into `demo-studio/Manuals/` (git ignores it), named as below. Korg's and Roland's sites show a licence agreement first.

| Save as | Manual | From |
|---|---|---|
| `KeyStep 37.pdf` | Arturia KeyStep 37 mk2 user manual 1.1.0 | [Arturia](https://www.arturia.com/products/hybrid-synths/keystep-mk2/resources) |
| `minilogue xd.pdf` | Korg minilogue xd owner's manual | [Korg](https://www.korg.com/us/support/download/manual/0/811/4277/) |
| `TR-8S.pdf` | Roland TR-8S reference manual, version 3.00 (`TR-8S_Reference_eng05_W.pdf`) | [Roland](https://www.roland.com/us/support/by_product/tr-8s/owners_manuals/) |
| `RE-202.pdf` | Boss RE-202 reference manual (`RE-202_reference_eng02_W.pdf`) | [Boss](https://www.boss.info/products/re-202/) |
| `1202VLZ4.pdf` | Mackie 1202VLZ4 owner's manual | [Mackie](https://mackie.com/img/file_resources/1202VLZ4_OM.pdf) |

A newer edition may give different page numbers in the citations.

## Rerun the examples

```bash
.venv/bin/studio-agent index --studio demo-studio
.venv/bin/studio-agent ask --studio demo-studio "Can the TR-8S drive the minilogue xd's tempo?"
.venv/bin/studio-agent ask --studio demo-studio "My minilogue xd is silent. What's in its chain, and what should I check?"
.venv/bin/studio-agent ask --studio demo-studio "What year did the 1202VLZ4 come out?"
```

The README shows the answers trimmed. Check a new answer against the manuals before putting it there.

## The cabling

`connections.yaml`, with jack names from each manual:

- **MIDI:** TR-8S → KeyStep 37 → minilogue xd, so the TR-8S's clock reaches the synth only through the KeyStep.
- **Audio:** the minilogue xd through the RE-202 to mixer channels 5-6; the TR-8S on 7-8; the mixer's main outs to two monitors, which have no manuals.

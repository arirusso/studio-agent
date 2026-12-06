# studio-agent

**Talk to your music studio.**

Put the manuals for your gear in a folder, list how it's cabled, or both, and ask questions about it:

```text
You:    Can the BeatStep Pro drive the SR-16's tempo?

Agent:  Yes. Set the BeatStep Pro to Internal sync; as master, it sends MIDI
        clock from its MIDI output. [BeatStep Pro p49] Connect that to the
        SR-16's MIDI input, and set its Clock In to ON. [SR-16 p49] …
```

Note the citations! It knows how your studio is cabled, too:

```text
You:    My Kick Lancet is silent. What's in its chain, and what should I check?

Agent:  MIDI:  BeatStep Pro → MIDIHub → Kick Lancet
        Audio: Kick Lancet → patchbay → Symetrix 525 → MX822 channel 4
        [connections]

        Press TRIG on the Lancet. If that's silent too, start with power and
        the audio path, not the sequencer. [Kick Lancet p9, p14] …
```

And it says when it doesn't know:

```text
You:    What year did the MX822 come out?

Agent:  The MX822 manual doesn't state what year it came out. [MX822 p1]
```

Ask from a chat app like Claude Desktop, by voice if you like. No chat app? studio-agent can answer by itself too. Coming later: controlling your gear directly, over MIDI.

**Status:** early, a work in progress. Tested on macOS.

## Get started

You'll need a Mac, Python 3.14 and an [OpenAI API key](https://platform.openai.com) (it's billed apart from ChatGPT).

1. Install it:

   ```bash
   git clone https://github.com/arirusso/studio-agent.git
   cd studio-agent && python3.14 -m venv .venv && .venv/bin/pip install -e ".[ocr]"
   ```

2. Add your key to `~/.zshrc`:

   ```bash
   export OPENAI_API_KEY="sk-…"
   ```

3. Tell it about your studio. Either of these is enough; both is best.

   - **Your manuals:** put them in `~/Studio Agent/Manuals`, each named after its device: `SR-16.pdf` (or [name them in a file](docs/guide.md#your-manuals) and leave the file names alone). Then read them in:

     ```bash
     .venv/bin/studio-agent index
     ```

     Do this again whenever you add or change a manual.

   - **Your cabling:** list your cables in `~/Studio Agent/connections.yaml`. The easy way: describe them to a chat app and have it write the file. [Here's the format](docs/guide.md#your-cabling).

## Ask from Claude Desktop

In Claude Desktop, open Settings → Developer → Edit Config, and add this, with your own path and key:

```json
{
  "mcpServers": {
    "studio-agent": {
      "command": "/path/to/studio-agent/.venv/bin/studio-agent",
      "args": ["mcp"],
      "env": { "OPENAI_API_KEY": "sk-…" }
    }
  }
}
```

Restart Claude Desktop, then ask about your gear. Restart it again after each `index`, so it sees the new manuals. Other chat apps that support MCP work too.

## No chat app?

Open studio-agent's own web page:

```bash
.venv/bin/studio-agent web
```

Then go to http://localhost:5001. Or ask from the terminal:

```bash
.venv/bin/studio-agent ask "How do I set the MIDI receive channel on the SR-16?"
```

## Good to know

- **Check the citations.** Every answer says where it came from, so you can look it up.
- **It costs pennies.** Reading in a studio's manuals costs about half a cent; a question, a fraction of a cent.
- **Your manuals' text goes to OpenAI,** to make them searchable. The files stay on your machine.
- **It isn't perfect yet.** Some tables and scanned manuals come out garbled.

## More

- [The guide](docs/guide.md): your manuals, your cabling, checking answers, costs and privacy.
- [How it works](docs/how-it-works.md): for the curious.
- [Contributing](CONTRIBUTING.md) and [the plan](BACKLOG.md).

## Licence

Copyright (C) 2026 Ari Russo. [AGPL-3.0-or-later](LICENSE): use it, change it and share it, as long as what you share stays under the same open licence. [More in the guide](docs/guide.md#licence).

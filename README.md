# studio-agent

**Talk to your music studio.**

Put the manuals for your gear in a folder, list how it's cabled, or both, and ask questions about it:

```text
You:    Can the BeatStep Pro drive the SR-16's tempo?

Agent:  Yes. Set the BeatStep Pro to Internal sync; as master, it sends MIDI
        clock from its MIDI output. [BeatStep Pro p49] Connect that to the
        SR-16's MIDI input, and set its Clock In to ON. [SR-16 p49] …
```

Note the citations! It knows how your studio is wired, too:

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

Ask from a chat app that supports MCP, such as Claude Desktop, by voice if you like: studio-agent gives the app's model your manuals and your wiring to work from. Without a chat app, studio-agent has its own agent, on a web page or the command line. Coming later: controlling your gear directly, over MIDI.

**Status:** early, a work in progress. Tested on macOS. The plan is in [`BACKLOG.md`](BACKLOG.md).

## How it works

1. **Extract:** text is read from each manual, one record per PDF page (or per file, for a folder of Markdown; a long file is split at its headings). Scanned PDFs are OCR'd first.
2. **Chunk:** the text is split into pieces of about 500 tokens, each tagged with its device and page.
3. **Embed:** each piece is turned into a vector with OpenAI's embedding model and stored on your machine.
4. **Ask:** a model gets two tools, `search(query, device)` over the manuals and `connections(device)` over the studio's connection list, and decides what to call. It keeps calling them until it has an answer, and cites each claim as [device page] or [connections]. In a chat app, the app's model does this. On the web page and the command line, studio-agent's own agent does, on OpenAI's models, in at most 10 turns.

Steps 1–3 are `studio-agent index`, which you run when manuals change; it only redoes the ones that did.

## Requirements

- macOS. Linux will likely work if `/usr/share/dict/words` exists (`apt install wamerican` on Debian and Ubuntu): `index` needs it to tell scans from digital PDFs. Windows is untested.
- Python 3.14.
- An OpenAI API key, from platform.openai.com. studio-agent uses it to embed your manuals and each search, and its own agent uses it for answers. API billing is separate from a ChatGPT subscription.
- A chat app that supports MCP, such as Claude Desktop. Optional: without one, use the web page or the command line.
- Optional, for scanned manuals: Tesseract and Ghostscript (`brew install ocrmypdf` installs both).

## Install

```bash
git clone https://github.com/arirusso/studio-agent.git
```

```bash
cd studio-agent && python3.14 -m venv .venv && .venv/bin/pip install -e ".[ocr]"
```

Leave out `[ocr]` if you don't need scanned manuals. Without it, a scan is indexed from whatever text it has, with a warning.

Put your key in your shell's environment, for example in `~/.zshrc`:

```bash
export OPENAI_API_KEY="sk-…"
```

## Set up your studio

studio-agent answers from two sources: your manuals, and a list of how your gear is cabled. Either is enough to start; both is best.

### Manuals

1. Make the folder `~/Studio Agent/Manuals`.
2. Put each manual in it, named after its device: `SR-16.pdf` becomes "SR-16", the name the agent searches by and citations show. Keep names short. A folder of Markdown files (a docs site's source, for example) counts as one manual, named after the folder.
3. Check what it found:

   ```bash
   .venv/bin/studio-agent status
   ```

4. Build the index:

   ```bash
   .venv/bin/studio-agent index
   ```

Run `index` again whenever you add, remove, rename or change a manual. `ask`, `status` and the web page tell you when it's out of date.

### How your studio is wired

List your cables in `~/Studio Agent/connections.yaml`, in the [patchlist](https://github.com/arirusso/patchlist) format, and the agent can answer questions like "what's plugged into the SR-16?":

```yaml
devices:
  "BeatStep Pro": { brand: "Arturia", model: "BeatStep Pro" }
  "SR-16":        { brand: "Alesis", model: "SR-16" }

connections:
  - from: { device: "BeatStep Pro", jack: "MIDI OUT" }
    to:   { device: "SR-16", jack: "MIDI IN" }
```

Easiest: stand with your gear and describe the cables to your favorite chat agent in voice mode, and have it write the file.

### Another studio folder

To use a studio folder other than `~/Studio Agent`, add `--studio FOLDER` to any command, or set `STUDIO_AGENT_HOME`. Each folder keeps its own index.

## Ask from a chat app

This is the main way to use studio-agent. A chat app that supports MCP, such as Claude Desktop, can search your manuals and read your connection list itself. The app runs the conversation, so you get follow-up questions, voice and the app's other features, and the chat runs on your subscription; studio-agent only pays for embedding each search (a tiny fraction of a cent).

In Claude Desktop, open Settings → Developer → Edit Config, and add this to `claude_desktop_config.json`, with your own paths and key:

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

The `env` line is needed because the app doesn't read your shell's settings. Restart the app. Then ask about your gear, or pick **ask_the_studio** from the + menu: it sends your question with the rules spelled out.

The server tells the app's model to trust your manuals over its own knowledge and to cite every claim, but it can't enforce that. Check the citations. Answers here haven't been measured yet: the test questions in [`test-studio/`](test-studio/) measure studio-agent's own agent (below), not a chat app's model. After running `index`, restart the app so the server loads the new index.

To see what the app actually searched for, read the server's log: `~/Library/Logs/Claude/mcp-server-studio-agent.log` has a line for every tool call, with its arguments, and for each search the pages it returned. Don't rely on the model's own account of its searches.

## Or use studio-agent's own agent

studio-agent can also answer by itself, with OpenAI's models, without a chat app: on a local web page, or on the command line, which shows each search as it happens.

### The web page

```bash
.venv/bin/studio-agent web
```

Then open http://localhost:5001. It's reachable only from your own machine.

### The command line

```bash
.venv/bin/studio-agent ask "How do I set the MIDI receive channel on the SR-16?"
```

While it works, it prints each model call (a turn) with its tokens, and each search with the pages it returned. The first example at the top, as the command line shows it:

```text
$ studio-agent ask "Can the BeatStep Pro drive the SR-16's tempo?"
turn 1: 372 in, 35 out
  search({"query":"MIDI clock tempo receive external clock …","device":"SR-16"}) -> SR-16 p49, SR-16 p61, …
turn 2: 2,206 in, 38 out
  search({"query":"MIDI clock output send clock sync …","device":"BeatStep Pro"}) -> BeatStep Pro p49, …
turn 3: 3,796 in, 223 out

Yes. Set the BeatStep Pro to Internal sync (INT lit); …

[gpt-6-luna: 6,374 in, 296 out in total, about $0.0008]
```

Every turn resends the whole conversation so far, which is why the input tokens grow.

- `--model gpt-6.1-sol`: a larger model, about 20 times the price.
- `--plain`: plain RAG, one search and one model call, for comparison.

## Cost

- **Indexing:** about half a cent for 16 manuals (about 275,000 tokens). Later runs only pay for manuals that changed.
- **A question in a chat app:** only the embedding of each search, a tiny fraction of a cent. The chat itself runs on your app's subscription.
- **A question to studio-agent's own agent:** about $0.001 to $0.004 on the default model, depending on how many searches it makes. Each answer prints its own cost.

It's worth setting a monthly spending limit in your OpenAI account.

## What leaves your machine

- **Sent to OpenAI:** the text of your manuals, once, to embed it; then each search's query. With studio-agent's own agent, also each question and the excerpts it found.
- **Sent to your chat app's provider,** when you ask from a chat app: the excerpts and connection-list lines its model asks for, as part of the conversation.
- **Stays local:** the PDFs, the index and OCR cache (in a hidden `.studio-agent` folder in `~/Studio Agent`) and the web page.

## Limitations

- **Tables without ruling lines lose their rows.** A table with drawn lines is read row by row; one without is read column by column.
- **Scans may be patchy.** OCR'd text can miss words or put lines out of order, depending on the scan.
- **Page numbers are the PDF's**, as a PDF viewer's "Go to Page" counts them, not the numbers printed on the page.
- **Only what's in the manuals and the connection list.** If they don't cover something, it should say so. Your own notes about your gear are on the backlog.
- **The connection list shows cables, not signal flow.** The agent sees a patchbay's normalling mode but can't follow signal through its normals, or through routing inside a device, and comments in the file are invisible to it.

## Manuals in this repository

Manuals are copyrighted, so yours live in your studio folder, never in this repository. The exceptions are all free to share: the tests use a made-up device, the Tiny Tempo TT-1, with a manual written for the project; and [`test-studio/`](test-studio/) holds four Mutable Instruments manuals published under CC BY-SA 3.0 (credit and details in its README), plus a made-up mixer's manual, also written for the project.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence

Copyright (C) 2026 Ari Russo.

[AGPL-3.0-or-later](LICENSE). It's AGPL because PyMuPDF, which reads the PDFs, is. You can use, change and share it. If you share it, changed or not, it stays under this licence, with its source. That includes running a changed version as a service for others: you must offer them its source. The Mutable Instruments manuals in `test-studio/Manuals/` are not covered by it: they stay under CC BY-SA 3.0.

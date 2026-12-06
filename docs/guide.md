# The guide

Everything past [getting started](../README.md#get-started). Curious about what goes on inside? See [how it works](how-it-works.md).

## Installing and updating

**`studio-agent: command not found`?** uv puts the command in a folder your terminal may not look in yet. Run `uv tool update-shell`, then open a new terminal window.

**To update** to the newest version:

```bash
uv tool upgrade studio-agent
```

## Your manuals

Put them in `~/Studio Agent/Manuals`, named however they came. A folder of Markdown files, such as a docs site's source, counts as one manual.

When `index` reads a new manual, it works out which device it's for and names it: `fface_802_e.pdf` becomes "Fireface 802". If you have a connection list, it uses the device's name from there, so the manual and the cables go together. That name is what you'll see in citations.

**A wrong name?** The names are in `~/Studio Agent/manual-names.yaml`, one line per manual:

```yaml
fface_802_e.pdf: Fireface 802
```

Fix the line and run `index` again. studio-agent never changes a line once it's written.

To see what studio-agent found:

```bash
studio-agent status
```

Run `index` again whenever you add, remove or change a manual. It only rereads the ones that changed, and `status` tells you when it's due.

**Scanned manuals** need two extra programs to be read properly:

```bash
brew install ocrmypdf
```

Without them, a scan is read from whatever text it already has, and you get a warning. If you don't have any scans, you can leave `[ocr]` out of the install command.

## Your cabling

List your cables in a connection list, `~/Studio Agent/connections.yaml`, and studio-agent can answer questions like "what's plugged into the SR-16?":

```yaml
devices:
  "BeatStep Pro": { brand: "Arturia", model: "BeatStep Pro" }
  "SR-16":        { brand: "Alesis", model: "SR-16" }

connections:
  - from: { device: "BeatStep Pro", jack: "MIDI OUT" }
    to:   { device: "SR-16", jack: "MIDI IN" }
```

The easy way: stand with your gear, describe the cables to a chat app in voice mode, and have it write the file. The full format is [patchlist](https://github.com/arirusso/patchlist).

Manuals alone, cabling alone or both: any of them works. With both, `status` shows which gear in the list has no manual yet, and which manuals are for gear that isn't in it.

## Asking from Claude Desktop

**The `env` line** in the config is there because Claude Desktop doesn't read your `~/.zshrc`.

**The ask_the_studio prompt**, in Claude Desktop's + menu, sends your question along with the rules for answering it.

**Check the answers.** studio-agent asks Claude to trust your manuals over what it already knows, and to cite everything, but it can't make it. Answers from chat apps [haven't been measured yet](how-it-works.md#how-well-it-works).

**If an answer looks wrong,** see what Claude actually looked up, in `~/Library/Logs/Claude/mcp-server-studio-agent.log`. Don't rely on Claude's own account of it.

## Another studio folder

Add `--studio FOLDER` to any command, or set `STUDIO_AGENT_HOME`. Each folder keeps its own index.

## On Linux

It will probably work, as long as there's a word list at `/usr/share/dict/words` (`apt install wamerican` on Debian and Ubuntu). Windows is untested.

## What it costs

- **Reading in your manuals:** about half a cent for 16 manuals. Later runs only pay for what changed.
- **A question from a chat app:** a tiny fraction of a cent. The chat itself is on your app's subscription.
- **A question [without a chat app](#without-a-chat-app):** about a tenth of a cent to half a cent. Each answer shows its cost.

It's worth setting a monthly spending limit in your OpenAI account.

## What gets sent where

- **To OpenAI:** your manuals' text, once, to make it searchable, and then each search. [Without a chat app](#without-a-chat-app), also your question and the bits of the manuals it found.
- **To your chat app's company,** such as Anthropic for Claude Desktop: the bits of your manuals and connection list that its model looks up.
- **Nowhere:** your files, the index and the web page stay on your machine. The index is in a hidden `.studio-agent` folder in `~/Studio Agent`.

## What it can't do yet

Each links to the plan for fixing it.

- **Some tables come out scrambled,** mostly ones without lines between the rows. [Better tables](../BACKLOG.md#better-table-extraction).
- **Scans can miss words** or mix up lines. [Better OCR](../BACKLOG.md#better-ocr-for-poor-scans).
- **Page numbers are the PDF's,** as your PDF viewer's "Go to Page" counts them, not the ones printed on the page. [Printed page numbers](../BACKLOG.md#printed-page-numbers).
- **It only knows your manuals and your connection list.** When they don't say, it should tell you. [Your own notes as a source](../BACKLOG.md#user-notes-as-a-source).
- **It sees your cables, not what happens inside your gear.** It can't tell how a device routes signal inside, or whether a cord on a patchbay's front panel changes where a signal goes, and it ignores comments in the connection list. [Following signals](../BACKLOG.md#follow-signals-through-patchbays-and-devices), [front-panel cords](../BACKLOG.md#say-whether-front-cords-are-complete), [notes in the connection list](../BACKLOG.md#notes-in-the-connection-list).

## Without a chat app

studio-agent has its own agent too, mostly for testing. It runs on OpenAI's models, so each question costs a little more (see above).

Ask from the terminal:

```bash
studio-agent ask "How do I set the MIDI channel on the minilogue xd?"
```

It shows each search as it happens. Two options:

- `--model gpt-6.1-sol` uses a bigger model, at about 20 times the price.
- `--plain` answers the simplest way, from a single search, [for comparison](how-it-works.md#the-simple-version).

Or open its web page with `studio-agent web`, then go to http://localhost:5001. It's only reachable from your own machine.

## Licence

[AGPL-3.0-or-later](../LICENSE), because PyMuPDF, which reads the PDFs, uses it. You can use, change and share studio-agent. Anything you share, changed or not, stays under this licence, with its source. That includes running a changed version as a service for others.

Your own manuals stay in your studio folder, never in this repository. The ones here are free to share: two written for the project, and four Mutable Instruments manuals in [`test-studio/`](../test-studio/README.md), which stay under CC BY-SA 3.0.

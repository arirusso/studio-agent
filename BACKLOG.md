# Backlog

The list is the plan, in order: reorder it by moving lines.  Each line links to its details below, which are in no particular order. Done work, with its results and the reasoning behind it, is in [`HISTORY.md`](HISTORY.md).

- **[Connections as a first-class source](#connections-as-a-first-class-source)**
  - [Follow a chain across devices](#follow-a-chain-across-devices) [1]
  - [Eval questions about connections](#eval-questions-about-connections)
- **[Test studio](#test-studio)**
  - [Its eval questions](#its-eval-questions)
- **Answer quality**
  - [Prompt tuning](#prompt-tuning) [1]
- **Connections**
  - [Manual mapping file](#manual-mapping-file) [3a]
    - [Document the format](#document-the-format)
    - [Read it in connections.py](#read-it-in-connectionspy)
    - [Report what's missing](#report-whats-missing)
  - [Follow signals through patchbays and devices](#follow-signals-through-patchbays-and-devices) [3a]
- **[Go public](#go-public)**
  - [README, CONTRIBUTING, LICENSE](#readme-contributing-license)
  - [README examples from popular gear](#readme-examples-from-popular-gear)
  - [Make the repo public](#make-the-repo-public)
  - [Issues for contributor-sized work](#issues-for-contributor-sized-work)
- **[Musician-friendly release](#musician-friendly-release)** (macOS first)
  - [One-click install in Claude Desktop](#one-click-install-in-claude-desktop)
    - [Python and OCR on a non-coder's Mac](#python-and-ocr-on-a-non-coders-mac)
    - [Index without a terminal](#index-without-a-terminal)
    - [Reload the index without restarting the chat app](#reload-the-index-without-restarting-the-chat-app)
  - [Install guide for non-coders](#install-guide-for-non-coders)
  - [Friendlier command line](#friendlier-command-line)
- **More kinds of source**
  - [Web manuals](#web-manuals) [2]
    - [HTML extractor](#html-extractor)
    - [Split very long pages](#split-very-long-pages)
  - [User notes as a source](#user-notes-as-a-source) [2]
- **Live data and actions**
  - [Live data](#live-data) [3b]
  - [Acting](#acting) [3c]
- **Connections v2**
  - [Schematic](#schematic)
  - [Studio guide](#studio-guide)
- **[Local models through Ollama](#local-models-through-ollama)**
  - [Provider interface](#provider-interface)
- **[Fine-tuning](#fine-tuning)**
  - [Distillation](#distillation) [4]
- **Icebox** (unordered; slot in when useful)
  - [Web page as the main interface](#web-page-as-the-main-interface)
  - [Suggested manual names](#suggested-manual-names)
  - [A community catalogue of manual URLs](#a-community-catalogue-of-manual-urls)
  - [Settings page](#settings-page)
  - [Packaged Mac app](#packaged-mac-app)
  - [Device categories](#device-categories)
  - [Follow-up questions in our own loop](#follow-up-questions-in-our-own-loop)
  - [Windows and Linux](#windows-and-linux)
  - [Check voice mode with the MCP server](#check-voice-mode-with-the-mcp-server)
  - [OCR cache keyed by content](#ocr-cache-keyed-by-content)
  - [Public-domain scan for OCR tests](#public-domain-scan-for-ocr-tests)
  - [Drop near-empty chunks](#drop-near-empty-chunks) [2]
  - [Expand ligatures at extraction](#expand-ligatures-at-extraction) [2]
  - [Better table extraction](#better-table-extraction) [2] (low priority)
    - [Table finder](#table-finder)
    - [Vision model on the page image](#vision-model-on-the-page-image)
    - [Hand-written corrections](#hand-written-corrections)
  - [Page links in citations](#page-links-in-citations) (low priority)
  - [Postgres with pgvector](#postgres-with-pgvector) (low priority)

## About this plan

**Audience:** musicians who code for now; later, musicians who don't. Everyday use (adding manuals, asking, rebuilding) should never need a hand-edited file or knowledge of the internals.

**Order:** build the test studio, finish the core against it (answer quality, connections), then go public, then the musician-friendly release. Going public waits so the file formats can still change without breaking anyone's files. The cost: no outside feedback on installing until then.

**Rungs:** the numbers in brackets are the rung each item sits on, in the usual order of fixes for an LLM application. Use the lowest rung that solves the problem:

1. **Prompting:** clearer instructions and examples.
2. **RAG:** give the model the right documents at question time.
3. **Tools and agents:** let the model call other systems. 3a: tools over the project's own data; 3b: live data; 3c: acting.
4. **Fine-tuning:** train a model further on examples, for a behaviour problem.

## Details

### Connections as a first-class source

The connection list is a source on a par with the manuals, not an add-on: some people will list their cabling without any manuals. Needed for going public. Done so far (Dec 4, 2026): either source alone is enough, and the prompts, docs, `status` and `list_devices` treat them as equals (see `HISTORY.md`).

### Follow a chain across devices

Asked "If I play the keyboard, does the Shruthi hear it?" in the test studio (Dec 4, 2026), the agent looked up only the two ends, the keyboard and the Shruthi, never the Anushri, MIDIpal and Ambika between them. Three runs: twice "can't tell", once a confident "no", claiming the Anushri's MIDI out went nowhere (it goes to the MIDIpal). `connections(device)` returns one hop, so a chain needs a lookup per device along it, or one call for the whole list. Try the lowest rung first: a line in the prompts and the tool description saying so. If that isn't enough, a tool that returns the path between two devices. Measure on this question and the other chain questions once they're in the eval.

### Eval questions about connections

No eval question needs the connection list, so the go-public target can't catch a regression in it. Add questions that do (what's in a device's chain; whether A can clock B as cabled), checked like the others: the agent calls `connections` and cites `[connections]`. On the test studio once it has its connection list.

### Test studio

A small made-up studio that features are built and measured against, committed to the repo so CI can run the eval on it. The owner's own studio stays the hand check, with the messy PDFs and scans the test studio lacks. Not for the README, which uses well-known gear.

### Its eval questions

Written for its manuals and wiring, with gold pages found by reading the manuals, and public. The go-public target is measured here. Include questions that need the connection list and several manuals (the MIDI chain from the keyboard to the Shruthi, whose every hop depends on a device setting; channel 1 silenced by its insert; what reaches channel 3 through the patchbay), and the LM-62's spec-table questions as a `table` kind, scored apart from the rest: the insert return's nominal level (blank in the table: the answer should say the manual doesn't give it, `never` "+4 dBu"), the aux send's (+4 dBu; failed 1 of 3 on Dec 4), and one maximum level as a clean control.

### Prompt tuning

Change the prompts in `ask.py` and `ask_agentic.py` one at a time, and measure each change with the eval and the answer checks: how to cite, when to say the manuals don't cover something, how to search for a question about two devices. Through the MCP server, only the tool descriptions and server instructions reach the model.

### Manual mapping file

Deferred until a real device name can't be matched: plain matching covers the current studio. A file beside the connection list saying which manual goes with each device, for names that don't match and for one manual covering a family of models. The agent that writes the connection list proposes matches and asks about look-alikes (Jupiter-6 vs Jupiter-8, mk1 vs mk2).

Open: key it by device (one entry per unit; breaks when a key is renamed) or by model (survives renames; can't tell mk1 from mk2 unless the model name does).

#### Document the format

Short enough that any chat agent can write the file from the docs.

#### Read it in connections.py

Turn a device into the manual name `search(device=...)` takes, with plain matching (already built) filling the gaps.

#### Report what's missing

Devices with no manual, manuals no device uses, and entries naming a device or file that no longer exists.

### Follow signals through patchbays and devices

`connections` returns cables as written. Following a signal through a patchbay's normals, or inside a device, needs a normaliser in patchlist first. The test studio has a case: the Anushri reaches the LM-62's channel 3 only through patchbay point 1's normal. A smaller step first: the tool prints only each device's manual, so the model doesn't even see that the patchbay is half-normalled (`type`, `normalling` and other device fields are dropped).

### Schematic

Drawn from the connection list's nets by plain code, no model. Mermaid (renders on GitHub) or Graphviz (draws individual ports, copes better with a dense graph).

### Studio guide

The schematic plus a section per device (ports in use, what each connects to, a link to its manual), rebuilt from the connection list with one click.

### Go public

Starts when, on the test studio's eval, the agent's cross-device recall is 90% or more, and the cross-device answer checks pass at 90% or more over two runs with no `never` check failing.

### README, CONTRIBUTING, LICENSE

First drafts exist. Before going public, check that every command still works.

### README examples from popular gear

Re-run the intro's examples on well-known gear (for example a Roland TR-8S, a Korg Minilogue, a Mackie mixer) in a separate demo studio folder with its own connection file, so readers recognise the gear. The manuals stay out of the repo (copyright). Could later become a `studio-agent demo` command.

### Make the repo public

Check the history for anything that shouldn't be public (last checked Nov 22, 2026). Then publish to PyPI.

### Issues for contributor-sized work

An issue for each item a newcomer could pick up, linking back here. `BACKLOG.md` stays the plan. A Projects board only if issues pile up.

### Musician-friendly release

Non-coders use studio-agent through a chat app (Claude Desktop) with the MCP server: install, ask, and keep the index current without a terminal (decided Dec 3, 2026). The web page is in the Icebox.

For the MVP the OpenAI key stays (decided Dec 3, 2026), and the work is making the current setup as easy as it can be. Local models can come later.

### Web page as the main interface

Asking, the list of indexed manuals, whether the index is out of date, a Rebuild button with progress (OCR is slow), and adding manuals (drop files on the page, or open `Manuals/` in Finder).

Iceboxed (Dec 3, 2026): the chat app covers asking, and Finder covers adding manuals. Bring it back if a rebuild is too slow for a chat tool call (OCR of a scan takes minutes; whether tool calls time out is unchecked), for people with no chat app, or for the Ollama route.

### Settings page

The API key, stored in the macOS Keychain (`keyring`); `OPENAI_API_KEY` in the environment still wins. Also the default model, and exceptions: a device name the file name can't express, or forcing OCR on or off.

Part of the web page, so iceboxed with it. The Claude Desktop extension's install dialog takes the API key.

### Friendlier command line

`open` (opens `~/Studio Agent` in Finder), `web` opening the browser, whether the key is set in `status`, and errors that say what to do next instead of a Python traceback.

### Suggested manual names

Downloaded manuals have poor file names (`fface_802_e.pdf`), and the file name becomes the name in citations. Suggest one, from the cover page for example, probably in `status`.

Iceboxed (Dec 3, 2026): a bad name shows in citations and the device list, so the user can rename the file in Finder, and the install guide says to name each manual after its device.

### One-click install in Claude Desktop

Setup now means editing the app's config file, with the API key copied in as plain text. Check whether a Claude Desktop extension installs in one click and keeps the key in the Keychain.

#### Python and OCR on a non-coder's Mac

Check whether an extension can run a Python server on a Mac without Python, and what happens to OCR, which needs Tesseract and Ghostscript. If it can't, the packaged Mac app moves out of the Icebox.

#### Index without a terminal

Today only `studio-agent index` builds the index. The server indexes on its own: when it starts, or through a rebuild tool the chat can call.

#### Reload the index without restarting the chat app

The MCP server loads the index once, so the chat app needs a restart after `index`.

### Install guide for non-coders

Step by step, with screenshots: getting an OpenAI key, setting a spending limit, what a question costs, and naming each manual after its device (`Fireface 802.pdf`, not `fface_802_e.pdf`).

### Local models through Ollama

No key, no bill, and data stays on the machine. Costs: a fairly recent Mac, a multi-gigabyte download, and likely weaker answers (measure with the eval).

Not in the MVP (Dec 3, 2026), but welcome later. For a musician, installing Ollama and a model is no easier than getting an OpenAI key.

#### Provider interface

The OpenAI calls behind one small interface (embed, respond with tools), built together with the second provider.

### Web manuals

Many manuals, most eurorack ones, are web pages. If the docs' source is on GitHub, clone it into `Manuals/` (as with the MIDIHub); a single page can be printed to PDF.

#### HTML extractor

Needs a decision on what "page" means in a citation (a heading or anchor, probably), and a local copy so the index can be rebuilt offline.

#### Split very long pages

A manual saved from a web page is one PDF page of up to 11 chunks (MG06X p2), so every citation says p1 or p2. Split by heading, as long Markdown files already are (`sections()` in `extract.py`); a PDF's headings have to be found from font sizes first.

### User notes as a source

Facts the manuals don't cover, written by the owner: one file per device in `Notes/`, read by the Markdown extractor. Citations say notes, not manual (`[Jupiter-6 notes]`), and the prompt tells the agent the difference.

### A community catalogue of manual URLs

Links to the official manual for each piece of gear, never the files. Links break as makers reorganise their sites, so keep several per manual (the maker's page, a Wayback Machine snapshot), and review contributions so no link points to an unofficial copy. On the Claude Desktop route the chat model can search the web for the manual itself, which covers much of this. Iceboxed Dec 3, 2026.

### Live data

A tool that lists the MIDI ports the computer sees right now (with `mido`, for example), so "is the BeatStep connected?" is answered from fact. Later, MIDI identity requests.

### Acting

A tool that sends MIDI: set a receive channel, recall a MIDIHub preset, send a program change. Every send needs the user's confirmation, with the exact message shown. Start with one device and one harmless message type.

### Fine-tuning

Only for a behaviour problem the lower rungs can't fix; the eval decides.

### Distillation

Record the larger model's agent runs, train the smaller one to search and cite the same way, and compare them with the eval. Check that the provider offers fine-tuning for the small model. A model fine-tuned in one account can't be shared; the open-source route is LoRA on an open-weight model through Ollama.

### Packaged Mac app

Python, Tesseract and Ghostscript bundled: installing is a download and a double-click, and launching opens the web page. Real work, signing and notarization included.

### Device categories

A category per manual (eurorack, pedal, synth, audio), maybe from subfolders of `Manuals/`, maybe with a `category` filter on `search`. Decide once searches return noise from the wrong kind of gear.

### Follow-up questions in our own loop

Only if users without a chat subscription ask; the MCP server covers the rest. Design: `ask_agentic(question, history=None)` returns the history; keep earlier questions and answers, not their search results (about 2,500 tokens a search, resent every turn); the web page keeps the history in the browser, so the server stays stateless; streaming.

### Windows and Linux

Left: the OCR tools, the packaged app, and the word list for the OCR quality check (it uses macOS's `/usr/share/dict/words`; ship a small list instead).

### Check voice mode with the MCP server

Untested: whether the desktop app's voice mode calls local MCP tools. Phone apps can't reach a local server at all.

### OCR cache keyed by content

The cache is named after the manual's file, so renaming a scan means running OCR on it again. Key it by content hash.

### Public-domain scan for OCR tests

A scanned manual that can be committed, so OCR can be tested in CI: a US government manual (always public domain; military audio gear, for example), or a US one from 1931–1963 whose copyright was never renewed (check the renewal records). Likely tube-era gear.

### Expand ligatures at extraction

PyMuPDF keeps a PDF's ligatures by default, so "specifications" can come out as "speciﬁcations", with "ﬁ" as one character (U+FB01). Seen Dec 4, 2026 in 13 MG06X chunks and 2 Rubberneck ones. Embeddings probably cope; a regex check or a keyword search doesn't. Fix in `extract_pdf` (a `get_text` flag, or Unicode NFKC normalisation), then `index --full`.

### Drop near-empty chunks

A nearly empty PDF page (SR-16 p72: 11 characters) becomes a chunk that can take a top-5 slot. Skip short chunks at indexing, as Markdown already does; check with the eval.

### Better table extraction

PDF text extraction reads tables column by column, losing which cell belongs to which row (the SR-16 troubleshooting chart, p70). A step per page before chunking, cached like OCR, checked with the eval. Its sub-items are in order of preference.

#### Table finder

PyMuPDF's `find_tables()` or pdfplumber rebuilds rows from word positions. Deterministic and can't invent anything; works best on ruled tables.

#### Vision model on the page image

For pages where that fails. Risk: a wrong pairing gets cited as the manual. Guard: every word in the output must appear in the page's text, or the page falls back to plain text. That catches invented words, not wrong pairings.

#### Hand-written corrections

For two or three tables that matter. Doesn't scale.

### Page links in citations

A link with each citation that opens the manual at that page (`#page=N`). Untested: probably reliable only on the web page, serving the PDF itself; Preview likely drops the page; Claude Desktop may block `file://` links. Try a hand-made link in each place first.

### Postgres with pgvector

Only for corpora far larger than a studio's: it adds a database server to every install. The change stays inside `search(query, device=None)`.

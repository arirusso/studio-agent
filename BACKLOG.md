# Backlog

The list is the plan, in order: reorder it by moving lines.  Each line links to its details below, which are in no particular order. Done work, with its results and the reasoning behind it, is in [`HISTORY.md`](HISTORY.md).

- **Answer quality**
  - [Prompt tuning](#prompt-tuning) [1]
  - [Find facts inside lists](#find-facts-inside-lists) [2]
- **Connections**
  - [Follow signals through patchbays and devices](#follow-signals-through-patchbays-and-devices) [3a]
- **[Go public](#go-public)**
  - [README, CONTRIBUTING, LICENSE](#readme-contributing-license)
  - [README examples from popular gear](#readme-examples-from-popular-gear)
  - [Make the repo public](#make-the-repo-public)
- **After going public**
  - [Better table extraction](#better-table-extraction) [2]
    - [Split aligned lines into rows](#split-aligned-lines-into-rows)
    - [Vision model on the page image](#vision-model-on-the-page-image)
    - [Hand-written corrections](#hand-written-corrections)
  - [Manual mapping file](#manual-mapping-file) [3a]
    - [Document the format](#document-the-format)
    - [Read it in connections.py](#read-it-in-connectionspy)
    - [Report what's missing](#report-whats-missing)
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
  - [Say whether front cords are complete](#say-whether-front-cords-are-complete)
  - [A date on each cable](#a-date-on-each-cable)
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
  - [Issues for contributor-sized work](#issues-for-contributor-sized-work) (once someone wants to contribute)
  - [Drop near-empty chunks](#drop-near-empty-chunks) [2]
  - [Expand ligatures at extraction](#expand-ligatures-at-extraction) [2]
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

### Prompt tuning

Found Dec 5, 2026: `gpt-6-luna` gives the patchbay's cord caveat less often when it follows the normal than when it barely finds it: with "look it up" in the patchbay note, 7 of the 14 runs that named the Anushri said a front-panel cord could change the path (main: 5 of 5, but only 5 of 15 got that far). An instruction to give the caveat changed nothing (see `HISTORY.md`). `gpt-6.1-sol` gave it 5 of 5 (Dec 4). Revisit with the default model.

Measured Dec 5, 2026, in a copy of the test studio with one front cord on an unused point (Ambika INDIVIDUAL OUT 2 → Patchbay FRONT TOP 5), so the note says front cords are "listed or not", as it does for the owner's studio: 15 runs of the channel 3 question looked up the patchbay 13 times and named the Anushri 13, but only 3 of those gave the cord caveat (with "not in this list": 15, 15 and 10). The likely reason: the list shows a front cord on point 5 and none on point 1, so the model treats point 1 as unpatched. Open: if the owner's list records every front cord, that's the right answer and the caveat isn't needed there.

Change the prompts in `ask.py` and `ask_agentic.py` one at a time, and measure each change with the eval and the answer checks: how to cite, when to say the manuals don't cover something, how to search for a question about two devices. Through the MCP server, only the tool descriptions and server instructions reach the model.

### Find facts inside lists

Blocks going public. The Shruthi's manual gives the cause of the test studio's silent channel 1 (external audio goes through its VCA, so you hear nothing until a note opens it) as item 5 of a rear-panel connector list, after a long paragraph on power-supply polarity. That chunk's embedding is mostly about power and panel switches, so searches for what the audio input does rarely reach it: 4 of 15 runs (Dec 5, 2026), and when they did, the answer gave the cause every time. Real manuals do this often. Options, each to measure with the eval since it changes every search: smaller chunks for lists (one item per chunk, with its heading), or a search on the jack's name from the connection list ("AUDIO IN").

Done so far (Dec 5, 2026): a Markdown heading now starts a chunk, which brought the sentence into the 5 results for 15 of 33 of the agent's earlier queries (from 4). The chunk is still the whole rear-panel list, mostly power-supply polarity. Next: one list item per chunk, with its heading. A simulation that re-embeds one chunk overstates the gain (it predicted 29 of 33 for cutting at headings), since the change sharpens every other chunk too. Eval blind spot: a need names a section, so it's met when the section comes back even if the chunk holding the fact doesn't.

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

`connections` returns cables as written. Following a signal through a patchbay's normals, or inside a device, needs a normaliser in patchlist first. The test studio has a case: the Anushri reaches the LM-62's channel 3 only through patchbay point 1's normal. Device fields are shown now, with a note under each patchbay saying what its normal joins and that a front-panel cord can break it (see `HISTORY.md`).

### Schematic

Drawn from the connection list's nets by plain code, no model. Mermaid (renders on GitHub) or Graphviz (draws individual ports, copes better with a dense graph).

### Studio guide

The schematic plus a section per device (ports in use, what each connects to, a link to its manual), rebuilt from the connection list with one click.

### Say whether front cords are complete

A patchbay field, `front_cords: complete`, for a list that records every front-panel cord. Without it the note hedges ("listed or not"), as now: a studio that repatches every session never gets a wrong route stated as fact, and one whose patchbay rarely changes can opt in. Measured Dec 5, 2026 (see Prompt tuning): with some front cords listed, `gpt-6-luna` treats an unlisted point as unpatched, which is right only for a complete list. Weakness: a stale "complete" is worse than no flag. A patchlist format question first. Not needed before going public: the note already says what it doesn't know.

### A date on each cable

When each cable was added or last checked ("verified Dec 3"), so an answer can say how fresh its route is. Considered instead: separate files for cabling that changes yearly, monthly and per session, each dated. Rejected, Dec 5, 2026: what will change is hard to predict (the owner's patchbay hasn't changed in a while), so cables would land in the wrong file, and a file's date says nothing about one cable. Weakness: dates get set when a cable is added and rarely when it's checked again. A patchlist format question first.

### Go public

Starts when, over five runs of each of the test studio's two cross-device sets (`questions.json`, tuned on, and `holdout.json`, never tuned on): cross-device recall and answer checks are each 90% or more, pooled and for `holdout.json` alone; every question passes all its answer checks in at least 4 of the 5 runs; and no `never` check fails. Five runs, not two (Dec 5, 2026): with three questions, one miss put a single run under 90%. The per-question floor because pooling hides a question that always fails behind easy ones.

Last measured Dec 5, 2026, after cutting Markdown chunks at headings: recall 100% and answers 92% (74 of 80) on `questions.json`; recall 98% and answers 96% (153 of 160) on `holdout.json`; no `never` failures. Pooled, that passes; the floor doesn't. Questions fully passing in 5 runs: ch1-silent 1 (the Shruthi's VCA, see [Find facts inside lists](#find-facts-inside-lists)), clock-shruthi 3, ch3-source, keyboard-shruthi and ambika-voice-eq 4 or 5, the other four 5.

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

Ruled tables are read row by row now (the table finder, done Dec 4, 2026; see `HISTORY.md`). Left: tables without ruling lines between their rows, which still come out a column at a time, each column one long run (the SR-16's MIDI note lists, p48 and p52: "Kick Snare Cls Hat …" then "036 038 042 …"). Measured Dec 4, 2026: "What MIDI note does the SR-16's Tom 2 pad send by default?" got 41, Tom 3's, in 3 of 3 runs (the page says 045); the Ride's was right 3 of 3. Not needed to go public, but next after it (Ari, Dec 4, 2026). The sub-items below are what's left to try, in order.

#### Split aligned lines into rows

The note list is found as a table (its header row is ruled), but its 12 rows share one cell per column. Split a cell row into several when every non-empty cell has the same number of lines at the same heights, as here. Deterministic, from positions the PDF already has. Risk: a row whose cells all wrap prose onto the same number of aligned lines would be split mid-sentence (words kept, rows wrong); split only at 3 or more lines, then check every split row in the real manuals with the word comparison used for the table finder. Measure on Tom 2, and on p52.

#### Vision model on the page image

For pages where that fails. Risk: a wrong pairing gets cited as the manual. Guard: every word in the output must appear in the page's text, or the page falls back to plain text. That catches invented words, not wrong pairings.

#### Hand-written corrections

For two or three tables that matter. Doesn't scale.

### Page links in citations

A link with each citation that opens the manual at that page (`#page=N`). Untested: probably reliable only on the web page, serving the PDF itself; Preview likely drops the page; Claude Desktop may block `file://` links. Try a hand-made link in each place first.

### Postgres with pgvector

Only for corpora far larger than a studio's: it adds a database server to every install. The change stays inside `search(query, device=None)`.

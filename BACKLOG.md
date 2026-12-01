# Backlog

Phases run in order; each is done one step at a time. The "Other improvements" are unordered and can slot in when useful.

**Order (revised Nov 30, 2026):** the MCP server first, since it's small and may decide what the web page is for; then the core of the tool, answer quality and connections; then going public; then the musician-friendly release. Going public waits so the patchlist and mapping formats can still change without breaking anyone's files, and so the README is written once, for the version people will use. The cost: no outside feedback on installing until then (the word list on Linux, the Tesseract setup, Python 3.14).

**Audience (decided Nov 22, 2026):** for now, musicians who code: comfortable installing a Python tool and using a terminal. Later, musicians who don't. Choices made now shouldn't block that: everyday use (adding manuals, asking, rebuilding) should never need a hand-edited file or knowledge of the internals, so the same design can later be driven from Finder and the web page alone.

Each item is tagged with the rung it sits on in the usual order of fixes for an LLM application. Each rung solves a different problem, and the rule is to use the lowest rung that solves it:

1. **Prompting:** clearer instructions and examples. Costs almost nothing.
2. **RAG:** give the model the right documents at question time (the model doesn't know the information).
3. **Tools and agents:** let the model call other systems (it needs live data, or has to act). Split here into 3a (tools over the project's own data), 3b (live data) and 3c (acting).
4. **Fine-tuning:** train a model further on examples (a behaviour problem: format, consistency, or a small model doing a big model's job, called distillation).

Continued pretraining and training from scratch are out of scope.

The agent in `ask_agentic.py` already uses rung 3's machinery (a tool-calling loop), but its only tool is `search` over the manuals, so it is still doing a rung 2 job.

## Phase 1: OCR for scanned PDFs (done Nov 16, 2026)

Three scans are already in `docs/` (QuadraVerb, Jupiter-6, Akai XR10), so this can be built and checked before collecting more. Doing it first also means a manual that only exists as a scan is no longer a blocker during collection.

- Tool: ocrmypdf with Tesseract (free, local, produces a PDF with a text layer, so `extract.py` reads it unchanged). Fall back to page images sent to a vision model only for manuals where Tesseract does badly.
- Needs a text-quality check per manual, since the QuadraVerb already has a text layer that is garbage: "the page has text" is not enough.

## Phase 2: open-source foundation

Make the project something others can install, point at their own manuals, and contribute to. The repo stays private until phase 6.

1. **Licence (done Nov 22, 2026): AGPL-3.0**, in `LICENSE`. PyMuPDF is AGPL-3.0, so keeping it made the project AGPL. AGPL also means anyone running a modified version as a service must offer its source. The other dependencies are permissive: ocrmypdf (MPL-2.0), Flask, NumPy, openai. Ghostscript (AGPL) is run by ocrmypdf as a separate program. If a permissive licence is ever wanted, pypdfium2 (Apache-2.0 or BSD-3, already installed with ocrmypdf) could replace PyMuPDF, checked with the eval. Relicensing then needs every contributor's consent.
2. **CI (done Nov 22, 2026).** GitHub Actions on every PR and every push to `main`: install the dependencies on Python 3.14, check every file compiles, run `pytest`. Starts with tests for the modules that have no outside dependencies (`citation.py`, `chunk.py`), so the pipeline is green and real from the start. CI installs without the `ocr` extra, so OCR tests that need it are skipped there.
3. **Backfill automated tests (done Nov 22, 2026).** 31 tests, no API key or real manuals needed, run in CI. A sample manual written for the project (a made-up device, the Tiny Tempo TT-1, as a PDF and a Markdown folder; none of the real manuals can be published) with fake embeddings that match words, not meaning, and a scripted model for the agent loop. Covers extraction, chunking, search with the device filter, the pipeline end to end, and the agent loop (runs the searches, sends results back, stops on an answer or at the turn cap, adds up tokens). `search.py` now loads its index and client on first use, so importing it needs neither. The tests found one bug, since fixed: a device filter padded short results with other devices' chunks.
4. **Separate code from user data: the folder is the config (done Nov 28, 2026).** `MANUALS`, `NEEDS_OCR` and `eval/questions.json` described one studio and were hard-coded. Design (decided Nov 22, 2026):
   - **Studio folder: `~/Studio Agent`.** One studio for now. Visible in Finder, and it holds only what the user touches: `Manuals/` now, later `Notes/` and the connection list. No config files in it.
   - **Convention over configuration:** every PDF and every Markdown folder in `Manuals/` is a manual, and its file or folder name (without the extension) is the device name: `Manuals/SR-16.pdf` is "SR-16". A manual kept elsewhere can be linked into `Manuals/` (a Finder alias needs checking; a symlink works).
   - **OCR is automatic:** a PDF whose text fails the text-quality check (dictionary words per sampled page: "has text" would pass the QuadraVerb's garbage layer, and the share of real words would pass the XR10, whose few words are real) goes through OCR. Built in `ocr.py` as `needs_ocr()` (step 2). The exceptions file for overriding it waits for a manual that fools the check. Users never need to know OCR exists. If the OCR tools aren't installed, warn and index the text as it is.
   - **App state out of sight:** the OCR cache, the index and settings go in the OS's application-data folder (`~/Library/Application Support/Studio Agent` on macOS), found with `platformdirs` (MIT) so Windows and Linux work later. Not the Caches folder: macOS may clear it, and rebuilding means minutes of OCR and a few cents of embeddings.
   - **Exceptions** (a device name the file name can't express, forcing OCR on or off) are settings, keyed by file name: a file in the application-data folder for now, the settings page later (phase 7).
   - **Incremental `index`:** a manifest records each manual's size, modification time and content hash. A run processes only added or changed manuals and drops removed ones. Still open: the OCR cache is named after the manual's file, so renaming a scan means OCR'ing it again; keying it by content hash would fix that.
   - **Staleness check:** `ask` and the web page compare `Manuals/` with the manifest and say when the index is out of date. Rebuilding is opt-in (a flag, or a button), since OCR of a scan takes minutes.
   - **Eval questions** are a developer tool: `eval.py` takes a questions file as an argument, defaulting to a public question set for the sample manual (item 3).
   - Open: where the word list for the quality check comes from on other systems. It uses macOS's `/usr/share/dict/words`; not every Linux has one, so probably ship a small list with Windows and Linux support.

   Build steps, one PR each, each updating `CLAUDE.md` for what it changes: (1) `studio.py`, which finds the folders, lists manuals with their device names, and finds the app-state folder (done); (2) the automatic OCR decision, checked to pick exactly the three scans (done; the exceptions file waits for a manual that fools the check); (3) switch `extract.py`, `ocr.py` and `config.py` to it, move the existing studio's manuals into place under readable names, and confirm the eval scores are unchanged (done Nov 28, 2026: same 853 chunks, identical eval output; `eval.py` taking a questions file, with a public set for the sample manual, is left for packaging, item 5); (4) incremental index (done Nov 28, 2026); (5) staleness check (done Nov 28, 2026; shown in the CLIs and on the web page, not yet the Rebuild button, which is phase 7).

   Found in step 1: downloaded manuals have poor file names (`fface_802_e.pdf`), and the file name becomes the name in citations. Musicians who code can rename; for non-coders, something should suggest a name (from the cover page, or the manual mapping in phase 5), probably in `status`.
5. **Packaging (done Nov 28, 2026).** `pyproject.toml` and one `studio-agent` command with subcommands (`index`, `ask`, `web`, `eval`), installable with `pipx` or `uv`. OCR is an optional extra, since it needs Tesseract and Ghostscript. The name `studio-agent` is free on PyPI; publishing waits for the repo to go public (phase 6). Build steps, one PR each: (1) `src/` layout and `pyproject.toml`, licence `AGPL-3.0-or-later` (done Nov 28, 2026); (2) the `studio-agent` command, with `eval` taking a questions file (done Nov 28, 2026); (3) OCR as an optional extra (done Nov 28, 2026; without it, scans are indexed from their own text with a warning, and installing it later needs `index --full`). The provider interface moved to phase 7 item 5, where a second provider first needs it.
6. **README and going public** moved to phase 6 (Nov 30, 2026).

## Phase 3: MCP server, for conversation through a chat app (done Nov 30, 2026)

`mcp_server.py`, using the official Python SDK (`mcp`, MIT), offers `search(query, device)` and `devices()` (later `connections()`) over the existing `search()`. A chat app that supports MCP (Claude Desktop, Claude Code, ChatGPT and others) starts it locally and then runs the conversation, the agent loop, streaming and the UI.

- Gains: follow-up questions, history and the app's other features (voice, file uploads) without building them; the chat runs on the user's subscription, so studio-agent pays only for embedding each search query; and a chat that can search the manuals and has file access (Claude Code, or a filesystem tool in a desktop app) can also write the patchlist and manual-mapping files (phase 5) and check jack names against the manuals.
- Costs: our instructions (cite every claim, don't fill gaps from memory) become suggestions in tool descriptions and server instructions, so the app's model may answer from its own knowledge; the eval can't score what happens inside the app; setup has meant editing the app's config file (check whether one-click extension installs cover it); and the embeddings still need an OpenAI key unless they move to a local model (phase 7 item 5).
- Check when building: whether voice mode in the desktop app can call local MCP tools. Phone apps can't reach a local server; that would need a hosted server, which means hosting copyrighted manuals and adding authentication.

**The manuals win (decided Nov 30, 2026).** The owner's manual is trusted over the app model's own training, as it would be over a forum post. Since our system prompt doesn't reach the app's model, the server says it everywhere it can: in its instructions and tool descriptions (search before answering about the user's gear; cite device and page; when the manuals don't cover something, say so, and label anything added from general knowledge as such), and in an MCP prompt, a ready-made "ask the studio" message that carries the full rules for users who pick it. None of this can be enforced, so check it by hand in Claude Desktop with a few eval questions, including one the manuals don't answer and one about famous gear (the Jupiter-6) that the model may think it knows.

Build steps, one PR each:

1. **The server (done Nov 30, 2026):** `search_manuals` and `list_devices` (prefixed, since a chat app lists every server's tools together), the `ask_the_studio` prompt, and the instructions above; `studio-agent mcp` starts it. Hand check in Claude Desktop (Nov 30, 2026): it searched unprompted, cited the right pages, and said plainly when the manual didn't cover something (then used the web, labelled); but it slipped a remembered detail into a cited sentence ("5-pin" for the BeatStep Pro's 1/8" MIDI jack), repeated a contradiction that was really OCR reading across columns (Jupiter-6 p19), and usually left out `device` while saying it had passed it, which the server now works around (see `CLAUDE.md`; on the retest every search named the device in its query and was filtered to it). Listing the device names as an enum in the tool's schema then got the model to pass `device` itself in 7 of 7 searches over four new chats, against 0 of 11 before. Through the `ask_the_studio` prompt the same question went better still: the model passed `device` itself, didn't go to the web, and labelled its addition "From general knowledge, not the manual". Rules in the user's message carry more weight than server instructions. Known gaps: the index loads once, so the app needs a restart after `index`; the key is copied into the app's config file in plain text (a Claude Desktop extension may keep it in the Keychain instead; check that with the one-click install).

`ask_agentic.py`, the CLI and the web page stay single-question. They remain the loop that can be read, changed and measured by the eval, and the path for users with no chat subscription (and the local-only Ollama path).

What it settles: whether the web page (phase 7) still needs to be the main interface for non-coders, or a chat app plus this server serves them better.

## Phase 4: answer quality [rungs 1–2]

1. **Grow the eval (done Nov 30, 2026).** It had 16 questions, 4 of them cross-device, so one question moved the cross row by 25%. Now 26, 14 of them cross-device: ten added, worded the way the owner actually asks them, with gold pages found by reading the manual text rather than with `search()`, so search isn't graded against its own results. Cross-device scores: plain search 93% hit and 52% recall; the agent 100% and 96% recall over two runs (its one miss: the MIDIHub's Transform page). So the "50% recall" weak spot was plain search, which finds about one device's pages per search; the agent, searching each device in turn, was already near the ceiling. The retrieval eval therefore no longer separates good agent runs from bad ones, and the failures seen in hand checks are in the answers instead (a remembered "5-pin" in a cited sentence, a contradiction that was really OCR noise). **Target for going public (decided Nov 30, 2026):** the agent's cross-device recall stays at 90% or more (a guard against regressions), and the answer checks (item 2) meet their pass bar.
2. **Answer checks [1–2] (done Nov 30, 2026).** `eval --agent` now also scores the agent's answer, at no extra cost, since it already ran the agent. Three kinds of check: `cites` (automatic: each need's pages are cited, a lower bound like recall), `says` and `never` (hand-written regexes per question in `questions.json`; a `never` pattern targets the wrong claim, not a word: "5-pin MIDI out" without an adapter nearby). A failed check prints the answer, because the check may be what's wrong: in the first run, three of five failures were the checks' own bugs (a page range in a citation, `\b16\b` missing "CH16", curly apostrophes). Two clean runs: 98% and 97% of checks passed, 96% and 95% on cross-device. Two failures in every run, the targets for items 3 and 4: the MIDIHub's Transform page (its Program Change support is in a Markdown table) is never found, and the agent doesn't say the MIDIHub isn't needed to clock the SR-16 from the BeatStep Pro. The "5-pin" error from the Claude Desktop hand check didn't happen: these checks score our own loop and model, not the chat app's. No model grader so far; add one only for a check regexes can't express. **Pass bar (decided Nov 30, 2026):** cross-device answer checks at 90% or more, averaged over two runs, and every `never` check passing in both, since a wrong claim is worse than a missing one.
3. **Dedupe results by page [2] (done Nov 30, 2026).** 8 of 26 eval questions repeated a page in their top 5 (13 of 130 slots), mostly manuals saved from web pages, where one PDF page is the whole manual (Moisturizer p1 took 4 slots). Now `search()` returns 5 distinct pages, merging further chunks of a chosen page that rank within the top 15 (decided Nov 30, 2026: merge rather than keep only the best chunk, which would show a quarter of the Moisturizer's manual; and no cap per page, since within one long page similarity ranks chunks badly and a cap of 3 would have cut the MG06X's input-jack list and the Moisturizer's preamp spec, to save 2% of the text). Results: plain search's cross-device recall 52% to 60% (it brought in SR-16 p12, a gold page, for the MG06X question); the agent unchanged within noise (cross-device answer checks 95% and 95%); search results 34% longer, so an agent eval run costs about $0.035 instead of $0.03. The MIDIHub Transform miss remains: a retrieval problem with its Markdown table, not a lack of slots. Found on the way: an 11-character chunk (SR-16 p72, a nearly empty page) ranks in the top 5; see Other improvements.
4. **Prompt tuning [1].** The prompts in `ask.py` and `ask_agentic.py` are short and were never tuned. Change them one at a time and measure each change with the eval and the answer checks: how to cite, when to say the manuals don't cover something, how to search for a question about two devices. Only our own loop uses these prompts; through the MCP server, only the tool descriptions and server instructions reach the app's model.

## Phase 5: connections [rung 3a]

What is actually patched to what is specific to each studio; no manual says it.

1. A connection list in the studio folder, in the patchlist format (a separate project, arirusso/patchlist): a YAML file with `devices` and `connections`, which a normaliser expands to nets. Connections carry no signal type: what a cable carries is a property of the jack, from a device library later and from `search` over the manual until then. studio-agent prescribes the file, not how it gets written: a person can describe their wiring to any chat agent (one with studio-agent's MCP server, phase 3, can also check jack names against the manuals), a form can write it later, and coders can edit it by hand.
2. **A manual mapping file** beside the connection list: which manual in `Manuals/` goes with each device. Needed because manual file names are the user's choice, spellings differ ("Beatstep Pro"), and one manual can cover a family of models. Again the file is prescribed, not the process: the agent that writes the connection list is the natural one to propose matches and ask about look-alikes (Jupiter-6 vs Jupiter-8, mk1 vs mk2) as devices or manuals are added. studio-agent's part:
   1. Document the format, short enough that any chat agent can write it from the docs.
   2. Read it to turn a device into the manual name that `search(device=...)` takes.
   3. Fill gaps with plain matching (names equal ignoring case, spaces and hyphens), for manuals dropped in without anyone updating the mapping.
   4. Report what's still missing: devices with no manual, manuals no device uses, entries naming a device or file that no longer exists (a rename on either side breaks the link).

   Open: what the mapping is keyed by. The device key (one entry per unit; handles two units of one model with different manual versions; breaks when a key is renamed) or the model (one entry per model; survives key renames; can't tell mk1 from mk2 unless the model string does). Writing a real studio's files first should settle it.
3. A schematic generated from the list's nets with plain code, no model involved. The drawing tool is open (Mermaid renders on GitHub and in Obsidian; Graphviz draws individual ports and copes better with a dense graph).
4. A second agent tool, for example `connections(device=None)`, so the agent can answer "how is X hooked up right now?" and combine that with `search` over the manuals. The first tool that reads structured data rather than documents.
5. A generated studio guide: the schematic plus a section per device (ports in use, what each connects to, a link to its manual), rebuilt from the connection list with one click.

The `connections` tool returns each device's key and its manual's name from the mapping, so the agent can pass that to `search(device=...)`. Gear with no manual (the computer, a patchbay) can still appear in the list. Design decisions for the format live in patchlist's `CLAUDE.md`, not here.

Items 1, 2 and 4 are what going public (phase 6) waits for; 3 and 5 can follow it.

## Phase 6: go public

Starts when the target set in phase 4 is met (the agent's cross-device recall at 90% or more; cross-device answer checks at 90% or more over two runs, with no `never` check failing), and phase 5 items 1, 2 and 4 are done.

1. **README, CONTRIBUTING, LICENSE.** For developers here; the non-coder install guide is in phase 7. First drafts written early (Nov 30, 2026), so they can be revised along the way; before going public, add the connection list and mapping files (phase 5) and check every command still works.
2. **Make the repo public.** Check the history for anything that shouldn't be public first (last checked Nov 22, 2026: no manual was ever committed; check again). Then publish to PyPI.
3. **Issues for contributor-sized work.** Open a GitHub issue for each item a newcomer could pick up (the "Other improvements", small bugs), linking back to its section here. `BACKLOG.md` stays the plan and the design record: reasoning, dates and rejected options don't fit issues, and backlog changes get reviewed in PRs. A Projects board only if issues pile up (decided Nov 30, 2026).

## Phase 7: musician-friendly release (macOS first)

Shaped by what the MCP server (phase 3) showed: items 1–4 assume the web page is the main interface for non-coders, which may no longer hold.

1. **The web page as the main interface.** Besides asking: the list of indexed manuals, whether the index is out of date, a Rebuild button with progress (OCR is slow), and adding manuals (drop files on the page, or a button that opens `Manuals/` in Finder).
2. **Settings page.** Paste the API key once; store it in the macOS Keychain (the `keyring` library) rather than a plain file. `OPENAI_API_KEY` in the environment still wins, for developers. Also the exceptions from phase 2 and the default model.
3. **A musician-friendly command line.** Mostly done in phase 2 item 5 (`status`, `index`, `ask`, `web`, `eval`). Left: `open` (opens `~/Studio Agent` in Finder), `web` opening the browser, whether the key is set in `status`, and errors that say what to do next ("No manuals yet: drop PDFs into ~/Studio Agent/Manuals"), never a Python traceback.
4. **Install guide for non-coders.** Step by step, with screenshots, including getting an OpenAI key, setting a spending limit, and what a question costs.
5. **Local models through Ollama, no account needed.** No key and no bill, and data stays on the machine. Costs: a fairly recent Mac, a multi-gigabyte model download, and likely weaker answers than `gpt-6-luna`; measure the gap with the eval. Needs a provider interface first: the OpenAI calls behind one small interface (embed, respond with tools), built with the second provider rather than before it.

## Phase 8: more kinds of source [rung 2]

1. **Web manuals.** If the docs site's source is on GitHub (Markdown), clone it into `Manuals/`, as with the MIDIHub; non-coders need a way that doesn't involve git. A single web page can be printed to PDF from a browser. Otherwise an **HTML extractor**: many eurorack manuals are web pages, not PDFs. Needs a decision on what "page" means in a citation for a web manual (section heading or anchor, probably) and on saving a local copy so the index can be rebuilt offline.
2. **User notes as a source.** Facts the manuals don't cover, written by the owner: for example the Jupiter-6's MIDI channel behaviour, which its owner's manual doesn't give (its MIDI section is four lines), or how a device is set up in this studio. Likely shape: one Markdown or plain-text file per device in `Notes/`, named after the device, read by the existing Markdown extractor; possibly edited from the web page. Citations must say the source is notes, not a manual (for example [Jupiter-6 notes]), and the prompt should tell the agent the difference, so a claim from notes is never presented as the manufacturer's.
3. **A community catalogue of manual URLs** (never the files), so users can find the official manual for their gear.

## Phase 9: live data and actions [rungs 3b, 3c]

1. **Live data [3b].** A tool that lists the MIDI ports the computer can see right now (for example with `mido`), so "is the BeatStep connected?" is answered from fact rather than from the connection list. Later, MIDI identity requests to ask a device what it is.
2. **Acting [3c].** A tool that sends MIDI to a device: set a receive channel, recall a MIDIHub preset, send a program change. The first point where the agent changes something outside itself, so every send needs the user's confirmation, with the exact message shown. Start with one device and one harmless message type.

## Phase 10: fine-tuning [rung 4]

Only worth doing for a behaviour problem the lower rungs can't fix; the eval decides whether there is one.

- **Distillation:** record agent runs from the larger model, train the smaller one to search and cite the same way, and compare the two with the eval. Check whether the provider offers fine-tuning for the small model first.
- A model fine-tuned in one person's provider account can't be shared, which conflicts with open source. The shareable route is LoRA on an open-weight model served locally through Ollama (phase 7).

## Other improvements

- **Packaged Mac app.** Python, Tesseract and Ghostscript bundled, so installing is a download and a double-click, and launching opens the web page. Much friendlier than the install guide, and real work (signing and notarization included). Ghostscript's AGPL is compatible now that the project is AGPL.
- **Device categories.** A category (eurorack, pedal, synth, audio, and so on) per manual, possibly from subfolders of `Manuals/`, and possibly a `category` filter on `search`. Decide once a corpus is large enough that searches across all manuals return noise from the wrong kind of gear.
- **Follow-up questions in our own loop.** The chat-app route (phase 3) covers conversation for anyone with a chat subscription. Build it here only if users without one ask. Design if so: `ask_agentic(question, history=None)` returns the updated history; keep only earlier questions and answers, not their search results (about 2,500 tokens per search, resent every turn); the web page keeps the history in the browser, so the server stays stateless (rejected: server-side sessions, lost on restart; OpenAI's `previous_response_id`, which still bills the whole context and can't be trimmed); streaming, so a chat doesn't sit silent for ten seconds a turn.
- **Windows and Linux.** `platformdirs` covers the folders; the OCR tools and the packaged app are the work.
- **Better table extraction (low priority).** Plain PDF text extraction reads tables column by column, so it loses which cell belongs to which row (for example the SR-16 troubleshooting chart, PDF page 70). Markdown sources don't have this problem. It would be a step on each page before chunking, cached like OCR. In order of preference:
  1. A table finder (PyMuPDF's `find_tables()`, or pdfplumber): rebuilds rows from word positions. Free and deterministic, and can't invent anything, but works best on ruled tables.
  2. For pages where that fails, send the page *image* (not the extracted text, which has already lost the pairing) to a vision model and ask for the table as Markdown. Risk: a wrong pairing goes into the index and is cited as the manual. Guard: every word in the output must appear in the page's original text, or the page falls back to plain text. This catches made-up words, not wrong pairings.
  3. For two or three tables that matter, hand-written corrections that take the place of those pages. Not repeatable at scale.

  Use the retrieval eval to check whether it actually improves answers.
- **Page links in citations (low priority, moved from phase 3 on Nov 30, 2026).** A link with each citation that opens the manual at that page, so a citation can be checked with one click. Not needed for the MVP: the citation already gives the device and page, and a PDF viewer's "Go to Page" finds it. `#page=N` counts PDF pages, the same numbering as our citations. Untested expectations: only the web page would be reliable, by serving the PDF itself (browsers block `file://` links from a localhost page, and Chrome's and Firefox's PDF viewers honour `#page=`); a click in the terminal opens Preview, which likely drops the page; in Claude Desktop the model has to copy the link into its answer, and the app may block `file://` links. Try one hand-made link in each place before building. Markdown manuals link to the file.
- **Drop near-empty chunks.** A page with almost no text (SR-16 p72: 11 characters) becomes a chunk that can rank in the top 5 and waste a slot. Skip chunks under a minimum length at indexing, or below it in `search()`; check with the eval.
- **Split very long pages at extraction.** A manual saved from a web page is one PDF page of up to 11 chunks (MG06X p2), so its citations all say p1 or p2 and dedupe merges large texts. Splitting by heading would give finer citations; it belongs with the HTML extractor (phase 8 item 1).
- **Switch the vector store from NumPy to Postgres with pgvector (low priority).** It would add a database server to every install, and the NumPy store needing no setup is a strength for a tool musicians download. Worth it only for corpora far larger than a studio's manuals. The change should stay inside `search(query, device=None)`.

## Done

- **Retrieval eval** (Nov 2026): `eval.py` and `eval/questions.json`, hit@k and recall@k per question kind, and `--agent` to score every search the agent makes.

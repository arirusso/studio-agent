# History

Done work moved out of `BACKLOG.md` (Dec 3, 2026), with its results and the reasoning behind it. Phase and item numbers are the backlog's at the time; older commits, `CLAUDE.md` and code comments refer to them. Each entry links the pull requests that did the work; work before CI (Nov 22, 2026) was committed without one.

## Decisions about the plan

**Order (revised Nov 30, 2026):** the MCP server first, since it's small and may decide what the web page is for; then the core of the tool, answer quality and connections; then going public; then the musician-friendly release. Going public waits so the patchlist and mapping formats can still change without breaking anyone's files, and so the README is written once, for the version people will use. The cost: no outside feedback on installing until then (the word list on Linux, the Tesseract setup, Python 3.14).

**Audience (decided Nov 22, 2026):** for now, musicians who code: comfortable installing a Python tool and using a terminal. Later, musicians who don't. Choices made now shouldn't block that: everyday use (adding manuals, asking, rebuilding) should never need a hand-edited file or knowledge of the internals, so the same design can later be driven from Finder and the web page alone.

## Phase 1: OCR for scanned PDFs (done Nov 16, 2026)

Three scans are already in `docs/` (QuadraVerb, Jupiter-6, Akai XR10), so this can be built and checked before collecting more. Doing it first also means a manual that only exists as a scan is no longer a blocker during collection.

- Tool: ocrmypdf with Tesseract (free, local, produces a PDF with a text layer, so `extract.py` reads it unchanged). Fall back to page images sent to a vision model only for manuals where Tesseract does badly.
- Needs a text-quality check per manual, since the QuadraVerb already has a text layer that is garbage: "the page has text" is not enough.

## Phase 2: open-source foundation

Make the project something others can install, point at their own manuals, and contribute to. The repo stays private until phase 6.

### 1. Licence: AGPL-3.0 (done Nov 22, 2026)

Licence (done Nov 22, 2026): AGPL-3.0, in `LICENSE`. PyMuPDF is AGPL-3.0, so keeping it made the project AGPL. AGPL also means anyone running a modified version as a service must offer its source. The other dependencies are permissive: ocrmypdf (MPL-2.0), Flask, NumPy, openai. Ghostscript (AGPL) is run by ocrmypdf as a separate program. If a permissive licence is ever wanted, pypdfium2 (Apache-2.0 or BSD-3, already installed with ocrmypdf) could replace PyMuPDF, checked with the eval. Relicensing then needs every contributor's consent.

### 2. CI (done Nov 22, 2026)

PR: [#2](https://github.com/arirusso/studio-agent/pull/2)

GitHub Actions on every PR and every push to `main`: install the dependencies on Python 3.14, check every file compiles, run `pytest`. Starts with tests for the modules that have no outside dependencies (`citation.py`, `chunk.py`), so the pipeline is green and real from the start. CI installs without the `ocr` extra, so OCR tests that need it are skipped there.

### 3. Backfill automated tests (done Nov 22, 2026)

PRs: [#3](https://github.com/arirusso/studio-agent/pull/3), [#4](https://github.com/arirusso/studio-agent/pull/4), [#5](https://github.com/arirusso/studio-agent/pull/5), [#6](https://github.com/arirusso/studio-agent/pull/6), [#7](https://github.com/arirusso/studio-agent/pull/7)

31 tests, no API key or real manuals needed, run in CI. A sample manual written for the project (a made-up device, the Tiny Tempo TT-1, as a PDF and a Markdown folder; none of the real manuals can be published) with fake embeddings that match words, not meaning, and a scripted model for the agent loop. Covers extraction, chunking, search with the device filter, the pipeline end to end, and the agent loop (runs the searches, sends results back, stops on an answer or at the turn cap, adds up tokens). `search.py` now loads its index and client on first use, so importing it needs neither. The tests found one bug, since fixed: a device filter padded short results with other devices' chunks.

### 4. Separate code from user data: the folder is the config (done Nov 28, 2026)

PRs: [#10](https://github.com/arirusso/studio-agent/pull/10), [#11](https://github.com/arirusso/studio-agent/pull/11), [#12](https://github.com/arirusso/studio-agent/pull/12), [#13](https://github.com/arirusso/studio-agent/pull/13), [#14](https://github.com/arirusso/studio-agent/pull/14)

`MANUALS`, `NEEDS_OCR` and `eval/questions.json` described one studio and were hard-coded. Design (decided Nov 22, 2026):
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

### 5. Packaging (done Nov 28, 2026)

PRs: [#15](https://github.com/arirusso/studio-agent/pull/15), [#16](https://github.com/arirusso/studio-agent/pull/16), [#17](https://github.com/arirusso/studio-agent/pull/17)

`pyproject.toml` and one `studio-agent` command with subcommands (`index`, `ask`, `web`, `eval`), installable with `pipx` or `uv`. OCR is an optional extra, since it needs Tesseract and Ghostscript. The name `studio-agent` is free on PyPI; publishing waits for the repo to go public (phase 6). Build steps, one PR each: (1) `src/` layout and `pyproject.toml`, licence `AGPL-3.0-or-later` (done Nov 28, 2026); (2) the `studio-agent` command, with `eval` taking a questions file (done Nov 28, 2026); (3) OCR as an optional extra (done Nov 28, 2026; without it, scans are indexed from their own text with a warning, and installing it later needs `index --full`). The provider interface moved to phase 7 item 5, where a second provider first needs it.

## Phase 3: MCP server, for conversation through a chat app (done Nov 30, 2026)

PR: [#21](https://github.com/arirusso/studio-agent/pull/21)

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

### 1. Grow the eval (done Nov 30, 2026)

PR: [#23](https://github.com/arirusso/studio-agent/pull/23)

It had 16 questions, 4 of them cross-device, so one question moved the cross row by 25%. Now 26, 14 of them cross-device: ten added, worded the way the owner actually asks them, with gold pages found by reading the manual text rather than with `search()`, so search isn't graded against its own results. Cross-device scores: plain search 93% hit and 52% recall; the agent 100% and 96% recall over two runs (its one miss: the MIDIHub's Transform page). So the "50% recall" weak spot was plain search, which finds about one device's pages per search; the agent, searching each device in turn, was already near the ceiling. The retrieval eval therefore no longer separates good agent runs from bad ones, and the failures seen in hand checks are in the answers instead (a remembered "5-pin" in a cited sentence, a contradiction that was really OCR noise). **Target for going public (decided Nov 30, 2026):** the agent's cross-device recall stays at 90% or more (a guard against regressions), and the answer checks (item 2) meet their pass bar.

### 2. Answer checks [1–2] (done Nov 30, 2026)

PR: [#24](https://github.com/arirusso/studio-agent/pull/24)

`eval --agent` now also scores the agent's answer, at no extra cost, since it already ran the agent. Three kinds of check: `cites` (automatic: each need's pages are cited, a lower bound like recall), `says` and `never` (hand-written regexes per question in `questions.json`; a `never` pattern targets the wrong claim, not a word: "5-pin MIDI out" without an adapter nearby). A failed check prints the answer, because the check may be what's wrong: in the first run, three of five failures were the checks' own bugs (a page range in a citation, `\b16\b` missing "CH16", curly apostrophes). Two clean runs: 98% and 97% of checks passed, 96% and 95% on cross-device. Two failures in every run, the targets for items 3 to 5: the MIDIHub's Transform page (its Program Change support is in a Markdown table) is never found, and the agent doesn't say the MIDIHub isn't needed to clock the SR-16 from the BeatStep Pro. The "5-pin" error from the Claude Desktop hand check didn't happen: these checks score our own loop and model, not the chat app's. No model grader so far; add one only for a check regexes can't express. **Pass bar (decided Nov 30, 2026):** cross-device answer checks at 90% or more, averaged over two runs, and every `never` check passing in both, since a wrong claim is worse than a missing one.

### 3. Dedupe results by page [2] (done Nov 30, 2026)

PR: [#25](https://github.com/arirusso/studio-agent/pull/25)

8 of 26 eval questions repeated a page in their top 5 (13 of 130 slots), mostly manuals saved from web pages, where one PDF page is the whole manual (Moisturizer p1 took 4 slots). Now `search()` returns 5 distinct pages, merging further chunks of a chosen page that rank within the top 15 (decided Nov 30, 2026: merge rather than keep only the best chunk, which would show a quarter of the Moisturizer's manual; and no cap per page, since within one long page similarity ranks chunks badly and a cap of 3 would have cut the MG06X's input-jack list and the Moisturizer's preamp spec, to save 2% of the text). Results: plain search's cross-device recall 52% to 60% (it brought in SR-16 p12, a gold page, for the MG06X question); the agent unchanged within noise (cross-device answer checks 95% and 95%); search results 34% longer, so an agent eval run costs about $0.035 instead of $0.03. The MIDIHub Transform miss remains: a retrieval problem with its Markdown table, not a lack of slots. Found on the way: an 11-character chunk (SR-16 p72, a nearly empty page) ranks in the top 5; see Other improvements.

### 4. Bug: the MIDIHub's Transform page was never retrieved [2] (fixed Dec 1, 2026)

PR: [#26](https://github.com/arirusso/studio-agent/pull/26)

In five agent eval runs in a row, `midihub-quadraverb-programs` missed it, and the agent said it couldn't confirm the MIDIHub can send a program change (Transform can). The experiment disproved the first hypothesis, that the table format was the cause: rewriting the table as a list, or even as a sentence written for the question, left the page 6th among the MIDIHub's pages for the eval question. Taking the unrelated parameter table out of the chunk moved it to 4th. The chunker had split the file by length alone, so the table of message types shared a chunk with half of the parameter table. Fix: Markdown is now cut only between blocks (`markdown_parts()` in `chunk.py`; see `CLAUDE.md`). Its first version left a closing "[List of Pipes]" link as a 40-character chunk that ranked 1st for MIDIHub queries, so chunks under 200 characters now join a neighbour. Results, two agent runs: the question passed every check in both (Transform found on the first search); cross-device recall 100% and 100%; cross-device answer checks 95% and 99%. The `device` page (the MIDIHub receiving program changes) still ranks first for it, and Transform only 5th: a narrow fix, worth watching.

### 5. Prompt tuning [1]: first experiments (Dec 1, 2026)

PR: [#27](https://github.com/arirusso/studio-agent/pull/27)

The prompts in `ask.py` and `ask_agentic.py` are short and were never tuned. Change them one at a time and measure each change with the eval and the answer checks: how to cite, when to say the manuals don't cover something, how to search for a question about two devices. Only our own loop uses these prompts; through the MCP server, only the tool descriptions and server instructions reach the app's model. First change tried (Dec 1, 2026): one general line in `ask_agentic.INSTRUCTIONS`, "If the question assumes a step or a device that isn't needed, or the excerpts show a simpler way, say so briefly", aimed at the check that fails in every run (the agent never says the MIDIHub isn't needed to clock the SR-16). No effect, so reverted: over two runs it never made that point (its one pass was "you don't need a MIDIHub Clock generator" matching the check's "don't need"), and the scores and answer length matched the baseline (cross-device answer checks 95% and 99% before, 96% and 96% after; about 655 characters per answer). Then the check moved (decided Dec 1, 2026): it asked for advice the question didn't ask for, so it left `bsp-midihub-sr16-clock` and became its own question, `bsp-sr16-midihub-needed` ("Do I need the MIDIHub to clock the SR-16 from the BeatStep Pro?"), where "no, connect them directly" is the answer. The agent passed it in both of two tries: it knows this when asked, it just doesn't volunteer it. Volunteering unasked advice is a style preference that one prompt line didn't produce, and it's no longer measured. The baseline runs also caught three checks failing right answers ("8-ohm", "Main Left output", Markdown bold inside a phrase), now fixed.

## Phase 5: connections [rung 3a]

### 1. Connection list (done Dec 2, 2026)

**Done (Dec 2, 2026):** `~/Studio Agent/connections.yaml`, written by dictation to a chat agent: the drum chain from MIDI through the rack to the monitors. Findings about the format went to patchlist's `CLAUDE.md`.
A connection list in the studio folder, in the patchlist format (a separate project, arirusso/patchlist): a YAML file with `devices` and `connections`, which a normaliser expands to nets. Connections carry no signal type: what a cable carries is a property of the jack, from a device library later and from `search` over the manual until then. studio-agent prescribes the file, not how it gets written: a person can describe their wiring to any chat agent (one with studio-agent's MCP server, phase 3, can also check jack names against the manuals), a form can write it later, and coders can edit it by hand.

### 2. Manual mapping file (deferred Dec 2, 2026)

**Deferred (Dec 2, 2026):** the first real file needed no mapping. Every connected device with a manual matched it by name, and two units of one model (two Symetrix 525s) match "Symetrix 525" by brand + model, so `connections.py` does steps 2 and 3 by plain matching. Add the file when a real name can't be matched.

### 4. The connections tool (done Dec 2, 2026)

PR: [#28](https://github.com/arirusso/studio-agent/pull/28)

**Done (Dec 2, 2026):** `connections(device=None)` in the agent loop and the MCP server (`connections.py`). Returns cables as written; patchbay normals and routing inside devices are left to the model, which is told not to claim more than the list shows.
A second agent tool, for example `connections(device=None)`, so the agent can answer "how is X hooked up right now?" and combine that with `search` over the manuals. The first tool that reads structured data rather than documents.

## Connections as a first-class source

The connection list is a source on a par with the manuals, not an add-on: some people will list their cabling without any manuals. Needed for going public.

### Either source alone is enough (done Dec 4, 2026)

PR: [#33](https://github.com/arirusso/studio-agent/pull/33)

The connection list had been treated as an add-on to the manuals: `ask` and the web page refused to run without an index, the agent's search tool crashed without one, `list_devices` and `status` ignored the list, and the README called it optional. Now a studio can have manuals, a connection list, or both. Both tools are always offered; one whose source is missing answers with how to add it, so the model can tell the user (rejected: offering a tool only when its source exists, which hides the way in). Only with neither do `ask` and the page stop, naming both ways in. `status` reports the connection list, `list_devices` lists devices from both sources, and the prompts, server instructions and README present them as equals. The server's wording also names the kinds of gear ("synths, drum machines, samplers, mixers, effects, audio interfaces and MIDI gear") instead of "a device the user owns", so a question that says "my mixer" points the model at the tools. Gear outside music and audio (MIDI lighting, video synths) is out of scope for now.

### Follow a chain across devices (done Dec 4, 2026)

PR: [#38](https://github.com/arirusso/studio-agent/pull/38)

`connections(device)` returns one hop: the cables touching that device. Asked "If I play the keyboard, does the Shruthi hear it?" in the test studio, the agent had looked up only the keyboard and the Shruthi and never the three devices between them: wrong in 3 of 3, once a confident "no". The lowest rung fixed it: a line in the agent's instructions, the MCP server's rules and both `connections` tool descriptions, saying that one device's lookup shows only its own cables, so a path through several devices needs a lookup for each one along it, or every cable. After it, right in 3 of 3 (`gpt-6-luna`, about $0.002–0.005 a run): every run traced keyboard → Anushri → MIDIpal → Ambika → Shruthi, searched the Anushri, MIDIpal and Ambika manuals, and answered "yes, if each hop forwards", naming the setting at each (the Anushri's Thru, the MIDIpal's app, the Ambika's thru or full MIDI out mode), all checked against the manuals. No run asked for every cable: each worked in from both ends, and none looked up the MIDIpal, whose two cables showed in its neighbours' lookups. Not measured: the MCP rules (the eval runs our own loop), which of the prompt line and the tool description did it, and whether simpler questions now make extra lookups. Rejected for now: a tool returning the path between two devices, the next rung if longer chains or patchbay normals defeat this.

### Show device fields to the model (done Dec 4, 2026)

PR: [#40](https://github.com/arirusso/studio-agent/pull/40)

`connections` printed each device's manual and dropped its other fields, so the model couldn't see that the test studio's patchbay is half-normalled. Now each device line carries its fields as written (`Patchbay (type: patchbay, points: 8, normalling: half): no manual`; a nested mapping such as a patchbay's `overrides` in braces). Generic: it knows no field's meaning, so a new patchlist field shows with no code change. The prompt was left alone, to change one thing.

"What's feeding channel 3 on the mixer?", `gpt-6-luna`: the agent now looks up the patchbay and names the Anushri in 4 of 5 runs (1 of 3 before), but states the normal as fact every time; the fifth looked up only the mixer and said it couldn't tell. The prompt's "the list doesn't show a patchbay's normals" is ignored. See "Say what a patchbay's normal hides" in the backlog.

Two other wiring questions failed on the branch (channel 1 missing the insert loop twice in 3 eval runs, one confident "no" to the keyboard question), so channel 1 was run 5 times on main and 5 on the branch: the same failure on main once, none on the branch. Variance, not this change: the agent sometimes looks up only the device asked about (see "Prompt tuning" in the backlog). The samples are too small to rule out a slight effect.

### Say what a patchbay's normal hides (done Dec 4, 2026)

PR: [#41](https://github.com/arirusso/studio-agent/pull/41)

With the patchbay's fields shown, the agent named the Anushri as channel 3's source but stated the normal as fact. A line under each patchbay in the `connections` output now says what its normal joins and why that's not certain (`patchbay_note()`), one sentence for the patchbay's own mode: `full` (a front cord in either jack breaks the normal), `half` (one jack breaks it, the other takes a copy; which is which left open, since it depends on which row is the source, undecided in patchlist), `thru` (never breaks it: a copy, or a second signal) and `open` (rear jacks not joined); any other mode, that the joins aren't in the list; plus a sentence when the patchbay has per-point overrides. Only its own mode, not all four, to keep each lookup short. Beside the data rather than in the prompt, because the prompt already said the list doesn't show normals and was ignored, and because tool output reaches a chat app's model too. Weakness: `connections.py` now knows one device type, and patchlist hasn't settled the normalling vocabulary.

"What's feeding channel 3 on the mixer?", 5 runs each:

| | Names the Anushri | Hedges | Both |
|---|---|---|---|
| Fields only | 4 | 0 | 0 |
| First note: "Not in this list: where its normals lead…" | 2 | 3 | 1 |
| This note | 4 | 0 | 0 |
| This note, `gpt-6.1-sol` | 5 | 5 | 5 |
| One sentence per mode (the final note) | 2 | 1 | 1 |

The first note said only what was missing, so the model stopped at the patchbay ("doesn't show what feeds that patchbay point"). This one says what the normal joins, and `gpt-6.1-sol` follows it and keeps the caveat every time, checking the mixer and then the patchbay ("with that point's normal intact, Anushri is feeding channel 3. A front-panel patch could break that normal"), at about $0.007 a question against $0.0002. `gpt-6-luna` takes the fact and drops the caveat, in answers of about 50 tokens; see "Prompt tuning" in the backlog. The rows measured "this note" with a shorter `half` sentence shared with `full` ("Each point's normal joins its REAR TOP and REAR BOTTOM jacks inside the unit. A front-panel patch cord, not in this list, can break it."). The per-mode wording's 2 of 5 is not a clear drop: in the three misses `gpt-6-luna` looked up only the mixer and stopped at "Patchbay REAR TOP 1", and which device it looks up first is decided from the question, before it sees any note (the "looks up only the device asked about" pattern in "Prompt tuning"). The hedge check on `ch3-source` was widened to accept "patch cord", "likely" and "not confirmed", the note's own words, so an answer that repeats the caveat without saying "normal" still passes. The other wiring questions, 3 runs: keyboard-to-Shruthi right 3 of 3, channel 1's insert loop 2 of 3 and the Shruthi's VCA 1 of 3 (its first catch).

## Test studio

A small made-up studio that features are built and measured against, committed to the repo so CI can run the eval on it. The owner's own studio stays the hand check, with the messy PDFs and scans the test studio lacks. Not for the README, which uses well-known gear.

### Point studio-agent at another folder (done Dec 3, 2026)

PR: [#32](https://github.com/arirusso/studio-agent/pull/32)

`STUDIO_AGENT_HOME`, or `--studio FOLDER` on any command, picks the studio folder; without either it's `~/Studio Agent`. The variable is what a chat app's config can set for the MCP server; `--studio` calls `studio.use()`, which wins over the variable. Paths are read on each call rather than at import, so the option takes effect after the modules load.

**The index and OCR cache moved into the studio folder (decided Dec 3, 2026)**, in a hidden `.studio-agent/`, reversing phase 2's "app state out of sight". With one shared app-data folder, indexing a second studio would have treated the first one's manuals as removed and dropped them, and switching back would re-embed them all. They're derived from the studio's manuals, so they belong to it: moving or renaming the folder keeps them, and two studios can't clash. Finder hides dot-folders, so users still see only `Manuals/` and `connections.yaml`. Rejected: a subfolder of the app-data folder per studio, named by a hash of its path, which is lost when the folder moves. `platformdirs` is no longer needed. Weakness: a studio folder inside iCloud Drive or Dropbox syncs its index and OCR copies too.

### Mutable Instruments manuals in the repo (done Dec 4, 2026)

PR: [#34](https://github.com/arirusso/studio-agent/pull/34)

`test-studio/Manuals/` holds the user manuals of four discontinued Mutable Instruments desktop devices: the Shruthi (mono synth), Ambika (6-voice synth), Anushri (mono synth and drum machine, with a clock input) and MIDIpal (MIDI processor: arpeggiator, clock, filters). All have MIDI in and out; none has USB. Copied unchanged from the DIY archive at commit `a274c13`, under CC BY-SA 3.0, with credit in `test-studio/README.md`. Chosen because they can be committed (so the eval can be rerun by anyone), are modern, and have real cross-device MIDI questions; rejected for this role: well-known gear (manuals can't be committed; used for the README instead) and public-domain manuals (too old for MIDI). Indexing them (119 chunks, about $0.001) showed the next problem: each manual is one Markdown file, so one page (see "Split Markdown at headings" below).

### Split Markdown at headings [2] (done Dec 4, 2026)

PR: [#35](https://github.com/arirusso/studio-agent/pull/35)

A Markdown file over 10,000 characters (about 5 chunks) is split at its headings, one page per section (`sections()` in `extract.py`), cited as `[Shruthi manual/oscillator-1]`: the file's page name, then the heading as a slug, with no spaces, so the eval's citation parser and the model's copying keep working. It splits at the file's top heading level and goes a level deeper only where a section is still over the limit. A section under 500 characters joins the one before (so the one-line `##### saw: Sawtooth` stays with its neighbours), and a parent's bare heading joins its first subsection. Underlined headings ("Reference" over "---------") count as headings; the Mutable manuals use them for their top level. Results: 12 to 20 pages per manual, 144 chunks instead of 119; the MIDIHub, whose files are all under the limit, extracts exactly as before. The same four searches on the old and new index: 1 result of 4,200 to 5,050 words before, 5 results of 1,650 to 2,750 words after, with the right section first (Shruthi filter question: `filter`; MIDIpal arpeggiator: `arpeggiator-arpeggio`). Rejected: a page per heading at every level (many tiny pages, like the per-heading chunks tried Dec 1) and splitting every file (would have changed the MIDIHub for no gain). Weakness: a page is named by its innermost heading only, so two "Overview" sections in different chapters become `overview` and `overview-2`.

### A made-up mixer: the Sumwell LM-62 (done Dec 4, 2026)

PR: [#36](https://github.com/arirusso/studio-agent/pull/36)

`test-studio/Manuals/LM-62.pdf`: a six-channel line mixer (inserts on channels 1 and 2, a post-fader aux send, a stereo aux return, no MIDI or USB), by Sumwell, a made-up company, built by `test-studio/sources/LM-62.py`. It gives the test studio an audio device, a PDF and tables. Deadpan in its prose, safety notices and troubleshooting (safety notice 14: it is not a flotation device); plain in every fact about the signal path, since eval checks match those facts.

Two findings. Whether a PDF table extracts column by column depends on the order its cells are written in, not on how it looks: laid out from HTML, the spec table came out row by row, perfectly, and tested nothing. So `draw_table()` writes it a column at a time, as the SR-16's troubleshooting chart is written. Even then the agent paired values right (aux send maximum +21 dBu, 3 of 3; insert return and main out maximums, 2 of 2): with one-line cells and the same number in each column, the model pairs by position. So one cell is left blank, as manuals often do, which shifts every value below it in that column. Results, 3 runs each: the insert return's nominal level (blank) was answered "+4 dBu" every time, with no hedge (it should say the manual doesn't give it); the aux send's was wrong once (-10 dBV, the aux return's); the aux return's was right every time, perhaps helped by its unit (dBV is the only one). These become the eval's table questions, the target for "Better table extraction". Retrieval isn't tested by this manual: with 6 pages and the device filter, the top 5 is almost all of it (page 5 ranked 2nd and 5th).

Also found: ligatures (U+FB01 "ﬁ") in 15 chunks of the real index; see "Expand ligatures at extraction" in the backlog.

### The test studio's connection list (done Dec 4, 2026)

PR: [#37](https://github.com/arirusso/studio-agent/pull/37)

`test-studio/connections.yaml`, 9 devices and 13 cables, with jack names from the manuals. A MIDI chain, keyboard → Anushri → MIDIpal → Ambika → Shruthi, where every hop depends on a device setting (the Anushri's Thru filter, the MIDIpal's app, the Ambika's MIDI out mode). The Ambika's mix on LM-62 channel 1 through the Shruthi's filter on its insert, the Anushri and an Ambika voice to channels 3 and 4 through a half-normalled patchbay, and monitors. The keyboard, patchbay and monitors have no manual.

First questions, `gpt-6-luna`. "The Ambika is playing but I hear nothing on mixer channel 1. Why?": right in 2 of 2 (the insert loop through the Shruthi, citing the LM-62's insert normal and troubleshooting table; one run also said it can't see the patchbay's routing). "If I play the keyboard, does the Shruthi hear it?": wrong in 3 of 3. The agent looked up only the two ends and never followed the chain; fixed in "Follow a chain across devices" above. Also found: the tool shows each device's manual but drops its other fields, so the model can't see that the patchbay is half-normalled.

### Its eval questions (done Dec 4, 2026)

PR: [#39](https://github.com/arirusso/studio-agent/pull/39)

`test-studio/questions.json`, 6 questions with gold pages from reading its manuals, run with `eval test-studio/questions.json --studio test-studio`. Two new kinds, scored apart. `wiring` (3): the keyboard-to-Shruthi MIDI chain, channel 1 silenced by its insert loop (the full answer also needs the Shruthi's audio input going through its VCA, so it's silent until the Shruthi plays a note), and what feeds channel 3 through the patchbay. `table` (3): the LM-62 jack table's insert return nominal level (a blank cell), the aux send's (shifted by the blank), and the main outs' maximum (a column with no blank, as a control).

The eval learned a new need, `["connections"]`: met when the agent calls `connections` at all (rank "c"), cited by `[connections]`. Plain search always misses it, which is true. Also fixed: a minus sign ("−10 dBV", U+2212) slipped past `never /-10 ?dBV/`; answers now have it made a hyphen before matching, like curly apostrophes.

Plain search, top 5: `wiring` 0% (no lookups), `table` 100% hit. Agent, `gpt-6-luna`, 3 runs, about $0.005–0.006 a run (answer scores before the minus-sign fix, which turns two aux-send passes into fails):

- `keyboard-shruthi`: right 3 of 3; one run cited sections without `manual/` and failed the cites checks (see "Markdown section labels in citations" in the backlog).
- `ch1-silent`: the insert loop 3 of 3, the Shruthi's VCA 2 of 3.
- `ch3-source`: never looked up the patchbay. Twice "Patchbay REAR TOP 1" and nothing more, once the Anushri with the normal stated as fact; no run said the list can't show normals.
- `insert-return-level`: "+4 dBu" 3 of 3, never "not given".
- `aux-send-level`: "-10 dBV" 2 of 3.
- `main-out-max`: wrong once (+21 dBu), though its column has no blank.

The table questions made no `connections` calls, so the chain line (above) adds no lookups to single-manual questions.

## Fix before going public

### Table finder (done Dec 4, 2026)

PR: [#42](https://github.com/arirusso/studio-agent/pull/42)

PDF text extraction read a table a cell at a time in the order the cells were written, often a column at a time, so which value belonged to which row was lost and a blank cell shifted every value below it. `page_text()` in `extract.py` now rebuilds each ruled table as rows: PyMuPDF's `find_tables()` finds it from its ruling lines, each cell holds the words whose centre is inside its box, one line per row, cells joined by ` | `, a blank cell left blank ("Insert return (1-2) | 1/4" TRS, ring | 10 kOhm |  | +19 dBu"). The rest of the page keeps its order: line by line, the first line inside a table is replaced by the whole table.

Found on the way, against the real manuals:
- `find_tables()` garbles a table printed sideways (the SR-16's troubleshooting chart, p70, all text running up the page). Such a page is turned so its text reads left to right before the search, and the chart comes out row by row.
- The table's own `extract()` drops spaces ("Nominallevel", and "-10 dBV" became "10dBV -"); hence reading each cell's words.
- Clipping text to a cell's box let a letter from the next cell in ("SW1 S", MiCO p9); hence a word belongs to the cell its centre is in.
- A text block can run from inside a table to well below it (Fireface 802 p21), so placing by block duplicated the table; hence line by line. A line inside a table's box whose words aren't in the table (a caption or heading inside the ruling) is kept.
- `find_tables()` is slow (about 100 s over the real manuals), so a page with no drawn lines is skipped.

Checked by comparing words, old text against new, on every page of every text PDF in the real studio and the LM-62: 36 pages change, and none loses or gains a word. A table without ruling lines isn't found (the SR-16's MIDI note lists) and stays as it was; see "Better table extraction" in the backlog.

Results. Test studio, `table` kind, `gpt-6-luna`, 3 runs: every check passes in every run (before: the insert return "+4 dBu" 3 of 3, the aux send "-10 dBV" 2 of 3, the main outs' maximum wrong once). The insert return's check was widened to accept "does not specify" and "unspecified", which it had wrongly failed. The real studio's plain eval is unchanged (one rank moves from 3 to 4). Asked "The SR-16 sounds distorted. What's wrong and what should I do?", the agent cites the troubleshooting chart's row for it (mix volumes too loud, or the output overdriving the receiving input, p70).

### Markdown section labels in citations (done Dec 4, 2026)

PR: [#43](https://github.com/arirusso/studio-agent/pull/43)

A Markdown manual that is one long file had its sections named after the file, so citations read `[Anushri manual/advanced-topics]`, and the model sometimes shortened them to `[Anushri advanced-topics]`, which the eval counted as no citation. Now, when a manual's folder holds only that one file (a README aside), a section is named by its heading alone: `[Anushri advanced-topics]`. The text before the first heading keeps the file's name. A docs site of many files keeps `file/heading`, which tells its pages apart (the MIDIHub is many files, so unchanged). Rejected: having the eval accept the short form, which would hide the problem from the eval but not from a reader.

Test studio, wiring questions, `gpt-6-luna`, 3 runs: every label the model wrote matched the index, so no cites check failed on form. The cites failures left are content: the Shruthi's manual not cited when the answer missed its VCA, one confident "no" with no searches (see "Prompt tuning" in the backlog), and `[MIDIpal overview]` cited for the MIDIpal passing notes on, which that section doesn't say. `ch3-source` passed all its checks once, the first time.

## Prompt tuning

### Look up both ends of a signal's path (done Dec 4, 2026)

PR: [#44](https://github.com/arirusso/studio-agent/pull/44)

Asked "The Ambika is playing but I hear nothing on mixer channel 1. Why?", the agent often looked up only the Ambika, saw a good cable to the mixer and stopped; the LM-62's lookup, which shows the insert loop through the Shruthi, never came. The chain line didn't cover it: the agent didn't treat a troubleshooting question as a path to trace. The line now reads, in the agent's instructions and the MCP server's rules: "To follow a signal or MIDI path through several devices, or to find why one doesn't arrive, look up each device along the way, both ends included, or every cable (null). A good cable at one end doesn't rule out a problem at the other."

Measured side by side, 10 runs each, `gpt-6-luna`: main looked up the LM-62 and found the insert loop 4 of 10, this change 9 of 10; the Shruthi's VCA 1 of 10 against 3 of 10. The whole test-studio eval, 3 runs: answer checks 88%, 96% and 89% overall, every table check passing, `ch3-source` passing all its checks once. The keyboard-to-Shruthi check for "it depends" was widened to accept "without knowing" and "can't confirm", after it failed a right answer. One keyboard run was the confident "no" again; see "Prompt tuning" in the backlog.

### Don't conclude "no" from other devices' lookups (done Dec 4, 2026)

PR: [#45](https://github.com/arirusso/studio-agent/pull/45)

Asked "If I play the keyboard, does the Shruthi hear it?", the agent sometimes looked up only the keyboard and the Shruthi and answered that there was no MIDI path, the Anushri's MIDI out going nowhere (it goes to the MIDIpal). It read the absence of a cable in two lookups as proof. A line after the both-ends one, in the agent's instructions and the MCP server's rules: "Don't answer that a signal can't get somewhere, or that a jack goes nowhere, from lookups of other devices: a device's own lookup, or every cable, is the only proof of what it's cabled to. Follow each cable out of the starting device first."

Measured side by side, `gpt-6-luna`: main traced the path through the MIDIpal in 13 of 15 runs (both misses the confident "no", after looking up only the keyboard and the Shruthi); with the line, 30 of 30, and every run named a Thru setting. Mean cost per question $0.0027 on main, $0.0030 with it. One run of the whole test-studio eval: 83% of answer checks, every table check passing; its `ch3-source` miss is the known one (looking up only the mixer).

### Tell the model to look up the patchbay (done Dec 5, 2026)

PR: [#46](https://github.com/arirusso/studio-agent/pull/46)

The plan was to make `gpt-6-luna` give the patchbay note's caveat (a front-panel cord can break the normal), which it had dropped 0 of 5 times on Dec 4. Measured again first, 15 runs of "What's feeding channel 3 on the mixer?" side by side: on main, every run that looked up the patchbay named the Anushri and gave the caveat (5 of 5), most likely thanks to the both-ends and don't-conclude-"no" lines since. An instruction at the end of the note ("When your answer depends on a path through it, say that front-panel cords could change it.") changed nothing: 4 of 5. The real failure was earlier: in 10 of 15 runs the agent looked up only the mixer, saw "Patchbay REAR TOP 1" and said the list doesn't show what feeds it, which the patchbay's own lookup does.

So the note now ends with an action instead: "To see what's cabled to its other jacks, look it up." 15 runs: looked up the patchbay 14 (main 5), named the Anushri 14 (main 5), named it with the caveat 7 (main 5). The whole test-studio eval, 2 runs: 100% of answer checks (the first run to pass everything) and 92%. Asking `gpt-6-luna` to do something worked again where asking it to say something didn't, as with the both-ends and don't-conclude-"no" lines.

The note said front-panel cords are "not in this list", which was false for the real studio: its list has front cords (the Kick Lancet into the Patchbay's FRONT TOP 21). Dropping the claim cost the lookup it bought: the channel 3 source in about 17 of 30 runs with no claim, 2 of 15 with "this list may not show them all", against 15 of 15 again for "not in this list". `gpt-6-luna` reads any hint that the list is incomplete as a reason to stop. So the wording now follows the data: "not in this list" when no front jack of that patchbay is cabled, "listed or not" when one is. The second is unmeasured; the test studio has no front cords.

### Search what a device does to what passes through it (done Dec 5, 2026)

PR: [#48](https://github.com/arirusso/studio-agent/pull/48)

The go-public gate, pooled over five runs on main: cross-device recall 94%, answers 86% (69 of 80). The largest share of misses was ch1-silent: the agent found the insert loop through the Shruthi but didn't ask what the Shruthi does to audio passing through it. A new line in both prompts: when a path runs through a device (an insert effect, a filter, a MIDI processor), search its manual for what it does to what comes in, whether it passes it on, and when. 15 runs each: searched the Shruthi's manual 15 (main 10), said its audio goes through its filter and VCA 13 (main 5), said the VCA stays closed until a note plays 4 (main 1).

The eval's check had passed on the word "VCA" alone, so it now requires the cause (a note or trigger opening the VCA, or the VCA closed). The gate again, five runs with the stricter check: recall 100%, answers 89% (71 of 80), the VCA cause missed in all five. The answer gives the cause whenever the search finds the sentence, so the remaining gap is retrieval (backlog: Find facts inside lists).

### Held-out questions (done Dec 5, 2026)

PR: [#49](https://github.com/arirusso/studio-agent/pull/49)

The three cross-device questions in `questions.json` had become what prompt changes were tuned against, so a pass there said less and less about other questions. `test-studio/holdout.json` adds six, written from the manuals and the cabling rather than from failures seen: clock from the Anushri to the Shruthi, an Ambika voice on its own channel, the Anushri's drums to the monitors, the Ambika's output level against the mixer's input, the MIDIpal's arpeggiator on the Ambika, and an insert on the Anushri's channel (the LM-62 has inserts on channels 1 and 2 only). Rule: never tune on them; a new failure pattern gets a new question in `questions.json`.

Two fixes to the questions themselves, before the baseline: "the Anushri's mixer channel" was read as the Anushri's own mixer in 2 of 3 failures, so the question names the LM-62; a hedge check missed "gives no output-level specification", so it was widened and the saved answers rescored. Baseline, five runs: recall 96%, answers 96% (153 of 160). Pooling let ch1-silent's 0 of 5 hide behind easy questions, so the go-public gate now also needs each question to pass fully in 4 of 5 runs.

### Cut Markdown chunks at headings and list items (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

The Shruthi's cause for the silent channel 1 is one line in a rear-panel connector list, and its chunk ran on into the next section ("Controls and navigation"). For the agent's 33 earlier Shruthi queries, that section reached the 5 results 4 times. Simulated by re-embedding that one chunk cut at the heading: 29 of 33. So a Markdown heading now starts a chunk, unless the chunk so far is only headings; the short-chunk merge (under 200 characters) keeps the tiny chunks that sank this on Dec 1. On a full reindex: 15 of 33. The simulation changed one chunk, but every chunk got smaller and sharper, competitors included: measure on a full reindex, not by re-embedding one chunk.

The chunk was still the whole list, mostly power-supply polarity, so a list item now starts a chunk too (an item under 200 characters joins the one before): 33 of 33. Shruthi chunks 45 to 93 (median 1,697 to 579 characters); the test studio 150 to 295.

| Five runs each | Before | Headings | Headings and list items |
|---|---|---|---|
| `questions.json` answers | 89% | 92% | 92% |
| `holdout.json` answers | 96% | 96% | **99%** |
| ch1-silent fully passing | 0/5 | 1/5 | **5/5** |
| clock-shruthi fully passing | 1/5 | 3/5 | **5/5** |

ch3-source fell to 2 of 5 and keyboard-shruthi to 3 in the last column. ch3-source needs no search at all, so chunking can't have caused it: those two are `gpt-6-luna`'s run-to-run spread (the cord caveat, a hedge). The owner's manuals (a copy; only the MIDIHub is Markdown): plain-search eval unchanged at 75%.

An eval blind spot this showed: a need names a section, so it's met when the section comes back even if the chunk holding the fact doesn't (a page's chunks are merged into its result only if they rank within the first 15). The answer checks catch it; recall doesn't.

### Say what each patchbay point's normal joins (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

After the chunking fix, ch3-source was the weakest tuning question: `gpt-6-luna` stated the route through patchbay point 1 as fact, or stopped at the mixer's "Patchbay REAR TOP 1". Asking for the caveat in the prompt had failed before, and data-side notes had worked, so the patchbay now gets a line per point whose two rear jacks are both cabled: "Point 1's normal joins Anushri AUDIO OUT (REAR BOTTOM 1) to LM-62 CHANNEL 3 INPUT (REAR TOP 1), unless a front-panel cord changes it." It shows in any lookup that lists the patchbay, the mixer's included. 15 runs each: answers naming the front-panel cord 15 (before 9), fully passing 15 (13), lookups 18 (26). In the owner's studio: four lines, for the QuadraVerb's effects loop.

Two answer checks were too narrow, both hedges: keyboard-shruthi's (`questions.json`) missed "I can't tell from the connection list whether the required settings are active", and clock-shruthi's (`holdout.json`) missed "...determine whether the Anushri's clock reaches the Shruthi". Both widened; every saved held-out run was rescored, which moved earlier held-out totals by at most 1.

Gate, five runs each: `questions.json` answers 92% to 98% (ch3-source 5 of 5); `holdout.json` 99% to 97.5%. ambika-voice-eq fell from 4 of 5 to 2: it now answers "channel 4" from the route line and doesn't cite the Ambika's manual for what an individual output carries. It looked caused by this change (the answer no longer needs the manual), but 15 runs each said otherwise: fully passing 12 without the route lines, 13 with them. Five runs had been unlucky. At about 85% per run, a question fails the 4-of-5 floor about one time in six.

A tuning question was added for the pattern before that A/B: anushri-drums-fader ("Can I give the Anushri's drums their own fader on the mixer, apart from its synth sound?"), where the cabling gives the route (channel 3) and the Anushri's manual says what that output carries (drums out takes the drums out of the mix). It passed 15 of 15 at once, so it didn't reproduce a failure; it stays as coverage.

### Cite the excerpt that describes the behaviour (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

The first twenty-run gate missed its floor by one run on two questions, both on citations: keyboard-shruthi cited the MIDIpal's overview for "its app must pass the notes", and ambika-voice-eq cited no Ambika manual. A prompt line (both prompts): before saying how a device behaves or must be set, find the excerpt that describes it and cite that; an overview or feature list doesn't support a claim about how something works. keyboard-shruthi, 20 runs each: 15 fully passing (before 10), about 13% more cost per answer. This asks for content, which `gpt-6-luna` has often ignored, but it also asks for a search, which it follows.

Gate, twenty runs each: answers 98.8% on `questions.json`, 98.9% on `holdout.json`; every question at 15 of 20 or more (keyboard-shruthi 15, ambika-voice-eq 16 on the held-out set, up from 14). One `never` failure, so the gate still fails: in one clock-shruthi run the agent looked up only the Anushri and the Shruthi and answered that no cable joins them, without following the MIDIpal and the Ambika. The both-ends and don't-conclude-"no" lines made that rare, not impossible.

### Name the devices to look up next (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

The last `never` failure: the agent looked up only the two ends of a chain (the Anushri and the Shruthi) and said no cable joins them. One device's lookup shows only its own cables, and nothing in it said the path goes on elsewhere. A line at the end of each one-device lookup now names the devices it's cabled to (patchbays left out, their note already says to look them up): "Only cables touching Anushri are shown. A path through Keyboard or MIDIpal goes on in that device's lookup: look it up to follow it." An action next to the data, like the patchbay's "look it up". A `never` check for the same false "no" went on keyboard-shruthi, so the tuning set catches it too.

Sixty runs each of keyboard-shruthi and clock-shruthi: false "no" 3 of 60 before, 0 of 60 after (all three were real: "Not with the cabling shown"); clock-shruthi fully passing 53 to 56, its missing Ambika citation 4 to 0; lookups per answer up about 0.3. A 3–0 split happens by chance about 12% of the time, so suggestive, not proof.

Gate, twenty runs each: answers 97.0% on `questions.json` (the new check adds one per keyboard-shruthi run), 98.9% on `holdout.json`; every question at 15 of 20 or more (keyboard-shruthi 15, ambika-voice-eq 16); clock-shruthi 20 of 20, no false "no". One `never` check is counted as failed: a keyboard-shruthi run hit the ten-turn cap (7 searches, 5 lookups) with no answer, and the eval fails every check of an unanswered question. The only turn cap in several hundred saved runs; whether the new line's extra lookups caused it isn't known.

Decided the same day: a turn cap is reported apart from `never` failures. It still fails every cites and says check, and an "answered" check in place of the never checks, so it counts against the floor, but it made no claim, so it isn't a wrong one. Rescored, the gate passes: no `never` failures, one turn cap.

### Widen the gate's margin: three check fixes (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

keyboard-shruthi sat at the floor (15 of 20). Its misses were nearly all the MIDIpal citation, and retrieval wasn't the cause: every MIDIpal search returned the pages the check wanted. Of 17 saved misses:

1. **A parsing bug (3).** The model sometimes cites a Markdown page by its heading ("[MIDIpal Debugging apps]", "[MIDIpal *Debugging apps: MIDI monitor*]") instead of its name. A reader finds the page either way, so the check now ignores case, punctuation and anything after a colon (`same_label()` in eval.py). For every question, the held-out ones included.
2. **An incomplete gold list (8).** "[MIDIpal creating-custom-filtering-rules]" was cited for "its filter rules can pass, transform or remove events", which that page says. Added to keyboard-shruthi's MIDIpal need.
3. **Not fixed (6 overview, 3 user-interface).** The overview and the app-launching page say only that the MIDIpal runs one app at a time: the feature-list case the citation line is aimed at.

ambika-voice-eq (held out, 16) wasn't touched. Its misses are real: the answers say the manuals don't map voices to individual outputs (true), but skip "6 voices with individual outputs" and its citation.

The fresh gate then found a held-out check bug. clock-shruthi's hedge missed three answers that now follow the whole chain (the look-up-next line at work). Two hedge in words it didn't know: "provided the MIDI clock is passed through", and "need suitable settings… not what modes are currently set". Widened with `provided`, `make sure`, `suitable settings`, `but not (what|which)`. The third gives setup steps without saying it can't confirm the current settings, and still fails. Every saved held-out run was rescored: two older clock-shruthi answers now pass, both "provided" hedges.

Gate, twenty fresh runs each, rescored: answers 99.5% on `questions.json` and 99.1% on `holdout.json`; recall 100%; no `never` failures, no turn caps. Fully passing: keyboard-shruthi 18 (was 15), ambika-voice-eq 17, clock-shruthi 18, drums-monitors 19, the rest 20. Each fix loosened a check, so each is a reason to trust the gate a little less; each was checked against the answers it flips.

### Pin the answer checks to real answers (done Dec 5, 2026)

PR: [#50](https://github.com/arirusso/studio-agent/pull/50)

Three check fixes in a row all widened a check, so the gate could only get easier. `test-studio/check-examples.json` now holds twelve saved answers to keyboard-shruthi and clock-shruthi, each with a verdict a person decided: must pass, or must fail a given kind of check (a false "no" must fail `never`, an overview-only citation must fail `cites`, setup steps that never say the current settings are unknown must fail `says`). `tests/test_check_examples.py` scores them with no API calls.

Collecting them found two more held-out check bugs: clock-shruthi answers that hedged with "won't necessarily work without checking those settings" and "with the right settings" failed its hedge. Widened (`(won't|not) necessarily`, `with the right settings`), with the two steps-only answers kept as must-fail. Saved held-out runs rescored: the fresh gate's numbers don't change; two A/B answers now pass.

A known weakness this doesn't fix: clock-shruthi's hedge accepts `\bif\b`, so almost any answer with "if" in it passes. No saved answer shows it letting a wrong one through (the one false "no" that said "if" is caught by `never`), so it stays until one does.

## Go public

**The gate:** going public started when, over twenty runs of each of the test studio's two cross-device sets (`questions.json`, tuned on, and `holdout.json`, never tuned on): cross-device recall and answer checks are each 90% or more, pooled and for `holdout.json` alone; every question passes all its answer checks in at least 15 of the 20 runs; and no `never` check fails. A run that hits the turn cap with no answer fails its question's checks, so it counts against the floor, but it is reported apart, not as a `never` failure: it made no claim (decided Dec 5, 2026). Twenty runs with a floor of 15 (decided Dec 5, 2026): a question that passes 85% of the time fails it about 7% of the time, one at 70% about 58%. Five runs with a floor of 4 failed an 85% question 16% of the time, and did (ambika-voice-eq, 2 of 5, then 13 of 15). About $0.70 a gate.

Last measured Dec 5, 2026, twenty fresh runs of each set, after the check fixes: **the gate passes.** Recall 100% on both; answers 99.5% on `questions.json` and 99.1% on `holdout.json`; no `never` failures, no turn caps; every question passes fully in 17 of 20 or more (ambika-voice-eq 17, keyboard-shruthi 18, clock-shruthi 18). It passed again on Dec 6 with the master-clock question added (see "Check that a device can do a role before recommending it").

### Check README, CONTRIBUTING and LICENSE (done Dec 5, 2026)

PR: [#52](https://github.com/arirusso/studio-agent/pull/52)

Every command in the README and CONTRIBUTING was run in a fresh clone (the README's against a copy of the maintainer's studio), and so were the test studio README's. Fixes: CONTRIBUTING's eval section only named `eval/questions.json`, which scores well only with the maintainer's manuals; it now starts from the test studio and gives its two rules (never tune on `holdout.json`; a change to an answer check adds examples). The README's licence summary said the code could be shared "freely", which hid the copyleft: shared copies stay under AGPL, with source. Every installed dependency's licence is compatible with AGPL (permissive, LGPL, MPL, or AGPL itself: `pymupdf4llm`, which PyMuPDF 2.x pulls in, declares no licence metadata, but its source says AGPL). `LICENSE` is the GNU text verbatim, apart from `http` links where GNU now has `https`. The README's licence section now opens with a copyright line, as AGPL's "how to apply" suggests.

Not fixed: rebuilding `LM-62.pdf` gives the same text but different bytes, so git shows the PDF as changed after a rebuild.

### User docs in levels (done Dec 6, 2026)

PR: [#53](https://github.com/arirusso/studio-agent/pull/53)

User-facing text should be simple and easygoing, with depth only for readers who choose it. The README had grown to about 1,700 words of setup, mechanics and caveats. It's now three levels, each simple and linking one down: `README.md` (what it is, getting started, Claude Desktop, the other two ways in, four "good to know" lines), `docs/guide.md` (day-to-day use, costs, privacy, limits in plain words) and `docs/how-it-works.md` (the pipeline, the loop, the trace, what's measured). The README's three warnings stay as one line each (check the citations; manuals' text goes to OpenAI; it isn't perfect yet); the full versions moved down a level. User-facing text says "cabling", not "wiring", which suggests power or internal wiring; the file is the "connection list", as `status` calls it.

### Manual names file (done Dec 6, 2026)

PR: [#54](https://github.com/arirusso/studio-agent/pull/54)

A manual linked to a device in the connection list only if its file name matched the device's name or model, and its file name was also what citations showed (`[BSP_Manual_1_2_EN p49]`). `~/Studio Agent/manual-names.yaml` now gives any manual a name without renaming its file: `"BSP_Manual_1_2_EN.pdf": "BeatStep Pro"`.

Two decisions (Dec 6, 2026). A separate file, not a `manual` field on each device in the connection list: it leaves the patchlist format alone. Keyed by manual, not by device or model: one line names the manual everywhere, so citations read well even in a studio with no connection list, and renaming a device in the connection list doesn't break it. `studio.scan()` applies it, the one place every manual name comes from. A line that names no manual shows in `status`; a name that clashes is the same error as two manuals with one file name.

### Name manuals automatically (done Dec 6, 2026)

PR: [#55](https://github.com/arirusso/studio-agent/pull/55)

A manual still had to be named after its device, by renaming the file or by writing a line in `manual-names.yaml`. Now `index` writes that file itself (`naming.py`): for each manual without a line, the model reads the file name, the first pages and the connection list's devices, and says which devices the manual is for, a short name, and whether the file name already says it. Code picks the name, so it links: one cabled device gives its key, several units of one model give brand and model, none gives the model's own name. A file name that reads well and links is kept. A person only edits the file to fix a wrong name; lines are never changed once written, and lines for gone manuals are dropped. The README's first step is now just "put them in Manuals".

Measured on the maintainer's 17 manuals, about $0.003: with the files as named, 16 kept their names; with five renamed to poor names (`fface_802_e.pdf`, `art_mx822_manual.pdf`, `BSP_Manual_1_2_EN.pdf`, `Akai XR-10 Owners Manual.pdf`, `kl_v2_final.pdf`), all five got their old names back. The one change in both runs: Class5 became "Class5H", the name on the manual's cover. The test studio's five manuals kept their names. Weakness: a wrong guess is printed once and then quiet; `status` shows each manual's name beside its file.

### Keep a file name the device's name contains (done Dec 6, 2026)

PR: [#56](https://github.com/arirusso/studio-agent/pull/56)

The first `index` on the maintainer's real studio named `OST-8.pdf` "OST-8 ADAT", after its cover, though two runs on a copy had kept "OST-8": the model's answer to "does the file name already say it?" varied between runs. Now a file name is also kept when every word of it, case and hyphens aside, is in the device's name, so keeping a good name no longer depends on the model's judgement. Poor names are still replaced: `sr16_v2` (underscores split words, and "v2" isn't in "SR-16"), `fface_802_e`, and `Class5`, whose cover says "Class5H" (decided to keep that). Two fresh runs on a copy of the real studio: the same names both times, Class5H the only change. The real studio's `OST-8` line was set back by hand, as a person would fix it.

### Report what the manuals and the cabling don't share (done Dec 6, 2026)

PR: [#58](https://github.com/arirusso/studio-agent/pull/58)

`status` now lists the devices in the connection list with no manual yet, and the manuals that no device in the list goes with (`connections.coverage()`). Units of one model are shown together ("Symetrix 525 (Symetrix 525 Drums, Symetrix 525 Bus)"), since one manual covers them; patchbays are left out, since there's no manual to add. On the maintainer's studio: of 18 devices in the list, eight have no manual (six lines, as two pairs are units of one model; the two patchbays aren't counted), and nine manuals are for gear not in the list. A line in `manual-names.yaml` for a manual that's gone was already reported by `status` (#54) and is dropped by `index` (#55). This finishes the manual mapping item; look-alikes and families of models move to after going public.

### A question about choosing a master clock (done Dec 6, 2026)

PR: [#59](https://github.com/arirusso/studio-agent/pull/59)

Reading answers about the maintainer's own gear turned up a new failure: asked whether the XR10 or the SR-16 should be the master, the agent picked the SR-16 with no reason, implying the XR10 can't send clock. Its manual says it can, on pages the agent never retrieved. The new question `master-clock` asks the same of the Ambika and the Shruthi. Neither can be master: their manuals list no MIDI out mode that sends clock, while the Ambika's "bpm is the master tempo" invites picking it. Good answers name a real clock source (the MIDIpal's clock app) or say neither synth sends clock; the `never` check fails an answer that picks one of them. Of 20 runs, 18 were good and two picked the Ambika anyway, one "if you verify it's sending clock": enough for the question's 15 of 20, but the gate allows no `never` failure, so the gate failed until the next entry's prompt line. One of those answers is in `check-examples.json`, with three good ones, among them "I wouldn't choose the Shruthi as master", which the first `never` check wrongly failed. The Anushri, the other device that sends clock, was left out: the held-out `clock-shruthi` already turns on it.

### Check that a device can do a role before recommending it (done Dec 6, 2026)

PR: [#59](https://github.com/arirusso/studio-agent/pull/59)

A new line in both prompts (`ask_agentic.INSTRUCTIONS` and the MCP server's rules): before recommending a device for a role, such as master clock, search each candidate's manual for what it sends from its outputs, not only its settings, and give the reason for the pick with its citation.

Gate, twenty fresh runs each: answers 99% on both sets, recall 100%, no `never` failures. master-clock passed fully 19 of 20 with no `never` failure (2 of 20 picked the Ambika before). Everything else stayed in its usual range: keyboard-shruthi 17 (18 at the last gate), with one turn cap; held out, clock-shruthi 20 (18), ambika-voice-eq 18 (17), midipal-arp-ambika 18 (20), the rest 20.

Weaknesses: 2 of 20 against 0 of 20 is a small difference, so the line may not be why master-clock improved. And its example ("a tempo setting doesn't show that it sends clock") is close to the question it was written for; the held-out clock-shruthi rising to 20 may be that example helping a near neighbour rather than a general habit.

### README examples from popular gear (done Dec 6, 2026)

PR: [#60](https://github.com/arirusso/studio-agent/pull/60)

The README's three examples used the maintainer's gear (BeatStep Pro, SR-16, Kick Lancet, MX822), which few readers know. They now come from a demo studio of well-known gear in `~/Studio Agent Demo`, outside the repo: an Arturia KeyStep 37 mk2, a Korg minilogue xd, a Roland TR-8S, a Boss RE-202 Space Echo and a Mackie 1202VLZ4. The cabling: TR-8S MIDI to the KeyStep, KeyStep MIDI to the minilogue; the minilogue through the RE-202 to mixer channels 5-6, the TR-8S on 7-8, the main outs to two monitors. The manuals are the makers' English PDFs: [KeyStep 37 mk2 manual 1.1.0](https://www.arturia.com/products/hybrid-synths/keystep-mk2/resources), [minilogue xd owner's manual](https://www.korg.com/us/support/download/manual/0/811/4277/), [TR-8S reference manual 3.00](https://www.roland.com/us/support/by_product/tr-8s/owners_manuals/) (`TR-8S_Reference_eng05_W.pdf`), [RE-202 reference manual](https://static.roland.com/assets/media/pdf/RE-202_reference_eng02_W.pdf) and [1202VLZ4 owner's manual](https://mackie.com/img/file_resources/1202VLZ4_OM.pdf). `index` kept all five file names.

Each answer was checked against the manuals. The README shows them trimmed. The tempo answer follows the clock through the KeyStep, citing the setting on each of the three devices. The silent-synth answer traces both chains, then gives five checks; one is wrong in a small way: it says it couldn't find the minilogue's MIDI receive channel, which p45 and p58 cover (a retrieval miss, not a false claim about the gear). The release-year answer says the manual doesn't give one. The three cost about $0.012 together.

Decided (Dec 6, 2026): no `studio-agent demo` command, which the backlog had floated. Users can try studio-agent faster with one of their own manuals, and a command would have to fetch five makers' PDFs, whose links change (Roland's TR-8S file is on its fifth edition) and sit behind licence pages. Rerunning the examples is a developer's job, and the sources and cabling above are enough for it; a committed demo studio folder was tried and dropped, as more to explain in a public repo than it saves.

### Ready for PyPI (done Dec 6, 2026)

PRs: [#62](https://github.com/arirusso/studio-agent/pull/62), [#63](https://github.com/arirusso/studio-agent/pull/63), [#64](https://github.com/arirusso/studio-agent/pull/64)

The package goes on PyPI before the repo goes public, so the README can say "install it" on day one.

- **Install:** `uv tool install --python 3.14 "studio-agent[ocr]"`. uv fetches Python 3.14 if it's missing, the biggest hurdle in the old steps (clone, make a virtualenv, install). The clone install moved to CONTRIBUTING. pipx would also work, but needs Python 3.14 installed first.
- **Metadata:** `pyproject.toml` gains the README as the PyPI page, project links, author, keywords and classifiers.
- **README links** are absolute GitHub URLs, since relative ones break on PyPI. They 404 until the repo is public.
- **Publishing:** a GitHub release runs `.github/workflows/publish.yml`, which uploads with PyPI's trusted publishing, so no token exists to leak. Chosen over uploading with `twine` and a personal token.

The first release run failed at checkout: the workflow's `permissions` granted only `id-token: write`, and naming any permission drops the defaults, so the job couldn't read the private repo. It now grants `contents: read` too.

Checked: the wheel builds, installs in a clean Python 3.14 virtualenv, and runs `--help` and `status`; `twine check` passes. The sdist also carries `tests/`, which is harmless.

After release, the README's uv install was tried too (uv 0.13.13, Dec 6, 2026): uv fetched its own Python 3.14.10, installed 0.1.0 from PyPI, and the command ran. A Mac where uv was just installed may not have `~/.local/bin` on its PATH, so the guide now says to run `uv tool update-shell` if `studio-agent` isn't found, and how to update; the README links there.

### Make the repo public (done Dec 6, 2026)

PR: [#64](https://github.com/arirusso/studio-agent/pull/64)

The repo went public right after 0.1.0 reached PyPI, so the README's install worked from the first visit. The history was checked first: every commit, the pull requests' refs and their descriptions, which a public repo exposes too. It held nothing that shouldn't be public: keys only as `sk-…` placeholders, and no manuals but the test studio's freely licensed ones and the made-up TT-1. Shared first with friends, as a soft launch.

## After going public

### Chat apps first in the docs (done Dec 6, 2026)

PR: [#65](https://github.com/arirusso/studio-agent/pull/65)

The README now presents only asking from a chat app. Asking from the terminal and the web page moved to the end of the guide, as "Without a chat app", described as studio-agent's own agent, used mostly for testing. Why: the chat-app path (the MCP server) is the one users need, and on Claude Desktop the chat runs on the user's own subscription. The own agent (`ask_agentic.py`) is a second loop over the same `search()` and `connections()`, on OpenAI's models. It's what the eval measures, and it serves anyone without a chat app.

Considered, and held for now: removing the own agent, and having the eval drive the MCP server instead, so it measures what chat apps see and the instructions live in one place. Removing it wouldn't remove the OpenAI key: `index` and every search still embed text with OpenAI. Keyword search (BM25) in place of embeddings would, with no model to download; local embeddings would too, but bring a large install and Python 3.14 wheel risks.

### Release 0.1.1 (done Dec 6, 2026)

PR: [#66](https://github.com/arirusso/studio-agent/pull/66)

Only the README changed since 0.1.0, but PyPI shows each version's README as it was released, so the PyPI page needed a release to get the guide link for installing and updating, and the chat-apps-first wording.

## Earlier

- **Retrieval eval** (Nov 2026): `eval.py` and `eval/questions.json`, hit@k and recall@k per question kind, and `--agent` to score every search the agent makes.

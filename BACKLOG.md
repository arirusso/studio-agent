# Backlog

Phases run in order; each is done one step at a time. The "Other improvements" are unordered and can slot in when useful.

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

Make the project something others can install, point at their own manuals, and contribute to. The repo stays private until the last step.

1. **Licence (done Nov 22, 2026): AGPL-3.0**, in `LICENSE`. PyMuPDF is AGPL-3.0, so keeping it made the project AGPL. AGPL also means anyone running a modified version as a service must offer its source. The other dependencies are permissive: ocrmypdf (MPL-2.0), Flask, NumPy, openai. Ghostscript (AGPL) is run by ocrmypdf as a separate program. If a permissive licence is ever wanted, pypdfium2 (Apache-2.0 or BSD-3, already installed with ocrmypdf) could replace PyMuPDF, checked with the eval. Relicensing then needs every contributor's consent.
2. **Separate code from user data.** `MANUALS`, `NEEDS_OCR` and `eval/questions.json` describe one studio and are hard-coded. Move them to a per-user config file (for example `studio.toml`) and a data folder holding `docs/`, `ocr/`, `index/` and the eval questions, outside the repo by default.
3. **Packaging.** `pyproject.toml` and one `studio-agent` command with subcommands (`index`, `ask`, `web`, `eval`), installable with `pipx` or `uv`. OCR is an optional extra, since it needs Tesseract and Ghostscript. Put the OpenAI calls behind one small interface (embed, respond with tools), so other providers can be added later. The name `studio-agent` is free on PyPI. Declare the licence in `pyproject.toml` (SPDX `AGPL-3.0-only` or `AGPL-3.0-or-later`; decide then).
4. **Tests and CI without an API key or manuals.** Fake the OpenAI calls. Use a small sample manual that can be published (written for the project, or under an open licence), with a public eval question set for it.
5. **README, CONTRIBUTING, LICENSE.** Install, adding your own manuals, where the key goes, cost, and why manuals are never committed (copyright).
6. **Make the repo public.** Last. Check the history for anything that shouldn't be public first.

## Phase 3: answer quality [rungs 1–2]

1. **Prompt tuning [1].** The prompts in `ask.py` and `ask_agentic.py` are short and were never tuned. Change them one at a time and measure each change with the eval: how to cite, when to say the manuals don't cover something, how to search for a question about two devices.
2. **Dedupe results by page [2].** Overlapping chunks from the same page take several of the top 5 slots. Keep the best chunk per page, or fetch more and dedupe. Measure with the eval.

## Phase 4: adding sources [rung 2]

1. **An `add` command and docs for adding a manual:** copy or link the file into the data folder, detect whether it needs OCR (text-quality check), and add it to the config. Possibly a community catalogue of manual URLs (never the files).
2. **Web manuals.** If the docs site's source is on GitHub (Markdown), clone it, as with the MIDIHub. A single web page can be printed to PDF from a browser. Otherwise an **HTML extractor**: many eurorack manuals are web pages, not PDFs. Needs a decision on what "page" means in a citation for a web manual (section heading or anchor, probably) and on saving a local copy so the index can be rebuilt offline.
3. **User notes as a source.** Facts the manuals don't cover, written by the owner: for example the Jupiter-6's MIDI channel behaviour, which its owner's manual doesn't give (its MIDI section is four lines), or how a device is set up in this studio. Likely shape: one Markdown file per device in a `notes/` folder, named after the device in the config, read by the existing Markdown extractor. Citations must say the source is notes, not a manual (for example [Jupiter-6 notes]), and the prompt should tell the agent the difference, so a claim from notes is never presented as the manufacturer's. Notes live in the user's data folder.

## Phase 5: connections [rung 3a]

What is actually patched to what is specific to each studio; no manual says it.

1. A structured connection list (a file in the user's data folder): from device and port, to device and port, signal type (audio, MIDI, CV/gate, clock, USB).
2. A schematic generated from that list with plain code (Graphviz or Mermaid), no model involved.
3. A second agent tool, for example `connections(device=None)`, so the agent can answer "how is X hooked up right now?" and combine that with `search` over the manuals. The first tool that reads structured data rather than documents.
4. A generated studio guide: the schematic plus a section per device (ports in use, what each connects to, a link to its manual), rebuilt from the connection list with one command.

The connection list uses the same device names as the config, so the guide, the tool and `search(device=...)` line up. Gear with no manual (the computer, a patchbay) can still appear in it. Graphviz is the likely choice over Mermaid for a graph this dense, and because it can draw individual ports.

## Phase 6: live data and actions [rungs 3b, 3c]

1. **Live data [3b].** A tool that lists the MIDI ports the computer can see right now (for example with `mido`), so "is the BeatStep connected?" is answered from fact rather than from the connection list. Later, MIDI identity requests to ask a device what it is.
2. **Acting [3c].** A tool that sends MIDI to a device: set a receive channel, recall a MIDIHub preset, send a program change. The first point where the agent changes something outside itself, so every send needs the user's confirmation, with the exact message shown. Start with one device and one harmless message type.

## Phase 7: fine-tuning [rung 4]

Only worth doing for a behaviour problem the lower rungs can't fix; the eval decides whether there is one.

- **Distillation:** record agent runs from the larger model, train the smaller one to search and cite the same way, and compare the two with the eval. Check whether the provider offers fine-tuning for the small model first.
- A model fine-tuned in one person's provider account can't be shared, which conflicts with open source. The shareable route is LoRA on an open-weight model served locally, which needs the other-providers item below first.

## Other improvements

- **Other model providers.** Local models through Ollama (free, and data stays on the machine). Needs the provider interface from Phase 2.
- **Device categories.** A category (eurorack, pedal, synth, audio, and so on) per manual in the config, and possibly a `category` filter on `search`. Decide once a corpus is large enough that searches across all manuals return noise from the wrong kind of gear.
- **Better table extraction (low priority).** Plain PDF text extraction reads tables column by column, so it loses which cell belongs to which row (for example the SR-16 troubleshooting chart, PDF page 70). Markdown sources don't have this problem. It would be a step on each page before chunking, cached like OCR. In order of preference:
  1. A table finder (PyMuPDF's `find_tables()`, or pdfplumber): rebuilds rows from word positions. Free and deterministic, and can't invent anything, but works best on ruled tables.
  2. For pages where that fails, send the page *image* (not the extracted text, which has already lost the pairing) to a vision model and ask for the table as Markdown. Risk: a wrong pairing goes into the index and is cited as the manual. Guard: every word in the output must appear in the page's original text, or the page falls back to plain text. This catches made-up words, not wrong pairings.
  3. For two or three tables that matter, hand-written corrections that take the place of those pages. Not repeatable at scale.

  Use the retrieval eval to check whether it actually improves answers.
- **Switch the vector store from NumPy to Postgres with pgvector (low priority).** It adds a database server to every install, and the NumPy store needing no setup is a strength for a tool people download. Worth it only for corpora far larger than a studio's manuals. The change should stay inside `search(query, device=None)`.

## Done

- **Retrieval eval** (Nov 2026): `eval.py` and `eval/questions.json`, hit@k and recall@k per question kind, and `--agent` to score every search the agent makes.

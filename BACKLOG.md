# Backlog

Phases run in order; each is done one step at a time. The "Other improvements" are unordered and can slot in when useful.

## Phase 1: OCR for scanned PDFs (done Nov 16, 2026)

Three scans are already in `docs/` (QuadraVerb, Jupiter-6, Akai XR10), so this can be built and checked before collecting more. Doing it first also means a manual that only exists as a scan is no longer a blocker during collection.

- Tool: ocrmypdf with Tesseract (free, local, produces a PDF with a text layer, so `extract.py` reads it unchanged). Fall back to page images sent to a vision model only for manuals where Tesseract does badly.
- Needs a text-quality check per manual, since the QuadraVerb already has a text layer that is garbage: "the page has text" is not enough.

## Phase 2: collect manuals

Cover every piece of gear in the studio, in batches of about 10 devices.

1. Pick the devices for a batch.
2. Find the official manual for each, preferring the manufacturer's site, and list them in a table: device, source URL, PDF or web page, size, notes (for example "likely a scan", "only a quick-start guide", "unofficial mirror").
3. Review the table and approve or edit the batch. Nothing is downloaded into `docs/` before this.
4. Download the approved files into `docs/`.
5. Check each file for a usable text layer (read a sample page). Run scans through OCR.
6. Add them to `MANUALS` in `extract.py` (scans also go in `NEEDS_OCR`), re-run `index.py`, and try a question or two.

**Web manuals:** if the docs site's source is on GitHub (Markdown), clone it into `docs/` and add the folder to `MANUALS`, as with the MIDIHub. A single web page can be printed to PDF from a browser. **HTML extractor**, built only when neither works for a batch. Many eurorack manuals are web pages, not PDFs. Needs a decision on what "page" means in a citation for a web manual (section heading or anchor, probably) and on whether to save a local copy in `docs/` so the index can be rebuilt offline.

## Phase 3: device categories

- Add a category (eurorack, pedal, synth, audio, and so on) to each chunk's metadata, set per manual next to its device name.
- Possibly a `category` filter on `search`, alongside `device`. Decide once the corpus is large enough that searches across all manuals return noise from the wrong kind of gear.

## Phase 4: connections

What is actually patched to what is specific to this studio; no manual says it.

1. A structured connection list (a file in the repo): from device and port, to device and port, signal type (audio, MIDI, CV/gate, clock, USB).
2. A schematic generated from that list with plain code (Graphviz or Mermaid), no model involved.
3. A second agent tool, for example `connections(device=None)`, so the agent can answer "how is X hooked up right now?" and combine that with `search` over the manuals.
4. A generated studio guide: the schematic plus a section per device (ports in use, what each connects to, a link to its manual), rebuilt from the connection list with one command.

The connection list uses the same device names as `MANUALS`, so the guide, the tool and `search(device=...)` line up. Gear with no manual (the computer, a patchbay) can still appear in it. Graphviz is the likely choice over Mermaid for a graph this dense, and because it can draw individual ports.

## Other improvements

- **Switch the vector store from NumPy to Postgres with pgvector.** The device (and later category) filter becomes a `WHERE` clause. The change should stay inside `search(query, device=None)`. Needs a local Postgres server; check that the Python client supports the installed Python version first.
- **Better table extraction (low priority).** Plain PDF text extraction reads tables column by column, so it loses which cell belongs to which row (for example the SR-16 troubleshooting chart, PDF page 70). Markdown sources don't have this problem. It would be a step on each page before chunking, cached like OCR. In order of preference:
  1. PyMuPDF's `find_tables()` (or pdfplumber): rebuilds rows from word positions. Free and deterministic, and can't invent anything, but works best on ruled tables.
  2. For pages where that fails, send the page *image* (not the extracted text, which has already lost the pairing) to a vision model and ask for the table as Markdown. Risk: a wrong pairing goes into the index and is cited as the manual. Guard: every word in the output must appear in the page's original text, or the page falls back to plain text. This catches made-up words, not wrong pairings.
  3. For two or three tables that matter, hand-written corrections that take the place of those pages. Not repeatable at scale.

  Use the retrieval eval to check whether it actually improves answers.
- **User notes as a source (low priority).** Facts the manuals don't cover, written by the owner: for example the Jupiter-6's MIDI channel behaviour, which its owner's manual doesn't give (its MIDI section is four lines), or how a device is set up in this studio. Likely shape: one Markdown file per device in a `notes/` folder, named after the device in `MANUALS`, read by the existing Markdown extractor. Citations must say the source is notes, not a manual (for example [Jupiter-6 notes]), and the prompt should tell the agent the difference, so a claim from notes is never presented as the manufacturer's. Open: commit `notes/` (it's the owner's own text, not copyrighted) or keep it git-ignored as personal.
- **A retrieval eval.** About 10 questions with known correct chunks; score the top-5 hit rate. Useful before and after the pgvector switch, and as the corpus grows, to catch retrieval getting worse.

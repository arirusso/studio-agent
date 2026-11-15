# Backlog

Phases run in order; each is done one step at a time. The "Other improvements" are unordered and can slot in when useful.

## Phase 1: collect manuals

Cover every piece of gear in the studio, in batches of about 10 devices.

1. Pick the devices for a batch.
2. Find the official manual for each, preferring the manufacturer's site, and list them in a table: device, source URL, PDF or web page, size, notes (for example "likely a scan", "only a quick-start guide", "unofficial mirror").
3. Review the table and approve or edit the batch. Nothing is downloaded into `docs/` before this.
4. Download the approved files into `docs/`.
5. Check each file for a usable text layer (some scans have a garbage OCR layer, so "has text" is not enough; read a sample page).
6. Add the ones with good text to `MANUALS` in `extract.py`, re-run `index.py`, and try a question or two. Scans and web pages wait for phase 2.

## Phase 2: extractors for what PyMuPDF can't read

Build these when a batch needs them, not before.

- **HTML extractor.** Many eurorack manuals are web pages, not PDFs. Needs a decision on what "page" means in a citation for a web manual (section heading or anchor, probably) and on whether to save a local copy in `docs/` so the index can be rebuilt offline.
- **OCR for scanned PDFs.** Three are already in `docs/`: QuadraVerb, Jupiter-6, Akai XR10. Options: ocrmypdf with Tesseract, or page images sent to a vision model. Needs a text-quality check, since the QuadraVerb already has a text layer that is garbage.

## Phase 3: device categories

- Add a category (eurorack, pedal, synth, audio, and so on) to each chunk's metadata, set per manual next to its device name.
- Possibly a `category` filter on `search`, alongside `device`. Decide once the corpus is large enough that searches across all manuals return noise from the wrong kind of gear.

## Phase 4: connections

What is actually patched to what is specific to this studio; no manual says it.

1. A structured connection list (a file in the repo): from device and port, to device and port, signal type (audio, MIDI, CV/gate, clock, USB).
2. A schematic generated from that list with plain code (Graphviz or Mermaid), no model involved.
3. A second agent tool, for example `connections(device=None)`, so the agent can answer "how is X hooked up right now?" and combine that with `search` over the manuals.

## Other improvements

- **Switch the vector store from NumPy to Postgres with pgvector.** The device (and later category) filter becomes a `WHERE` clause. The change should stay inside `search(query, device=None)`. Needs a local Postgres server; check that the Python client supports the installed Python version first.
- **Better table extraction.** Plain text extraction loses which cell belongs to which row (for example the SR-16 troubleshooting table). Try PyMuPDF's `find_tables()` or pdfplumber.
- **A retrieval eval.** About 10 questions with known correct chunks; score the top-5 hit rate. Useful before and after the pgvector switch, and as the corpus grows, to catch retrieval getting worse.

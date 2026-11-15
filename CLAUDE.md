# studio-agent

A command-line reference agent for the gear in a music studio: synths, drum machines, audio tools (mixers, effects), MIDI gear, eurorack modules, and possibly guitar pedals and amps. It answers questions from the equipment manuals, with citations.

The questions worth an agent are the cross-device ones ("can device A clock device B over USB?", "what's the cleanest way to get the SR-16 into the mixer?"). A single retrieval handles these badly; an agent that can search each manual in turn handles them well.

## Settled decisions

- **Platform:** OpenAI API, direct, for both embeddings and chat. One SDK, one key.
- **Language:** Python 3.14, virtualenv in `.venv`, dependencies in `requirements.txt` (`openai`, `numpy`, `pymupdf`).
- **Interface:** command line only. Output is prose with citations (device and page).
- **Models:** embeddings `text-embedding-3-small` ($0.02 per million tokens). Chat defaults to `gpt-6-luna` ($0.10 in, $0.50 out per million) and can be switched per run with `--model gpt-6.1-sol` ($2 in, $10 out). Prices checked Nov 12, 2026. Model names and prices live only in `config.py`. Changing the embedding model means re-running `index.py`.
- **API:** the Responses API, not Chat Completions (the `gpt-6-luna` model page says Chat Completions supports function calling only with reasoning off).
- **Vector storage:** local. A NumPy array (`index/vectors.npy`) with brute-force cosine similarity; chunk text and tags in `index/chunks.json` in the same row order. All access goes through `search(query, device=None)` in `search.py`, so the store can be swapped (pgvector is on the backlog).
- **PDF extraction:** PyMuPDF, plain `page.get_text()`. Known weaknesses: tables come out column by column (row relationships lost), and two-column pages can interleave lines. AGPL licence.
- **Citations use PDF page numbers**, which match a PDF viewer's "Go to Page", not printed page numbers (SR-16: printed 37 is PDF page 41).
- **`docs/` and `index/` are git-ignored.** Manuals are copyrighted and large; the index is rebuilt from them.
- **Device names** come from the `MANUALS` map in `extract.py`. They are what citations show and what the agent passes as `search(device=...)`, so keep them short and stable.

## Pipeline and entry points

1. **Extract** (`extract.py`): one record per PDF page, `{"device", "page", "text"}`.
2. **Chunk** (`chunk.py`): about 500 tokens (2,000 chars), 300-char overlap, never crossing a page boundary.
3. **Embed** (`index.py`): each chunk with a `"<device> manual, page N:"` header in front; only the vector sees the header.
4. **Search** (`search.py`): embed the query, dot product against all rows (the vectors have length 1, so that is the cosine), optional device filter, top 5.
5. **Answer:** `ask_agentic.py` (the model gets the `search` tool and loops until it answers, capped at 10 turns) is the main entry point. `ask.py` (plain RAG: one search, one model call) is kept for comparison.

Run `index.py` once, and again whenever a manual is added or `MANUALS` changes. Each entry point prints token counts and an approximate cost.

## Corpus state

- Indexed (digital text): Arturia BeatStep Pro, Alesis SR-16, ART MX822.
- In `docs/` but not indexed (scans with no usable text; the QuadraVerb's OCR layer is garbage): Alesis QuadraVerb, Roland Jupiter-6, Akai XR10. Waiting on OCR.
- New manuals are added in reviewed batches; see phase 1 in `BACKLOG.md`.

## Secrets and cost

- The API key is read from the `OPENAI_API_KEY` environment variable. Never commit it or print it.
- Re-indexing the current corpus costs well under a cent; an agentic question on `gpt-6-luna` costs about $0.001.

## Backlog

See `BACKLOG.md`. Add new ideas there, not here.

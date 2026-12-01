# studio-agent

A command-line reference agent for the gear in a music studio: synths, drum machines, audio tools (mixers, effects), MIDI gear, eurorack modules, and possibly guitar pedals and amps. It answers questions from the equipment manuals, with citations.

The questions worth an agent are the cross-device ones ("can device A clock device B over USB?", "what's the cleanest way to get the SR-16 into the mixer?"). A single retrieval handles these badly; an agent that can search each manual in turn handles them well.

## Settled decisions

- **Platform:** OpenAI API, direct, for both embeddings and chat. One SDK, one key.
- **Language:** Python 3.14, virtualenv in `.venv`. A package, `studio_agent`, in `src/studio_agent/`; metadata and dependencies in `pyproject.toml` (`openai`, `numpy`, `pymupdf`, `flask`, `platformdirs`, `mcp`; `ocrmypdf` in the `ocr` extra, `pytest` in the `dev` extra). Install with `.venv/bin/pip install -e ".[ocr,dev]"` (editable: code changes apply without reinstalling). Everything runs through one command, `.venv/bin/studio-agent` (`cli.py`, declared in `[project.scripts]`): `status`, `index [--full]`, `ask "…" [--model …] [--plain]`, `web`, `mcp`, `eval FILE [-k N] [--agent] [--kind …]`. `python -m studio_agent` is the same. The pipeline-inspection tools stay as modules: `python -m studio_agent.search`, `.extract`, `.chunk`, `.ocr --check`. Licence declared as `AGPL-3.0-or-later`. OCR also needs Tesseract and Ghostscript (`brew install ocrmypdf` installs both). Without the extra or those programs, everything still works except OCR: see below.
- **Interfaces:** the command line, and a local web page (`web.py`, Flask, bound to `127.0.0.1:5001`; port 5000 is taken by AirPlay Receiver on macOS). Both are thin layers over `ask_agentic()`, which returns a dict (answer, searches, tokens, cost) and reports progress through an optional `log` callback. No server beyond localhost. Output is prose with citations (device and page, for example [SR-16 p49] or [MIDIHub clock]). Third, an MCP server (`mcp_server.py`, `studio-agent mcp`, official Python SDK 2.x, whose API differs from 1.x: `MCPServer`, not `FastMCP`): a chat app such as Claude Desktop starts it over stdio and runs the conversation itself; the server offers `search_manuals(query, device)` and `list_devices()` (prefixed names, since an app sees every server's tools side by side) and an `ask_the_studio` prompt. Our system prompt doesn't reach the app's model, so the rules (the manuals win over the model's training, cite every claim, say what's missing) go in the server's instructions, the tool descriptions and the prompt; they can't be enforced. The server is built by `server()` at start-up, since its instructions list the indexed devices; the index is loaded once, so after `index` the app must be restarted. Nothing may print to stdout in `mcp` mode (the protocol channel); logs go to stderr, which Claude Desktop saves to `~/Library/Logs/Claude/mcp-server-studio-agent.log`: one line per tool call with its arguments exactly as they arrived (middleware, before the SDK validates them and silently drops unknown names), and one with the search as run and the pages returned. That log is the evidence for what the app's model did; its own account of its tool calls is not. Found in the Claude Desktop hand check (Nov 30, 2026): the model usually left out `device` while reporting that it had passed it (dictated calls kept it, so the app passes it through). So when `device` is empty and the query names exactly one indexed device (`device_named_in()`), the search is limited to that manual and the result says so; the instructions also ask for the device name in the query. The `device` parameter's schema lists the indexed names as an enum, and a search of all manuals adds a note saying how to filter. With both, the model passed `device` in 7 of 7 searches (four new chats, Nov 30, 2026) against 0 of 11 before; the note never showed, so the enum most likely did it. Aliases ("JP-6" for "Jupiter-6") don't match; the manual mapping (phase 5) could add them.
- **Models:** embeddings `text-embedding-3-small` ($0.02 per million tokens). Chat defaults to `gpt-6-luna` ($0.10 in, $0.50 out per million) and can be switched per run with `--model gpt-6.1-sol` ($2 in, $10 out). Prices checked Nov 12, 2026. Model names and prices live only in `config.py`. Changing the embedding model makes the next `studio-agent index` run rebuild everything (the manifest records the model).
- **API:** the Responses API, not Chat Completions (the `gpt-6-luna` model page says Chat Completions supports function calling only with reasoning off).
- **Vector storage:** local. A NumPy array (`index/vectors.npy` in the app-state folder, `~/Library/Application Support/Studio Agent` on macOS) with brute-force cosine similarity; chunk text and tags in `index/chunks.json` beside it, in the same row order. All access goes through `search(query, device=None)` in `search.py`, so the store can be swapped (pgvector is on the backlog).
- **Source types:** `extract()` dispatches on the source. A PDF is read with PyMuPDF, plain `page.get_text()`, one record per page. A folder is read as Markdown (a docs site's source, such as a git clone), one record per `.md` file, with the file's path as its "page". Web manuals with no Markdown source can be printed to PDF from a browser.
- **PDF weaknesses:** tables come out column by column (row relationships lost), and two-column pages can interleave lines. Markdown tables keep their rows.
- **Licence:** AGPL-3.0 (`LICENSE`), because PyMuPDF is AGPL. New dependencies must be compatible with it (permissive licences, LGPL, MPL, GPL-3.0 and AGPL-3.0 are; GPL-2.0-only is not).
- **OCR:** `needs_ocr()` in `ocr.py` decides which PDFs are scans (dictionary words per sampled page, against `/usr/share/dict/words`; it picks exactly the three scans in the corpus), and those are read from an OCR'd copy made by `ocr_pdf()` (ocrmypdf with Tesseract, `force_ocr` so garbage text layers are replaced). `.venv/bin/python -m studio_agent.ocr --check ~/"Studio Agent/Manuals/"*.pdf` shows its decision. Copies are cached in `ocr/` in the app-state folder, named after the manual's file, and redone only when the original is newer. `ocr_pdf(src) -> path` is the only interface, so another OCR method could replace it. It imports `ocrmypdf` only when it has to OCR, and raises `OCRUnavailable` when ocrmypdf, Tesseract or Ghostscript is missing; `extract_manual()` then warns and indexes the scan's own text. Measured on this corpus (Nov 28, 2026): the eval's `ocr` row drops from 67% to 0%, the other rows are unchanged, and no scan chunk reaches the top 5 of a question about another device; but a question about a scan gets its top 5 filled with that scan's garbage, since the device name in each chunk's header still matches. The index doesn't notice OCR being installed later (the PDFs haven't changed), so the warning says to run `studio-agent index --full`.
- **Citations use PDF page numbers**, which match a PDF viewer's "Go to Page", not printed page numbers (SR-16: printed 37 is PDF page 41).
- **User data lives outside the repo.** Manuals are in the studio folder, `~/Studio Agent/Manuals` (`studio.py`); the OCR copies and the index are in the app-state folder and can be rebuilt from the manuals. Manuals are copyrighted and never committed.
- **Device names** are the manuals' file or folder names in `Manuals/`, without `.pdf` (`SR-16.pdf` is "SR-16"). They are what citations show and what the agent passes as `search(device=...)`, so keep them short and stable. The eval's questions name devices, so renaming a manual means updating `eval/questions.json`.

## Pipeline and entry points

1. **Extract** (`extract.py`): one record per PDF page or Markdown file, `{"device", "page", "text"}`. `page` is an int for PDFs and a name for Markdown. Scans go through `ocr.py` first.
2. **Chunk** (`chunk.py`): about 500 tokens (2,000 chars), 300-char overlap, never crossing a page boundary.
3. **Embed** (`index.py`): only manuals that are new or changed since the last run (`manifest.json` records each one's size, modification time and content hash; the hash is read only when size or time differ, so a touched file isn't re-embedded); removed manuals lose their rows. Each chunk is embedded with a `"<device> manual, page N:"` (or `"section <name>:"`) header in front; only the vector sees the header.
4. **Search** (`search.py`): embed the query, dot product against all rows (the vectors have length 1, so that is the cosine), optional device filter, top 5.
5. **Answer:** `ask_agentic.py` (the model gets the `search` tool and loops until it answers, capped at 10 turns) is the main entry point, from the command line or through `web.py`. `ask.py` (plain RAG: one search, one model call) is kept for comparison.

Retrieval eval: `.venv/bin/studio-agent eval eval/questions.json` scores plain `search()` against `eval/questions.json` (hit@k and recall@k per question kind; the gold pages may be incomplete, so scores are a lower bound). `--agent` scores every search the agent makes instead (costs money, varies between runs), and checks its answer: each need cited, plus the question's `checks` (`says` regexes must match, `never` regexes must not; matched ignoring case, with curly apostrophes made straight). A failed check prints the answer, since the check may be the bug. Use it to judge any change to extraction, chunking, search or prompts.

Tests: `.venv/bin/python -m pytest` (after the install above). They need no API key and no manuals, and CI (`.github/workflows/tests.yml`) runs them on every PR and every push to `main`. Covered: `citation.py`, `chunk.py`, `extract.py`, `studio.py`, `needs_ocr()`, the incremental index and the staleness check, `search.py`, extract → chunk → embed → search end to end, the agent loop in `ask_agentic.py`, and the MCP server (tools, errors, prompt, in-process; plus one test that starts `studio-agent mcp` over stdio and checks stdout carries only protocol messages). Tests use a sample manual written for the project (`tests/fixtures/`: a made-up device, the Tiny Tempo TT-1, as a PDF built at test time and as a small Markdown folder) and `tests/fakes.py`: fake embeddings that match words, not meaning, and a `ScriptedModel` whose replies (search requests, then an answer) are written in each test. `search.py` loads its index and OpenAI client on first use through `index()` and `client()` (cached), and tests swap those two functions for fakes; keep new code free of work at import time for the same reason. The OCR fallback is tested (ocrmypdf missing, Tesseract missing, a cached copy used without ocrmypdf); the OCR itself, `ask.py` and `web.py` have no tests yet. CI installs only the `dev` extra, so it also proves the package works without OCR; the Tesseract test is skipped there.

Web page: `.venv/bin/studio-agent web`, then open http://localhost:5001. `src/studio_agent/web/index.html` is a single static page, shipped inside the package; it posts the question to `/ask` and renders the JSON, and on load asks `/status` and shows a warning if the index is missing or out of date. Questions are stand-alone (no follow-ups) and the page waits for the whole answer (no streaming).

Run `studio-agent index` whenever a manual is added, removed, renamed or changed; it redoes only those. `--full` rebuilds everything, which is needed after changing extraction or chunking code (the manifest can't see code changes). Each entry point prints token counts and an approximate cost.

The query side (`search.py`, `ask.py`, `ask_agentic.py`, `web.py`) never imports the extraction side (`extract.py`, `ocr.py`); they meet only through the index files. Code both sides need, such as citation labels and folder locations, goes in a module with no dependencies on either side (`citation.py`, `studio.py`).

## Corpus state

16 devices, 853 chunks (Nov 16, 2026):

| Kind | Devices |
|---|---|
| PDF, digital text | BeatStep Pro, SR-16, MX822, MG06X, Rubberneck, Class5, Fireface 802, OST-8, CabClone, MiCO |
| PDF printed from a web page (includes some shop-page clutter) | MicroMASS, Moisturizer |
| PDF scan, OCR'd | Jupiter-6, QuadraVerb (margins cropped in the scan, so some line starts are missing), XR10 (lines sometimes out of order) |
| Markdown (git clone of github.com/BlokasLabs/midihub-docs, as `Manuals/MIDIHub`) | MIDIHub |

The Fireface 802 is about a quarter of all text, so general searches can be crowded by it; the `device` filter works around this.

Studio folder: `studio.py` finds `~/Studio Agent`, lists the manuals in its `Manuals/` folder (each PDF, and each folder of Markdown), and names the app-state folder, `~/Library/Application Support/Studio Agent` on macOS. One studio for now; tests swap `studio.home()` for a temporary folder. `.venv/bin/studio-agent status` shows what it finds.

Adding a manual: put it in `~/Studio Agent/Manuals`, named after the device, re-run `studio-agent index`, and try a question or two. Scans are found and OCR'd automatically, and only the new manual is embedded. `ask.py`, `ask_agentic.py` and the web page say when to re-run `studio-agent index`: `index_status()` in `search.py` compares `Manuals/` with the manifest by size and modification time only (about a millisecond), so a touched file shows as changed until the next `index.py` run, which finds nothing to embed. With no index at all, the CLIs exit and the page refuses to ask. Audience: musicians who code for now, musicians who don't later (see `BACKLOG.md`).

## Secrets and cost

- The API key is read from the `OPENAI_API_KEY` environment variable. Never commit it or print it.
- A full re-index of the current corpus costs about half a cent (OCR is cached, and free); a run with nothing changed costs nothing. An agentic question on `gpt-6-luna` costs about $0.001 to $0.004, depending on how many turns it takes.

## Workflow

Changes reach `main` only through pull requests; nothing is pushed to `main` directly.

1. One PR per backlog build step, small enough to review in about 15 minutes. Work on a branch (a worktree per task when run from Claude Code).
2. The PR description has: what changed and why; how it was checked (test output, and eval scores when retrieval or prompts change); what to look at closely; anything left undone.
3. Commits written by Claude Code carry a `Co-Authored-By: Claude` trailer.
4. The maintainer reviews and merges. Review comments are answered with new commits on the same branch.
5. Once tests exist (backlog phase 2 items 2 and 3), every PR keeps them passing and adds tests for what it changes.
6. `README.md` (for users) and `CONTRIBUTING.md` (for contributors) are kept current: a PR that changes installing, commands, cost, what's sent to OpenAI or the rules in `CONTRIBUTING.md` updates them too.

## Backlog

See `BACKLOG.md`. Add new ideas there, not here.

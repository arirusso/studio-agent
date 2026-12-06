# Contributing

Thanks for helping. This covers setting up, the rules the code follows, and how changes get in.

## Set up

```bash
git clone https://github.com/arirusso/studio-agent.git
cd studio-agent && python3.14 -m venv .venv && .venv/bin/pip install -e ".[ocr,dev]"
```

This is an editable install, so code changes apply without reinstalling. `dev` adds pytest. Leave out `ocr` if you don't have Tesseract and Ghostscript.

## Tests

```bash
.venv/bin/python -m pytest
```

They need no API key and no manuals, and run in a few seconds. CI runs them on every pull request.

- **A made-up device.** The tests use the Tiny Tempo TT-1 (`tests/fixtures/`), as a PDF built at test time and as a small Markdown folder. Real manuals are copyrighted and can't be in the repo.
- **Fakes, not OpenAI** (`tests/fakes.py`):
  - `FakeOpenAI` makes embeddings that match words, not meaning.
  - `ScriptedModel` plays back the agent's turns (search requests, then an answer) as written in each test.
- **Check that a new test can fail.** Break the code it covers and watch it fail before you rely on it.

## How the code is laid out

The package is in `src/studio_agent/`. The pipeline, in order:

1. `extract.py` reads PDFs, one record per page, and Markdown folders, one record per file. Scans go through `ocr.py` first.
2. `chunk.py` splits records into pieces of about 500 tokens, never across a page. Markdown is cut only between blocks (paragraphs, lists, tables).
3. `index.py` embeds new or changed manuals and keeps a manifest, so unchanged ones aren't embedded again.
4. `search.py` has `search(query, device=None)`: cosine similarity over a NumPy array, one result per page (chunks of the same page are merged).
5. `ask_agentic.py` is the agent loop, and `ask.py` is plain RAG for comparison. Each turn of the loop resends the whole conversation so far, so input tokens grow every turn; `ask` prints them per turn. `cli.py` and `web.py` are thin layers over them.
6. `mcp_server.py` offers `search()` and `connections()` to a chat app's model instead, as MCP tools, and the app runs the loop. This is the main way in, as the README presents it; nothing measures it yet (the eval runs `ask_agentic.py`).

Rules the code keeps:

- **The two sides meet only through the index files.** The query side (`search.py`, `ask*.py`, `web.py`, `mcp_server.py`) never imports the extraction side (`extract.py`, `ocr.py`). Code both sides need goes in a module that depends on neither (`citation.py`, `studio.py`).
- **All retrieval goes through `search()`**, so the vector store can be swapped without touching anything else.
- **No work at import time.** Clients and the index load on first use, so tests can swap them, and `studio-agent --help` works without a key.
- **Model names and prices live only in `config.py`.**
- **New dependencies must be compatible with AGPL-3.0.** Permissive licences, LGPL, MPL, GPL-3.0 and AGPL-3.0 are; GPL-2.0-only is not.

[`CLAUDE.md`](CLAUDE.md) has the design decisions in more detail. It's written for coding agents and works as a reference for people too.

## Measuring retrieval and answers

Use the test studio, [`test-studio/`](test-studio/): its manuals are in the repository, so anyone gets the same scores. Index it once (about $0.001), then run its eval:

```bash
.venv/bin/studio-agent index --studio test-studio
.venv/bin/studio-agent eval test-studio/questions.json --studio test-studio
```

This scores whether `search()` puts the right pages in its top 5: hit@k and recall@k for each kind of question. Run it before and after any change to extraction, chunking, search or prompts. `--agent` scores the agent's searches instead, and checks its answers; it costs about a cent a run and varies between runs, so run it several times.

Two rules keep these scores honest (more in the [test studio's README](test-studio/README.md)):

- **Don't tune on `test-studio/holdout.json`.** Choose and test a change on `questions.json`; run the held-out questions only to judge it.
- **A change to an answer check adds examples.** `test-studio/check-examples.json` holds real answers with a decided verdict, and the tests score them. Add an answer the changed check must pass and one it must still fail.

`eval/questions.json` describes the maintainer's studio, so it only scores well with the same manuals. For your own studio, write a file in the same shape. Each question lists the facts its answer needs, and each fact the pages that contain it. Optional `checks` are regexes the agent's answer must match (`says`) or must not (`never`):

```json
{"id": "bsp-sr16-clock", "kind": "cross",
 "question": "Can the BeatStep Pro drive the SR-16's tempo?",
 "needs": [["BeatStep Pro p49"], ["SR-16 p49", "SR-16 p61"]],
 "checks": {"says": ["clock in"], "never": ["5-pin (DIN )?MIDI out(?!.{0,80}adapter)"]}}
```

The answer must also cite at least one page of each need. Aim a `never` pattern at the wrong claim, not a word: "5-pin MIDI out" is wrong for the BeatStep Pro, but "an adapter to 5-pin MIDI" is right.

## Making a change

1. **Start from the plan.** Bigger changes come from [`BACKLOG.md`](BACKLOG.md), which holds the plan; [`HISTORY.md`](HISTORY.md) holds what's done and why. Add new ideas to the backlog.
2. **One change per pull request**, small enough to review in about 15 minutes. Nothing is pushed to `main` directly.
3. **Say in the description:**
   - what changed and why,
   - how you checked it (test output; eval scores if retrieval or prompts changed),
   - what deserves a close look,
   - what's left undone.
4. **Keep the tests passing**, and add tests for what you change.
5. **Update the docs.** If the change makes something in `README.md`, `docs/`, `CLAUDE.md` or `BACKLOG.md` out of date, update it in the same pull request.
6. **Never commit manuals or API keys.**

## Releasing

Publishing a GitHub release uploads that version to PyPI (`.github/workflows/publish.yml`). It uses PyPI's trusted publishing, so no token is stored anywhere.

1. Raise `version` in `pyproject.toml`, in a pull request. PyPI never accepts the same version twice.
2. Once it's merged, publish a release on GitHub tagged with that version (`v0.1.1`).

Contributions are licensed under the project's licence, [AGPL-3.0-or-later](LICENSE).

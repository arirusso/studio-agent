"""Pipeline step 4: find the chunks most similar to a query.

This is the one function both ask (plain RAG) and ask-agentic (as a tool) use.
No chat model is involved: one embedding call for the query, then arithmetic.

Run on its own to inspect results:
  .venv/bin/python -m studio_agent.search "how do I sync to external clock"
  .venv/bin/python -m studio_agent.search "clock input" --device SR-16
"""
import argparse
import json
from functools import cache

import numpy as np
from openai import OpenAI

from studio_agent.citation import location
from studio_agent.config import CHUNKS_FILE, EMBED_MODEL, MANIFEST_FILE, VECTORS_FILE, index_dir
from studio_agent.studio import manuals, manuals_dir, quick_stat

# Nothing is loaded when this module is imported, so code that imports it (and
# the tests) needs neither an index on disk nor an API key until it searches.
# @cache runs a function once and returns the same result on every later call,
# like @index ||= ... in Ruby. Tests replace these functions with fakes.


@cache
def index():
    """The vectors (one row per chunk) and the chunks, in the same row order."""
    vectors = np.load(index_dir() / VECTORS_FILE)                # shape (number of chunks, 1536)
    chunks = json.loads((index_dir() / CHUNKS_FILE).read_text())  # one dict per row
    return vectors, chunks


@cache
def client():
    return OpenAI()


def index_status():
    """How the studio folder differs from the index. Instant: size and time only.

    Returns {"added": [...], "changed": [...], "removed": [...]} (all empty when
    the index is up to date), or None when there is no index yet. "changed" can
    include a manual whose time changed but whose bytes didn't (a touched or
    copied file); index.py then finds nothing to do and records the new time.
    """
    try:
        recorded = json.loads((index_dir() / MANIFEST_FILE).read_text())["manuals"]
    except FileNotFoundError:
        return None
    found = manuals()
    return {
        "added": sorted(d for d in found if d not in recorded),
        "changed": sorted(d for d in found if d in recorded
                          and quick_stat(found[d]) != {k: recorded[d][k] for k in ("size", "mtime")}),
        "removed": sorted(d for d in recorded if d not in found),
    }


def status_message(status):
    """A line telling the user what to do, or None if the index is up to date."""
    run = "Run: studio-agent index"
    if status is None:
        return f"No index yet. {run}"
    parts = [f"{kind}: {', '.join(names)}" for kind, names in status.items() if names]
    return f"The index is out of date ({'; '.join(parts)}). {run}" if parts else None


def devices():
    """The device names in the index, sorted."""
    return sorted({c["device"] for c in index()[1]})  # {...} is a set: unique names


def has_index():
    return index_status() is not None


def indexed_devices():
    """The device names in the index, or [] when there's no index yet."""
    return devices() if has_index() else []


def nothing_to_answer_from():
    """What to do when there are neither manuals nor a connection list, or None
    when there's either: each is enough on its own."""
    from studio_agent import connections  # here, not at the top: connections isn't needed to search

    if index_status() is not None or connections.load() is not None:
        return None
    return (f"Nothing to answer from yet. Put your manuals in {manuals_dir()} and run: "
            f"studio-agent index\nOr list how your gear is cabled in {connections.path()} "
            "(patchlist format). Either is enough; both is best.")


def search(query, device=None, k=5):
    """Return the k pages most similar to the query, best first, with scores.

    Each result is a chunk record; when several chunks of one page rank, its
    text is those chunks merged (see join_chunks), so a page fills one slot."""
    vectors, chunks = index()
    if device is not None and device not in devices():
        raise ValueError(f"Unknown device {device!r}. Known devices: {', '.join(devices())}")

    response = client().embeddings.create(model=EMBED_MODEL, input=query)
    q = np.array(response.data[0].embedding, dtype=np.float32)  # shape (1536,)

    # Cosine similarity, for all chunks at once. Cosine similarity is the
    # dot product divided by both vectors' lengths, and OpenAI's vectors all
    # have length 1, so the dot product alone is the cosine. "@" is matrix
    # multiplication: (n x 1536) @ (1536,) gives n scores, one per chunk.
    scores = vectors @ q

    if device is not None:
        # Rule out other devices' chunks by giving them the lowest possible score.
        other = np.array([c["device"] != device for c in chunks])
        scores[other] = -np.inf

    # argsort gives row numbers ordered by score, lowest first; [::-1] reverses.
    ranked = np.argsort(scores)[::-1][:k * POOL]
    # A device with fewer than k chunks would otherwise be padded out with other
    # devices' chunks scored -inf (which also isn't valid JSON for the web page).
    ranked = [i for i in ranked if scores[i] > -np.inf]

    # One result per page: walk down the ranking until there are k pages, and
    # merge any further chunk of a page already chosen into that page's result.
    pages = {}  # (device, page) -> its chunks' rows, best first; a dict keeps insertion order
    for i in ranked:
        key = (chunks[i]["device"], chunks[i]["page"])
        if key in pages:
            pages[key].append(i)
        elif len(pages) < k:
            pages[key] = [i]
    # {**d, "text": t} copies dict d and replaces a key, like d.merge(text: t) in Ruby.
    # A page ranks by its best chunk.
    return [{**chunks[rows[0]], "text": join_chunks(rows, chunks), "score": float(scores[rows[0]])}
            for rows in pages.values()]


# How far down the ranking search() looks for more chunks of its k pages:
# k * POOL chunks. A limit, so one long page can't pull in all its chunks.
POOL = 3


def join_chunks(rows, chunks):
    """One page's chunks as one text, in page order (the index keeps each
    manual's chunks in reading order). Neighbouring chunks share overlap lines
    (chunk.py), so those are dropped from the later one; a gap, where a chunk
    between them didn't rank, is marked with a line holding "…"."""
    lines, previous = [], None
    for i in sorted(rows):
        new = chunks[i]["text"].split("\n")
        if previous is not None and i == previous + 1:
            # The longest run of lines that ends the text so far and starts this chunk.
            shared = next((n for n in range(min(len(lines), len(new)), 0, -1)
                           if lines[-n:] == new[:n]), 0)
            new = new[shared:]
        elif previous is not None:
            lines.append("…")
        lines += new
        previous = i
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search the manual index.")
    parser.add_argument("query")
    parser.add_argument("--device", choices=devices())
    parser.add_argument("-k", type=int, default=5, help="number of results")
    args = parser.parse_args()

    for rank, r in enumerate(search(args.query, args.device, args.k), 1):
        preview = " ".join(r["text"].split())[:150]  # collapse newlines for display
        print(f"{rank}. {r['score']:.3f}  {r['device']} {location(r)}")
        print(f"   {preview}...")

"""Pipeline step 3: embed the chunks and save the index, redoing only what changed.

Each run:
  1. compare every manual in the studio folder with manifest.json from the last run
  2. keep the rows of unchanged manuals; drop the rows of removed ones
  3. extract, chunk and embed the new and changed manuals
  4. save, in the app-state folder (config.py):
       vectors.npy    a (chunks x 1536) array, one row per chunk
       chunks.json    the chunk records, in the same order as the rows
       manifest.json  each manual's size, modification time and content hash,
                      plus a hash of the two files above
     The manifest is written last, as the record that the other two are
     complete. A run that dies before it leaves files whose hashes don't match
     the manifest, so the next run rebuilds from scratch instead of trusting them.

Run:  .venv/bin/python index.py          # only what changed
      .venv/bin/python index.py --full   # everything: after changing extraction or chunking code
"""
import argparse
import hashlib
import json

import numpy as np
from openai import OpenAI

from chunk import chunk
from config import CHUNKS_FILE, EMBED_MODEL, INDEX_DIR, MANIFEST_FILE, VECTORS_FILE
from extract import extract_manual
from studio import manuals

BATCH_SIZE = 100  # chunks per API request; the endpoint accepts a list of inputs


def embedding_text(c):
    """What actually gets embedded: the chunk with its device and page in front.

    Without the header, a chunk that never names its device has a vector that
    doesn't know which device it's about. Only the vector sees this header;
    chunks.json stores the plain text.
    """
    # PDF pages are numbers; Markdown pages are names, such as "clock".
    where = f"page {c['page']}" if isinstance(c["page"], int) else f"section {c['page']}"
    return f"{c['device']} manual, {where}:\n{c['text']}"


def embed(client, texts):
    """Embed a list of texts, in batches. Returns (vectors, tokens billed)."""
    vectors, tokens = [], 0
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]  # a slice, like batch[start, BATCH_SIZE] in Ruby
        response = client.embeddings.create(model=EMBED_MODEL, input=batch)
        # Results come back in the same order as the inputs.
        vectors += [item.embedding for item in response.data]
        tokens += response.usage.total_tokens
    return vectors, tokens


# --- Telling what changed ---------------------------------------------------
# Size and modification time are free to read; a content hash means reading
# the whole file. So the hash is only computed when size or time differ, and
# then decides: a file that was only touched or copied (new time, same bytes)
# isn't re-embedded. A check before every question (the staleness check, next
# step) can use size and time alone, and stay instant.

def files_of(path):
    """The files that make up a manual: the PDF itself, or a folder's Markdown files."""
    return sorted(path.rglob("*.md")) if path.is_dir() else [path]


def quick_stat(path):
    stats = [f.stat() for f in files_of(path)]
    return {"size": sum(s.st_size for s in stats), "mtime": max(s.st_mtime for s in stats)}


def content_hash(path):
    digest = hashlib.sha256()
    for f in files_of(path):
        # The relative path too, so renaming a Markdown page counts as a change.
        digest.update(f.relative_to(path).as_posix().encode() + b"\0")
        digest.update(f.read_bytes())
    return digest.hexdigest()


def compare(found, manifest):
    """Sort the manuals into unchanged and to-index.

    found     {device: path}, from the studio folder
    manifest  {device: {"size", "mtime", "sha256"}}, from the last run
    Returns (keep, redo, new_manifest): two sets of device names, and the
    manifest entries to save for this run.
    """
    keep, redo, new_manifest = set(), set(), {}
    for device, path in found.items():
        entry, old = quick_stat(path), manifest.get(device)
        if old and (old["size"], old["mtime"]) == (entry["size"], entry["mtime"]):
            keep.add(device)
            new_manifest[device] = old
            continue
        entry["sha256"] = content_hash(path)
        same = old is not None and old["sha256"] == entry["sha256"]
        (keep if same else redo).add(device)
        new_manifest[device] = entry
    return keep, redo, new_manifest


# --- Reading and writing the index ------------------------------------------

def file_hashes(index_dir):
    """A hash of each index file as it is on disk."""
    return {f.name: hashlib.sha256((index_dir / f.name).read_bytes()).hexdigest()
            for f in (VECTORS_FILE, CHUNKS_FILE)}


def load(index_dir):
    """The last run's (vectors, chunks, manifest), or None if there's nothing usable.

    Unusable means: a file missing; files that aren't the ones the manifest
    was written with (a run died partway, so the vectors and chunks may not
    even be from the same run); or vectors made with a different embedding
    model (they can't be compared with new ones).
    """
    try:
        meta = json.loads((index_dir / MANIFEST_FILE.name).read_text())
        if meta.get("files") != file_hashes(index_dir) or meta.get("embed_model") != EMBED_MODEL:
            return None
        vectors = np.load(index_dir / VECTORS_FILE.name)
        chunks = json.loads((index_dir / CHUNKS_FILE.name).read_text())
    except FileNotFoundError:
        return None
    return vectors, chunks, meta["manuals"]


def update_index(found, index_dir, client, full=False):
    """Bring the index in index_dir up to date with the manuals in found.

    Returns a summary: which devices were kept, indexed and removed, the
    number of chunks in the index, and the tokens billed.
    """
    last = None if full else load(index_dir)
    vectors, chunks, manifest = last if last else (np.zeros((0, 0)), [], {})

    keep, redo, new_manifest = compare(found, manifest)
    removed = sorted(manifest.keys() - found.keys())  # keys() supports set operations
    summary = {"kept": sorted(keep), "indexed": sorted(redo), "removed": removed, "tokens": 0}
    if last and not redo and not removed and new_manifest == manifest:
        return {**summary, "chunks": len(chunks)}  # up to date: write nothing

    rows = [i for i, c in enumerate(chunks) if c["device"] in keep]
    new_chunks = chunk([r for d in sorted(redo) for r in extract_manual(d, found[d])])
    new_vectors, summary["tokens"] = embed(client, [embedding_text(c) for c in new_chunks])

    parts = [vectors[rows]] if rows else []  # a list of row numbers selects those rows
    if new_vectors:
        parts.append(np.array(new_vectors, dtype=np.float32))  # float32: half the size of Python floats
    matrix = np.vstack(parts) if parts else np.zeros((0, 0), dtype=np.float32)  # vstack: stack rows
    all_chunks = [chunks[i] for i in rows] + new_chunks

    index_dir.mkdir(parents=True, exist_ok=True)
    np.save(index_dir / VECTORS_FILE.name, matrix)
    (index_dir / CHUNKS_FILE.name).write_text(json.dumps(all_chunks, indent=1, ensure_ascii=False))
    meta = {"embed_model": EMBED_MODEL, "files": file_hashes(index_dir), "manuals": new_manifest}
    (index_dir / MANIFEST_FILE.name).write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    return {**summary, "chunks": len(all_chunks)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Update the index from the studio folder.")
    parser.add_argument("--full", action="store_true", help="rebuild everything")
    args = parser.parse_args()

    s = update_index(manuals(), INDEX_DIR, OpenAI(), full=args.full)
    print(f"kept {len(s['kept'])}, indexed {len(s['indexed'])}, removed {len(s['removed'])}")
    for label in ("indexed", "removed"):
        if s[label]:
            print(f"  {label}: {', '.join(s[label])}")
    print(f"{s['chunks']} chunks in the index")
    print(f"tokens billed: {s['tokens']:,}  (about ${s['tokens'] * 0.02 / 1_000_000:.4f} at $0.02 per million)")

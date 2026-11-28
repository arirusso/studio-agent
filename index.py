"""Pipeline step 3: embed every chunk and save the index.

Rebuilds from scratch each time: extract -> chunk -> embed -> save.
Writes two files to the app-state folder (config.py), which must stay in step:
  vectors.npy   a (chunks x 1536) array, one row per chunk
  chunks.json   the chunk records, in the same order as the rows

Run:  .venv/bin/python index.py
"""
import json

import numpy as np
from openai import OpenAI

from chunk import chunk
from config import CHUNKS_FILE, EMBED_MODEL, INDEX_DIR, VECTORS_FILE
from extract import extract_all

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


if __name__ == "__main__":
    chunks = chunk(extract_all())
    print(f"{len(chunks)} chunks to embed with {EMBED_MODEL}")

    vectors, tokens = embed(OpenAI(), [embedding_text(c) for c in chunks])

    # float32 halves the file size compared with Python's 64-bit floats.
    matrix = np.array(vectors, dtype=np.float32)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(VECTORS_FILE, matrix)
    CHUNKS_FILE.write_text(json.dumps(chunks, indent=1, ensure_ascii=False))

    print(f"tokens billed: {tokens:,}  (about ${tokens * 0.02 / 1_000_000:.4f} at $0.02 per million)")
    print(f"array shape: {matrix.shape}")
    print(f"{VECTORS_FILE.name}: {VECTORS_FILE.stat().st_size / 1e6:.2f} MB")
    print(f"{CHUNKS_FILE.name}: {CHUNKS_FILE.stat().st_size / 1e6:.2f} MB")
    # Each vector's length (its "norm"). If they're all 1.0, cosine similarity
    # reduces to a plain dot product, which the search step can rely on.
    norms = np.linalg.norm(matrix, axis=1)
    print(f"vector lengths: min {norms.min():.4f}, max {norms.max():.4f}")

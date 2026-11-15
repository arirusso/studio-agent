"""Settings shared by index, ask and ask-agentic. Model names live only here."""
from pathlib import Path

# Changing this means re-running index: vectors from different embedding
# models are not comparable.
EMBED_MODEL = "text-embedding-3-small"

# Chat models that --model accepts. Luna is the cheap default; Sol is for comparisons.
CHAT_MODELS = ["gpt-6-luna", "gpt-6.1-sol"]
DEFAULT_CHAT_MODEL = "gpt-6-luna"

# Dollars per million tokens (input, output), from OpenAI's pricing page on
# Nov 12, 2026. Only used to print an approximate cost per run.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-sol": (2.00, 10.00),
}

INDEX_DIR = Path(__file__).parent / "index"
VECTORS_FILE = INDEX_DIR / "vectors.npy"  # one row per chunk
CHUNKS_FILE = INDEX_DIR / "chunks.json"   # same order as the rows above

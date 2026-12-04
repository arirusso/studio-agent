"""Settings shared by index, ask and ask-agentic. Model names live only here."""
from studio_agent.studio import state_dir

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

# The index's files, in index_dir().
VECTORS_FILE = "vectors.npy"      # one row per chunk
CHUNKS_FILE = "chunks.json"       # same order as the rows above
MANIFEST_FILE = "manifest.json"   # what each manual looked like when indexed


def index_dir():
    """The current studio's index (in its hidden .studio-agent folder; see studio.py)."""
    return state_dir() / "index"

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent


def test_importing_loads_nothing_and_needs_no_key():
    env = {k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"}
    code = "import search, ask_agentic, web; assert search.index.cache_info().currsize == 0"
    subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, check=True)

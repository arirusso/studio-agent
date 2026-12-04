"""The studio folder: where the user's manuals are, and where app state goes.

Folder as config: nothing here is set in a file. A manual is any PDF, or any
folder of Markdown files, in Manuals/, and its name (without ".pdf") is the
device name: Manuals/SR-16.pdf is "SR-16".

  ~/Studio Agent/          home(): what the user touches
    Manuals/                manuals_dir()
    connections.yaml        connections.py
    .studio-agent/          state_dir(): the index and OCR cache, hidden in Finder

Another studio folder (a test studio, a demo) is chosen with the
STUDIO_AGENT_HOME environment variable, or `--studio FOLDER` on any command.
Each studio keeps its own index in its own .studio-agent/, so switching
between them never overwrites one with the other.

To see what it finds:  studio-agent status
"""
import os
import unicodedata
from pathlib import Path

APP_NAME = "Studio Agent"
ENV_VAR = "STUDIO_AGENT_HOME"


# Read on every call, never stored at import, so `--studio` (which sets the
# variable after the modules are loaded) and tests (which patch these
# functions or set the variable) both take effect.
def home():
    """The studio folder: $STUDIO_AGENT_HOME if set, else ~/Studio Agent."""
    if folder := os.environ.get(ENV_VAR):  # := assigns and tests in one go
        return Path(folder).expanduser()     # expanduser: "~/x" means x in the home folder
    return Path.home() / APP_NAME


def manuals_dir():
    return home() / "Manuals"


def state_dir():
    """Where the index and OCR cache live: a hidden folder in the studio folder.
    Not created here.

    They're derived from the studio's manuals, so they belong to the studio:
    moving or renaming the folder keeps them, and two studios can't clash.
    """
    return home() / ".studio-agent"


def scan():
    """Look through Manuals/. Returns (manuals, ignored).

    manuals  {device name: path}, sorted by device name
    ignored  paths in Manuals/ that aren't manuals, so they can be reported
             (a text file, a folder with no Markdown, a broken link)
    """
    folder = manuals_dir()
    if not folder.is_dir():
        return {}, []

    manuals, ignored = {}, []
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):  # .DS_Store and other hidden files
            continue
        if path.is_dir() and any(path.rglob("*.md")):
            device = path.name
        elif path.is_file() and path.suffix.lower() == ".pdf":  # .PDF counts too
            device = path.stem  # the name without its extension
        else:
            ignored.append(path)
            continue
        # macOS stores file names decomposed ("e" + a separate accent mark);
        # NFC composes them, so a name typed by a person or a model matches.
        device = unicodedata.normalize("NFC", device)
        if device in manuals:
            raise ValueError(f"Two manuals for {device!r}: {manuals[device].name} and {path.name}. "
                             "Rename one of them.")
        manuals[device] = path
    return dict(sorted(manuals.items())), ignored


def manuals():
    """{device name: path} for every manual in Manuals/."""
    return scan()[0]


def files_of(path):
    """The files that make up a manual: the PDF itself, or a folder's Markdown files."""
    return sorted(path.rglob("*.md")) if path.is_dir() else [path]


def quick_stat(path):
    """A manual's total size and latest modification time: free to read, no hashing."""
    stats = [f.stat() for f in files_of(path)]
    return {"size": sum(s.st_size for s in stats), "mtime": max(s.st_mtime for s in stats)}

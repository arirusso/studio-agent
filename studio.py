"""The studio folder: where the user's manuals are, and where app state goes.

Folder as config: nothing here is set in a file. A manual is any PDF, or any
folder of Markdown files, in Manuals/, and its name (without ".pdf") is the
device name: Manuals/SR-16.pdf is "SR-16".

  ~/Studio Agent/                                   home(): what the user touches
    Manuals/                                        manuals_dir()
  ~/Library/Application Support/Studio Agent/       on macOS
    Studios/Studio Agent-1a2b3c4d/                  state_dir(): index, OCR cache

Nothing reads this module yet; extract.py, ocr.py and config.py switch to it
in a later step (BACKLOG.md, phase 2 item 4).

Run on its own to see what it finds:
  .venv/bin/python studio.py
  STUDIO_AGENT_HOME=/tmp/other-studio .venv/bin/python studio.py
"""
import hashlib
import os
import unicodedata
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "Studio Agent"


def home():
    """The studio folder: $STUDIO_AGENT_HOME if set, else ~/Studio Agent."""
    # "or" falls through on an empty string too, like Ruby's presence || default.
    return Path(os.environ.get("STUDIO_AGENT_HOME") or Path.home() / APP_NAME)


def manuals_dir():
    return home() / "Manuals"


def state_dir():
    """Where this studio's index and OCR cache live, out of sight. Not created here.

    One folder per studio, so a second studio ($STUDIO_AGENT_HOME) never
    overwrites the first one's index. The name is readable, and the hash of
    the studio's full path keeps two folders with the same name apart.
    """
    studio = home().resolve()
    digest = hashlib.sha256(str(studio).encode()).hexdigest()[:8]
    return Path(user_data_dir(APP_NAME, appauthor=False)) / "Studios" / f"{studio.name}-{digest}"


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


if __name__ == "__main__":
    found, ignored = scan()
    print(f"Studio folder:  {home()}")
    print(f"App state:      {state_dir()}")
    if not manuals_dir().is_dir():
        print(f"\nNo Manuals folder yet. Create {manuals_dir()} and put PDFs in it.")
    for device, path in found.items():
        print(f"  {device:20} {path.name}")
    for path in ignored:
        print(f"  (ignored)            {path.name}")

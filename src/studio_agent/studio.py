"""The studio folder: where the user's manuals are, and where app state goes.

Folder as config: nothing here is set in a file. A manual is any PDF, or any
folder of Markdown files, in Manuals/, and its name (without ".pdf") is the
device name: Manuals/SR-16.pdf is "SR-16".

  ~/Studio Agent/                                home(): what the user touches
    Manuals/                                     manuals_dir()
  ~/Library/Application Support/Studio Agent/    state_dir(): index, OCR cache (macOS)

Nothing reads this module yet; extract.py, ocr.py and config.py switch to it
in a later step (BACKLOG.md, phase 2 item 4).

Run on its own to see what it finds:
  .venv/bin/python -m studio_agent.studio
"""
import unicodedata
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "Studio Agent"


# One studio for now. Tests point these functions elsewhere (monkeypatch),
# the way they swap search.index().
def home():
    """The studio folder."""
    return Path.home() / APP_NAME


def manuals_dir():
    return home() / "Manuals"


def state_dir():
    """Where the index and OCR cache live, out of sight. Not created here.

    platformdirs picks the OS's place for app data, so Windows and Linux
    work later; appauthor=False leaves out a company-name folder (Windows).
    """
    return Path(user_data_dir(APP_NAME, appauthor=False))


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

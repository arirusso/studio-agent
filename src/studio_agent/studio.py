"""The studio folder: where the user's manuals are, and where app state goes.

Folder as config. A manual is any PDF, or any folder of Markdown files, in
Manuals/. Its device name comes from manual-names.yaml, which `index` fills
in by reading each new manual (naming.py); a manual not listed there is
named after its file, without ".pdf": Manuals/SR-16.pdf is "SR-16".

  ~/Studio Agent/          home(): what the user touches
    Manuals/                manuals_dir()
    manual-names.yaml       names_path(): each manual's name, written by `index`
    connections.yaml        connections.py
    .studio-agent/          state_dir(): the index and OCR cache, hidden in Finder

Another studio folder (a test studio, a demo) is chosen with the
STUDIO_AGENT_HOME environment variable (what a chat app's config can set),
or `--studio FOLDER` on any command (use(), below).
Each studio keeps its own index in its own .studio-agent/, so switching
between them never overwrites one with the other.

To see what it finds:  studio-agent status
"""
import os
import unicodedata
from pathlib import Path

import yaml

APP_NAME = "Studio Agent"
ENV_VAR = "STUDIO_AGENT_HOME"
NAMES_FILE = "manual-names.yaml"


# The folder chosen with use() (the --studio option), or None.
_chosen = None


def use(folder):
    """Use this studio folder from now on, over $STUDIO_AGENT_HOME (cli.py's --studio)."""
    global _chosen  # global: assign the module's variable, not a new local one
    _chosen = Path(folder).expanduser()  # expanduser: "~/x" means x in the home folder


# Worked out on every call, never stored at import, so use() (called after
# the modules are loaded) and tests both take effect.
def home():
    """The studio folder: the one chosen with use(), else $STUDIO_AGENT_HOME,
    else ~/Studio Agent."""
    if _chosen:
        return _chosen
    if folder := os.environ.get(ENV_VAR):  # := assigns and tests in one go
        return Path(folder).expanduser()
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


def names_path():
    return home() / NAMES_FILE


def nfc(name):
    """macOS stores file names decomposed ("e" + a separate accent mark); NFC
    composes them, so a name typed by a person or a model matches."""
    return unicodedata.normalize("NFC", name)


def manual_names():
    """{manual: name} from manual-names.yaml, or {} if there's no file.

    One line per manual, its file or folder name in Manuals/, then the name
    to use everywhere (citations, searches, the connection list):
      "BSP_Manual_1_2_EN.pdf": "BeatStep Pro"
    `index` writes a line for each new manual (naming.py); a person only
    edits one to fix a wrong name. The key may leave out ".pdf". A manual
    not listed keeps its file name.
    """
    if not names_path().exists():
        return {}
    data = yaml.safe_load(names_path().read_text()) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{NAMES_FILE} should be lines like "
                         '"BSP_Manual_1_2_EN.pdf": "BeatStep Pro", one per manual.')
    names = {}
    for manual, name in data.items():
        # str(): YAML reads an unquoted 808 as a number, like connections.py's keys.
        if name is None or not str(name).strip():
            raise ValueError(f"{NAMES_FILE}: {manual!r} has no name after it.")
        names[nfc(str(manual))] = nfc(str(name).strip())
    return names


def scan(named=True):
    """Look through Manuals/. Returns (manuals, ignored).

    manuals  {device name: path}, sorted by device name; with named=False,
             by file name alone, ignoring manual-names.yaml (naming.py)
    ignored  paths in Manuals/ that aren't manuals, so they can be reported
             (a text file, a folder with no Markdown, a broken link)
    """
    folder = manuals_dir()
    if not folder.is_dir():
        return {}, []

    names = manual_names() if named else {}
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
        device = nfc(device)
        # A name from manual-names.yaml, by file name or by the name without ".pdf".
        device = names.get(nfc(path.name), names.get(device, device))
        if device in manuals:
            raise ValueError(f"Two manuals for {device!r}: {manuals[device].name} and {path.name}. "
                             f"Rename one of them, or give it another name in {NAMES_FILE}.")
        manuals[device] = path
    return dict(sorted(manuals.items())), ignored


def unknown_names():
    """Lines in manual-names.yaml that name no manual in Manuals/ (a typo, or a
    manual since removed), so status can say so. They're otherwise ignored."""
    folder = manuals_dir()
    present = set()
    if folder.is_dir():
        for path in folder.iterdir():
            present.add(nfc(path.name))
            if path.is_file():
                present.add(nfc(path.stem))  # a key may leave out ".pdf"
    return [manual for manual in manual_names() if manual not in present]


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

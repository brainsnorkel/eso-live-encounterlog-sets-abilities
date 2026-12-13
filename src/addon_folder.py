"""
Where the game's addons are: the AddOns folder of the install the log in use
belongs to, and an addon in it. Read only: nothing here writes to it.

Design: Which AddOns folder is the current one. A machine can hold several.
The maintainer's had three on 2026-12-14: the real one under
OneDrive\\Documents, one with a single addon left under Documents from
before Windows moved that folder to OneDrive, and an empty one of the test
server. The log says which is right, since the game writes Encounter.log to
<user folder>\\live\\Logs and loads addons from <user folder>\\live\\AddOns
beside it. So the folders are tried in this order (candidates):

1. the one chosen in Settings, and then no other: a choice that holds no
   addon is said to hold none, never quietly passed over;
2. the one beside the live log's folder, whether that log was configured or
   found. It holds under Wine and Proton too, with no list of paths. A log
   open for review says nothing: a split can be in any folder;
3. live\\AddOns under the Documents folder the system reports (the caller's:
   gui.player_icons asks Qt), for a log kept somewhere else.

The first that holds the addon is taken, else the first there is, so that
Settings can say where it looked.

Which folder in it is the addon: the one of the addon's name that has a
manifest of that name in it, <Name>\\<Name>.addon or .txt. The game loads
no other: since API version 100021 only a manifest named after its folder
is one. The name is the test and the version is not. That folder on the
maintainer's machine had four older copies beside it, LibCustomIcons-bak
and the like, each with a LibCustomIcons.addon inside, and one is stamped
AddOnVersion 99999999. A copy of a library inside another addon's folder is
not looked for; none was found there.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

ADDONS = "AddOns"
MANIFEST_SUFFIXES = (".addon", ".txt")
GAME_FOLDER = "Elder Scrolls Online"

CHOSEN, BESIDE_LOG, DOCUMENTS = "chosen", "log", "documents"


class Found(NamedTuple):
    """What find() found. *addons*: the AddOns folder, None when there is
    none; *addon*: the addon's own folder in it, None when it is not
    installed there; *how*: CHOSEN, BESIDE_LOG or DOCUMENTS, '' with no
    folder."""
    addons: Path | None = None
    addon: Path | None = None
    how: str = ""


def manifest_of(folder: Path) -> Path | None:
    """The manifest of the addon in *folder*, named after it; None when the
    game would load nothing from there."""
    for suffix in MANIFEST_SUFFIXES:
        manifest = folder / (folder.name + suffix)
        if _is(manifest, file=True):
            return manifest
    return None


def find(name: str, chosen: str | Path | None = None, log: str | Path | None = None,
         documents: str | Path | None = None) -> Found:
    """The current AddOns folder and the addon *name* in it (see the
    module). *chosen*: the folder picked in Settings; *log*: the live
    Encounter.log; *documents*: the system's Documents folder."""
    if chosen:
        addons = _chosen_addons(Path(chosen), name)
        return Found(addons, _addon_in(addons, name), CHOSEN)
    first = Found()
    for addons, how in candidates(log, documents):
        if not _is(addons):
            continue
        found = Found(addons, _addon_in(addons, name), how)
        if found.addon is not None:
            return found
        if first.addons is None:
            first = found
    return first


def candidates(log, documents) -> list[tuple[Path, str]]:
    """The AddOns folders to try, best first, there or not."""
    folders = []
    if log:
        folders.append((Path(log).parent.parent / ADDONS, BESIDE_LOG))
    if documents:
        folders.append((Path(documents) / GAME_FOLDER / "live" / ADDONS, DOCUMENTS))
    return folders


def _chosen_addons(folder: Path, name: str) -> Path:
    """The AddOns folder a choice means: itself, or the one it holds when
    the folder above was picked ('live'), or the one it is in when the
    addon's own folder was."""
    if _addon_in(folder, name) is None:
        if _is(folder / ADDONS):
            return folder / ADDONS
        if folder.name == name and manifest_of(folder) is not None:
            return folder.parent
    return folder


def _addon_in(addons: Path, name: str) -> Path | None:
    folder = addons / name
    return folder if manifest_of(folder) is not None else None


def _is(path: Path, file: bool = False) -> bool:
    """Whether *path* is there; a drive that cannot be read has nothing."""
    try:
        return path.is_file() if file else path.is_dir()
    except OSError:
        return False

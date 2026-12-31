"""
Application configuration: a JSON file in the per-user config directory.

Human-readable and toolkit-independent (usable by the engine without Qt).
The installer's uninstall step leaves it in place.

A value of the wrong kind. The file can be edited by hand, and up to 0.85.1
whatever stood in it was taken over the default: a list for the log's path, a
word for a number. Every setting tried with 14 values of all kinds (issue
#491): ten kept Settings from opening, which is where a player would put them
right, three of those kept the engine from starting as well, and a list for
the log's path kept the window from opening at all. Two did harm without a
word: a switch is on for any text, so ``"delete_original": "false"`` deleted
the log once it was archived, and an age of -1 week is one that every split has
passed (of ten made-up ones, nine were to go to the Recycle Bin, all but the
newest session's). So each value is held against its default as the file is
read, in the one place all readers share, and not at each of the hundred places
that read one:

- A text or a path is text, a number is one from 0 to LARGEST (a spin box can
  hold no more), a switch is true or false, a section is a section. A number in
  quotes, 1 and 0 for a switch, and null or an empty text are read as they were:
  null is a setting left out for most, off for a switch and no rules for the
  rules. A switch may be one of SWITCH_WORDS, which now mean what they say.
  What only happened to work no longer does: 2 for a switch that is on, false
  for a folder left blank, an empty list for no rules.
- What is none of these gives way to the setting's default, and is kept in
  AppConfig.wrong for the window to name (MainWindow._tell_settings).
- No job that zips, deletes or archives runs on a default that stands in
  (AppConfig.usable). Its switch may be right and on beside an age or a size
  that is not: "5 GB" for the archive's size would have had the log archived at
  the default 1 GB and deleted, and "104 weeks" the splits of the second year
  put in the Recycle Bin. Up to 0.85.1 both raised, which left the job out as
  well (found by the review of PR #629). For the same reason what these jobs go
  by is a whole number (WHOLE_FROM), and an empty text is none: "1.5" weeks, read
  as a number and cut to 1, had a split of eight days deleted, and the default
  stood in for an age of 0. Nor is one with a dot, though it be whole: much of
  Europe writes five thousand as 5.000, which JSON takes for 5, and the log
  would be archived at 5 MB.
- The file keeps what was typed. The app saves as it closes, so without that a
  list of twenty rules would be gone with the first start that could not read
  it. The value goes when its setting is given another one, by a Save in
  Settings for all of them.
- What the app keeps for itself (OWN) falls back without a word: nobody typed
  it, and there is no place to put it right. But for the log's size at its last
  archive (MARKER), which a job goes by: at 0, all of the log is new since.

A file that is no settings file. One comma too many, or a file cut short, and
up to 0.85.1 every setting was at its default without a word, and the close
wrote the defaults over the file: the log's path, the rules and the folders
were gone. Now it is kept beside itself, as config.json.bad-<time>, before
anything is written, and the window says so (AppConfig.unread, or .noted when
it was damaged as the app ran). A file with the byte order mark that Notepad
can put in front is a settings file.

A file that another program holds (a sync, a virus scanner) is tried again for
a second. If that does not help, the app runs on the defaults, says so, and has
nothing to write over the file with: see the next point. So it does with a
damaged file that somebody has put right by the time Settings is opened
(look_again). In all of these every setting is a default that stands in, so no
job runs by itself (AppConfig.usable).

A save. The app used to write all it had read at its start, with its own
changes in it, over whatever the file had become since. So of two copies of the
app the last to close won, and a file corrected by hand while the app ran went
back to what it was. Now a save reads the file first. Each setting that is
another there than when this copy last read or wrote it, or is there no more,
is somebody else's choice, and stays so, unless this copy has changed the same
one since. The rules and their version are one choice: a text saved under
another version is given rules by the next start, or not given them.

This copy goes on with the values it has: its engine and its pages were made
with them, and the next start reads the others. So a value of the wrong kind
that is put right in the file while the app runs still has a default standing
in for it here (AppConfig.wrong), and its jobs wait until the next start or a
Save in Settings. Taken for right at once, "104 weeks" corrected to 104 had the
splits deleted at 52 (found by the review of PR #632).

What two have chosen can meet in a job that neither chose. One copy has deleting
switched on for the folder it shows, which Settings asks about, and the other,
which shows it off, is given another folder and asks nothing: the next start
would have deleted the splits there. A file held at the start does the same with
one copy. So a save leaves such a switch on only beside a log, a folder, an age
and a size that this copy, or the file, has it on for (SWITCHES). If not, it is
switched off in the file and here (found by the second review of PR #632).

Two saves in the same few milliseconds can still cross: of four copies made to
save every 30 ms, one lost its last choice. People at two windows do not get
there, so there is no lock over the copies.

What a save had to do to the file is said (AppConfig.noted), and by the next
start as well: most are found by the save that closes the app, with nobody left
to read it. It goes to the next start in the file itself (NOTE), where every
copy leaves it until a start has read it, or a Save in Settings has answered it.

A save that fails (a full disk, a file held or read-only) was silent. It is
now tried three times, from the reading on, since an editor that held the file
may have written it. It says so for as long as it lasts (AppConfig.unsaved), and
is tried again by the window every half minute (MainWindow._watch_settings).
The new text is on the disk before it takes the old file's place, so a crash or
a power cut leaves the one or the other, not a file cut short.
"""

import contextlib
import json
import os
import threading
import time
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any, Optional

import platformdirs

from effect_rules import DEFAULT_RULES, UPTIME_LINE_RULES, lines_to_add, upgrade_rules_text

APP_NAME = "esolog-tail"

# The rules text's layout: 1 held the user's additions to a line whose
# group buffs and taunt were built in; 2 has those as rules too; 3 gives
# them ``expected`` words and Touch of Z'en the ``dots`` measure; 4 takes
# Powerful Assault's ``expected`` off again (issue #48); 5 comments out the
# default Crux line (issue #80); 6 adds the Major Breach and Elemental
# Catalyst defaults to a text without them (issue #243); 7 has the
# default Major Brittle line follow the debuff's own id (issue #421); 8 has a
# rule for every row of the timeline, in the new default order where nobody
# had edited the rules (issue #423); 9 has the Powerful Assault and Major
# Slayer lines measure how much of the group had the buff (issue #652)
TRACKING_VERSION = 9

DEFAULTS = {
    "log_path": None,           # None -> auto-detect
    "split": {
        "enabled": False,
        "dir": None,            # None -> log file's directory
        # Zip splits older than this many weeks (split_retention, issue #86)
        "zip_enabled": False,
        "zip_after_weeks": 4,
        # Move splits older than this to the Recycle Bin (issue #87); more
        # than zip_after_weeks while zipping is on
        "delete_enabled": False,
        "delete_after_weeks": 52,
    },
    "archive": {
        "size_threshold_mb": 1024,   # ~5 veteran trials (100-300 MB each)
        "dir": None,                 # None -> log file's directory
        "delete_original": False,    # opt-in
        "size_at_last_archive": 0,   # re-trigger marker
    },
    "history": {
        "load_recent_mb": 0,    # 0 -> attach at end; N -> parse trailing N MB
        # The status bar's one hint that the fight history (fight_index,
        # issue #170) can be built from the split logs has been shown
        "backfill_offered": False,
    },
    "tracking": {
        "rules": DEFAULT_RULES,  # tracked effects, one rule per line (effect_rules)
        "version": TRACKING_VERSION,
    },
    "update": {
        "check_enabled": True,   # check GitHub releases at startup
        "skip_version": None,    # releases the user chose to skip (update_check.add_skipped)
        "channel": "stable",     # "stable" or "beta" (issue #134; update_check.CHANNELS)
    },
    # The build window's Penetration and Critical damage sections (pen_crit):
    # Champion Point stars the log cannot show, assumed or not, and the
    # target's resistance ("auto": 18,200 in dungeons, trials and arenas,
    # 9,100 overland; or a number)
    "pen_crit": {
        "piercing": True,
        "fighting_finesse": True,       # in solo and small-group fights, never in a large group
        "backstabber": False,
        "force_of_nature": False,
        "force_of_nature_per_effect": 660,
        "cap": "auto",
    },
    # The Hide names switch (gui/name_mask): every player's handle and
    # character name but the logging player's hidden, for screenshots
    "privacy": {
        "hide_names": False,
    },
    # The trial completion banner grabbed from the screen after END_TRIAL
    # (banner_capture, issue #167), Windows only: off until switched on
    # (Chris, 2026-11-01); the folder, None -> <log folder>\Banners
    "banner": {
        "enabled": False,
        "dir": None,
    },
    # A companion has its own row under its owner (companions.py); this
    # also counts its damage and healing as the owner's (off: Combat
    # Metrics never does)
    "companions": {
        "accrue_to_owner": False,
    },
    # The death recap window: seconds of damage and healing kept before
    # each death (death_recap, issues #95 and #133), 1 to 10; 3 for a new
    # install, while a stored 5 from an older version is kept
    "death_recap": {
        "window_s": 3,
    },
    # The app-wide text size, a percentage of the system font (gui.text_size,
    # issue #77): 80 to 200, set in Settings or with Ctrl+=, Ctrl+- and Ctrl+0
    "display": {
        "text_scale": 100,
        # The DPS graph's colour-blind colours and strokes (gui.dps_graph)
        "colorblind_graph": False,
        # The taunt ring stays still rather than pulsing (gui.fight_view)
        "reduce_motion": False,
        # A trial's or an arena's art on its header in the fight list and
        # on the Instance tab (gui.instance_art, issue #249), and a run's score
        # banner under its result in the list (gui.banner_thumb, issue #357)
        "instance_art": True,
        # The players' own icons from the LibCustomIcons addon, when it is
        # installed, and whether the moving ones move (gui.player_icons,
        # issue #384)
        "player_icons": True,
        "animate_player_icons": True,
    },
    # The buff timeline beside the DPS graph (gui.dps_graph, issue #599):
    # "off", "above" or "below" the chart, and the rows the reader ticked or
    # unticked there, by the rule's name, where that is not the default
    "graph": {
        "timeline": "off",
        "rows": {},
    },
    # The game's AddOns folder (addon_folder), None -> found beside the log
    # or in Documents
    "addons": {
        "dir": None,
    },
    "window": {
        "geometry": None,        # base64 QMainWindow.saveGeometry(), set on close
        "splitter": None,        # base64 QSplitter.saveState() of the main split
    },
    # The positions window's ticked units (gui.positions_ticks, issue #302):
    # the names of the players and of the bosses and adds the reader
    # follows, each in the order ticked, saved at every tick. Whether its
    # Show menu's Map is on (gui.positions_map, issue #417). And the size of
    # the players' icons on its picture, a percentage, one of
    # gui.positions_canvas.ICON_SIZES (issue #465). And whether its Show
    # menu's Isometric view is on (gui.positions_tilt). And which raid
    # addons' markers its Show menu's Markers draws, by the addon
    # (addon_markers.SOURCES), all off in a new install (issue #532)
    "positions": {
        "ticked": {"players": [], "enemies": []},
        "map_outline": True,
        "icon_size": 100,
        "isometric": False,
        "markers": {"elms": False, "m0r": False, "breadcrumbs": False, "crutch": False},
    },
}


# The sections and settings the app writes for itself and Settings has no row
# for: where windows were, what was ticked, a log's size at its last archive
MARKER = "archive.size_at_last_archive"
OWN = ("window", "positions", "graph", "history", "tracking.version", "update.skip_version", MARKER)
# The rules' text and the layout it is in (TRACKING_VERSION): read, kept and
# written as one
RULES, VERSION = "tracking.rules", "tracking.version"
# The switches of the jobs that zip and delete: each with the job in words, and
# what else it goes by, which is what the player agreed to with the switch
SWITCHES = {
    "split.zip_enabled": ("Zipping old split logs", "log_path", "split.dir", "split.zip_after_weeks"),
    "split.delete_enabled": ("Deleting old split logs", "log_path", "split.dir", "split.delete_after_weeks"),
    "archive.delete_original": ("Deleting Encounter.log once it is archived", "log_path", "archive.dir",
                                "archive.size_threshold_mb"),
}
# Where the file has what the next start is to say, a list of sentences: no setting
NOTE = "for_the_next_start"
# What a setting is that the file does not have, as null is one that it has
GONE = object()
# The largest number a setting can have: Qt's spin boxes hold 32 bits, and
# setValue raises past that. Not for OWN's, one of which is a size in bytes
LARGEST = 2 ** 31 - 1
# What a switch may be in words, in a setting that a player can type
SWITCH_WORDS = {"true": True, "yes": True, "on": True, "1": True,
                "false": False, "no": False, "off": False, "0": False}
# What the jobs that zip, delete and archive go by, each with the least it can be.
# A whole number with no dot in it: their readers cut a part of one off, and
# 5.000 may be five thousand, so a job would come early
WHOLE_FROM = {"split.zip_after_weeks": 1, "split.delete_after_weeks": 1, "archive.size_threshold_mb": 0}
# Settings that only a hand edit puts in the file, each with a value of its
# kind: checked as the others are, and not written for those who have none
BY_HAND = {"update.check_interval_min": 15}
# AppConfig.unread for a file that is there and could not be opened, and for a
# damaged one that somebody has put right since: true until the next start,
# whatever is saved
HELD = ("config.json could not be opened, so the default settings are used. It is left as it "
        "is: start the app again to use it")
MENDED = ("config.json was damaged as the app started, so the default settings are used. It has been "
          "changed since: start the app again to use it")
LEFT_ALONE = (HELD, MENDED)


def default_config_path() -> Path:
    return Path(platformdirs.user_config_dir(APP_NAME, appauthor=False)) / "config.json"


def _within(key: str, section: str) -> bool:
    """Whether the dotted *key* is *section* or is in it."""
    return key == section or key.startswith(section + ".")


def _overlap(one: str, other: str) -> bool:
    """Whether one dotted key is the other's or in it, or the other in it."""
    return _within(one, other) or _within(other, one)


def _end(held: dict[str, Any], dotted_key: str) -> None:
    """Drop from *held* what is held for *dotted_key*, for a section it is in
    or for a setting in it."""
    for key in [key for key in held if _overlap(key, dotted_key)]:
        del held[key]


def _at(data: Any, dotted_key: str) -> Any:
    """The value at *dotted_key*, GONE where there is none."""
    for part in dotted_key.split("."):
        data = data.get(part, GONE) if isinstance(data, dict) else GONE
    return data


def _same(one: Any, other: Any) -> bool:
    """Whether two values are the same in the file, where true is not 1 and
    not a number is itself."""
    if one is GONE or other is GONE:
        return one is other
    return json.dumps(one, sort_keys=True) == json.dumps(other, sort_keys=True)


def _settings(data: dict, base: dict, above: str = "") -> Iterator[tuple[str, Any]]:
    """Each setting of *data* by its dotted key: what the sections of *base*
    (DEFAULTS) hold, down to a value or to a dict that is free, as
    graph.rows is."""
    for name, value in data.items():
        inner = base.get(name)
        if isinstance(value, dict) and inner and isinstance(inner, dict):
            yield from _settings(value, inner, f"{above}{name}.")
        elif "." not in name:  # a dotted key could not say which it is
            yield above + name, value


def _patiently(call, tries: int, pause_s: float) -> Any:
    """What *call* returns. Another program may have the file open for a
    moment, so an OSError is tried again, but not a file that is not there."""
    while True:
        try:
            return call()
        except FileNotFoundError:
            raise
        except OSError:
            tries -= 1
            if tries <= 0:
                raise
            time.sleep(pause_s)


def _parsed(raw: bytes) -> dict:
    """The settings in a file's bytes; ValueError for no settings file."""
    stored = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(stored, dict):
        raise ValueError("no settings")  # noqa: TRY004 - one error for every such file
    return stored


def _notes(stored: dict) -> list[str]:
    """What the file has for the next start to say (NOTE)."""
    notes = stored.get(NOTE)
    return [text for text in notes if isinstance(text, str)] if isinstance(notes, list) else []


def _put(data: dict, dotted_key: str, value: Any) -> None:
    """Give *data* a value at *dotted_key*, or take it out for GONE."""
    *above, last = dotted_key.split(".")
    for part in above:
        data = data.setdefault(part, {})
    if value is GONE:
        data.pop(last, None)
    else:
        data[last] = value


def _is_own(key: str) -> bool:
    """Whether the setting or section *key* is one the app writes for itself."""
    return any(_within(key, kept) for kept in OWN)


def _as_kind(value: Any, default: Any, own: bool) -> Any:
    """A stored *value* as a setting whose default is *default* takes it;
    TypeError, ValueError or OverflowError for one of the wrong kind (see the
    module's docstring). One of the app's *own* has no words for a switch and
    no largest number."""
    if value is None or (value == "" and default is not None and not isinstance(default, str)):
        return None  # left out: every reader has its own word for null, not all for ""
    if isinstance(default, bool):
        if isinstance(value, str):
            value = None if own else SWITCH_WORDS.get(value.strip().lower())
        if value not in (True, False):  # 1 and 0 are equal to them
            raise ValueError("no switch")
        return value  # a 1 stays one: the raid addons' markers are on for true alone
    if isinstance(default, int):
        if isinstance(value, str):
            value = int(value)  # as most readers did, so "5.000" is not 5
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not (
                0 <= value <= (float("inf") if own else LARGEST)):
            raise ValueError("no number")  # not a number is in no range
        return int(value) if value == int(value) else value
    if not isinstance(value, list if isinstance(default, list) else str):
        raise TypeError("no text, or no list")
    return value


def _taken(key: str, value: Any, default: Any, own: bool) -> Any:
    """_as_kind for the setting *key*, of which some are whole numbers."""
    kept = _as_kind(value, default, own)
    if key in WHOLE_FROM and value is not None and (
            value == "" or isinstance(value, float) or kept < WHOLE_FROM[key]):
        raise ValueError("no whole number, or too small")
    return kept


def _read(dotted_key: str, value: Any) -> Any:
    """A setting's *value* as its readers take it, in one form of each, or as
    it is when they cannot: 1 is a switch that is on, "60" is 60, and null is a
    switch that is off, no rules, or else the default, which GONE is for all."""
    default = _at(DEFAULTS, dotted_key)
    if value is GONE:
        return default
    try:
        value = _taken(dotted_key, value, default, False)
    except (TypeError, ValueError, OverflowError):
        return value
    if isinstance(default, bool):
        return bool(value)
    return ("" if dotted_key == RULES else default) if value is None or value == "" else value


def _laid_over(base: dict, stored: dict, wrong: dict, above: str = "") -> dict:
    """The defaults *base* with the *stored* values over them. One of the
    wrong kind leaves the default standing and goes into *wrong* by its
    dotted key, unless it is one of OWN and not MARKER. A key *base* does not have, from a
    newer version, is kept as it is, but for those of BY_HAND."""
    out = deepcopy(base)
    for name, value in stored.items():
        key = above + name
        if name not in base and key not in BY_HAND:
            out[name] = value
            continue
        default, own = base[name] if name in base else BY_HAND[key], _is_own(key)
        if isinstance(default, dict):
            if isinstance(value, dict):
                out[name] = _laid_over(default, value, wrong, key + ".")
            elif value is not None and not own:
                wrong[key] = value
            continue
        if key == "pen_crit.cap" and value != default:
            default = 0  # "auto", or a number
        try:
            out[name] = _taken(key, value, default, own)
        except (TypeError, ValueError, OverflowError):
            if not own or key == MARKER:
                wrong[key] = value
    return out


class AppConfig:
    """Dotted-key access over a JSON config file merged with DEFAULTS.

    What went wrong with the file, for the window to say (the module's
    docstring has the reasoning):

    - ``wrong``: what it had of the wrong kind as it was read, by dotted key, a
      whole section as well as a setting: those a default stands in for here
    - ``unread``: why nothing of it was used, in a sentence's words, or ""
    - ``noted``: what saves of this run, and of those before that nobody has
      read, had to do to it: a damaged file written anew, a job switched off
      (SWITCHES), each a sentence
    - ``unsaved``: why the last save failed, or ""

    The window and the engine's thread both change and save it, one at a time
    (_lock)."""

    def __init__(self, path: Optional[Path] = None):
        self._start(Path(path) if path else default_config_path())
        self.reload()

    def _start(self, path: Path) -> None:
        self.path = path
        self.data = deepcopy(DEFAULTS)
        self.wrong: dict[str, Any] = {}
        self.unread = ""
        self.noted: list[str] = []
        self.unsaved = ""
        self._told: set[str] = set()  # what a start has said, or a Save in Settings answered
        self._damaged: bytes | None = None  # the file as it was read, when it was that
        self._seen: dict = {}      # the file as this copy last read or wrote it
        self._typed: dict[str, Any] = {}  # those of ``wrong`` that a save writes back
        self._changed: set[str] = set()  # what was given a new value since
        self._others: dict[str, Any] = {}  # what somebody else changed in it, or GONE
        self._lock = threading.RLock()

    def reload(self) -> None:
        """Read the file over DEFAULTS. A rules text saved before the uptime
        line's group buffs and taunt became rules (tracking.version absent,
        0.8.0 and earlier) kept only the user's own additions, so the line
        would lose those items on upgrade: the missing ones are put in
        front of it, by name, so a rule the user had already written under
        the same name stays theirs. A text saved before version 3 then has
        the default rules that are expected given their ``expected`` words
        and Touch of Z'en's ``stacks`` turned into ``dots``, by name (upgrade_rules_text:
        a renamed or already-flagged line is left alone), so a trial fight
        still shows a missing group buff at 0% after the upgrade. A text
        saved before version 4 has the ``expected large`` that version 3
        put on its Powerful Assault line taken off again (issue #48: the
        one default no longer expected). A text saved before version 5 has
        the default Crux line commented out (issue #80). A text saved
        before version 6 is given the Major Breach (issue #243) and
        Elemental Catalyst (issue #53) defaults it has no rule of, since a
        new default otherwise reaches fresh installs alone. A text saved
        before version 7 has a Major Brittle line that names 263825 alone
        follow the debuff's own id, 145977, instead (issue #421). A text
        saved before version 8 is given the Major Berserk and Major
        Vulnerability rules, whose rows were built in, or the new defaults
        whole if nobody had edited it (issue #423). A text saved before
        version 9 has its Powerful Assault and Major Slayer lines measure
        ``each``, how much of the group had the buff (issue #652). Nothing is
        written back; the version is saved with the next Save, and every
        step is harmless to repeat.

        The timeline strip's old switch (experimental.buff_timeline, until
        issue #25 made the strip the only view of the rules) is dropped
        here, so the next Save leaves it out of the file.
        """
        self.unread = ""
        try:
            raw = _patiently(self.path.read_bytes, 10, 0.1)
            stored = _parsed(raw)
        except FileNotFoundError:
            return  # a first start
        except OSError:
            self.unread = HELD
            return
        except ValueError:
            self._damaged = raw
            self.unread = self._not_used(self._keep_aside(raw))
            return
        self._seen = deepcopy(stored)
        self.noted = _notes(stored)
        self._told = set(self.noted)
        self.wrong, self._changed, self._others = {}, set(), {}
        self.data = _laid_over(DEFAULTS, stored, self.wrong)
        self._typed = dict(self.wrong)
        experimental = self.data.get("experimental")
        if isinstance(experimental, dict):
            experimental.pop("buff_timeline", None)
            if not experimental:
                del self.data["experimental"]
        tracking = stored.get("tracking")
        if not (isinstance(tracking, dict) and isinstance(tracking.get("rules"), str)):
            return
        if "version" not in tracking:
            missing = lines_to_add(UPTIME_LINE_RULES.splitlines(), tracking["rules"])
            if missing:
                self.data["tracking"]["rules"] = ("\n".join(missing) + "\n"
                                                  + tracking["rules"])
        version = tracking.get("version", 0)
        if not isinstance(version, int):
            version = 0
        if version < TRACKING_VERSION:
            self.data["tracking"]["rules"] = upgrade_rules_text(self.data["tracking"]["rules"], version)
        self.data["tracking"]["version"] = TRACKING_VERSION

    @staticmethod
    def _not_used(kept: str | None) -> str:
        """What there is to say of a damaged file that this copy has nothing
        of, by the name it is *kept* under."""
        return ("config.json was damaged, so the default settings are used"
                + (f". It is kept as {kept}, beside it" if kept else ""))

    def look_again(self) -> None:
        """Before Settings opens: a file that was damaged at the start and has
        been put right by hand since is one that this copy has not used, and a
        Save there is not to put the defaults over it."""
        with self._lock:
            if self.unread and self.unread not in LEFT_ALONE:
                with contextlib.suppress(OSError, ValueError):  # gone, held, or damaged still
                    if not _same(_parsed(self.path.read_bytes()), self._seen):
                        self.unread = MENDED

    def _keep_aside(self, raw: bytes) -> str | None:
        """The name of a copy of the file's bytes *raw* beside it, "" for
        nothing worth one (a crash can leave a file empty, or all zeros), or
        None when none could be made. The same bytes are kept once: the app
        may be ended before its first save, and start on them again."""
        if not raw.strip(b"\0 \r\n\t"):
            return ""
        copy = self.path.with_name(f"{self.path.name}.bad-{time.strftime('%y%m%d%H%M%S')}")
        for earlier in self.path.parent.glob(f"{self.path.name}.bad-*"):
            with contextlib.suppress(OSError):  # one that cannot be read is no reason to keep none
                if earlier.read_bytes() == raw:
                    return earlier.name
        try:
            file = open(copy, "xb")  # noqa: SIM115 - what is there already is not to be deleted below
        except OSError:
            return None  # such as two in one second: the next save has another name
        try:
            with file:
                file.write(raw)
        except OSError:
            with contextlib.suppress(OSError):
                copy.unlink()  # cut short by a full disk
            return None
        return copy.name

    def _on_disk(self, last: bool) -> tuple[dict, str]:
        """The file as it is now, for a save to go over; as this copy knows
        it when it is gone, or is no settings file and has been kept aside,
        with what the window has to say of that. OSError when it cannot be
        read or kept, and so not written over, or while it is damaged and
        this is not the *last* try: an editor may be writing it."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return self._seen, ""
        try:
            return _parsed(raw), ""
        except ValueError:
            if not last:
                raise OSError("config.json is damaged") from None
        kept = self._keep_aside(raw)
        if kept is None:
            raise OSError("no copy of the damaged file could be made")
        if self.unread and not self._seen:
            return self._seen, self._not_used(kept)
        if raw == self._damaged:
            return self._seen, ""  # as it was at the start, and a Save in Settings has answered that
        return self._seen, ("config.json was damaged while the app ran, and is written anew as the app last "
                            "knew it" + (f". What was in it is kept as {kept}, beside it" if kept else ""))

    def _merged(self, now: dict) -> tuple[dict, dict[str, Any], dict[str, Any], dict[str, str]]:
        """What a save writes over the file *now*: this copy's settings, but
        for those somebody else has changed in it, and each wrong value as it
        was typed (see the module's docstring). With it the typed values and
        the others' that it holds, this copy's own once it is written, and what
        the window has to say of a job that was switched off."""
        typed, others = dict(self._typed), dict(self._others)
        if not _same(now, self._seen):
            for key in list(typed):
                if not _same(_at(now, key), _at(self._seen, key)):
                    del typed[key]  # put right, or taken out, by hand
            theirs = dict(_settings(now, DEFAULTS))
            theirs.update({key: GONE for key, _value in _settings(self._seen, DEFAULTS)
                           if not any(_overlap(key, there) for there in theirs)})
            for key, value in theirs.items():
                if key == VERSION or all(_same(_at(now, one), _at(self._seen, one))
                                         for one in ((RULES, VERSION) if key == RULES else (key,))):
                    continue
                # What the app notes for itself is no choice of all it is in
                if any(_within(key, mine) or (_within(mine, key) and not _is_own(mine)) for mine in self._changed):
                    continue
                _end(others, key)
                others[key] = value
                if key == RULES:
                    others[VERSION] = _at(now, VERSION)
        data = deepcopy(self.data)
        for key, value in (*typed.items(), *others.items()):
            _put(data, key, value if value is GONE else deepcopy(value))
        return data, typed, others, self._switched_off(data, now, others)

    def _switched_off(self, data: dict, now: dict, others: dict[str, Any]) -> dict[str, str]:
        """Switch off in *data* each job of SWITCHES that is on there beside
        something that neither this copy nor the file *now* has it on for. What
        there is to say of each, by the switch."""
        def has(settings, key):
            return _read(key, _at(settings, key))

        said = {}
        for switch, (job, *goes_by) in SWITCHES.items():
            agreed = any(all(_same(has(data, key), has(one, key)) for key in (switch, *goes_by))
                         for one in (self.data, now))
            if has(data, switch) is True and not agreed:
                _put(data, switch, False)
                others.pop(switch, None)  # it is off here too, once that is written
                said[switch] = (f"{job} is switched off now, in this window and in config.json, which had "
                                "different settings for it. After a new start of the app, switch it on again in "
                                "Settings if you want it")
        return said

    def _write(self, last: bool) -> None:
        """One try of a save. What it found is this copy's once it is on the
        disk, and not when it failed: the next one looks again."""
        now, replaced = self._on_disk(last)
        afresh = replaced and not self._seen  # over a file that this copy has nothing of
        data, typed, others, off = self._merged(now)
        new = [*off.values(), *([replaced] if replaced else [])]
        # With what an earlier save, or another copy's, has there to be said; it
        # is no setting, so what _merged has of it is of no account
        data[NOTE] = [*(note for note in _notes(now) if note not in self._told and note not in new), *new]
        if not data[NOTE]:
            del data[NOTE]
        text = json.dumps(data, indent=2)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            tmp.replace(self.path)
        except OSError:
            with contextlib.suppress(OSError):
                tmp.unlink()
            raise
        self._seen, self._typed, self._others, self._changed = json.loads(text), typed, others, set()
        for switch in off:
            _put(self.data, switch, False)
        self._told.difference_update(new)
        if afresh and self.unread:
            self.unread = new.pop()  # said here as that
        self.noted = [*(note for note in self.noted if note not in new), *new]

    def save(self) -> bool:
        """Write the settings; whether that worked (``unsaved`` has why not)."""
        with self._lock:
            for left in (2, 1, 0):
                try:
                    self._write(last=not left)
                except OSError as problem:
                    self.unsaved = problem.strerror or str(problem)
                    if left:
                        time.sleep(0.05)
                else:
                    self.unsaved = ""
                    break
            return not self.unsaved

    def confirmed(self) -> None:
        """The player has gone through Settings and saved: that is their word
        on every setting, so on those Settings has no row for on this platform
        as well, and on a file that was no settings file. What to say of a
        file that could not be opened stays true until the next start."""
        with self._lock:
            self.wrong.clear()
            self._typed.clear()
            self._told.update(self.noted, [self.unread])
            self.noted = []
            if self.unread not in LEFT_ALONE:
                self.unread = ""

    def get(self, dotted_key: str, default: Any = None) -> Any:
        node = self.data
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def usable(self, *keys: str) -> bool:
        """Whether the file could be used and has nothing of the wrong kind for
        any of *keys*, settings or whole sections: what a job that deletes or
        archives asks before it goes by them (see the module's docstring)."""
        return not self.unread and not any(
            _within(wrong, key) or _within(key, wrong) for wrong in list(self.wrong) for key in keys)

    def stand_ins(self) -> str:
        """What Settings has to say of its rows when some of them show a
        default in the place of what the file has, or "". A Save replaces
        those, also one made for another row, and may start a job again that
        waited for them."""
        if self.unread in LEFT_ALONE:
            return ("config.json could not be used as the app started, so the settings here are the defaults "
                    "and what you have chosen since. Save changes only the ones you change here.")
        if self.unread:
            return "config.json was damaged, so every setting here is the default. Save keeps them as they are here."
        if self.wrong:
            return (f"config.json has an unusable value for {', '.join(sorted(self.wrong))}. The default is "
                    "shown here instead, and Save puts it in the file.")
        return ""

    def snapshot(self) -> "AppConfig":
        """A copy of the settings as they are now, for work on another
        thread (a review, issue #107) while Settings may change these; it
        is read, never saved."""
        copy = object.__new__(AppConfig)
        copy._start(self.path)
        with self._lock:
            copy.data = deepcopy(self.data)
            copy.wrong = dict(self.wrong)
            copy.unread = self.unread
        return copy

    def set(self, dotted_key: str, value: Any) -> None:
        """Give a setting a new value, which ends a wrong one of its own or of
        the section it is in. What the app notes for itself (OWN) ends no
        section it is in: the log's size at an archive would have the defaults
        saved over a whole section that was typed the wrong way.

        The value it has already is no change, in whatever form (_read):
        Settings gives every setting its value at each Save, and that must not
        undo what another copy of the app has chosen. But it is one where a default stands in for the
        file's, as Settings says that a Save puts the default there."""
        def end(held):
            if _is_own(dotted_key):
                for key in [key for key in held if _within(key, dotted_key)]:
                    del held[key]
            else:
                _end(held, dotted_key)

        with self._lock:
            stands_in = self.unread not in ("", *LEFT_ALONE) or any(_overlap(dotted_key, key) for key in self.wrong)
            end(self.wrong)
            end(self._typed)
            same = _same(_read(dotted_key, self.get(dotted_key)), _read(dotted_key, value))
            if dotted_key != VERSION and (stands_in or not same):
                self._changed.add(dotted_key)
                end(self._others)
                if _within(RULES, dotted_key):
                    self._others.pop(VERSION, None)
            _put(self.data, dotted_key, value)

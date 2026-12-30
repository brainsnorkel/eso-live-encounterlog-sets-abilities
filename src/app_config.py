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
  AppConfig.wrong for the window to name (MainWindow._tell_wrong_settings).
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
"""

import json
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
# had edited the rules (issue #423)
TRACKING_VERSION = 8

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


def default_config_path() -> Path:
    return Path(platformdirs.user_config_dir(APP_NAME, appauthor=False)) / "config.json"


def _within(key: str, section: str) -> bool:
    """Whether the dotted *key* is *section* or is in it."""
    return key == section or key.startswith(section + ".")


def _put(data: dict, dotted_key: str, value: Any) -> None:
    *above, last = dotted_key.split(".")
    for part in above:
        data = data.setdefault(part, {})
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
            kept = _as_kind(value, default, own)
            if key in WHOLE_FROM and value is not None and (
                    value == "" or isinstance(value, float) or kept < WHOLE_FROM[key]):
                raise ValueError("no whole number, or too small")
            out[name] = kept
        except (TypeError, ValueError, OverflowError):
            if not own or key == MARKER:
                wrong[key] = value
    return out


class AppConfig:
    """Dotted-key access over a JSON config file merged with DEFAULTS.

    ``wrong`` holds what the file has of the wrong kind, by dotted key, a
    whole section as well as a setting (see the module's docstring)."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else default_config_path()
        self.data = deepcopy(DEFAULTS)
        self.wrong: dict[str, Any] = {}
        self.reload()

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
        whole if nobody had edited it (issue #423). Nothing is written back; the version is saved with the next Save, and every
        step is harmless to repeat.

        The timeline strip's old switch (experimental.buff_timeline, until
        issue #25 made the strip the only view of the rules) is dropped
        here, so the next Save leaves it out of the file.
        """
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(stored, dict):
            return
        self.wrong = {}
        self.data = _laid_over(DEFAULTS, stored, self.wrong)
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

    def save(self) -> None:
        """Write the settings, each wrong value as it was typed."""
        data = deepcopy(self.data)
        for key, value in list(self.wrong.items()):
            _put(data, key, value)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def get(self, dotted_key: str, default: Any = None) -> Any:
        node = self.data
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def usable(self, *keys: str) -> bool:
        """Whether the file has nothing of the wrong kind for any of *keys*,
        settings or whole sections: what a job that deletes or archives asks
        before it goes by them (see the module's docstring)."""
        return not any(_within(wrong, key) or _within(key, wrong) for wrong in list(self.wrong) for key in keys)

    def snapshot(self) -> "AppConfig":
        """A copy of the settings as they are now, for work on another
        thread (a review, issue #107) while Settings may change these; it
        is read, never saved."""
        copy = object.__new__(AppConfig)
        copy.path = self.path
        copy.data = deepcopy(self.data)
        copy.wrong = dict(self.wrong)
        return copy

    def set(self, dotted_key: str, value: Any) -> None:
        """Give a setting a new value, which ends a wrong one of its own or of
        the section it is in. What the app notes for itself (OWN) ends its own
        alone: the log's size at an archive would have the defaults saved over a
        whole section that was typed the wrong way."""
        _put(self.data, dotted_key, value)
        if _is_own(dotted_key):
            self.wrong.pop(dotted_key, None)
            return
        for key in list(self.wrong):
            if _within(dotted_key, key):
                self.wrong.pop(key, None)

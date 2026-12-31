#!/usr/bin/env python3
"""Capture the screenshots the user guide and README show, from the real app
drawn offscreen over a log file.

    python scripts/capture_screenshots.py --log path/to/split.log --hide-names --out some/folder

Look at every picture before copying it into docs/screencaps/, which the
repository publishes: --hide-names covers every player but the one who wrote
the log. Without it the script writes into no checkout of this repository,
its own or another, unless the log is the fixture, which names the maintainer
and made-up players (issue #637). The pictures of Settings and of a review show
made-up folders, since a real one can name the machine's user; the Instance
tab's shows the real --split-dir, so with one the fixture needs --hide-names
too, which leaves the file's name alone.

The log is read, never written: the run uses a scratch config of its own
(split files and archiving off, no update check), so the user's settings are
untouched. --split-dir turns split files on into a scratch folder that holds
a copy of the log, for the split log's line on the Instance tab. The default log is the two-fight fixture the tests use; a
veteran trial split log from the app's split folder makes the pictures the
guide expects (twelve players, a death, taunts). Output goes to
docs/screencaps/ (--out to change), overwriting the same file names each
time, so the pictures stay in step with the app:

    main-window.png                 detail view and timeline strip, a boss fight selected
    compact-view.png                Detail view off
    search.png                      a search in the fight
    fight-deaths.png                the fight's Deaths tab, every death of the fight
    instance.png                    the Instance tab: the instance the fight belongs to
    events-tab.png                  the Events tab: the fight's events in order, at its first death
    player-actions.png              the Events tab with Who on the player who wrote the log
    positions-window.png            the positions window at the fight's first death, paused,
                                    the tanks and the bosses ticked
    build-window.png                the top damage dealer's player window, on its Build tab
    build-pen-crit.png              the same window on its Pen and crit tab
    build-resources.png             the same window on its Resources tab
    build-issues.png                the (i) popup of a player's possible build issues
    update-button.png               the toolbar with the Update button and its ⓘ (a crafted release)
    update-notes.png                the ⓘ popup with that release's notes
    damage-window.png               the same window on its Damage done tab
    taken-window.png                the fight's tank's Damage taken tab
    healing-received.png            the same player's Healing received tab
    credited-dps.png                the same player's Credited DPS tab
    healing-done.png                the fight's top healer's Healing done tab
    dps-graph.png                   the DPS graph tab: the dps over time graph
    dps-graph-timeline.png          the same with the buff timeline above it
    fight-healing.png               the Healing tab: the group's healing and shields by player
    death-recap.png                 the Deaths tab, the fullest recap of the fight shown
    settings-general.png            the Settings dialog, one picture per page
    settings-fights.png
    settings-tracked-effects.png
    settings-history.png
    settings-display.png
    settings-files-and-splits.png
    examples-dialog.png             the example tracking rules picker
    review-mode.png                 a log opened for review

The README's first picture is drawn apart, from a boss's kill, always with
Hide names on, which leaves the handle of the player who wrote the log:

    python scripts/capture_screenshots.py --replay --log path/to/split.log --boss Nahviintaas --dark

    replay-isometric.png            the positions window in the isometric view, a fifth of the way
                                    into the fight, its picture two thirds of the window wide

The fight list's own pictures need no log and are drawn apart too, on Windows:

    python scripts/capture_screenshots.py --fight-list

    fight-list-light.png            made-up fights: a block past midnight, one fight selected
    fight-list-dark.png             the same in the dark theme
    fight-list-sticky-light.png     scrolled, the block's header pinned
    fight-list-push-light.png       and the next block's header pushing it off

They have the style of the installed app, which the offscreen platform does
not: it draws Fusion, whose rows are half as high and whose selection is
another, and Windows 11's style set on it comes out with blank tabs and
washed-out text (issue #252). So they are drawn on the real platform, kept
off the desktop by Qt.WA_DontShowOnScreen.

Needs PySide6 and, on Windows, the fonts under C:\\Windows\\Fonts (the
offscreen platform draws nothing without a font directory).
"""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "golden_fight.log"
PICTURES = ROOT / "docs" / "screencaps"
SIZE = (1400, 880)

# What the pictures show for folders of the machine they are taken on, whose
# real paths can hold its user's name (issue #637)
SHOWN_LOG = r"C:\Users\You\Documents\Elder Scrolls Online\live\Logs\Encounter.log"
SHOWN_SPLITS = r"D:\esologs\splits"
SHOWN_ADDON = ("Found LibCustomIcons, with icons for 1,000 players, in\n"
               r"C:\Users\You\Documents\Elder Scrolls Online\live\AddOns\LibCustomIcons")

# The fights of the fight list's own pictures, made up, block by block: boss
# or mob, how it ended (KILL, the health a wipe left the boss at, or TRASH),
# deaths, start, length, group DPS (a block's best pull some 2.5 times its
# weakest, as in real ones)
KILL, TRASH = "kill", "trash"
LISTED = (
    ("Sunspire", "1121", (
        ("Yolnahkriin", KILL, 1, "2026-10-21 23:31:08", 214.0, 398200.0),
        ("Frost Atronach", TRASH, 0, "2026-10-21 23:38:20", 38.0, 611400.0),
        ("Lokkestiiz", 41, 12, "2026-10-21 23:42:37", 168.0, 271900.0),
        ("Lokkestiiz", KILL, 0, "2026-10-21 23:49:52", 237.0, 512600.0),
        ("Flame Atronach", TRASH, 2, "2026-10-21 23:58:03", 52.0, 587900.0),
        ("Nahviintaas", 63, 14, "2026-10-22 00:03:27", 141.0, 205300.0),
        ("Nahviintaas", KILL, 3, "2026-10-22 00:09:40", 402.0, 389700.0))),
    ("Cloudrest", "1051", (
        ("Shade of Galenwe", KILL, 0, "2026-10-23 20:14:05", 96.0, 533100.0),
        ("Shade of Relequen", KILL, 1, "2026-10-23 20:19:31", 102.0, 420800.0),
        ("Z'Maja", 28, 12, "2026-10-23 20:27:16", 318.0, 236500.0),
        ("Z'Maja", KILL, 2, "2026-10-23 20:36:02", 371.0, 344400.0))),
)


def listed_fights():
    from fight_history import FightHistoryEntry
    fights = []
    for zone, zone_id, pulls in LISTED:
        for boss, ended, deaths, stamp, duration, dps in pulls:
            entry = FightHistoryEntry()
            entry.boss_name, entry.zone_name, entry.zone_id = boss, zone, zone_id
            entry.difficulty, entry.is_vet = "VETERAN", True
            entry.timestamp, entry.duration_s, entry.group_dps = stamp, duration, dps
            entry.deaths = deaths
            if ended != TRASH:
                entry.pull = {"outcome": "kill" if ended == KILL else "wipe", "boss": boss,
                              "bosses": [boss], "health_left": 0.0 if ended == KILL else float(ended),
                              "zone": zone_id}
            if deaths > 2:
                entry.players = [{"build_issues": [{"title": "No food"}]}]
            fights.append(entry)
    return fights


def fight_list_pictures(out):
    """The fight list's own pictures, in the installed app's look (see the
    module)."""
    if sys.platform != "win32":
        sys.exit("--fight-list draws the look of the app on Windows, on Windows")
    os.environ.pop("QT_QPA_PLATFORM", None)
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    app.setFont(QFont("Segoe UI", 9))
    from gui.fight_list import FightList
    fights = listed_fights()

    def settle():
        for _ in range(20):
            app.processEvents()
            time.sleep(0.02)

    def scroll_to(listing, row, y):
        """*row*'s top to *y* in the list."""
        bar = listing.verticalScrollBar()
        bar.setValue(bar.value() + listing.visualItemRect(listing.item(row)).top() - y)

    def picture(name, height, selected, scroll=None):
        listing = FightList()
        listing.setAttribute(Qt.WA_DontShowOnScreen)
        listing.set_fights(fights)
        listing.resize(560, height)
        listing.show()
        settle()
        listing.select_entry(fights[selected])
        if scroll is not None:
            header = listing.visualItemRect(listing.item(0)).height()
            scroll(listing, header)
        settle()
        listing.grab().save(str(out / name))
        print(f"  {name}")
        listing.close()

    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    picture("fight-list-light.png", 480, 5)
    # The selected fight straight under its block's pinned header
    picture("fight-list-sticky-light.png", 180, 5, lambda listing, header:
            scroll_to(listing, listing.row_of(fights[5]), header))
    # The second block's header a third up the first one's
    picture("fight-list-push-light.png", 180, 7, lambda listing, header:
            scroll_to(listing, listing.row_of(fights[7]) - 1, header * 2 // 3))
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    settle()
    picture("fight-list-dark.png", 480, 5)


def names_in_repository(log, out, hidden, split_dir=""):
    """Why these pictures may not be written, '' when they may: a real
    log's players would stand by name in a folder of the repository, or the
    folder of the split logs, which can name the machine's user.

    A checkout is told by this script in it: the work is done in worktrees
    beside each other, so ROOT alone is not enough, and a .git is no mark,
    since a user's whole home folder can be a repository of its own."""
    out = out.resolve()
    if hidden or not any((folder / "scripts" / Path(__file__).name).exists()
                         for folder in (out, *out.parents)):
        return ""
    if log.resolve() != FIXTURE:
        shown = "the players of that log by name"
    elif split_dir:
        shown = "the whole path of --split-dir"
    else:
        return ""
    return (f"the pictures would show {shown}, in a folder of the repository: "
            "add --hide-names, or --out with a folder outside it")


def replay_picture(win, fight, pump, save):
    """replay-isometric.png: the positions window in the isometric view, for
    the README. A fifth of the way in, the group stands at the boss and the
    trails have their length. The tanks and the bosses are ticked, as in
    positions-window.png, and the tank with the most health is selected: the
    boss hits that one, so the lower table has rows. The picture gets two
    thirds of the width: the boss's room is what this one shows."""
    from gui.positions_canvas import MARK_BOSS, MARK_PLAYER
    from gui.positions_window import DEFAULT_SIZE

    locator = getattr(fight, "locator", None)
    if locator is None:
        sys.exit("that fight has no place in the log to read again: no picture")
    tanks = [p for p in fight.players if p.get("role") == "T"]
    tank = max(tanks, key=lambda p: p.get("h") or 0, default=None)
    win.show_moment(fight, locator.start_ms + int(fight.duration_s * 200),
                    str(tank["unit_id"]) if tank is not None else None)
    window = win._positions_window
    if window is None:
        sys.exit("no session start in this log: no picture")
    t0 = time.time()
    while time.time() - t0 < 60 and not window.has_states_for(locator):
        pump(0.2)
    if not window.has_states_for(locator):
        sys.exit("the fight's lines were not read in time: no picture")
    window.resize(*DEFAULT_SIZE)
    window.set_isometric(True)
    pump(0.5)
    window.splitter.setSizes([2 * DEFAULT_SIZE[0] // 3, DEFAULT_SIZE[0] // 3])
    for unit in window.model.units():
        if unit.mark == MARK_BOSS or (unit.mark == MARK_PLAYER and unit.role == "T"):
            window.set_ticked(unit.key, True)
    pump(1)
    print(f"showing {fight.boss_name} ({fight.duration_s:.0f}s)")
    save(window, "replay-isometric.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--log", default=str(FIXTURE),
                        help="encounter log or split file to show (read only)")
    parser.add_argument("--out", default=str(PICTURES),
                        help="folder for the PNG files")
    parser.add_argument("--boss", default="",
                        help="select the first fight whose boss name contains this (default: the longest fight)")
    parser.add_argument("--hide-names", action="store_true",
                        help="capture with the Hide names switch on: every player but the one "
                             "who wrote the log is pixelated (the guide's pictures are taken so)")
    parser.add_argument("--text-size", type=int, default=100,
                        help="the app's text size in percent, 80 to 200 (Settings → Display)")
    parser.add_argument("--colorblind-graph", action="store_true",
                        help="the DPS graph's colour-blind colours and strokes (Settings → Display)")
    parser.add_argument("--split-dir", default="",
                        help="split logs on, into this folder: the Instance tab lists the run's "
                             "split log when the folder holds a copy of the log. Never the real "
                             "split folder: attaching writes a session's missing split")
    parser.add_argument("--dark", action="store_true",
                        help="the dark theme (the Windows 11 style's dark palette, set by hand)")
    parser.add_argument("--fight-list", action="store_true",
                        help="only the fight list's own pictures, in both themes and the installed "
                             "app's look, over made-up fights (Windows; no log is read)")
    parser.add_argument("--replay", action="store_true",
                        help="only the README's picture of a fight's replay in the isometric view: "
                             "the longest kill of the log's last session, of --boss when given, "
                             "with every name hidden but the log's writer's")
    args = parser.parse_args()
    out = Path(args.out)
    # The fight list's fights are made up, and --replay hides the names itself
    refused = names_in_repository(Path(args.log), out,
                                  args.hide_names or args.fight_list or args.replay, args.split_dir)
    if refused:
        sys.exit(refused)
    out.mkdir(parents=True, exist_ok=True)
    if args.fight_list:
        fight_list_pictures(out)
        return
    log = Path(args.log).resolve()
    if not log.exists():
        sys.exit(f"no such log: {log}")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if sys.platform == "win32":
        os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
    sys.path.insert(0, str(ROOT / "src"))

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    app.setFont(QFont("Segoe UI", 9))
    if args.dark:
        # The offscreen platform ignores the colour scheme hint, so the
        # dark palette of Qt's Windows 11 style is set by hand
        from PySide6.QtGui import QColor, QPalette
        palette = QPalette()
        for role, value in ((QPalette.Window, "#1e1e1e"), (QPalette.Base, "#2d2d2d"),
                            (QPalette.AlternateBase, "#353535"), (QPalette.Button, "#2d2d2d"),
                            (QPalette.WindowText, "#ffffff"), (QPalette.Text, "#ffffff"),
                            (QPalette.ButtonText, "#ffffff"), (QPalette.ToolTipBase, "#2d2d2d"),
                            (QPalette.ToolTipText, "#ffffff"), (QPalette.Highlight, "#4cc2ff"),
                            (QPalette.HighlightedText, "#000000"), (QPalette.Link, "#99ebff"),
                            (QPalette.PlaceholderText, "#9d9d9d")):
            palette.setColor(role, QColor(value))
        app.setPalette(palette)

    from app_config import AppConfig
    from gui.main_window import MainWindow
    from gui.settings_dialog import SettingsDialog

    scratch = tempfile.TemporaryDirectory()
    config_path = Path(scratch.name) / "config.json"
    config_path.write_text(json.dumps({
        "log_path": str(log),
        "split": {"enabled": bool(args.split_dir), "dir": args.split_dir},
        "archive": {"delete_original": False, "size_threshold_mb": 1000000},
        "update": {"check_enabled": False},
        # No icons of an addon installed on this machine: the pictures are
        # the same wherever they are taken, and an icon is another's art
        "display": {"text_scale": args.text_size, "colorblind_graph": args.colorblind_graph,
                    "player_icons": False},
    }), encoding="utf-8")

    # The engine says "monitoring started" once it has replayed the log's
    # session; the fight list is complete only then (a long fight can take
    # seconds to replay, during which the list looks finished)
    started = {"flag": False}

    def pump(seconds, until_started=False):
        t0 = time.time()
        while time.time() - t0 < seconds:
            app.processEvents()
            time.sleep(0.05)
            if until_started and started["flag"]:
                pump(1)
                return
        if until_started:
            sys.exit("the engine did not finish loading the log in time")

    def save(widget, name):
        path = out / name
        widget.grab().save(str(path))
        print(f"  {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")

    win = MainWindow(AppConfig(path=config_path))
    win.worker.monitoring_started.connect(lambda _path: started.__setitem__("flag", True))
    win.resize(*SIZE)
    win.show()
    pump(600, until_started=True)

    def close():
        """Before every way out from here: with the window and the engine's
        thread still there the process dies as it ends (0xC0000409)."""
        win.close()
        pump(1)
        scratch.cleanup()

    fights = win._current_fights()
    if not fights:
        close()
        sys.exit("no fights in that log")

    def pick(fights):
        if args.boss:
            for i, f in enumerate(fights):
                if args.boss.lower() in (f.boss_name or "").lower():
                    return i
        return max(range(len(fights)), key=lambda i: fights[i].duration_s)

    if args.replay:
        try:
            # A kill, and none of another boss's in its place: the caption names it
            kills = [f for f in fights if (f.pull or {}).get("outcome") == "kill"
                     and args.boss.lower() in (f.boss_name or "").lower()]
            if not kills:
                sys.exit(f"no kill of {args.boss or 'a boss'} in that log's last session: no picture")
            win.hide_names_action.setChecked(True)
            replay_picture(win, max(kills, key=lambda f: f.duration_s), pump, save)
        finally:
            close()
        return
    row = pick(fights)
    fight = fights[row]
    if args.hide_names:
        # The toolbar switch: saved to the scratch config, so the Settings
        # picture shows its box ticked too
        win.hide_names_action.setChecked(True)
    win.history_list.select_fight(row)
    # "Monitoring <path>" sits in the status bar for eight seconds after
    # the load; the guide's picture should show the freshness label instead
    pump(9)
    print(f"{len(fights)} fights; showing {fight.boss_name} ({fight.duration_s:.0f}s)")
    save(win, "main-window.png")

    # Compact view, then back
    win.detail_action.setChecked(False)
    pump(1)
    save(win, "compact-view.png")
    win.detail_action.setChecked(True)
    pump(1)

    # A search: the most common ability name on the bars
    names = [s.get("name") for p in fight.players for s in p.get("front_bar_slots", []) if s.get("name")]
    if names:
        term = max(set(names), key=names.count).split()[0]
        win.search_field.setText(term)
        pump(1)
        save(win, "search.png")
        win.search_field.clear()
        pump(0.5)

    # The fight's Deaths and Instance tabs (issue #196), then the Fight tab again
    win.fight_tabs.setCurrentWidget(win.deaths_view)
    pump(1)
    save(win, "fight-deaths.png")
    # The Instance tab, at its top
    win.fight_tabs.setCurrentWidget(win.instance_view)
    pump(1)
    save(win, "instance.png")
    # The Events tab (issue #214): everyone's events, at the first death;
    # then one player's actions, the player who wrote the log picked in Who
    events = win.events_view
    win.fight_tabs.setCurrentWidget(events)
    pump(1)
    save(win, "events-tab.png")
    local = next((p for p in fight.players if p.get("is_local") and not p.get("companion")), None)
    if local is not None and events.show_player(str(local["unit_id"])):
        pump(1)
        save(win, "player-actions.png")
        events.who_picker.setCurrentIndex(0)
        pump(0.5)
    else:
        print("  (no logging player's casts in this fight: player-actions.png not written)")
    win.fight_tabs.setCurrentIndex(0)
    pump(0.5)

    # The positions window (issue #214) at the fight's first death, that
    # player selected, once the fight's lines are read again (a worker
    # thread); paused, as a link opens it
    deaths = sorted(fight.death_recaps or [], key=lambda r: r.get("time_ms") or 0)
    locator = getattr(fight, "locator", None)
    if deaths and locator is not None:
        win.show_moment(fight, locator.start_ms + int(deaths[0]["time_ms"]),
                        str(deaths[0]["unit_id"]))
        window = win._positions_window
        t0 = time.time()
        while (window is not None and time.time() - t0 < 60
               and not window.has_states_for(locator)):
            pump(0.2)
        pump(1)
        if window is None:
            # show_moment opens nothing for a log whose session it does not
            # know (no BEGIN_LOG: death_render.positions_known)
            print("  (no session start in this log: positions-window.png not written)")
        elif window.has_states_for(locator):
            # At its default size, as the player window below is: on the
            # offscreen platform's small virtual screen it opens capped at
            # nine tenths of that screen, where the table's DPS and Role
            # columns (#446) are out of sight. Its table's first share of
            # the width is made again for that size
            from gui.positions_window import DEFAULT_SIZE as POSITIONS_SIZE
            window.resize(*POSITIONS_SIZE)
            pump(0.5)
            window._split_done = False
            window._first_split()
            # The tanks and the bosses ticked (#302), as a reader watching
            # a swap has them: their trails in colour, their names beside
            # their marks, their checkboxes in the table. The ticks go to
            # the scratch config
            from gui.positions_canvas import MARK_BOSS, MARK_PLAYER
            for unit in window.model.units():
                if unit.mark == MARK_BOSS or (unit.mark == MARK_PLAYER and unit.role == "T"):
                    window.set_ticked(unit.key, True)
            pump(0.5)
            save(window, "positions-window.png")
        else:
            print("  (the fight's lines were not read in time: positions-window.png not written)")
        if window is not None:
            window.hide()
            pump(0.5)
    else:
        print("  (no death or no locator in this fight: positions-window.png not written)")

    # The player window (issue #196) for the top damage dealer, one picture
    # per tab, at its default size: on the offscreen platform's small
    # virtual screen it would open capped at nine tenths of that screen
    from gui.player_window import (
        CREDIT_TAB,
        DEFAULT_SIZE,
        HEALING_TAB,
        PEN_CRIT_TAB,
        RESOURCES_TAB,
        TAB_KEYS,
    )

    def player_window(open_link, unit_id, name):
        open_link(unit_id)
        window = win._player_window
        window.resize(*DEFAULT_SIZE)
        pump(1.5)
        save(window, name)
        return window

    def tab(window, key, name):
        window.tabs.setCurrentIndex(TAB_KEYS.index(key))
        pump(0.5)
        save(window, name)

    players = sorted(fight.players, key=lambda p: -p.get("dps", 0))
    if players:
        window = player_window(win._show_build, players[0]["unit_id"], "build-window.png")
        tab(window, PEN_CRIT_TAB, "build-pen-crit.png")
        tab(window, RESOURCES_TAB, "build-resources.png")
        window.hide()

    # The (i) popup: the first player of the fight with a possible build issue
    flagged = next((p for p in fight.players if p.get("build_issues")), None)
    if flagged is not None:
        from gui.build_issues_popup import BuildIssuesPopup
        win._show_issues(flagged["unit_id"])
        pump(1)
        popup = next((w for w in app.topLevelWidgets() if isinstance(w, BuildIssuesPopup)), None)
        if popup is not None:
            save(popup, "build-issues.png")
            popup.close()
            pump(0.5)
    else:
        print("  (no player with a build issue in this fight: build-issues.png not written)")

    # The Update button and its ⓘ popup, from a crafted release one patch up
    from PySide6.QtWidgets import QToolBar

    from gui.update_popup import UpdateNotesPopup
    from update_check import GITHUB_REPO, UpdateInfo
    from version import __version__
    parts = __version__.split(".")
    next_version = ".".join(parts[:-1] + [str(int(parts[-1]) + 1)])
    win._on_update_available(UpdateInfo(
        version=next_version, tag=f"v{next_version}", installer_url="",
        installer_name=f"esolog-tail-windows-setup-{next_version}.exe",
        notes=(f"## What's Changed\n"
               f"* Updates: a toolbar button, checked every 15 minutes, no pop-up (#56) "
               f"by @brainsnorkel in https://github.com/{GITHUB_REPO}/issues/56\n\n\n"
               f"**Full Changelog**: https://github.com/{GITHUB_REPO}/compare/"
               f"v{__version__}...v{next_version}"),
        page_url=f"https://github.com/{GITHUB_REPO}/releases/tag/v{next_version}",
        published=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    pump(1)
    save(win.findChild(QToolBar), "update-button.png")
    win._show_update_notes()
    pump(1)
    popup = next((w for w in app.topLevelWidgets() if isinstance(w, UpdateNotesPopup)), None)
    if popup is not None:
        save(popup, "update-notes.png")
        popup.close()
        pump(0.5)
    win._on_update_gone()
    pump(0.5)

    # Damage done for the same player
    if players:
        player_window(win._show_damage, players[0]["unit_id"], "damage-window.png").hide()

    # Damage taken, Healing received and Credited DPS for the fight's tank
    # (the reader they are for), else the same player
    if players:
        tank = next((p for p in players if p.get("role") == "T"), players[0])
        window = player_window(win._show_taken, tank["unit_id"], "taken-window.png")
        tab(window, HEALING_TAB, "healing-received.png")
        tab(window, CREDIT_TAB, "credited-dps.png")
        window.hide()

    # Healing done for the fight's top healer (issue #242): the H row that
    # healed the others most, else whoever healed them most
    healers = sorted((p for p in fight.players if not p.get("companion") and p.get("healing")),
                     key=lambda p: (p.get("role") != "H", -int(p.get("healing") or 0)))
    if healers:
        player_window(win._show_healing_done, healers[0]["unit_id"], "healing-done.png").hide()
    else:
        print("  (nobody healed anyone else in this fight: healing-done.png not written)")

    # The dps over time graph of the fight, the main window on its DPS graph
    # tab (issue #196), then the Fight tab again
    win._show_graph()
    pump(1.5)
    save(win, "dps-graph.png")
    # The same with the buff timeline above the chart (issue #599)
    win.dps_panel.timeline_picker.setCurrentIndex(1)
    pump(0.5)
    save(win, "dps-graph-timeline.png")
    win.dps_panel.timeline_picker.setCurrentIndex(0)
    # The Healing tab: the group's healing and shields by who gave them
    win.fight_tabs.setCurrentWidget(win.healing_view)
    pump(1)
    save(win, "fight-healing.png")
    win.fight_tabs.setCurrentIndex(0)
    pump(0.5)

    # The Deaths tab: in the fight shown, the death with the most hits and
    # heals logged before it, for a full table; else the first fight with a
    # death, its first death
    recaps = sorted(fight.death_recaps, key=lambda r: -len(r.get("events") or []))
    dead = ((fight, recaps[0]) if recaps
            else next(((f, r) for f in fights for r in f.death_recaps), None))
    if dead is not None:
        f, recap = dead
        win.history_list.select_fight(fights.index(f))
        pump(1)
        player_window(win._show_death_recap, recap["unit_id"], "death-recap.png").hide()
        win.history_list.select_fight(row)
        pump(1)
    else:
        print("  (no death in this log: death-recap.png not written)")

    # Settings, and the example-rules picker it opens. The History page
    # shows the fight history's line without its folder (a path names the
    # machine's user, which the pictures keep out) and its button enabled
    status = win.history_status().replace(str(win.fight_index.path), win.fight_index.path.name)
    dialog = SettingsDialog(win.config, win, history_status=status,
                            on_build_history=win.start_backfill)
    # The box only, not the config (no check runs): the guide shows the
    # update channel as a user with checks on sees it
    dialog.update_check.setChecked(True)
    # The box only, again: the scratch config keeps archiving off with a
    # threshold at the spin box's maximum, which is not what a user sees
    dialog.threshold.setValue(1024)
    # And as a user has it, on
    dialog.player_icons.setChecked(True)
    # The boxes only, once more: the folders of this machine, in the fields
    # and in what the app says it found (SHOWN_LOG)
    dialog.log_row.edit.setText(SHOWN_LOG)
    dialog.log_row.edit.setCursorPosition(0)  # from its start, where it is cut
    if args.split_dir:
        dialog.split_dir.edit.setText(SHOWN_SPLITS)
    dialog.show()
    pump(1)
    # The page looks for the addon again after a change of the log's place; a
    # late look would write the real folder over the made-up one
    dialog._look_again.stop()
    dialog.addons_status.setText(SHOWN_ADDON)
    # One picture per page, the dialog at its natural size (its tallest
    # page's, 734 px at 100%, more than the 800 px virtual screen allows:
    # docs/development.md says how to give it a larger one)
    from gui.settings_dialog import PAGES
    for index, name in enumerate(PAGES):
        dialog.tabs.setCurrentIndex(index)
        pump(0.3)
        save(dialog, f"settings-{name.lower().replace(' ', '-')}.png")
    from effect_rules import parse_rules
    from gui.examples_dialog import ExamplesDialog
    present = [rule.name for rule in parse_rules(dialog.rules_edit.toPlainText())[0]]
    picker = ExamplesDialog(present, dialog)
    picker.resize(720, 520)
    picker.show()
    pump(1)
    save(picker, "examples-dialog.png")
    picker.deleteLater()
    dialog.deleteLater()
    pump(0.5)

    # Review mode: the same fights as a reviewed file. With names hidden the
    # app shows the file's name alone, which it finds in a Windows path on
    # Windows only
    win._on_review_loaded(log.name if args.hide_names else SHOWN_SPLITS + "\\" + log.name,
                          list(fights))
    win.history_list.select_fight(row)
    pump(1)
    save(win, "review-mode.png")
    win._exit_review()
    pump(1)
    close()


if __name__ == "__main__":
    main()

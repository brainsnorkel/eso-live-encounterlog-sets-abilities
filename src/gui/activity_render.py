"""
The pane before the first fight (issue #191): what the app is doing, when
Encounter.log was last archived, and Recent activity, the newest archives
and split logs, each a link that reviews it.

The pane is the right place: it is empty exactly then, where the fight
list's rows are a session's fights and a row that opened a file would look
like one, and a dialog would say something was wrong when nothing is. The
first line, in the pane's own text colour, says what is happening; the
archive's detail follows in the muted colour. Archives and splits are
listed apart, five of each: archives are rare (one per gigabyte of log) and
splits frequent, so one list of five would nearly always be five splits
and no archive. The lists start open, since they are the proof the reader
came for (a UX review of 2026-11-03: a page that is three lines and white
space, with the proof behind a link, reassures nobody); the Recent
activity link closes them, and the choice is kept for the session.

Each group's heading counts the files and their bytes on disk rather than
naming the folder: "how much" is what a worried reader wants, and the full
path is on each file's hover. Under Hide names (*hide_paths*) the hover has
the file's name alone, and where the log is looked for is said without the
folders that name the Windows user (gui.name_mask, issue #567). A link to
a file carries its place in activity_paths, never the path: a path put in
an href comes back through QUrl with its percent-encoding undone here and
there, and the window holds the list the page was drawn from anyway.
Clicking one runs Open log for review on it, the toolbar action's own path,
so a zipped split or an archive streams from its zip and a large log is
outlined and the reader asked first.

With no log and the app's own archive to explain it, the first line says
so in the words of the setting that did it (*Delete Encounter.log after a
verified archive*), and the advice on turning logging on goes last, under
the lists, since it is then a reminder and not a fix; with nothing to
explain the absence, the advice follows the first line as it always did.
The explanation comes from this session's archive event (the archive
whose completion deleted the log, ArchiveEvent.original_deleted), never
from the setting and an archive's mere presence: an old archive beside a
log missing for another reason (Settings pointing at a mistyped path, the
game writing elsewhere) must not turn that problem into a reassurance.

When the engine could not begin to read the log (reason 'stopped',
engine_worker._failed), the page says that, and where crash.log is, in place
of the "Starting…" it said for good up to 0.84.1 (issue #488). The fault
itself is in the status bar's ⚠ line. The advice begins with config.json,
since a setting put wrong there by hand was the one cause seen; since issue
#491 app_config leaves such a value out. It says to close the app first, whose
close wrote the settings it had read at its start over the file until then. It
says to look through crash.log before it goes on GitHub, where
anyone can read it: a traceback holds the exception's own text, which can be
a player's name or a folder's, from every session since the file was made.
Recent activity stays under it: a review needs no live log.

A log that is there and not being written had the same page as one that is,
"Monitoring Encounter.log", so whoever forgot to turn logging on read that
all was well (issue #635). Its first line is now what gui.log_state makes of
the log's newest line, with the advice of the missing log under it. The
advice's addresses are links, since a reader who needs them had to type
them; Settings is one because the log's place is set there.
"""

import html
from pathlib import Path

from gui.about import REPO_URL
from gui.fight_render import link_color
from gui.name_mask import from_game_folder
from recent_activity import (
    ArchiveFile,
    RecentActivity,
    format_when,
    split_label,
    split_time,
)
from split_retention import format_bytes

# The link that opens and closes the lists, + 'show' or 'hide'
ACTIVITY_HREF = "esolog:activity/"
# A file to review, + its index in activity_paths
REVIEW_HREF = "esolog:review/"

ACTIVITY_TITLE = "Recent activity"
CLOSED_CUE, OPEN_CUE = "▸", "▾"
# The lists start open (see the module)
OPEN_AT_FIRST = True

# The link that opens Settings, on its General page
SETTINGS_HREF = "esolog:open-settings"
ALWAYS_LOGGING_URL = "https://github.com/brainsnorkel/AlwaysLogging"
EASY_STALKING_URL = "https://www.esoui.com/downloads/info2332-EasyStalking-Encounterlog.html"
FIRST_RUN_URL = f"{REPO_URL}/blob/main/docs/user-guide.md#first-run"
# The page's links that open in the browser, or Settings: their hover text
_ADVICE_TIPS = {
    ALWAYS_LOGGING_URL: f"Open {ALWAYS_LOGGING_URL} in your browser",
    EASY_STALKING_URL: "Open the addon's page on ESOUI in your browser",
    FIRST_RUN_URL: "Open the user guide in your browser, at First run",
    SETTINGS_HREF: "Open Settings, where the log's place is set",
}
# The advice when the reading could not begin
_STOPPED_ADVICE = (
    "If you have edited config.json by hand, close the app first, then put the "
    "setting right or take it out, and start the app again. "
    "If not, start the app again, and if that does not help, please report it "
    "on GitHub and attach crash.log, which has the details. Anyone can read "
    "what is on GitHub, so take players' names and your own folders out of the "
    "file first.")
_TOOLBAR_NOTE = "Older files: Open log for review… on the toolbar."


def _logging_advice(reason: str, dark: bool, may_be_on: bool = False) -> str:
    """How to turn logging on, as HTML: for a log that is not there
    ('waiting') and for one the game is not writing. *may_be_on*: the log
    just stopped, so logging can be on, and the game's command turns it off
    then."""
    def link(href, words):
        return f"<a href='{href}' style='color:{link_color(dark)}'>{words}</a>"
    then = ("Monitoring starts automatically when the file appears." if reason == "waiting" else
            "This page changes as soon as the game writes to the log again.")
    how = ("If it is off, type /encounterlog in the game's chat; if it is on, do not: the same "
           "command turns it off. Or install" if may_be_on else
           "Enable encounter logging in ESO (/encounterlog), or install")
    return (f"{how} an "
            f"addon that turns it on for you, one or the other but not both: "
            f"{link(ALWAYS_LOGGING_URL, 'Always Logging')} (from GitHub) "
            f"or {link(EASY_STALKING_URL, 'Easy Stalking')} (ESOUI or Minion). {then}</p>"
            f"<p>More in the guide's {link(FIRST_RUN_URL, 'First run')}. If the game writes its log "
            f"somewhere else, set the place in {link(SETTINGS_HREF, 'Settings')}.")


def activity_paths(activity: RecentActivity | None) -> list:
    """The files the page links to, in href order: archives, then splits."""
    if activity is None:
        return []
    return [a.path for a in activity.archives] + [s.path for s in activity.splits]


def review_index_from_href(href: str) -> int | None:
    """The index into activity_paths when *href* is a review link, else None."""
    if not href or not href.startswith(REVIEW_HREF):
        return None
    rest = href[len(REVIEW_HREF):]
    # isdigit alone takes '²', which int refuses
    return int(rest) if rest.isascii() and rest.isdigit() else None


def activity_action_from_href(href: str) -> str | None:
    """'show' or 'hide' when *href* is the Recent activity link, else None."""
    if href and href.startswith(ACTIVITY_HREF):
        action = href[len(ACTIVITY_HREF):]
        if action in ("show", "hide"):
            return action
    return None


def activity_tooltips(activity: RecentActivity | None, hide_paths: bool = False) -> dict:
    """Hover text per link: the file's full path, or with *hide_paths* its
    name, and what a click does."""
    tooltips = dict(_ADVICE_TIPS)
    for index, path in enumerate(activity_paths(activity)):
        tooltips[f"{REVIEW_HREF}{index}"] = f"Open {path.name if hide_paths else path} for review"
    tooltips[f"{ACTIVITY_HREF}show"] = "Show the newest archives and split logs, each a click from a review"
    tooltips[f"{ACTIVITY_HREF}hide"] = "Close the lists"
    return tooltips


def explaining_archive(activity: RecentActivity | None, deleted_archive
                       ) -> ArchiveFile | None:
    """The archive that explains a missing log: *deleted_archive*, the one
    whose completion deleted the log this session (see the module), as
    listed in *activity*; None when there was no such archive or it is no
    longer in the folder."""
    if activity is None or not deleted_archive:
        return None
    wanted = Path(deleted_archive)
    for archive in activity.archives:
        if archive.path == wanted or archive.path.name == wanted.name:
            return archive
    return None


def _archive_detail(archive: ArchiveFile) -> str:
    """'Encounter-261102204800.zip, 65 MB, ending 2 Nov 2026, 20:48': the
    archive's name and size, and the time of the last line it holds."""
    detail = f"{archive.path.name}, {format_bytes(archive.size)}"
    if archive.last_entry is not None:
        detail += f", ending {format_when(archive.last_entry)}"
    return detail


def first_line(reason: str, activity: RecentActivity | None, deleted_archive=None,
               not_written: str = "") -> str:
    """What the app is doing, as plain text: *reason* is 'monitoring' (the
    log is watched, no fight yet), 'waiting' (no log file), 'stopped' (the
    reading could not begin, see the module) or 'back' (Back to live, no
    fight in the session yet). With no log, the archive that
    deleted it this session (*deleted_archive*) explains where it went, in
    the delete setting's own words. *not_written*: what to say of a log that
    is there and not being written (gui.log_state.page_line), '' for one
    that is."""
    if not_written and reason in ("monitoring", "back"):
        return not_written
    if reason == "waiting":
        archive = explaining_archive(activity, deleted_archive)
        if archive is not None:
            return (f"Encounter.log was archived at {format_when(archive.made)}, verified and "
                    f"deleted, as set in Settings. Waiting for encounters.")
        return "Waiting for Encounter.log…"
    if reason == "stopped":
        return ("Something in the app failed, so Encounter.log is not being read and no fights are "
                "listed. The ⚠ line at the bottom of the window names the fault.")
    if reason == "back":
        return "Back to live monitoring. No fight has ended in this session yet."
    return "Monitoring Encounter.log. Fight summaries appear here as combat ends."


def archive_line(reason: str, activity: RecentActivity | None, deleted_archive=None) -> str:
    """The newest archive, under the first line: which file it is when the
    first line said the log was archived, else when the log was last
    archived; '' with no archive."""
    newest = activity.newest_archive if activity is not None else None
    if newest is None:
        return ""
    explaining = explaining_archive(activity, deleted_archive) if reason == "waiting" else None
    if explaining is not None:
        return (f"The archive is {_archive_detail(explaining)}. ESO starts a fresh log the next "
                f"time encounter logging is on.")
    return f"Encounter.log was last archived at {format_when(newest.made)}: {_archive_detail(newest)}."


def status_text(reason, activity: RecentActivity | None, deleted_archive=None) -> str:
    """The status bar's text while nothing is monitored: the archive that
    explains it, so the bar does not say in red what the pane says is
    fine; '' when there is none."""
    if reason != "waiting":
        return ""
    archive = explaining_archive(activity, deleted_archive)
    if archive is None:
        return ""
    return f"Waiting for Encounter.log (archived {format_when(archive.made)})"


def _group_heading(name: str, count: int, size: int, shown: int) -> str:
    """'Archives: 12, 820 MB (newest five)'; the bracket only when some are
    left out. *count* is never less than the files shown."""
    count = max(count, shown)
    text = f"<b>{name}</b>: {count}, {format_bytes(size)}"
    if count > shown:
        text += f" (newest {'five' if shown == 5 else shown})"
    return text


def _lists_html(activity: RecentActivity, dark: bool) -> str:
    """One table for both groups, so the columns line up: a header row, a
    bold row for each group, then its files, the size right-aligned."""
    link = link_color(dark)
    rows = ["<tr><th align='left'>When</th><th align='left'>File</th>"
            "<th align='right'>Size</th><th align='left'>Note</th></tr>"]
    index = 0
    if activity.archives:
        rows.append(f"<tr><td colspan='4'>{_group_heading('Archives', activity.archive_count, activity.archive_bytes, len(activity.archives))}</td></tr>")
        for archive in activity.archives:
            note = (f"ending {format_when(archive.last_entry)}"
                    if archive.last_entry is not None else "")
            rows.append(
                f"<tr><td>{format_when(archive.made)}</td>"
                f"<td><a href='{REVIEW_HREF}{index}' style='color:{link}'>"
                f"{html.escape(archive.path.name)}</a></td>"
                f"<td align='right'>{format_bytes(archive.size)}</td>"
                f"<td>{note}</td></tr>")
            index += 1
    if activity.splits:
        rows.append(f"<tr><td colspan='4'>{_group_heading('Split logs', activity.split_count, activity.split_bytes, len(activity.splits))}</td></tr>")
        for split in activity.splits:
            name = html.escape(split_label(split))
            note = "zipped" if split.zipped else ""
            rows.append(
                f"<tr><td>{format_when(split_time(split))}</td>"
                f"<td><a href='{REVIEW_HREF}{index}' style='color:{link}'>{name}</a></td>"
                f"<td align='right'>{format_bytes(split.size)}</td>"
                f"<td>{note}</td></tr>")
            index += 1
    return (f"<table cellpadding='3' cellspacing='0'>{''.join(rows)}</table>"
            f"<p>{_TOOLBAR_NOTE}</p>")


def empty_state_html(reason: str, activity: RecentActivity | None, *, dark: bool,
                     text_color: str = "", deleted_archive=None,
                     expected: str = "", show_activity: bool = OPEN_AT_FIRST,
                     hide_paths: bool = False, settings_folder: str = "",
                     not_written: str = "", may_be_on: bool = False, places=()) -> str:
    """The pane's page while the fight list is empty (see the module). The
    page goes inside the pane's muted placeholder, so the first line takes
    the pane's own *text_color* when given. *deleted_archive* is the
    archive whose completion deleted the log this session, if any;
    *expected* is where the log is looked for, shown with the logging
    advice while there is none; *hide_paths*: Hide names is on (see the
    module); *settings_folder* has config.json and crash.log, for
    'stopped'; *not_written* is first_line's, and *may_be_on* that logging
    can be on all the same (_logging_advice); *places*: where the log
    was looked for, named when none of them is there (*expected* is '')."""
    link = link_color(dark)
    opening = html.escape(first_line(reason, activity, deleted_archive, not_written))
    parts = [f"<p style='color:{text_color}'>{opening}</p>" if text_color else f"<p>{opening}</p>"]
    archived = archive_line(reason, activity, deleted_archive)
    if archived:
        parts.append(f"<p>{html.escape(archived)}</p>")
    advice = []
    if reason == "waiting":
        looked = [expected] if expected else [str(place) for place in places]
        if hide_paths:
            # Two folders can read the same now, and one outside the game's
            # Documents folder is no more than a name
            looked = list(dict.fromkeys(from_game_folder(place) for place in looked))
            looked = [place for place in looked if len(Path(place).parts) > 1] or looked
        where = "<br>".join(html.escape(place) for place in looked) or "known ESO log locations"
        words = "Expected at" if expected or not looked else "Looked for in"
        advice = [f"<p>{words}:<br><code>{where}</code></p>",
                  f"<p>{_logging_advice(reason, dark)}</p>"]
    elif not_written and reason in ("monitoring", "back"):
        advice = [f"<p>{_logging_advice(reason, dark, may_be_on)}</p>"]
    elif reason == "stopped":
        advice = [f"<p>{_STOPPED_ADVICE}</p>"]
        if settings_folder and not hide_paths:
            advice.append(f"<p>Both files are in:<br><code>{html.escape(settings_folder)}</code></p>")
    explained = reason == "waiting" and explaining_archive(activity, deleted_archive) is not None
    if not explained:
        parts.extend(advice)
    if activity:
        action, cue = ("hide", OPEN_CUE) if show_activity else ("show", CLOSED_CUE)
        parts.append(f"<p><a href='{ACTIVITY_HREF}{action}' style='color:{link}'>"
                     f"{ACTIVITY_TITLE} {cue}</a></p>")
        if show_activity:
            parts.append(_lists_html(activity, dark))
    if explained:
        parts.extend(advice)
    return "".join(parts)

"""
The session recap (issue #171): the fight list as plain text for Discord,
for the raid lead who posts the night, not one fight.

Design: the recap is the list's own two groupings written out. Each
instance block (fight_blocks) gets a heading with its zone, the time it
spans and the group's size; under it, one line per boss's pulls in a row
(pull_outcome.runs), in the order they were fought; then the trash, as a
count and a time; then how many players had a possible build issue; then
the run's result when the block completed a trial. After the last instance of
an evening spent on one trial, the bosses pulled in two of its instances or
more, each with its pulls, kills and deaths over all of them
(evening_pulls): on a night of resets each instance's paragraph holds a pull
or two, and the count is what the night was. A boss killed on the
first pull is one line with the kill's time and boss dps. Two pulls or
more are the run row's summary, the kill's time and dps after it, then
the first two lines of its hover, the first deaths and the killers,
indented under it: what ended the pulls is the part of a progression
night nobody wants to retype. The hover's third line, the players
longest dead, is left out (see below).

The copy is plain lines: Discord keeps the breaks and wraps them on a
phone, where a code block would run off the side. A message is 2,000
characters at most; a long night is pasted in parts, and the status bar
says how long the copy is. Every name goes through the Hide names mask.
A recap posted to a channel is the wrong place to call players out, so
build issues are a count, never names, and the players longest dead,
the third line of the run row's hover, are left out (issue #301, the
maintainer's ask of 2026-12-05; the line was in the recap from #171
until then). The hover and the Instance tab, read in the app and not
posted, still name them. A recap still names a player where the log
gives them as a killer, on the first deaths and the killers lines: over
the 117 logs below, 5 handles in all, each a player the log credits with
a raid mechanic (Destructive Outbreak, Mirror Drain); issue #305 asks
whether to drop those too.

Each copy that names players, Copy fight, Copy session and Copy this
instance, comes in two forms: for Discord and as plain text. They differ
in the handles alone. Discord takes a pasted @name for a mention when it
is also the name of a member of the server, and pings them (the
maintainer's report of 2026-12-05: "unnecessary pings"); a fight's copy
names the whole group, a recap a player only as a killer. The form for
Discord writes each handle as inline code, `@name`, which Discord reads
for no mention; the plain form leaves them as they are, for a paste where
the backticks would only be noise. The handle is put in code where the name
is written, by the mask every name of a copy already goes through
(gui.name_mask.DiscordMask), and not found again in the finished text: a
handle holds full stops, apostrophes, hyphens and underscores, so where
one ends in a line of words is a guess. A name Hide names hides stays its
blocks, which name nobody. The buttons, Ctrl+C, Ctrl+Shift+C and the
Instance page's first link give the form for Discord, where the copies
are pasted; the plain form is under each button's arrow, on Ctrl+P and
Ctrl+Shift+P (P for plain), and the page's second link. The menu of the
two forms belongs to the button's action, not to the button, so a button
the toolbar has moved into its overflow menu still offers both, and the
plain form's key is the window's, so it works wherever the button is. The
positions window's Ctrl+C is left as it was, a table with tabs between
its cells, which is for a spreadsheet and not for a chat.

Measured over one split log per zone (2026-12-05: 117 logs, 2,295
fights): the fights' copies held 13,184 handles and the recaps 100 (5
once #301 took the players longest dead out of them, and 110 of the 113
recaps then the same in both forms), every one in code in the form for
Discord, which was the plain form to the letter once the backticks were
taken out. The 232 handles held 30
underscores, 12 full stops, 10 hyphens and an apostrophe, and no
backtick; one would still be written as an apostrophe, so that no handle
can end its code (gui.name_mask.inline_code), a log being a file anyone
can write. Nothing
else in the copies is Markdown to Discord, so nothing else is escaped:
the one find was an ability's name with underscores inside its words,
which Discord leaves alone.

The sums in the data the lines come from (2026-11-01, 378 split
sessions): a median session had 18 fights, 4 boss fights over 3 bosses
and 15 minutes in combat (p90 44 fights), so a typical recap is under 15
lines.
"""

from datetime import timedelta

from anon_names import row_identity
from evening_pulls import evenings, instance_count, tallies, tally_text
from fight_blocks import blocks, header_text, start
from pull_outcome import (
    KILL,
    clock,
    dps_text,
    outcome_text,
    run_details,
    run_name,
    run_summary,
    runs,
)
from trial_result import result_text

DISCORD_LIMIT = 2000  # characters in one Discord message
# The copy's two forms as the menus and the hover texts say them (see the
# module)
FOR_DISCORD = "For Discord"
AS_PLAIN_TEXT = "As plain text"
DISCORD_FORM = "each handle as `@name`, so the paste pings nobody"
PLAIN_FORM = ("the handles as they are: pasted into Discord, a handle that is also a "
              "member's name there pings them")


def span(fights) -> str:
    """'2026-10-31 20:05 to 22:40': the first fight's start to the last's
    end, from the first and the last fights with a clock (one fought
    before the log gave the time reads 'Unknown Time'); '' with none. The
    Instance tab's heading uses it too (gui.instance_render)."""
    timed = [(began, fight) for fight in fights if (began := start(fight)) is not None]
    if not timed:
        return ""
    first, (last, last_fight) = timed[0][0], timed[-1]
    end = last + timedelta(seconds=float(last_fight.duration_s or 0))
    end_text = end.strftime("%H:%M") if end.date() == first.date() else end.strftime("%Y-%m-%d %H:%M")
    return f"{first.strftime('%Y-%m-%d %H:%M')} to {end_text}"


def kill_figures(pull_fights) -> tuple[float, float, bool]:
    """(seconds, dps, whether that is boss dps) of a kill: the time over the
    pull's fights, and the dps over the same, the boss damage of each fight
    (its boss dps by its boss dps time) over their boss dps times; the
    group's dps the same way when the fights kept no boss figure (a boss
    the game does not flag). The Instance tab writes the same figures
    (gui.instance_render)."""
    duration = sum(float(f.duration_s or 0) for f in pull_fights)
    boss_time = sum(float(getattr(f, "boss_dps_time_s", 0) or 0) for f in pull_fights)
    if boss_time > 0 and any(f.group_boss_dps for f in pull_fights):
        damage = sum(float(f.group_boss_dps or 0) * float(getattr(f, "boss_dps_time_s", 0) or 0)
                     for f in pull_fights)
        return duration, damage / boss_time, True
    times = sum(float(getattr(f, "dps_time_s", 0) or 0) for f in pull_fights)
    if times > 0:
        damage = sum(float(f.group_dps or 0) * float(getattr(f, "dps_time_s", 0) or 0)
                     for f in pull_fights)
        return duration, damage / times, False
    return duration, float(pull_fights[-1].group_dps or 0), False


def _kill_part(pull_fights) -> str:
    """'3:00, 441k boss dps' for a kill (kill_figures); plain 'dps' when the
    fights kept no boss figure."""
    duration, dps, of_bosses = kill_figures(pull_fights)
    return f"{clock(duration)}, {dps_text(dps)} {'boss dps' if of_bosses else 'dps'}"


def players(fights) -> int:
    """The group's size: the largest a pull counted, else the most player
    rows in a fight. The Instance tab's heading uses it too
    (gui.instance_render)."""
    pulls = [int(f.pull.get("players") or 0) for f in fights if getattr(f, "pull", None)]
    if pulls:
        return max(pulls)
    return max((sum(1 for p in f.players if not p.get("companion")) for f in fights), default=0)


def _deaths(count: int) -> str:
    return f"{count} death{'s' if count != 1 else ''}" if count else "no deaths"


def _run_lines(run, names) -> list:
    """A boss's pulls in a row: one line for a single pull, the run row's
    summary with the deaths over every pull and then the kill's own time
    and dps for several, with what ended them under it."""
    fights = [fight for pull in run for fight in pull]
    deaths = sum(int(getattr(f, "deaths", 0) or 0) for f in fights)
    final = run[-1][-1]
    killed = final.pull.get("outcome") == KILL
    if len(run) == 1:
        outcome = outcome_text(final.pull)
        outcome = f"{outcome[:1].lower()}{outcome[1:]}"
        if killed:
            return [f"{run_name(run)}: {outcome} in 1 pull, {_kill_part(run[-1])}, {_deaths(deaths)}"]
        return [f"{run_name(run)}: 1 pull, {outcome}, {_deaths(deaths)}"]
    line = f"{run_summary(run)}, {_deaths(deaths)}"
    if killed:
        line += f"; the kill {_kill_part(run[-1])}"
    # The hover's lines without the players longest dead (see the module)
    return [line] + [f"  {detail}" for detail in run_details(run, names)]


def _flagged_players(fights) -> int:
    """The players with a possible build issue in any fight: by name, and
    a player the log gives no name by their session and letter, or their
    unit id when they have none (anon_names.row_identity), so several of
    them are not one and one of them is not several."""
    flagged = set()
    for fight in fights:
        session = getattr(fight, "session_stamp", "")
        for p in fight.players:
            if p.get("build_issues"):
                flagged.add(row_identity(p.get("name"), p.get("anon_letter"), session,
                                         p.get("unit_id", "")))
    return len(flagged)


def trash_text(fights) -> str:
    """'14 fights, 9:30, 3 deaths': the fights of *fights* that are no
    pull, their time and their deaths; '' with none. The Instance tab
    writes the same (gui.instance_render)."""
    trash = [f for f in fights if not getattr(f, "pull", None)]
    if not trash:
        return ""
    deaths = sum(int(f.deaths or 0) for f in trash)
    text = (f"{len(trash)} fight{'s' if len(trash) != 1 else ''}, "
            f"{clock(sum(float(f.duration_s or 0) for f in trash))}")
    return text + (f", {_deaths(deaths)}" if deaths else "")


def _block_lines(fights, names) -> list:
    heading = [header_text(fights[0])]
    when = span(fights)
    if when:
        heading.append(when)
    size = players(fights)
    if size:
        heading.append(f"{size} player{'s' if size != 1 else ''}")
    lines = [" · ".join(heading)]
    for run in runs(fights):
        lines += _run_lines(run, names)
    trash = trash_text(fights)
    if trash:
        lines.append(f"Trash: {trash}")
    flagged = _flagged_players(fights)
    if flagged:
        lines.append(f"ⓘ {flagged} player{'s' if flagged != 1 else ''} with possible build issues")
    # A block ends at the fight that completed its run (fight_blocks)
    result = getattr(fights[-1], "trial_result", None)
    if result:
        lines.append(result_text(result))
    return lines


def _evening_lines(evening) -> list:
    """The bosses of an evening pulled in more than one of its instances
    (evening_pulls.tallies), a line each under a heading; [] with none."""
    lines = [f"{tally_text(tally)}, "
             + _deaths(sum(int(fight.deaths or 0) for pull in tally for fight in pull))
             for tally in tallies(evening)]
    if not lines:
        return []
    heading = f"{header_text(evening[0])}, {instance_count(evening)} instances"
    when = span(evening)
    return [f"{heading} · {when}" if when else heading, *lines]


def recap_text(entries, names=None) -> str:
    """The recap of *entries* (the fight list's fights, in order), one
    block per instance, and after an evening's last instance the pulls
    counted over it, blocks apart by a blank line; '' for none.
    *names*: the Hide names mask (None keeps every name)."""
    counted = {id(evening[-1]): evening for evening in evenings(entries)}
    parts = []
    for fights in blocks(entries):
        parts.append(_block_lines(fights, names))
        parts += [_evening_lines(counted[id(fight)]) for fight in fights if id(fight) in counted]
    return "\n\n".join("\n".join(lines) for lines in parts if lines)

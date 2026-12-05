"""
The app's own change history (issue #290): what its newest releases
changed, read from the CHANGELOG.md bundled with the build, for the Recent
changes window opened from About (gui/changes_dialog.py).

Why the bundled file and not GitHub. The history asked for is that of the
version running: a copy of the changelog in the bundle is exactly that, is
there offline, and costs no request against GitHub's limit of 60 an hour
(update_check). The update popup already shows the notes of a release that
is newer than the one running. The file is found under
ability_icons.bundle_root() like every bundled table, and self_check reads
it through load() in every build CI makes: a bundle that lost it would
otherwise only show an empty window.

What is read. The release commit (scripts/release.py) writes each release
as ``## [X.Y.Z] - YYYY-MM-DD`` over Keep a Changelog's sections (``###
Added`` and so on), each entry a bullet written for the people who use the
app. Only a heading that names a version is a release, so an
``[Unreleased]`` section is left out, and the newest RECENT_RELEASES are
shown: the file holds every release since 0.1.0 (over a hundred, 200 KB),
the oldest written to other conventions, and the full file is one link
away on GitHub.

Headlines and details. An entry runs to a paragraph (500 characters on
average over the newest twenty releases at 0.47.2, 2,200 a release), which
buries the list of what changed. Since 0.29.0 every entry opens with its
headline in bold, followed by its issue number: ``- **A Healing tab for
the fight** (#278): a sixth tab ...``. The window opens on the headlines
alone, with the issue numbers, and shows the entries in full when asked.
An entry with no bold lead gives its first sentence, cut short when that
is long. The text is handed to Qt as markdown
(QTextBrowser.setMarkdown), which reads the entries' code spans, emphasis
and nested bullets as GitHub does; this module only cuts the entries down,
turns the issue numbers into links and escapes each ``<`` (plain_angles
has why), leaving code spans alone, where ``#3`` is whatever the entry
quoted.

No Qt here, so the tests and self_check read the file without it.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ability_icons import bundle_root
from update_check import GITHUB_REPO, changelog_url, format_release_date

CHANGELOG = "CHANGELOG.md"
RECENT_RELEASES = 20
HEADLINE_MAX = 140          # an entry with no bold lead is cut to about this
ISSUE_URL = f"https://github.com/{GITHUB_REPO}/issues/"

_HEADING_RE = re.compile(r"^## +(.*?)\s*$")
_RELEASE_RE = re.compile(r"\[(\d+\.\d+\.\d+)\](?:\s+-\s+(\S+))?$")
_SECTION_RE = re.compile(r"^### +(.*?)\s*$")
_ENTRY_RE = re.compile(r"^[-*] +(.*)$")
# The bold lead of an entry and the issue numbers in brackets right after it
_LEAD_RE = re.compile(r"\*\*(.+?)\*\*(\s*\(#\d+(?:,\s*#\d+)*\))?")
# A code span as markdown reads it: a run of backticks to the next run of
# the same length, so ``a ` b`` is one span
_CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
# An issue number: not part of a word, an entity or a URL, nor already a link's text
_ISSUE_RE = re.compile(r"(?<![\w&/\[])#(\d+)\b")
_SENTENCE_END_RE = re.compile(r"[.:](?=\s|$)")


@dataclass(frozen=True)
class Entry:
    """One bullet of a release: its first line without the bullet, and the
    lines under it as written (nested bullets, wrapped text)."""
    text: str
    more: tuple = ()


@dataclass(frozen=True)
class Release:
    version: str            # '0.47.2'
    date: str               # as written after the version: '2026-12-05', or ''
    sections: tuple = ()    # ((heading, (Entry, ...)), ...) in the file's order


def changelog_path() -> Path:
    """The bundled changelog: beside data/ in a build, the repository's own
    from source."""
    return bundle_root() / CHANGELOG


def parse(text: str) -> tuple:
    """The releases in *text*, in its order (newest first as the release
    commit writes it). Text under a heading that names no version, and
    anything before the first heading, belongs to no release."""
    releases, release = [], None
    sections, name, entries = [], "", []

    def close_section():
        nonlocal name, entries
        if entries:
            sections.append((name, tuple(Entry(first, tuple(more)) for first, more in entries)))
        name, entries = "", []

    def close_release():
        nonlocal release, sections
        close_section()
        if release is not None:
            releases.append(Release(release[0], release[1], tuple(sections)))
        release, sections = None, []

    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            close_release()
            named = _RELEASE_RE.match(heading.group(1))
            release = (named.group(1), named.group(2) or "") if named else None
            continue
        if release is None:
            continue
        section = _SECTION_RE.match(line)
        if section:
            close_section()
            name = section.group(1)
            continue
        entry = _ENTRY_RE.match(line)
        if entry:
            entries.append((entry.group(1).strip(), []))
        elif line.strip() and entries:
            entries[-1][1].append(line.rstrip())
        elif line.strip():
            # Text straight under a heading, with no bullet: an entry of its own
            entries.append((line.strip(), []))
    close_release()
    return tuple(releases)


@lru_cache(maxsize=1)
def load() -> tuple:
    """The bundled changelog's releases; none when the file is missing or
    cannot be read, so that the window says so and the app carries on."""
    try:
        text = changelog_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    return parse(text)


def recent(releases=None, limit: int = RECENT_RELEASES) -> tuple:
    """The newest *limit* of *releases* (the bundled ones by default)."""
    releases = load() if releases is None else releases
    return tuple(releases[:limit])


def _pieces(text: str):
    """*text* in order as (piece, whether it is a code span)."""
    at = 0
    for span in _CODE_SPAN_RE.finditer(text):
        yield text[at:span.start()], False
        yield span.group(0), True
        at = span.end()
    yield text[at:], False


def link_issues(text: str) -> str:
    """*text* with each ``#123`` made a markdown link to the issue (GitHub
    sends a pull request's number on to the pull request), outside code
    spans."""
    return "".join(piece if code else _ISSUE_RE.sub(rf"[#\1]({ISSUE_URL}\1)", piece)
                   for piece, code in _pieces(text))


def plain_angles(text: str) -> str:
    """*text* with each ``<`` outside a code span escaped, so that it is
    shown. Qt's markdown reader takes ``<owner>`` for raw HTML, and with it
    drops the rest of the entry, its nested bullets included (PySide6
    6.12.0: ``- raw <owner> gone, and this`` shows as ``raw``). The
    entries so far write such a word inside a code span, where it is safe,
    but nothing holds a later one to that."""
    return "".join(piece if code else piece.replace("<", "\\<")
                   for piece, code in _pieces(text))


def _shown(text: str) -> str:
    """A line of an entry as the window's markdown has it."""
    return link_issues(plain_angles(text))


def headline(text: str) -> str:
    """What an entry says in a line: its bold lead, unbolded, with the issue
    numbers that follow it; for an entry with no bold lead its first
    sentence, cut at a word near HEADLINE_MAX when that is longer."""
    lead = _LEAD_RE.match(text)
    if lead:
        return lead.group(1).rstrip(" .:") + (lead.group(2) or "")
    # A sentence ends outside a code span: `Encounter.log: 3` is one word
    first = ""
    for piece, code in _pieces(text):
        end = None if code else _SENTENCE_END_RE.search(piece)
        if end:
            first += piece[:end.start()]
            break
        first += piece
    if len(first) > HEADLINE_MAX:
        cut = first.rfind(" ", 0, HEADLINE_MAX)
        first = first[:cut if cut > 0 else HEADLINE_MAX].rstrip(" ,;") + "…"
        if first.count("`") % 2:
            first += "`"   # the cut fell inside a code span: close it
    return first


def release_heading(release: Release, running: str = "") -> str:
    """'0.47.2 · 5 December 2026', and ' · the version you have' for the
    release that is *running*. A date that cannot be read is left out."""
    parts = [release.version]
    when = format_release_date(release.date)
    if when:
        parts.append(when)
    if running and release.version == running:
        parts.append("the version you have")
    return " · ".join(parts)


def to_markdown(releases, details: bool = False, running: str = "") -> str:
    """*releases* as markdown for the window: a heading for each release,
    its sections, and under each the entries, as headlines or, with
    *details*, in full; issue numbers are links either way."""
    out = []
    for release in releases:
        out += [f"## {release_heading(release, running)}", ""]
        for name, entries in release.sections:
            if name:
                out += [f"### {name}", ""]
            for entry in entries:
                if details:
                    out.append("- " + _shown(entry.text))
                    out += [_shown(line) for line in entry.more]
                else:
                    out.append("- " + _shown(headline(entry.text)))
            out.append("")
    return "\n".join(out).rstrip() + "\n" if out else ""


def full_changelog_url(releases=None) -> str:
    """The whole changelog on GitHub, as it stood at the newest bundled
    release (main's when there is none)."""
    releases = load() if releases is None else releases
    return changelog_url(f"v{releases[0].version}" if releases else "")

"""
Update check against GitHub releases (stdlib only, no extra dependencies).

Queries the repository's latest release and compares its tag against the
running version. Network problems are never fatal: every failure is a
result the caller can read, and the app carries on.

Design: the check repeats every 15 minutes while the app runs (issue #56,
2026-10-26; gui/update_poller.py has the schedule), so it is conditional.
GitHub returns an ``ETag`` with every reply; sent back as
``If-None-Match``, an unchanged release is answered ``304 Not Modified``
with no body. GitHub limits unsigned requests to 60 an hour per address
and does not count a 304 against that limit, so four checks an hour cost
nothing while nothing changes, and a household of several copies behind
one address stays far under the limit; a plain GET each time would spend
four of the 60 per copy for a few KB of unchanged JSON. A limit reply
(403 or 429) names a reset time in ``X-RateLimit-Reset`` (epoch seconds)
or ``Retry-After`` (seconds); the result carries it, capped at an hour
from now, and the poller makes no request before then. The ETag is kept
for the run only, so each start sends one full request.

The release body is GitHub's generated notes (one line per pull request
and a compare link), shown in the ⓘ popup beside the Update button; the
release date comes from ``published_at``.

Two channels (issue #134, 2026-10-29). Stable reads ``/releases/latest``,
which GitHub never points at a prerelease or a draft, so it follows a
release made Stable, or taken back, exactly. Beta reads the newest ten
releases (``/releases?per_page=10``, about 80 KB for a full reply, then
304s like the latest endpoint) and offers the highest version among them,
prerelease or not. Every release is published as a prerelease, a beta, and
a promotion makes one a full release (scripts/promote_release.py), so Beta
gets each release at once and Stable the ones made Stable; until the first
beta (0.26.0 and before) every release was a full one. A demoted release
is a draft again, which neither endpoint shows without a login. A release
counts only when its tag is exactly
``vX.Y.Z``: the list also carries data releases (``esobuild-assets-<update>-
<date>``), and a search for three dotted numbers anywhere in a tag would
read any such tag as a version. Neither channel offers a version lower
than the one running, so someone who leaves Beta keeps the version they
have until a Stable release passes it.

A version the user skips is never offered again, however many they skip.
Beta then offers the release below it, when that is newer than the running
one and not skipped too: a bad beta skipped does not hide a good one (the
maintainer's decision of 2026-12-14, issue #398). Stable has one release to
offer, so there a skip means nothing until the next. The setting holds the
versions as text, the last skipped first ("0.29.0 0.28.0"), and not as a
list: up to 0.59.0 it held one version and was read by a search for the
first, so an older app started on the same settings keeps to the last skip,
where a list would end each of its checks in an error. A check says which
release it passed over (``CheckResult.skipped``), so that About, where the
user asked, can tell a skipped release from none at all (issue #450).

A download is checked before anything runs it (issue #387). GitHub's reply
gives each file's ``size`` and a SHA-256 of it (``digest``; all 290 files of
the 99 releases up to 0.58.0 have both), so the check costs no request. It
is needed because a connection lost on the way raises nothing: ``read(n)``
on the reply returns what came and then an empty chunk, the same as at the
end of a whole file (tried on Python 3.13.17 and 3.14.10 with a server that
sent 500,000 of the 1,000,000 bytes it announced). Up to 0.58.0 the app
started that half file as the installer and closed. The checksum is taken
from the file on disk once it is closed, not from the chunks as they arrive:
it is the file that will be run, and reading 52 MB back took 30 ms.

The check finds a file damaged on its way here, not one tampered with at its
source: the checksum comes from the same release as the file, so whoever can
replace one can replace the other. Only a signed installer would show that,
and ours is not signed. So a reply without a checksum still lets the update
through when its size is right (the maintainer's decision of 2026-12-14).
Refusing would end one-click updates for every installed copy should GitHub
ever drop the field, and the checksum was no defence against a tampered
release to begin with.
"""

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Optional

GITHUB_REPO = "brainsnorkel/eso-live-encounterlog-sets-abilities"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=10"
# The update channels (issue #134): key, name, what it offers. Settings and
# About show these words; CHANNELS is derived so the two cannot disagree.
CHANNEL_CHOICES = (
    ("stable", "Stable", "releases that have been in use for a while"),
    ("beta", "Beta", "every release, as soon as it is published"),
)
CHANNELS = tuple(key for key, _name, _offers in CHANNEL_CHOICES)
DEFAULT_CHANNEL = "stable"
# Release asset that carries the update on each platform: (name prefix, suffix).
# Windows gets the installer; Linux the tarball; macOS the zip of the app for
# Apple Silicon (issue #32). Other platforms have no build. A release without
# this platform's asset is not offered, so a Mac is told of no release older
# than the first that carries the zip. Only Windows downloads the asset
# (main_window.HAS_INSTALLER); elsewhere the button opens the release page.
PLATFORM_ASSETS = {
    "win32": ("esolog-tail-windows-setup", ".exe"),
    "linux": ("esolog-tail-linux-x86_64", ".tar.gz"),
    "darwin": ("esolog-tail-macos-arm64", ".zip"),
}
_TIMEOUT_S = 10
_MAX_WAIT_S = 3600          # the longest a rate-limit reply can hold checks off
_RATE_LIMIT_CODES = (403, 429)
_VERSION_RE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
_TAG_RE = re.compile(r"v(\d+)\.(\d+)\.(\d+)")   # a release tag, matched whole
_SHA256_RE = re.compile(r"sha256:([0-9a-f]{64})", re.IGNORECASE)   # an asset's digest

# Why a download did not give a file to run (download_file)
DOWNLOAD_FAILED = "download failed"
DOWNLOAD_DAMAGED = "download damaged"


@dataclass
class UpdateInfo:
    version: str          # e.g. "0.4.0"
    tag: str              # e.g. "v0.4.0"
    installer_url: str    # browser_download_url of this platform's asset
    installer_name: str   # asset filename
    notes: str            # release body (may be empty)
    page_url: str         # html_url of the release
    published: str = ""   # published_at as GitHub gives it (ISO 8601), may be empty
    installer_size: int = 0      # the asset's bytes; 0 when the reply names none
    installer_sha256: str = ""   # its SHA-256 in lower-case hex; "" when the reply has none


@dataclass
class FetchResult:
    """What one request to a releases endpoint came back with."""
    release: Optional[dict] = None     # the latest endpoint's full reply
    releases: Optional[list] = None    # the releases endpoint's full reply
    etag: Optional[str] = None         # the validator to send next time
    not_modified: bool = False         # 304: the release is as it was
    retry_at: Optional[float] = None   # epoch seconds: no request before this
    error: Optional[str] = None        # anything else that went wrong


@dataclass
class CheckResult:
    """A fetch read against the running version."""
    info: Optional[UpdateInfo] = None  # a newer, unskipped release with this platform's asset
    skipped: Optional[UpdateInfo] = None  # no info, but for this newer one the user skipped
    etag: Optional[str] = None
    not_modified: bool = False
    retry_at: Optional[float] = None
    error: Optional[str] = None


def parse_version(text: str) -> Optional[tuple]:
    match = _VERSION_RE.search(text or "")
    if not match:
        return None
    return tuple(int(g) for g in match.groups())


def parse_versions(text) -> set:
    """Every version named in *text*, as parse_version gives one."""
    return {tuple(int(g) for g in found) for found in _VERSION_RE.findall(str(text or ""))}


def add_skipped(skipped, version: str) -> str:
    """The setting ``update.skip_version`` (*skipped*) with *version* added
    in front of the versions it holds already (see the module's docstring)."""
    earlier = (".".join(found) for found in _VERSION_RE.findall(str(skipped or "")))
    return " ".join([version, *(v for v in earlier if v != version)])


def is_newer(candidate: str, current: str) -> bool:
    cand = parse_version(candidate)
    cur = parse_version(current)
    if cand is None or cur is None:
        return False
    return cand > cur


def normalize_channel(value) -> str:
    """The configured update channel; Stable for anything unknown."""
    return value if value in CHANNELS else DEFAULT_CHANNEL


def _asset_size(asset: dict) -> int:
    """The bytes GitHub says the file has, or 0 when it does not say."""
    size = asset.get("size")
    return size if isinstance(size, int) and size > 0 else 0


def _asset_sha256(asset: dict) -> str:
    """The file's SHA-256 from its ``digest`` ("sha256:<64 hex digits>"), or
    "" for none and for any other kind, which could not be compared."""
    match = _SHA256_RE.fullmatch(str(asset.get("digest") or ""))
    return match.group(1).lower() if match else ""


def release_to_update_info(release: dict,
                           platform: Optional[str] = None,
                           allow_prerelease: bool = False) -> Optional[UpdateInfo]:
    """Extract UpdateInfo from a GitHub release JSON dict, or None.

    None also for a draft, for a prerelease unless *allow_prerelease* (the
    Beta channel), for a tag that is not exactly ``vX.Y.Z``, and when the
    release has no asset for *platform* (default: the running one).
    """
    if not isinstance(release, dict) or release.get("draft"):
        return None
    if release.get("prerelease") and not allow_prerelease:
        return None
    tag = release.get("tag_name") or ""
    match = _TAG_RE.fullmatch(tag)
    if match is None:
        return None
    version = tuple(int(g) for g in match.groups())
    wanted = PLATFORM_ASSETS.get(platform or sys.platform)
    if wanted is None:
        return None
    prefix, suffix = wanted
    installer = None
    for asset in release.get("assets") or []:
        name = asset.get("name") or ""
        if name.startswith(prefix) and name.endswith(suffix):
            installer = asset
            break
    if installer is None:
        return None
    return UpdateInfo(
        version=".".join(str(part) for part in version),
        tag=tag,
        installer_url=installer.get("browser_download_url") or "",
        installer_name=installer.get("name") or "",
        notes=(release.get("body") or "").strip(),
        page_url=release.get("html_url") or "",
        published=release.get("published_at") or "",
        installer_size=_asset_size(installer),
        installer_sha256=_asset_sha256(installer),
    )


def newest_release(releases, platform: Optional[str] = None,
                   skip_version: Optional[str] = None) -> Optional[UpdateInfo]:
    """The highest version in *releases* (the releases endpoint's list) that
    carries *platform*'s asset, prerelease or not; never a draft, and never
    a version named in *skip_version*, so skipping a bad beta still offers
    the release below it when that one is newer than the running version."""
    skipped = parse_versions(skip_version)
    best = None
    for release in releases or []:
        info = release_to_update_info(release, platform, allow_prerelease=True)
        if info is None or parse_version(info.version) in skipped:
            continue
        if best is None or parse_version(info.version) > parse_version(best.version):
            best = info
    return best


_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


def format_release_date(published: str) -> str:
    """'2026-10-26T00:23:57Z' -> '26 October 2026'; '' when unreadable.
    The month is named from a list here, not by strftime, which follows
    the process locale, and Qt sets that from the environment on Linux
    and macOS as the application starts: in an app that is in English the
    date would read 'Dezember' on a German system. The date is read
    without strptime for the same reason: under a locale it cannot make
    sense of (Windows' 'de-DE' as LC_TIME) it raises for every date, and
    the release would show none."""
    try:
        day = date.fromisoformat((published or "")[:10])
    except ValueError:
        return ""
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def changelog_url(tag: str) -> str:
    """The changelog as it stood at *tag*, on GitHub."""
    return f"https://github.com/{GITHUB_REPO}/blob/{tag or 'main'}/CHANGELOG.md"


def compare_url(installed: str, tag: str) -> str:
    """Every change from the running version to *tag*, on GitHub."""
    return f"https://github.com/{GITHUB_REPO}/compare/v{installed}...{tag}"


def _retry_at(headers) -> Optional[float]:
    """When a limit reply says to come back, capped at an hour from now;
    None when it names no time (or one already past)."""
    now = time.time()
    retry_after = (headers.get("Retry-After") or "").strip() if headers else ""
    reset = (headers.get("X-RateLimit-Reset") or "").strip() if headers else ""
    try:
        if retry_after:
            when = now + float(retry_after)
        elif reset:
            when = float(reset)
        else:
            return None
    except ValueError:
        return None
    if when <= now:
        return None
    return min(when, now + _MAX_WAIT_S)


def fetch_latest_release(etag: Optional[str] = None) -> FetchResult:
    """One request for the latest release; conditional when *etag* is given."""
    body, result = _fetch(LATEST_RELEASE_URL, etag)
    result.release = body
    return result


def fetch_releases(etag: Optional[str] = None) -> FetchResult:
    """One request for the newest releases (the Beta channel), conditional
    when *etag* is given; a full reply's list is in ``releases``."""
    body, result = _fetch(RELEASES_URL, etag)
    if isinstance(body, list):
        result.releases = body
    elif body is not None:
        result.error = "unexpected reply"
    return result


def _fetch(url: str, etag: Optional[str]):
    """One conditional GET: (the parsed JSON of a full reply or None, the
    result with everything but the body)."""
    headers = {"User-Agent": "esolog-tail-update-check",
               "Accept": "application/vnd.github+json"}
    if etag:
        headers["If-None-Match"] = etag
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            body = json.loads(response.read().decode("utf-8", errors="replace"))
            return body, FetchResult(etag=response.headers.get("ETag") or etag)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return None, FetchResult(not_modified=True, etag=etag)
        if exc.code in _RATE_LIMIT_CODES:
            return None, FetchResult(retry_at=_retry_at(exc.headers),
                                     error=f"rate limited ({exc.code})")
        return None, FetchResult(error=f"HTTP {exc.code}")
    except Exception as exc:
        return None, FetchResult(error=str(exc) or exc.__class__.__name__)


def check_for_update(current_version: str,
                     skip_version: Optional[str] = None,
                     etag: Optional[str] = None,
                     channel: str = DEFAULT_CHANNEL) -> CheckResult:
    """The channel's newest release read against *current_version*:
    ``info`` is set when a newer, unskipped release with this platform's
    asset exists, and ``skipped`` when the only newer ones were skipped (the
    newest of them); ``not_modified`` when GitHub confirmed the reply *etag*
    stood for; ``retry_at`` and ``error`` as the fetch reported them. The
    *etag* must come from a check on the same channel (two endpoints)."""
    if normalize_channel(channel) == "beta":
        fetched = fetch_releases(etag)
        replied = fetched.releases is not None
        newest = newest_release(fetched.releases)
        info = newest_release(fetched.releases, skip_version=skip_version)
    else:
        fetched = fetch_latest_release(etag)
        replied = fetched.release is not None
        newest = info = release_to_update_info(fetched.release) if replied else None
    result = CheckResult(etag=fetched.etag, not_modified=fetched.not_modified,
                         retry_at=fetched.retry_at, error=fetched.error)
    if not replied:
        return result
    if (info is not None and is_newer(info.version, current_version)
            and parse_version(info.version) not in parse_versions(skip_version)):
        result.info = info
    elif newest is not None and is_newer(newest.version, current_version):
        result.skipped = newest   # newer, and only a skip keeps it from being offered
    return result


def _is_whole(path, size: int, sha256: str) -> bool:
    """Whether the file at *path* has *size* bytes and the checksum *sha256*;
    a size of 0 or a checksum of "" is not known, and not checked."""
    if size and os.path.getsize(path) != size:
        return False
    if not sha256:
        return True
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == sha256


def download_file(url: str, dest_path, progress=None,
                  size: int = 0, sha256: str = "") -> Optional[str]:
    """Stream *url* to *dest_path*; progress(done, total) per chunk.

    None when the whole file arrived: *size* bytes (as many as the server
    announced when *size* is 0) whose checksum is *sha256*, when one is
    given. Otherwise the reason, DOWNLOAD_FAILED or DOWNLOAD_DAMAGED: what
    did arrive must not be run, and is deleted unless another program (a
    virus scanner, say) has it open, when Windows refuses.
    """
    request = urllib.request.Request(
        url, headers={"User-Agent": "esolog-tail-update-check"})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with open(dest_path, "wb") as out:
                while True:
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    if progress is not None:
                        progress(done, total)
        if _is_whole(dest_path, size or total, sha256):
            return None
        error = DOWNLOAD_DAMAGED
    except Exception:
        error = DOWNLOAD_FAILED
    try:
        os.unlink(dest_path)
    except OSError:
        pass
    return error

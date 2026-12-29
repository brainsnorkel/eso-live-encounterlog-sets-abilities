#!/usr/bin/env python3
"""Print the facts the review of the build and release path rests on, so that
each can be taken again with one command (issue #390, part 1.3).

Design: nothing between a dependency and a player's machine is recorded
anywhere but in settings pages and in the log of a build. The requirements
files hold floors, so what a release shipped is whatever was newest on the
day; seven of the eight actions follow a tag their authors can move; and
who may merge, tag or publish is a matter of repository settings that no
file in the repository shows. The security review needed all of that in one
place, read the same way each time, and so does anyone who later asks "has
something changed that nobody asked for?" (the "looking back" control of
part 1.4). This script reads and prints. It changes nothing.

Four groups of facts:

- **The workflows**, read from the checkout: every job, the token rights it
  asks for, every action it uses and whether the reference is a full commit
  id (the only kind its author cannot move), and every ``pip install`` that
  names a package with no version at all.
- **The repository's settings**, read with the GitHub CLI: rulesets, the
  Actions policy, the security switches, environments and their rules, and
  how many collaborators, deploy keys, webhooks, secrets and variables there
  are.
- **What a tag's build installed** (``--tag``): from that run's log, the
  packages ``pip`` reported per job, the Python and runner image, and the
  commit each action reference resolved to; and, from PyPI, how many days
  old each installed file was when the build ran. The maintainer's choice
  of 2026-12-14 is to keep floors but hold back anything younger than about
  a week, so the age is the number that matters: in the build of v0.59.0
  the youngest was pip at 3.7 days, and three of twenty package versions
  were under seven days old. One of them (platformdirs) goes into the
  installer and another (pyinstaller-hooks-contrib) runs while it is made.
- **Looking back**: remote branches, ``v*`` tags whose commit is not on
  ``main``, every release with a file that arrived after it was published,
  every draft, who uploaded each file of the newest releases, of GitHub's
  latest and of any release that is not a ``v*`` tag, each build of a
  release tag that was built more than once, run again or started by hand,
  the advisories GitHub's database holds for each action in use, the
  commits of the last 30 days that touch the build, the scripts the
  workflows run or the instruction files, and whether every download link
  of the live home page still points at this repository's own releases.

**Not read is never printed as none.** A setting, a list, a log or a git
answer that could not be read is printed as "not read". The two mean
different things, and "no rulesets" from a login that may not see them
would be a false comfort.

A second build of a tag is looked for because of what it would do. The
release job publishes to the tag it runs on. The action it uses
(softprops/action-gh-release, read at the pinned commit, ``src/github.ts``)
deletes and uploads again any file of the same name (``overwrite_files``
defaults to true) and sets the pre-release flag from the workflow's input,
which is always true. So a re-run of a tag's build, or a run started by hand
on a tag, would replace a published release's files with a build from that
day's packages and take a Stable release back to beta. That is read from
the action's source and was not tried. GitHub's list of runs gives a run
that was run again once, with its last attempt's outcome, so each earlier
attempt is read on its own and counted. On 2026-12-14, of 93 builds of a tag
none had succeeded twice, and of the 294 files of 101 releases the latest
arrived 246 seconds after its release was published: hence ten minutes as
the line between a file of the release and a file that came later. A
release made a draft and published again most likely gets a new publishing
time (not tried), so a file replaced in between would read as on time:
every draft is therefore listed.

The advisories are looked up here because Dependabot's alerts skip an action
that is pinned to a commit. Once the actions are pinned, nothing else would
say that a pinned version has a known hole.

A package's age is the age of the file pip downloaded, as the log names it,
and not of the version: a wheel added later to an old version would
otherwise read as old. Where the log does not name the file, the newest
file of the version is used and the line says so.

The log's own lines are trusted for what was installed ("Successfully
installed a-1.0 b-2.0"): pip prints them after the fact, and a build has no
other record. A package name is split from its version at the last hyphen,
which is right for every name pip prints, since a version never holds one.

The workflow files are read line by line, not with a YAML parser, which the
standard library lacks. A job is a key at the indent of the first key under
``jobs:``; a comment after a key, a quoted ``uses:``, a quoted
``permissions:`` value and a ``permissions: { ... }`` on one line are read.
Anchors, a quoted job name, and a key spread over lines in some other way,
are not.

Needs git. The settings, ``--tag`` and the releases need the GitHub CLI,
logged in; without it those groups say so and the rest is printed.
``--no-network`` prints the first group only. Standard library only.

    python scripts/build_release_facts.py
    python scripts/build_release_facts.py --tag v0.59.0
    python scripts/build_release_facts.py --no-network
"""

import argparse
import http.client
import json
import re
import shlex
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "brainsnorkel/eso-live-encounterlog-sets-abilities"
WORKFLOW_DIR = ROOT / ".github" / "workflows"
RELEASE_WORKFLOW = "build-installers.yml"
# The live home page; scripts/build_site.py builds it and names the same address
HOME_PAGE = "https://xop.co/eso-live-encounterlog-sets-abilities/"
_DOWNLOAD_RE = re.compile(r"\.(?:exe|msi|zip|tar\.gz|dmg|appimage)(?:[?#]|$)", re.IGNORECASE)
_TIMEOUT_S = 45
YOUNG_DAYS = 7
NOT_READ = "not read"

_SHA_RE = re.compile(r"[0-9a-f]{40}")
_KEY_RE = re.compile(r"^(\s*)([A-Za-z0-9_-]+):\s*(?:#.*)?$")
_JOBS_RE = re.compile(r"^jobs:\s*(?:#.*)?$")
_USES_RE = re.compile(r"""^\s*(?:-\s*)?uses:\s*["']?([^\s#"']+)""")
_PIP_RE = re.compile(r"\b(?:pip3?|uv\s+pip)\s+install\b")
_SPEC_RE = re.compile(r"[<>=!~]")
_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[^\]]*\])?")
_SCRIPT_RE = re.compile(r"scripts[\\/][\w.\\/-]+\.(?:py|ps1)\b")
# pip options whose value is the next word, so that the value is not read
# as a package
_VALUE_OPTIONS = frozenset((
    "-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-i", "--index-url",
    "--extra-index-url", "-f", "--find-links", "--only-binary", "--no-binary", "--uploaded-prior-to",
    "--python-version", "--platform", "--abi", "--implementation", "-t", "--target", "--prefix",
    "--root", "--report", "--cache-dir", "--trusted-host", "--upgrade-strategy", "--progress-bar"))
_SHELL_STOPS = frozenset(("&&", "||", ";", "|", "&"))
# A release tag, as scripts/release_guard.py accepts one
_TAG_RE = re.compile(r"v\d+\.\d+\.\d+")


# ---- the workflows, from the checkout ----

def workflow_files() -> list:
    """Every workflow file of the checkout. GitHub runs ``.yaml`` as it runs
    ``.yml``."""
    return sorted(path for path in WORKFLOW_DIR.glob("*") if path.suffix in (".yml", ".yaml"))


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _jobs(text: str) -> list:
    """(job name, its lines) for each job of a workflow file; the lines
    outside ``jobs:`` come first under the name ''."""
    head, jobs, indent, in_jobs = [], [], None, False
    for line in text.splitlines():
        if _JOBS_RE.match(line):
            in_jobs = True
            continue
        bare = line.strip()
        if in_jobs and bare and not bare.startswith("#") and _indent(line) == 0:
            in_jobs = False  # a top-level key after the jobs
        if not in_jobs:
            head.append(line)
            continue
        match = _KEY_RE.match(line)
        if match and indent is None:
            indent = len(match.group(1))
        if match and len(match.group(1)) == indent:
            jobs.append((match.group(2), []))
        elif jobs:
            jobs[-1][1].append(line)
    return [("", head), *jobs]


def workflow_jobs(text: str) -> list:
    """The names of a workflow's jobs, in the file's order."""
    return [name for name, _lines in _jobs(text) if name]


def workflow_uses(text: str) -> list:
    """Every action a workflow uses: (job, action, reference, pinned).
    *pinned* is True only for a full 40-character commit id. A reusable
    workflow a job calls is listed the same way."""
    found = []
    for job, lines in _jobs(text):
        for line in lines:
            match = _USES_RE.match(line)
            if match:
                action, _, ref = match.group(1).partition("@")
                found.append((job, action, ref, bool(_SHA_RE.fullmatch(ref))))
    return found


def _permissions(lines: list):
    """The ``permissions`` of one job's lines (or of the workflow's own),
    or None when it sets none. Only a key at the level of the job's own
    keys counts, so a step's input of that name is not read as one. A
    comment after the key is dropped before the value is read: taken as the
    value, it would hide the rights listed on the lines below it."""
    level = next((_indent(line) for line in lines
                  if line.strip() and not line.strip().startswith("#")), None)
    block, inside = {}, False
    for line in lines:
        bare = line.strip()
        if not bare or bare.startswith("#"):
            continue
        if not inside:
            match = re.match(r"permissions:\s*(.*)$", bare) if _indent(line) == level else None
            if not match:
                continue
            inline = re.sub(r"(^|\s)#.*$", "", match.group(1)).strip()
            if inline.startswith("{"):
                for part in inline.strip("{} ").split(","):
                    scope, colon, value = part.partition(":")
                    if colon:
                        block[scope.strip()] = value.strip().strip("'\"")
                return block
            if inline:
                return {"*": inline.strip("'\"")}
            inside = True
            continue
        if _indent(line) <= level:
            break
        scope, _, value = bare.partition(":")
        block[scope.strip()] = value.split("#")[0].strip().strip("'\"")
    return block if inside else None


def workflow_permissions(text: str) -> dict:
    """The token rights each job asks for, as ``{job: {scope: level}}``;
    the workflow's own default is under ''. A job with no block of its own
    is left out: it gets the workflow's default. An empty block is kept: it
    asks for no rights at all. ``read-all`` and ``write-all`` are under
    ``'*'``."""
    rights = {}
    for job, lines in _jobs(text):
        block = _permissions(lines)
        if block is not None:
            rights[job] = block
    return rights


def _joined(lines: list) -> list:
    """*lines* with each line that ends in a backslash joined to the next."""
    whole, carry = [], ""
    for line in lines:
        line = carry + line.split("#")[0].rstrip()
        if line.endswith("\\"):
            carry = line[:-1] + " "
            continue
        whole.append(line)
        carry = ""
    if carry:
        whole.append(carry)
    return whole


def unversioned_installs(text: str) -> list:
    """(job, package) for each package a ``pip install`` names with no
    version at all. A requirements file (``-r``) is not one: its lines
    carry their own floors. Reading stops at the end of the command
    (``&&``, ``;``, ``|``), and a path or an address is not a package."""
    found = []
    for job, lines in _jobs(text):
        for line in _joined(lines):
            for match in _PIP_RE.finditer(line):
                rest = line[match.end():]
                try:
                    words = shlex.split(rest)
                except ValueError:
                    words = rest.split()
                skip = False
                for word in words:
                    last = word.endswith(";")
                    word = word.rstrip(";")
                    if word in _SHELL_STOPS:
                        break
                    if skip:
                        skip = False
                    elif word in _VALUE_OPTIONS:
                        skip = True
                    elif (not word.startswith("-") and not _SPEC_RE.search(word)
                          and _NAME_RE.fullmatch(word)):
                        found.append((job, word))
                    if last:
                        break
    return found


def workflow_scripts(text: str) -> list:
    """The repository's own scripts a workflow names, so that a change to
    one counts as a change to the build. Python's and PowerShell's, written
    with either slash, since the Windows jobs use both."""
    return sorted({name.replace("\\", "/") for name in _SCRIPT_RE.findall(text)})


def requirements(text: str) -> list:
    """(name, what follows it) for each requirement line. A line that is an
    option (``-r other.txt``, ``--hash=...``) is given whole, so that it is
    seen and not read as a package."""
    found = []
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        match = re.match(r"([A-Za-z0-9][A-Za-z0-9_.-]*(?:\[[^\]]*\])?)\s*(.*)", line)
        found.append((match.group(1), match.group(2).strip()) if match
                     else (line, "(an option, not a package)"))
    return found


# ---- a build's log ----

def _log_lines(log: str):
    """(job, message) for each line of ``gh run view --log``, which is
    job, step and text separated by tabs; the text starts with a time."""
    for line in log.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            yield parts[0], parts[2].partition(" ")[2]


def installed_from_log(log: str) -> dict:
    """``{job: [(name, version), ...]}`` from pip's "Successfully installed"
    lines, in the order pip printed them."""
    found = {}
    for job, message in _log_lines(log):
        if message.startswith("Successfully installed "):
            for word in message.split()[2:]:
                name, hyphen, version = word.rpartition("-")
                if hyphen:
                    found.setdefault(job, []).append((name, version))
    return found


def downloads_from_log(log: str) -> dict:
    """``{job: [file name, ...]}``: every wheel or source archive pip said it
    downloaded or took from its cache."""
    found = {}
    pattern = re.compile(r"(?:Downloading|Using cached) (\S+?\.(?:whl|tar\.gz|zip))(?=\s|$)")
    for job, message in _log_lines(log):
        match = pattern.search(message)
        if match:
            name = match.group(1).rsplit("/", 1)[-1]
            if name not in found.setdefault(job, []):
                found[job].append(name)
    return found


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def installed_file(name: str, version: str, downloaded: list):
    """The file among *downloaded* that holds *version* of *name*, or None.
    A wheel is ``name-version-...whl`` and a source archive
    ``name-version.tar.gz``, with the name's hyphens as underscores."""
    for filename in downloaded:
        parts = filename.split("-")
        if len(parts) < 2 or _norm(parts[0]) != _norm(name):
            continue
        if parts[1] == version or parts[1] in (f"{version}.tar.gz", f"{version}.zip"):
            return filename
    return None


def actions_from_log(log: str) -> dict:
    """``{job: [(action, reference, commit), ...]}``: the commit each action
    reference resolved to when the job ran."""
    found = {}
    pattern = re.compile(r"Download action repository '([^'@]+)@([^']+)' \(SHA:([0-9a-f]{40})\)")
    for job, message in _log_lines(log):
        match = pattern.search(message)
        if match:
            found.setdefault(job, []).append(match.groups())
    return found


def tools_from_log(log: str) -> dict:
    """``{job: {what: version}}`` for the Python, the runner image, Inno
    Setup and pip, each as the log names it first. setup-python prints
    "Successfully set up CPython" whether it downloaded that Python or found
    it on the runner. When it downloads one it also installs the newest pip
    of the day ("Successfully installed pip" in the log of v0.59.0's build),
    before any step of the workflow runs; when the runner already has the
    Python it does not (v0.53.0's). In both, the workflow's own upgrade step
    then prints "Requirement already satisfied: pip", which is where the pip
    in use is read from."""
    patterns = {
        "python": re.compile(r"^Successfully set up CPython \((\d+\.\d+\.\d+)\)"),
        "image": re.compile(r"^Image: (\S+)"),
        "inno setup": re.compile(r"^Compiler engine version: Inno Setup (\S+)"),
        "pip": re.compile(r"^Requirement already satisfied: pip in .* \((\d[\d.]*)\)$"),
    }
    found = {}
    for job, message in _log_lines(log):
        for what, pattern in patterns.items():
            match = pattern.match(message)
            if match:
                found.setdefault(job, {}).setdefault(what, match.group(1))
    return found


def _time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def age_days(uploaded: str, at: str) -> float:
    """Days between a package's upload and a build's start, both ISO times."""
    return (_time(at) - _time(uploaded)).total_seconds() / 86400


def file_age(times: dict, filename, at: str) -> tuple:
    """(days old at *at*, whether the file itself was found) for an installed
    file, from *times*, a version's ``{file name: upload time}``. A file the
    log did not name is given the age of the version's newest file, the
    cautious reading."""
    if filename in times:
        return age_days(times[filename], at), True
    return age_days(max(times.values()), at), False


def download_links(html: str) -> list:
    """(address, ours) for each link of a page that ends like a download;
    *ours* is True when it is a file of one of this repository's releases."""
    ours = f"https://github.com/{REPO}/releases/download/"
    return [(href, href.startswith(ours))
            for href in re.findall(r'href="([^"]+)"', html) if _DOWNLOAD_RE.search(href)]


def stray_tags(ls_remote: str, on_main: set) -> list:
    """The tags of ``git ls-remote --tags`` whose commit is not in *on_main*.
    The remote's own answer is used, not this clone's tags, so a tag that
    was moved on the remote shows even where the clone still has the old
    one. An annotated tag has two lines; the one ending ``^{}`` names its
    commit."""
    commits = {}
    for line in ls_remote.splitlines():
        sha, _, ref = line.partition("\t")
        if not ref.startswith("refs/tags/"):
            continue
        name = ref[len("refs/tags/"):]
        if name.endswith("^{}"):
            commits[name[:-3]] = sha
        else:
            commits.setdefault(name, sha)
    return sorted(tag for tag, sha in commits.items() if sha not in on_main)


def late_files(release: dict, slack_min: float = 10) -> list:
    """(file, minutes) for each file of a release that was uploaded or
    replaced more than *slack_min* minutes after the release was published.
    A draft has no publishing time and so no late file: the report lists
    every draft instead."""
    published = release.get("published_at")
    late = []
    for asset in (release.get("assets") or []) if published else []:
        minutes = age_days(published, asset["updated_at"]) * 1440
        if minutes > slack_min:
            late.append((asset["name"], minutes))
    return late


def tag_builds(runs: list) -> dict:
    """``{tag: [run, ...]}`` for the runs of the release workflow on a plain
    ``vX.Y.Z`` tag, each tag's runs oldest first."""
    builds = {}
    for run in sorted(runs, key=lambda run: run.get("created_at") or ""):
        tag = run.get("head_branch") or ""
        if _TAG_RE.fullmatch(tag):
            builds.setdefault(tag, []).append(run)
    return builds


def repeated_tag_runs(runs: list, earlier: dict | None = None) -> list:
    """(tag, attempts, how many of them succeeded, earlier attempts that
    could not be read, one line per build) for each release tag that was
    built more than once, run again or started by hand. Two successes are
    the case that replaces a release's files. The commit of each build tells
    a tag that was moved from one pushed twice.

    GitHub's list of runs gives a run that was run again once, with the
    outcome of its last attempt. A success run again to a second success
    would so read as one build that succeeded, which is the very case this
    looks for. ``earlier`` therefore holds the outcome of each attempt
    before the last (:func:`earlier_attempts`), and each one counts. An
    attempt it does not hold is counted as not read, never as a failure."""
    found = []
    for tag, builds in tag_builds(runs).items():
        by_hand = any(run.get("event") == "workflow_dispatch" for run in builds)
        again = any((run.get("run_attempt") or 1) > 1 for run in builds)
        if len(builds) < 2 and not by_hand and not again:
            continue
        notes, attempts, successes, unread = [], 0, 0, 0
        for run in builds:
            last = run.get("run_attempt") or 1
            before = list((earlier or {}).get(run.get("id")) or [])
            before += [None] * (last - 1 - len(before))
            attempts += last
            successes += (run.get("conclusion") == "success") + before.count("success")
            unread += before.count(None)
            notes.append(
                ("started by hand" if run.get("event") == "workflow_dispatch" else "pushed")
                + f" {(run.get('created_at') or '')[:10]}, commit {(run.get('head_sha') or '?')[:7]}, "
                + f"{run.get('conclusion') or 'not finished'}"
                + (f", attempt {last}" if last > 1 else "")
                + "".join(f"; attempt {number}: {outcome or NOT_READ}"
                          for number, outcome in enumerate(before, 1)))
        found.append((tag, attempts, successes, unread, notes))
    return found


def advisory_package(action: str):
    """The name GitHub's advisory database knows an action by: its owner
    and repository, without a path inside it. None for an action that is a
    local path or a container image, which the database does not hold."""
    if action.startswith((".", "docker:")):
        return None
    parts = action.split("/")
    return "/".join(parts[:2]) if len(parts) >= 2 else None


def advisory_notes(package: str, advisories: list) -> list:
    """One line per advisory that names *package*: its id, its severity, and
    the versions it covers with the first fixed one."""
    notes = []
    for advisory in advisories:
        ranges = [f"{hit.get('vulnerable_version_range')} (fixed in "
                  f"{hit.get('first_patched_version') or 'no version'})"
                  for hit in advisory.get("vulnerabilities") or []
                  if (hit.get("package") or {}).get("name") == package]
        notes.append(f"{advisory.get('ghsa_id')} {advisory.get('severity')}: "
                     f"{'; '.join(ranges) or 'versions not given'}")
    return notes


# ---- the network ----

def gh(*args):
    """A GitHub CLI call's output, or None when it failed or is not there.
    Tried twice: on 2026-12-14 one call in about twenty failed in its TLS
    handshake and passed when repeated, and a setting that reads as "not
    read" for that reason hides a fact."""
    for _attempt in range(2):
        try:
            done = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=_TIMEOUT_S, check=False)
        except FileNotFoundError:
            return None
        except (OSError, subprocess.TimeoutExpired):
            continue
        if done.returncode == 0:
            return done.stdout
        if "HTTP 4" in done.stderr:  # refused or absent: a second try reads the same
            return None
    return None


def gh_json(path: str):
    """One GitHub API reply as JSON, or None when it could not be read."""
    out = gh("api", path)
    try:
        return json.loads(out) if out else None
    except ValueError:
        return None


def gh_pages(path: str, key: str = "", most: int = 10) -> tuple:
    """(every item of a paged GitHub API list, whether all of it was read).
    *key* names the list inside each reply when the reply is an object."""
    found = []
    for page in range(1, most + 1):
        reply = gh_json(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        items = reply.get(key) if key and isinstance(reply, dict) else reply
        if not isinstance(items, list):
            return found, False
        found.extend(items)
        if len(items) < 100:
            return found, True
    return found, False


def _fetch(address: str):
    """An address's body as text, or None when it could not be read."""
    request = urllib.request.Request(address, headers={"User-Agent": "build-release-facts"})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            return response.read().decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException):
        return None


def pypi_upload_times(name: str, version: str):
    """``{file name: upload time}`` for the files of *version* of *name* on
    PyPI (ISO times), or None when it could not be read."""
    body = _fetch(f"https://pypi.org/pypi/{name}/{version}/json")
    try:
        files = (json.loads(body).get("urls") or []) if body else []
    except (ValueError, AttributeError):
        return None
    times = {f.get("filename"): f.get("upload_time_iso_8601") for f in files
             if f.get("filename") and f.get("upload_time_iso_8601")}
    return times or None


def earlier_attempts(runs: list) -> dict:
    """``{run id: [outcome of attempt 1, of attempt 2, ...]}`` up to the
    attempt before the last, for each run that was run again. None stands
    for an attempt that could not be read. One call per earlier attempt:
    on 2026-12-14 one run of a release tag had been run again, once."""
    found = {}
    for run in runs:
        last = run.get("run_attempt") or 1
        if last > 1:
            found[run.get("id")] = [
                (gh_json(f"repos/{REPO}/actions/runs/{run.get('id')}/attempts/{number}") or {})
                .get("conclusion") for number in range(1, last)]
    return found


def _git(*args):
    """A git command's output, or None when it failed."""
    try:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=False)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


# ---- the report ----

def report_workflows(out) -> None:
    out("== The workflows (from this checkout) ==")
    total = pinned = 0
    distinct = set()
    for path in workflow_files():
        text = path.read_text(encoding="utf-8")
        rights, uses = workflow_permissions(text), workflow_uses(text)
        out(f"\n{path.name}: default token rights "
            f"{rights.get('', 'not set (the repository default)')}")
        for job in workflow_jobs(text):
            asked = rights.get(job, "the default")
            out(f"  job {job}: token rights {asked if asked != {} else 'none at all'}")
            for _job, action, ref, is_pinned in (use for use in uses if use[0] == job):
                total += 1
                pinned += is_pinned
                distinct.add(action)
                out(f"    {action}@{ref[:12]}  {'pinned to a commit' if is_pinned else 'FOLLOWS ' + ref}")
        for job, package in unversioned_installs(text):
            out(f"  job {job}: pip installs {package} with no version")
    out(f"\n{len(distinct)} actions, in {total} references; {pinned} of them pinned to a commit.")
    out("\nRequirements:")
    for path in sorted(ROOT.glob("requirements*.txt")):
        for name, spec in requirements(path.read_text(encoding="utf-8")):
            out(f"  {path.name}: {name} {spec}")


def _count(path: str) -> str:
    """How many items a list of the API holds, read to its last page; the
    lists of secrets and variables give their own total."""
    reply = gh_json(f"{path}?per_page=1")
    if isinstance(reply, dict) and isinstance(reply.get("total_count"), int):
        return str(reply["total_count"])
    items, whole = gh_pages(path)
    return str(len(items)) if whole else NOT_READ


def report_settings(out) -> None:
    out("\n== The repository's settings (GitHub CLI) ==")
    base = f"repos/{REPO}"
    repo = gh_json(base)
    if repo is None:
        out(f"{NOT_READ}: the GitHub CLI is missing, not logged in, or may not see this repository")
        return
    out(f"visibility {repo.get('visibility')}, default branch {repo.get('default_branch')}")
    switches = repo.get("security_and_analysis")
    if not isinstance(switches, dict):
        out(f"  the security switches: {NOT_READ} (GitHub shows them only to a login that may "
            "change them)")
    for name, value in sorted((switches or {}).items()):
        out(f"  {name}: {value.get('status')}")
    alerts = gh("api", f"{base}/vulnerability-alerts", "-i")
    out(f"  dependabot alerts: {'on' if alerts and ' 204' in alerts.splitlines()[0] else 'off, or ' + NOT_READ}")
    for label, path in (("private vulnerability reporting", "private-vulnerability-reporting"),
                        ("immutable releases", "immutable-releases"),
                        ("actions policy", "actions/permissions"),
                        ("workflow token default", "actions/permissions/workflow"),
                        ("fork pull request approval", "actions/permissions/fork-pr-contributor-approval")):
        reply = gh_json(f"{base}/{path}")
        out(f"  {label}: {json.dumps(reply, sort_keys=True) if reply is not None else NOT_READ}")
    rulesets = gh_json(f"{base}/rulesets")
    out("Rulesets:" + ("" if isinstance(rulesets, list) and rulesets
                       else f" {NOT_READ}" if not isinstance(rulesets, list) else " none"))
    for item in rulesets if isinstance(rulesets, list) else []:
        rules = gh_json(f"{base}/rulesets/{item.get('id')}")
        if not isinstance(rules, dict):
            out(f"  {item.get('name')}: {NOT_READ}")
            continue
        include = ((rules.get("conditions") or {}).get("ref_name") or {}).get("include")
        out(f"  {rules.get('name')} ({rules.get('target')}, {rules.get('enforcement')}) on {include}; "
            f"bypass {[a.get('actor_type') for a in rules.get('bypass_actors') or []] or 'nobody'}")
        for rule in rules.get("rules") or []:
            detail = rule.get("parameters") or {}
            if rule.get("type") == "pull_request":
                detail = {k: detail.get(k) for k in ("required_approving_review_count",
                                                     "require_code_owner_review",
                                                     "require_last_push_approval")}
            elif rule.get("type") == "required_status_checks":
                detail = {"checks": [c.get("context") for c in detail.get("required_status_checks") or []],
                          "strict": detail.get("strict_required_status_checks_policy")}
            out(f"    {rule.get('type')} {json.dumps(detail, sort_keys=True) if detail else ''}".rstrip())
    environments = (gh_json(f"{base}/environments") or {}).get("environments")
    out("Environments:" + ("" if isinstance(environments, list) and environments
                           else f" {NOT_READ}" if not isinstance(environments, list) else " none"))
    for env in environments if isinstance(environments, list) else []:
        kinds = [r.get("type") for r in env.get("protection_rules") or []]
        out(f"  {env.get('name')}: rules {kinds or 'none'}; "
            f"branch policy {json.dumps(env.get('deployment_branch_policy'), sort_keys=True)}")
        path = f"{base}/environments/{urllib.parse.quote(str(env.get('name')), safe='')}"
        if (env.get("deployment_branch_policy") or {}).get("custom_branch_policies"):
            refs = (gh_json(f"{path}/deployment-branch-policies?per_page=100") or {}).get("branch_policies")
            out("    open to: " + (", ".join(f"{ref.get('type')} {ref.get('name')}" for ref in refs) or "nothing"
                                   if isinstance(refs, list) else NOT_READ))
        out(f"    secrets {_count(f'{path}/secrets')}, variables {_count(f'{path}/variables')}")
    out("Counts: " + ", ".join(f"{label} {_count(f'{base}/{path}')}" for label, path in (
        ("collaborators", "collaborators"), ("deploy keys", "keys"), ("webhooks", "hooks"),
        ("actions secrets", "actions/secrets"), ("actions variables", "actions/variables"))))


def report_tag(tag: str, out) -> None:
    out(f"\n== What the build of {tag} installed ==")
    runs = gh("run", "list", "--repo", REPO, "--workflow", RELEASE_WORKFLOW, "--event", "push",
              "--branch", tag, "--limit", "1",
              "--json", "databaseId,createdAt,startedAt,conclusion,attempt")
    try:
        runs = json.loads(runs) if runs else None
    except ValueError:
        runs = None
    if not runs:
        out(f"{NOT_READ}: no run of the release workflow for that tag, or no GitHub CLI")
        return
    run = runs[0]
    # The log is the last attempt's, and so is ``startedAt``. ``createdAt``
    # is the first attempt's: against it, a package uploaded between two
    # attempts would read as younger than it was, or as not yet uploaded.
    built_at = run.get("startedAt") or run["createdAt"]
    attempt = run.get("attempt") or 1
    out(f"run {run['databaseId']}, started {built_at}, {run['conclusion']}"
        + (f", attempt {attempt}: the log and the ages below are that attempt's" if attempt > 1 else ""))
    log = gh("run", "view", str(run["databaseId"]), "--repo", REPO, "--log")
    if not log:
        out(f"its log: {NOT_READ} (GitHub deletes a log after 90 days; or the run has not "
            "finished, or the call failed)")
        return
    tools, actions, installed = tools_from_log(log), actions_from_log(log), installed_from_log(log)
    downloads = downloads_from_log(log)
    if not installed:
        out("no line of the log says what pip installed: its wording may have changed")
    ages = {}
    for job in sorted(set(tools) | set(actions) | set(installed)):
        out(f"\n  job {job}: " + ", ".join(f"{k} {v}" for k, v in sorted(tools.get(job, {}).items())))
        for action, ref, commit in actions.get(job, []):
            out(f"    {action}@{ref[:12]} was commit {commit[:12]}")
        for name, version in installed.get(job, []):
            filename = installed_file(name, version, downloads.get(job, []))
            if (name, version, filename) not in ages:
                times = pypi_upload_times(name, version)
                ages[(name, version, filename)] = file_age(times, filename, built_at) if times else None
            age = ages[(name, version, filename)]
            out(f"    {name} {version}: " + (
                f"age {NOT_READ}" if age is None else f"{age[0]:.1f} days old at the build"
                + ("" if age[1] else " (its file is not named in the log: the version's newest file)")))
    known = sorted({(age[0], name, version) for (name, version, _file), age in ages.items()
                    if age is not None})
    versions = {(name, version) for name, version, _file in ages}
    if known:
        young = [k for k in known if k[0] < YOUNG_DAYS]
        out(f"\n  {len(versions)} package versions; the youngest was {known[0][1]} {known[0][2]} at "
            f"{known[0][0]:.1f} days; {len({k[1:] for k in young})} were under {YOUNG_DAYS} days old: "
            + (", ".join(f"{n} {v} ({a:.1f})" for a, n, v in young) or "none"))


_NOT_ALL = " (NOT all of them: a page was not read)"


def _look_back_releases(out, detail: int) -> None:
    listed, whole = gh_pages(f"repos/{REPO}/releases")
    if not listed:
        out(f"releases: {NOT_READ}")
        return
    latest = (gh_json(f"repos/{REPO}/releases/latest") or {}).get("tag_name")
    if latest is None:
        out(f"GitHub's latest release: {NOT_READ}")
    for index, release in enumerate(listed):
        tag = release.get("tag_name") or ""
        if (index >= detail and tag != latest and _TAG_RE.fullmatch(tag)
                and not release.get("draft")):
            continue
        kind = "DRAFT" if release.get("draft") else "beta" if release.get("prerelease") else "stable"
        out(f"  {tag} ({kind}{', the latest' if tag == latest else ''}, "
            f"{'immutable' if release.get('immutable') else 'can be edited'}, "
            f"published {release.get('published_at')}, by {(release.get('author') or {}).get('login')})")
        for asset in release.get("assets") or []:
            out(f"    {asset['name']} by {(asset.get('uploader') or {}).get('login')}")
    late = [f"{release.get('tag_name')}: {name} ({minutes:.0f} min)"
            for release in listed for name, minutes in late_files(release)]
    drafts = [release.get("tag_name") or "(no tag)" for release in listed if release.get("draft")]
    out(f"{len(listed)} releases{'' if whole else _NOT_ALL}, "
        f"{sum(bool(release.get('immutable')) for release in listed)} of them immutable; "
        f"drafts: {', '.join(drafts) or 'none'}; files that arrived more than 10 minutes after "
        f"publishing: {', '.join(late) or 'none'}")


def _look_back_runs(out) -> None:
    runs, whole = [], True
    for event in ("push", "workflow_dispatch"):
        found, all_read = gh_pages(
            f"repos/{REPO}/actions/workflows/{RELEASE_WORKFLOW}/runs?event={event}", "workflow_runs")
        runs += found
        whole = whole and all_read
    if not runs and not whole:
        out(f"builds of release tags: {NOT_READ}")
        return
    builds = tag_builds(runs)
    repeated = repeated_tag_runs(
        runs, earlier_attempts([run for tagged in builds.values() for run in tagged]))
    out(f"{sum(len(b) for b in builds.values())} builds of {len(builds)} release tags, among "
        f"{len(runs)} runs of the release workflow{'' if whole else _NOT_ALL}; tags built more "
        "than once, run again or started by hand: " + ("" if repeated else "none"))
    for tag, attempts, successes, unread, notes in repeated:
        out(f"  {tag}: {len(notes)} builds"
            + (f" in {attempts} attempts" if attempts > len(notes) else "")
            + f", {successes} succeeded"
            + (": ITS RELEASE'S FILES WERE REPLACED" if successes > 1 else "")
            + (f"; {unread} earlier attempts {NOT_READ}, any of which may have succeeded"
               if unread else ""))
        for note in notes:
            out(f"    {note}")


def _look_back_advisories(out) -> None:
    out("advisories in GitHub's database for the actions in use:")
    packages = sorted({package for path in workflow_files()
                       for _job, action, _ref, _pinned in workflow_uses(path.read_text(encoding="utf-8"))
                       if (package := advisory_package(action))})
    for package in packages:
        reply = gh_json(f"advisories?ecosystem=actions&affects={package}&per_page=100")
        if not isinstance(reply, list):
            out(f"  {package}: {NOT_READ}")
            continue
        out(f"  {package}: {len(reply) or 'none'}")
        for note in advisory_notes(package, reply):
            out(f"    {note}")


def build_paths() -> list:
    """The paths whose change is a change to the build, the release or what
    an agent is told: the workflows and every script they run, the release
    scripts, the requirements, the installer's files and the instruction
    files."""
    scripts = {script for path in workflow_files()
               for script in workflow_scripts(path.read_text(encoding="utf-8"))}
    scripts |= {"scripts/release.py", "scripts/release_guard.py", "scripts/promote_release.py",
                "scripts/build_site.py", "scripts/build_release_facts.py"}
    return [".github", "requirements.txt", "requirements-build.txt", *sorted(scripts),
            "installer", "esolog-tail.spec", "AGENTS.md", "CLAUDE.md", ".claude"]


def report_look_back(out, releases: int = 8) -> None:
    out("\n== Looking back ==")
    heads = _git("ls-remote", "--heads", "origin")
    out("remote branches: " + (NOT_READ if heads is None else str(
        sum("refs/heads/" in line for line in heads.splitlines()))))
    tags, on_main = _git("ls-remote", "--tags", "origin", "v*"), _git("rev-list", "origin/main")
    out("v* tags of the remote whose commit is not on this clone's origin/main (fetch first, or a "
        "new tag is listed): " + (NOT_READ if tags is None or on_main is None else
                                  ", ".join(stray_tags(tags, set(on_main.split()))) or "none"))
    _look_back_releases(out, releases)
    _look_back_runs(out)
    _look_back_advisories(out)
    changed = _git("log", "--since=30.days", "--format=%h %ad %s", "--date=short", "origin/main",
                   "--", *build_paths())
    out("commits on main in 30 days that touch the build, the scripts it runs, the release scripts "
        "or the instruction files:" + (f" {NOT_READ}" if changed is None else ""))
    for line in [] if changed is None else changed.splitlines() or ["none"]:
        out(f"  {line.strip()}")
    page = _fetch(HOME_PAGE)
    if page is None:
        out(f"home page: {NOT_READ}")
        return
    links = download_links(page)
    foreign = [href for href, ours in links if not ours]
    out(f"home page: {len(links)} download links, "
        + (f"{len(foreign)} NOT to this repository's releases: {', '.join(foreign)}" if foreign
           else "all to this repository's releases"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tag", help="also print what this tag's build installed, e.g. v0.59.0")
    parser.add_argument("--no-network", action="store_true",
                        help="the workflows and requirements only: no GitHub CLI, no PyPI")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    report_workflows(print)
    if not args.no_network:
        report_settings(print)
        if args.tag:
            report_tag(args.tag, print)
        report_look_back(print)
    return 0


if __name__ == "__main__":
    sys.exit(main())

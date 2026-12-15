#!/usr/bin/env python3
"""Make a release's commit, or tag a release once its pull request is merged.

Design (issue #134, task 2.5; the maintainer's decisions 11 and 12 of
2026-10-29): every session cut releases its own way, and almost every pull
request edited the same lines of two shared files, the top of
CHANGELOG.md and docs/design.md, so each merge put every other open pull
request in conflict (24 merges of main into PR branches in five days).
Three changes together end that:

- A change adds its notes as a fragment, ``changelog.d/<issue>-<slug>.md``,
  written under the same ``### Added`` / ``### Changed`` / ``### Fixed``
  headings CHANGELOG.md uses. Two pull requests never edit the same file,
  and the CI check (scripts/changelog_check.py) asks every pull request for
  one.
- ``docs/design.md`` is rebuilt in the release commit only. Between
  releases the docstrings it is built from are the source; a tag whose
  design notes lag the code is refused, here before the tag is made and in
  the tag's workflow run before either build (build_design_doc --check).
- This script makes the release commit's edits the same way every time:
  the version in src/version.py, the fragments gathered under
  ``## [X.Y.Z] - YYYY-MM-DD`` at the top of CHANGELOG.md (an
  ``[Unreleased]`` section a branch from before fragments still carries at
  the top is folded in, not lost), the fragments removed, the design notes
  rebuilt, and one commit, ``chore: release X.Y.Z``. Sections come out in
  Keep a Changelog's order and, within a section, in fragment file name
  order, so the same fragments always give the same text. Everything that
  can refuse (an unreadable fragment, one git does not track yet, a design
  note that cannot be built) is checked before the first file is written,
  so a refusal never leaves a release half made.

The release commit goes inside the last pull request of the release, or one
of its own, since main takes pull requests only. The script refuses to
commit on main or over uncommitted changes, and the version must be higher
than the current one. ``minor`` or ``patch`` picks the next number; the
choice stays the releasing session's (a release with only Fixed entries is
a patch).

A fragment can reach the release branch after the release commit: the
branch must be up to date with main to merge, and a merge of main brings in
whatever merged meanwhile. Its change would ship in the build while its
note waited for the next release. The Changelog check refuses a release
pull request that still holds fragments, and ``--tag`` refuses such a merge
commit; the remedy is to drop the release commit (``git revert``) and run
the script again.

Once the pull request is merged, ``--tag X.Y.Z`` finds the commit on
origin/main that first carries the version (the merge commit, on main's
first-parent line), runs the release job's tag checks on it
(scripts/release_guard.py), checks its design notes and its changelog.d/,
and makes the annotated tag. Pushing the tag publishes a beta to every
install on the Beta channel, so it happens only with ``--push``, and
``--dry-run`` runs every check and makes nothing. ``--watch`` then follows
the tag's workflow run and checks what it published: a pre-release with
all three files, and ``/releases/latest`` (Stable) not moved. The run is
followed to its own end, not to its watcher's (follow, issue #502).
``--watch`` without ``--push`` makes no tag: it follows the run of a tag
that is already on origin and checks its release, for a build whose
terminal was closed or whose run could not be followed. Its checks are a
new beta's, so a release made Stable since is reported as not a
pre-release (and, while it is the newest Stable, as the latest release),
and the script ends with status 1. Making a beta Stable stays
scripts/promote_release.py's, on the maintainer's word.

Needs git; ``--watch`` needs the GitHub CLI, logged in.

    python scripts/release.py minor|patch|X.Y.Z [--date YYYY-MM-DD] [--trailer TEXT] [--dry-run]
    python scripts/release.py --tag X.Y.Z [--dry-run | --push [--watch] | --watch]
"""

import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_design_doc
import release_guard
from promote_release import ASSETS, REPO

ROOT = Path(__file__).resolve().parents[1]
FRAGMENTS = "changelog.d"
FRAGMENT_GUIDE = "README.md"
# Keep a Changelog's sections, in its order
SECTIONS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
# A release with any of these is a minor one; Fixed and Security alone, a patch
MINOR_SECTIONS = ("Added", "Changed", "Deprecated", "Removed")
TAG_MESSAGE = "ESO Log Tail {version}"
RUN_APPEARS_S = 120
# After a watcher that stopped before the run ended, the next is started this
# long after; this many looks at the run in a row with no answer end the
# following (follow)
WATCH_TRIES = 5
WATCH_RETRY_S = 30

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_SECTION_RE = re.compile(r"^###\s+(\S.*?)\s*$")
_RELEASE_HEADING_RE = re.compile(r"^## \[", re.MULTILINE)
_UNRELEASED_RE = re.compile(r"^## \[Unreleased\][^\n]*\n(.*?)(?=^## \[|\Z)",
                            re.MULTILINE | re.DOTALL)


class ReleaseError(Exception):
    """A refusal or a failed step; the message says which."""


# ---- fragments and the changelog ----

def parse_notes(text: str, name: str) -> dict:
    """{section: [entry text]} from Markdown written under ``### Section``
    headings. Text before the first heading, an unknown heading or a
    fragment with no entries is refused: a note filed under no section
    would be dropped from the release notes without a word."""
    sections = {}
    current = None
    for line in text.splitlines():
        heading = _SECTION_RE.match(line)
        if heading:
            current = heading.group(1)
            if current not in SECTIONS:
                raise ReleaseError(f"{name}: unknown section '### {current}' "
                                   f"(use {', '.join(SECTIONS)})")
            sections.setdefault(current, [])
            continue
        if not line.strip():
            if current and sections[current]:
                sections[current].append("")
            continue
        if current is None:
            raise ReleaseError(f"{name}: text before the first '### Added', '### Changed' "
                               f"or '### Fixed' heading")
        sections[current].append(line.rstrip())
    out = {}
    for section, lines in sections.items():
        entry = "\n".join(lines).strip("\n")
        if entry:
            out[section] = [entry]
    if not out:
        raise ReleaseError(f"{name}: no entries")
    return out


def merge(into: dict, notes: dict) -> dict:
    for section, entries in notes.items():
        into.setdefault(section, []).extend(entries)
    return into


def is_fragment_name(name: str) -> bool:
    """A fragment is a ``.md`` file directly in changelog.d/, not the guide."""
    return name.endswith(".md") and name != FRAGMENT_GUIDE and "/" not in name


def fragment_files(root: Path) -> list:
    """The fragments in changelog.d/, by file name."""
    folder = root / FRAGMENTS
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.md") if is_fragment_name(p.name))


def gather(root: Path) -> tuple:
    """({section: [entries]}, [fragment paths]) from changelog.d/."""
    notes = {}
    files = fragment_files(root)
    for path in files:
        merge(notes, parse_notes(path.read_text(encoding="utf-8"), path.name))
    return notes, files


def split_unreleased(changelog: str) -> tuple:
    """(the changelog without its ``[Unreleased]`` section, that section's
    notes or {}). A branch from before fragments may still carry one. Only
    a section above the newest release counts: the changelog's history
    keeps an old ``[Unreleased] - 2025-01-22`` that is not to be touched."""
    first = _RELEASE_HEADING_RE.search(changelog)
    match = _UNRELEASED_RE.search(changelog)
    if not match or match.start() != (first.start() if first else -1):
        return changelog, {}
    body = match.group(1)
    notes = parse_notes(body, "CHANGELOG.md [Unreleased]") if body.strip() else {}
    return changelog[:match.start()] + changelog[match.end():], notes


def release_section(version: str, day: str, notes: dict) -> str:
    out = [f"## [{version}] - {day}", ""]
    for section in SECTIONS:
        if notes.get(section):
            out += [f"### {section}", *notes[section], ""]
    return "\n".join(out).rstrip("\n") + "\n"


def add_release(changelog: str, section: str) -> str:
    """*section* placed above the newest release, or at the end when there
    is none yet."""
    match = _RELEASE_HEADING_RE.search(changelog)
    if not match:
        return changelog.rstrip("\n") + "\n\n" + section
    return changelog[:match.start()] + section + "\n" + changelog[match.start():]


# ---- versions ----

def parse_version(text: str) -> tuple:
    match = _VERSION_RE.fullmatch(text.strip())
    if not match:
        raise ReleaseError(f"{text!r} is not X.Y.Z")
    return tuple(int(part) for part in match.groups())


def next_version(current: str, wanted: str) -> str:
    """*wanted* as a version: ``major``, ``minor`` or ``patch`` counted from
    *current*, or an X.Y.Z of its own, which must be higher."""
    major, minor, patch = parse_version(current)
    bumps = {"major": (major + 1, 0, 0), "minor": (major, minor + 1, 0),
             "patch": (major, minor, patch + 1)}
    new = bumps.get(wanted) or parse_version(wanted)
    if new <= (major, minor, patch):
        raise ReleaseError(f"{'.'.join(map(str, new))} is not higher than {current}")
    return ".".join(map(str, new))


def suggested_bump(notes: dict) -> str:
    return "minor" if any(notes.get(s) for s in MINOR_SECTIONS) else "patch"


def set_version(text: str, version: str) -> str:
    """src/version.py's text with ``__version__`` and ``__version_info__``
    set to *version*; refused when either line is missing."""
    info = ", ".join(str(n) for n in parse_version(version))
    text, n_version = re.subn(r'^__version__\s*=.*$', f'__version__ = "{version}"',
                              text, flags=re.MULTILINE)
    text, n_info = re.subn(r'^__version_info__\s*=.*$', f'__version_info__ = ({info})',
                           text, flags=re.MULTILINE)
    if not (n_version and n_info):
        raise ReleaseError("src/version.py has no __version__ or no __version_info__ line")
    return text


# ---- git ----

def git(root: Path, *args, check: bool = True) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False)
    if check and done.returncode != 0:
        raise ReleaseError(f"git {' '.join(args[:2])} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def current_version(root: Path) -> str:
    """``__version__`` in the working tree's src/version.py (the release
    commit is made from the working tree; release_guard reads commits)."""
    match = re.search(r"""^__version__\s*=\s*["']([^"']+)["']""",
                      (root / "src" / "version.py").read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise ReleaseError("src/version.py has no __version__")
    return match.group(1)


def build_design_text() -> str:
    """docs/design.md as the code builds it; build_design_doc exits on a
    source it cannot read, which is a refusal here."""
    try:
        return build_design_doc.build()
    except SystemExit as exc:
        raise ReleaseError(f"the design notes cannot be built: {exc}") from None


# ---- the release commit ----

def prepare(wanted: str, day: str = "", trailers=(), dry_run: bool = False,
            root: Path = ROOT, build_design=None) -> str:
    """Make the release commit; returns the version. *build_design* gives
    docs/design.md's text (build_design_text unless a test passes its own)."""
    if not dry_run:
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        if branch in ("main", "HEAD"):
            raise ReleaseError(f"on {branch}: the release commit goes on a pull request's branch")
        if git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ReleaseError("uncommitted changes: commit or set them aside first, so the "
                               "release commit holds only the release")
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "--", FRAGMENTS,
                    check=False)
    if untracked and not dry_run:
        raise ReleaseError(f"fragments git does not track yet: {untracked.replace(chr(10), ', ')}; "
                           f"commit them first")
    current = current_version(root)
    changelog_path = root / "CHANGELOG.md"
    changelog, leftover = split_unreleased(changelog_path.read_text(encoding="utf-8"))
    notes, files = gather(root)
    notes = merge(leftover, notes) if leftover else notes
    if not notes:
        raise ReleaseError(f"nothing to release: no fragments in {FRAGMENTS}/ and no "
                           f"[Unreleased] section")
    version = next_version(current, wanted)
    day = day or datetime.now(timezone.utc).astimezone().date().isoformat()
    section = release_section(version, day, notes)
    print(f"{current} -> {version} (the notes suggest a {suggested_bump(notes)} release); "
          f"{len(files)} fragment{'s' if len(files) != 1 else ''}"
          f"{' and the [Unreleased] section' if leftover else ''}"
          f"{' (some not tracked by git yet)' if untracked else ''}\n")
    print(section)
    if dry_run:
        return version
    # Everything that can refuse is done; from here only writes
    design_text = (build_design or build_design_text)()
    version_path = root / "src" / "version.py"
    version_path.write_text(set_version(version_path.read_text(encoding="utf-8"), version),
                            encoding="utf-8")
    changelog_path.write_text(add_release(changelog, section), encoding="utf-8")
    (root / "docs" / "design.md").write_text(design_text, encoding="utf-8")
    if files:
        git(root, "rm", "-q", "--", *[p.relative_to(root).as_posix() for p in files])
    git(root, "add", "--", "src/version.py", "CHANGELOG.md", "docs/design.md")
    message = f"chore: release {version}"
    if trailers:
        message += "\n\n" + "\n".join(trailers)
    git(root, "commit", "-q", "-m", message)
    print(f"Committed {git(root, 'rev-parse', '--short', 'HEAD')} chore: release {version}. "
          f"Push it, merge the pull request once its checks pass, then:\n"
          f"    python scripts/release.py --tag {version} --push --watch")
    return version


# ---- the tag ----

def merge_commit_of(version: str, ref: str = "origin/main", root: Path = ROOT) -> str:
    """The commit on *ref*'s first-parent line that first carries *version*
    in src/version.py: the release pull request's merge commit; '' when
    none does."""
    for commit in git(root, "rev-list", "--first-parent", ref, "--", "src/version.py").split():
        if (release_guard.version_at(commit, root) == version
                and release_guard.version_at(f"{commit}^", root) != version):
            return commit
    return ""


def fragments_at(commit: str, root: Path = ROOT) -> list:
    """The fragments *commit* still holds in changelog.d/."""
    names = git(root, "ls-tree", "--name-only", f"{commit}:{FRAGMENTS}", check=False)
    return [name for name in names.splitlines() if is_fragment_name(name)]


def design_current_at(commit: str, root: Path = ROOT) -> bool:
    """True when docs/design.md at *commit* is what that commit's code
    builds: its src/, scripts/ and design.md, unpacked in a scratch folder
    and checked with that commit's own build_design_doc.py."""
    done = subprocess.run(["git", "archive", "--format=tar", commit, "src", "scripts",
                           "docs/design.md"], cwd=root, capture_output=True, check=False)
    if done.returncode != 0:
        raise ReleaseError(f"git archive failed: {done.stderr.decode(errors='replace').strip()}")
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
            archive.extractall(tmp, filter="data")
        check = subprocess.run([sys.executable, "-I", str(Path(tmp) / "scripts" / "build_design_doc.py"),
                                "--check"], cwd=tmp, capture_output=True, text=True, check=False)
    return check.returncode == 0


def tag_here(tag: str, root: Path = ROOT) -> bool:
    """True when this repository has *tag*, pushed or not."""
    return bool(git(root, "rev-parse", "-q", "--verify", f"refs/tags/{tag}", check=False))


def tag_on_origin(tag: str, root: Path = ROOT) -> bool:
    """True when origin has *tag*. Origin itself is asked: a tag made here
    and never pushed started no run."""
    return bool(git(root, "ls-remote", "--tags", "origin", f"refs/tags/{tag}"))


def make_tag(version: str, push: bool = False, dry_run: bool = False, ref: str = "origin/main",
             fetch: bool = True, root: Path = ROOT, design_check=None) -> str:
    """Tag the merged release *version*; returns the commit it is (or, in a
    dry run, would be) on. *design_check* is design_current_at unless a
    test passes its own."""
    tag = f"v{version}"
    parse_version(version)
    if fetch:
        git(root, "fetch", "-q", "--tags", "origin", "main")
    if tag_here(tag, root):
        raise ReleaseError(f"{tag} already exists")
    if push and tag_on_origin(tag, root):
        raise ReleaseError(f"{tag} already exists on origin")
    commit = merge_commit_of(version, ref, root)
    if not commit:
        raise ReleaseError(f"no commit on {ref} carries {version}: is the release pull "
                           f"request merged (and fetched)?")
    errors = release_guard.check(tag, commit, release_guard.version_at(commit, root), ref, root)
    left = fragments_at(commit, root)
    if left:
        errors.append(f"changelog.d/ at {commit[:12]} still holds {', '.join(left)}: merged "
                      f"after the release commit, so their changes ship in {tag} with their "
                      f"notes left for the next release; revert the release commit on a "
                      f"branch and run release.py again")
    if not (design_check or design_current_at)(commit, root):
        errors.append(f"docs/design.md at {commit[:12]} is not what its code builds: the tag's "
                      f"run would refuse it; rebuild it in a release commit")
    if errors:
        raise ReleaseError("; ".join(errors))
    subject = git(root, "log", "-1", "--format=%s", commit)
    if dry_run:
        print(f"Would tag {tag} on {commit[:12]} ({subject}); every check passed")
        return commit
    git(root, "tag", "-a", tag, "-m", TAG_MESSAGE.format(version=version), commit)
    print(f"Tagged {tag} on {commit[:12]} ({subject})")
    if push:
        git(root, "push", "-q", "origin", tag)
        print(f"Pushed {tag}: the Build Installers run publishes it as a beta")
    else:
        print(f"Not pushed. Pushing publishes the beta:\n    git push origin {tag}")
    return commit


def gh(*args) -> str:
    """The GitHub CLI on this repository, whatever folder the script is
    run from. ``gh api`` has no --repo flag (its path names the repository),
    and gh writes UTF-8 whatever the Windows code page (a byte that is not
    UTF-8 still reaches the error)."""
    repo = [] if args[0] == "api" else ["--repo", REPO]
    done = subprocess.run(["gh", *args, *repo], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False)
    if done.returncode != 0:
        raise ReleaseError(f"gh {' '.join(args[:2])} failed: {done.stderr.strip()}")
    return done.stdout


def published_problems(release: dict, latest_tag: str, tag: str) -> list:
    """What is wrong with a just-published beta: it must be a pre-release,
    not a draft, with all three files named, and not GitHub's latest
    release."""
    problems = []
    if not release.get("isPrerelease"):
        problems.append(f"{tag} is not a pre-release")
    if release.get("isDraft"):
        problems.append(f"{tag} is a draft")
    version = tag[1:]
    names = {asset.get("name", "") for asset in release.get("assets") or []}
    for prefix, suffix in ASSETS:
        if f"{prefix}{version}{suffix}" not in names:
            problems.append(f"{tag} lacks {prefix}{version}{suffix}")
    if latest_tag == tag:
        problems.append(f"{tag} is the latest release: Stable moved")
    return problems


def run_state(run_id: str) -> tuple:
    """The run's own (status, conclusion); ('', '') when GitHub gives no
    answer that can be read, which is not a failed run."""
    try:
        shown = json.loads(gh("run", "view", run_id, "--json", "status,conclusion"))
    except (ReleaseError, ValueError):
        return "", ""
    if not isinstance(shown, dict):
        return "", ""
    return str(shown.get("status") or ""), str(shown.get("conclusion") or "")


def follow(run_id: str, version: str) -> None:
    """Follow the run to its end, and return once it has succeeded.

    Design (issue #502): ``gh run watch --exit-status`` ends with a status
    that is not 0 when the run failed, and also when one request of its own
    does. It asks GitHub every 30 s, so a 15-minute build is 30 requests or
    more, and one bad answer among them ends it. That happened on v0.69.0's
    run (49466540172, 2026-12-15): an HTTP 502 on the jobs request while
    the Windows build was still running. The script said the run had
    failed and that nothing was published; the run ended in success a few
    minutes later and published the beta. That is a false alarm at the
    step where the next move is to ask about moving or deleting a tag, and
    it skipped the checks of what was published.

    So the watcher's status is not taken as the run's. After a status that
    is not 0 the run itself is asked (run_state):

    - completed in success: the watcher stopped at the end, and the checks
      go on;
    - completed any other way: the run failed, and the error says how it
      ended;
    - not completed: the watcher stopped early, and it is started again
      after WATCH_RETRY_S, as often as it takes. The watcher asks for the
      run's jobs, the request that failed on v0.69.0, and this look does
      not (gh 2.80.0 asks for the run and its workflow), so the one can
      fail for minutes while the other answers. A run that says it is
      going on is not given up;
    - no answer: the watcher is started again as well, but WATCH_TRIES
      looks in a row with no answer end the following. A look that gets no
      answer is never taken as a failed run.

    The error then says that the run could not be followed and may still
    be running, with the two commands to go on with: nothing is said about
    failure or about what was published, since neither is known. Five
    looks half a minute apart outlast a bad answer or two and end within
    three minutes when GitHub stays unreachable."""
    tag = f"v{version}"
    unanswered = 0
    while unanswered < WATCH_TRIES:
        # The run's progress goes straight to the terminal: a build takes 15 minutes
        done = subprocess.run(["gh", "run", "watch", run_id, "--repo", REPO, "--exit-status",
                               "--interval", "30"], check=False)
        if done.returncode == 0:
            return
        status, conclusion = run_state(run_id)
        if status == "completed":
            if conclusion == "success":
                return
            raise ReleaseError(f"run {run_id} ended as {conclusion or 'unknown'}; nothing was "
                               f"published (gh run view {run_id} --repo {REPO} --log-failed)")
        unanswered = 0 if status else unanswered + 1
        if unanswered < WATCH_TRIES:
            print(f"The watcher of run {run_id} stopped while the run is "
                  f"{status or 'not answering'}; following it again in {WATCH_RETRY_S} s",
                  flush=True)
            time.sleep(WATCH_RETRY_S)
    raise ReleaseError(f"run {run_id} could not be followed to its end: GitHub gave no answer "
                       f"about it {WATCH_TRIES} times in a row. It may still be running, and "
                       f"{tag} may yet be published. Look at it with "
                       f"gh run view {run_id} --repo {REPO}; once it has ended, "
                       f"python scripts/release.py --tag {version} --watch checks the release")


def watch(version: str) -> list:
    """Follow the tag's Build Installers run (follow), then check the
    release. The run is the newest one of the tag, so this also serves a
    tag pushed earlier, whose run is under way or over.

    None of its own three requests is tried again when it fails. One that
    fails says nothing of the run or the release, so its error ends with
    the command that does all of this again without making a tag. A tag
    with no release is not such a failure: gh says "release not found" of
    it every time, and after a run that ended in success that is the
    finding, so the error says that and advises no second try."""
    tag = f"v{version}"

    def ask(*args) -> str:
        try:
            return gh(*args)
        except ReleaseError as exc:
            if args[:2] == ("release", "view") and "release not found" in str(exc):
                raise ReleaseError(f"{tag} has no release, though run {run_id} ended in "
                                   f"success: nothing is published under that tag "
                                   f"(gh run view {run_id} --repo {REPO})") from exc
            raise ReleaseError(f"{exc}. That request failed, which says nothing of the run or "
                               f"of the release: python scripts/release.py --tag {version} "
                               f"--watch follows {tag}'s run and checks the release again") from exc

    run_id = ""
    deadline = time.monotonic() + RUN_APPEARS_S
    while not run_id and time.monotonic() < deadline:
        runs = json.loads(ask("run", "list", "--workflow", "build-installers.yml",
                              "--branch", tag, "--limit", "1", "--json", "databaseId"))
        run_id = str(runs[0]["databaseId"]) if runs else ""
        if not run_id:
            time.sleep(10)
    if not run_id:
        raise ReleaseError(f"no Build Installers run for {tag} after {RUN_APPEARS_S} s")
    print(f"Following run {run_id}", flush=True)
    follow(run_id, version)
    release = json.loads(ask("release", "view", tag, "--json", "isPrerelease,isDraft,assets"))
    latest = ask("api", f"repos/{REPO}/releases/latest", "--jq", ".tag_name").strip()
    problems = published_problems(release, latest, tag)
    for problem in problems:
        print(f"problem: {problem}")
    if not problems:
        print(f"{tag} is published as a beta with its three files; Stable is still {latest}")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("version", nargs="?",
                        help="major, minor, patch or X.Y.Z: make the release commit")
    parser.add_argument("--tag", metavar="X.Y.Z", help="tag this merged release instead")
    parser.add_argument("--date", default="", help="the release date (default: today)")
    parser.add_argument("--trailer", action="append", default=[],
                        help="a line for the end of the commit message (repeatable)")
    parser.add_argument("--push", action="store_true", help="push the tag (publishes the beta)")
    parser.add_argument("--watch", action="store_true",
                        help="follow the tag's run and check the new beta: after --push, "
                             "or alone for a tag that is already on origin")
    parser.add_argument("--dry-run", action="store_true",
                        help="run every check, show the result, change nothing")
    args = parser.parse_args(argv)
    try:
        if args.tag:
            if args.dry_run and (args.push or args.watch):
                parser.error("--dry-run makes no tag, so there is nothing to push or watch")
            if args.watch and not args.push:
                # A release already tagged: its run is followed and its
                # release checked, and no tag is made (issue #502)
                parse_version(args.tag)
                tag = f"v{args.tag}"
                if not tag_on_origin(tag):
                    if tag_here(tag):
                        # What --tag without --push leaves, and also what a
                        # tag deleted on origin after a failed run leaves (a
                        # fetch keeps it here). The two look the same, and a
                        # push of the second puts a withdrawn tag back with
                        # none of the tag's checks, so no push is advised:
                        # making the tag again runs them all
                        raise ReleaseError(f"{tag} is here and not on origin, so no run is "
                                           f"building it. It was never pushed, or it was "
                                           f"deleted on origin: git tag -d {tag} removes it "
                                           f"here, and python scripts/release.py --tag "
                                           f"{args.tag} --push --watch then makes it again "
                                           f"with every check and publishes the beta")
                    raise ReleaseError(f"{tag} is not on origin, so no run is building "
                                       f"it: --watch alone checks a release that is already "
                                       f"tagged; add --push to tag {args.tag} and publish it")
            else:
                make_tag(args.tag, push=args.push, dry_run=args.dry_run)
            if args.watch and watch(args.tag):
                return 1
        elif args.version:
            prepare(args.version, args.date, args.trailer, args.dry_run)
        else:
            parser.error("name the release (minor, patch or X.Y.Z) or --tag X.Y.Z")
    except ReleaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Piped or redirected on Windows, print uses the code page, which has no ⓘ
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())

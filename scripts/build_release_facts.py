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

- **The workflows**, read from the checkout: every action each job uses and
  whether its reference is a full commit id (the only kind its author cannot
  move), the token rights each job asks for, and every ``pip install`` that
  names a package with no version at all.
- **The repository's settings**, read with the GitHub CLI: rulesets, the
  Actions policy, the security switches, environments and their rules, and
  how many collaborators, deploy keys, webhooks, secrets and variables there
  are. A setting the login may not read is printed as "not read", never as
  absent: the two mean different things.
- **What a tag's build installed** (``--tag``): from that run's log, the
  packages ``pip`` reported per job, the Python and runner image, and the
  commit each action reference resolved to; and, from PyPI, how many days
  old each package version was when the build ran. The maintainer's choice
  of 2026-12-14 is to keep floors but hold back anything younger than about
  a week, so the age is the number that matters: in the build of v0.59.0
  the youngest was pip at 3.7 days, and three of twenty package versions
  were under seven days old, one of them (platformdirs) a package that goes
  into the installer.
- **Looking back**: remote branches, ``v*`` tags whose commit is not on
  ``main``, every release with a file that arrived after it was published,
  who uploaded each file of the newest releases, of GitHub's latest and of
  any release that is not a ``v*`` tag, builds of a release tag that ran
  more than once or were started by hand, the advisories GitHub's database
  holds for each action in use, the commits of the last 30 days that touch
  the build, the release scripts or the instruction files, and whether
  every download link of the live home page still points at this
  repository's own releases.

A second build of a tag is looked for because of what it would do. The
release job publishes to the tag it runs on. The action it uses
(softprops/action-gh-release, read at the pinned commit, ``src/github.ts``)
deletes and uploads again any file of the same name (``overwrite_files``
defaults to true) and sets the pre-release flag from the workflow's input,
which is always true. So a re-run of a tag's build, or a run started by hand
on a tag, would replace a published release's files with a build from that
day's packages and take a Stable release back to beta. That is read from
the action's source and was not tried. On 2026-12-14, of 93 builds of a tag
none had succeeded twice, and of the 294 files of 101 releases the latest
arrived 246 seconds after its release was published: hence ten minutes as
the line between a file of the release and a file that came later.

The advisories are looked up here because Dependabot's alerts skip an action
that is pinned to a commit. Once the actions are pinned, nothing else would
say that a pinned version has a known hole.

The log's own lines are trusted for what was installed ("Successfully
installed a-1.0 b-2.0"): pip prints them after the fact, and a build has no
other record. A package name is split from its version at the last hyphen,
which is right for every name pip prints, since a version never holds one.

Needs git. The settings, ``--tag`` and the releases need the GitHub CLI,
logged in; without it those groups say so and the rest is printed.
``--no-network`` prints the first group only. Standard library only.

    python scripts/build_release_facts.py
    python scripts/build_release_facts.py --tag v0.59.0
    python scripts/build_release_facts.py --no-network
"""

import argparse
import json
import re
import subprocess
import sys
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

_SHA_RE = re.compile(r"[0-9a-f]{40}")
_JOB_RE = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
_USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)")
_PIP_RE = re.compile(r"\bpip install\b(.*)")
_SPEC_RE = re.compile(r"[<>=!~]")
# A release tag, as scripts/release_guard.py accepts one
_TAG_RE = re.compile(r"v\d+\.\d+\.\d+")


# ---- the workflows, from the checkout ----

def _jobs(text: str):
    """(job name, its lines) for each job of a workflow file; the lines
    above ``jobs:`` come first under the name ''."""
    name, lines, in_jobs = "", [], False
    for line in text.splitlines():
        if line.rstrip() == "jobs:":
            yield name, lines
            name, lines, in_jobs = None, [], True
            continue
        match = _JOB_RE.match(line) if in_jobs else None
        if match:
            if name is not None:
                yield name, lines
            name, lines = match.group(1), []
        else:
            lines.append(line)
    if name is not None:
        yield name, lines


def workflow_uses(text: str) -> list:
    """Every action a workflow uses: (job, action, reference, pinned).
    *pinned* is True only for a full 40-character commit id."""
    found = []
    for job, lines in _jobs(text):
        for line in lines:
            match = _USES_RE.match(line)
            if match:
                action, _, ref = match.group(1).partition("@")
                found.append((job, action, ref, bool(_SHA_RE.fullmatch(ref))))
    return found


def workflow_permissions(text: str) -> dict:
    """The token rights each job asks for, as ``{job: {scope: level}}``;
    the workflow's own default is under ''. A job with no block of its own
    is left out: it gets the workflow's default."""
    rights = {}
    for job, lines in _jobs(text):
        indent, block = None, {}
        for line in lines:
            stripped = line.strip()
            here = len(line) - len(line.lstrip())
            if indent is None:
                if stripped == "permissions:" or stripped.startswith("permissions: "):
                    indent = here
                    inline = stripped.partition(":")[2].strip()
                    if inline:
                        block["*"] = inline
                continue
            if not stripped or stripped.startswith("#"):
                continue
            if here <= indent:
                break
            scope, _, level = stripped.partition(":")
            block[scope.strip()] = level.split("#")[0].strip()
        if indent is not None:
            rights[job] = block
    return rights


def unversioned_installs(text: str) -> list:
    """(job, package) for each package a ``pip install`` line names with no
    version at all. A requirements file (``-r``) is not one: its lines
    carry their own floors."""
    found = []
    for job, lines in _jobs(text):
        for line in lines:
            match = _PIP_RE.search(line.split("#")[0])
            if not match:
                continue
            words = match.group(1).split()
            skip = False
            for word in words:
                if skip:
                    skip = False
                elif word in ("-r", "--requirement", "-c", "--constraint"):
                    skip = True
                elif not word.startswith("-") and not _SPEC_RE.search(word):
                    found.append((job, word))
    return found


def requirements(text: str) -> list:
    """(name, what follows it) for each requirement line."""
    found = []
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        match = re.match(r"([A-Za-z0-9_.-]+)\s*(.*)", line) if line else None
        if match:
            found.append((match.group(1), match.group(2).strip()))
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
    Setup and pip, each as the log names it. setup-python prints
    "Successfully set up CPython" whether it installed that Python or found
    it on the runner. pip prints "Successfully installed pip" only when the
    upgrade step changed it, so the pip in use is read from the first
    "Requirement already satisfied: pip" line, when the log has one (the
    builds of v0.53.0 and v0.59.0 both do)."""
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
    replaced more than *slack_min* minutes after the release was published."""
    published = release.get("published_at")
    late = []
    for asset in (release.get("assets") or []) if published else []:
        minutes = age_days(published, asset["updated_at"]) * 1440
        if minutes > slack_min:
            late.append((asset["name"], minutes))
    return late


def repeated_tag_runs(runs: list) -> list:
    """(tag, why it is listed) for each plain ``vX.Y.Z`` tag whose build ran
    more than once, was run again, or was started by hand, from the runs of
    the release workflow as the API lists them."""
    reasons = {}
    for run in runs:
        tag = run.get("head_branch") or ""
        if not _TAG_RE.fullmatch(tag):
            continue
        seen = reasons.setdefault(tag, {"runs": 0, "notes": []})
        seen["runs"] += 1
        if run.get("event") == "workflow_dispatch":
            seen["notes"].append(f"started by hand {run.get('created_at')} ({run.get('conclusion')})")
        elif (run.get("run_attempt") or 1) > 1:
            seen["notes"].append(f"{run['run_attempt']} attempts ({run.get('conclusion')})")
    found = []
    for tag, seen in reasons.items():
        notes = ([f"{seen['runs']} runs"] if seen["runs"] > 1 else []) + seen["notes"]
        if notes:
            found.append((tag, ", ".join(notes)))
    return found


def advisory_notes(action: str, advisories: list) -> list:
    """One line per advisory that names *action*: its id, its severity, and
    the versions it covers with the first fixed one."""
    notes = []
    for advisory in advisories:
        ranges = [f"{hit.get('vulnerable_version_range')} (fixed in "
                  f"{hit.get('first_patched_version') or 'no version'})"
                  for hit in advisory.get("vulnerabilities") or []
                  if (hit.get("package") or {}).get("name") == action]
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


def pypi_upload_time(name: str, version: str):
    """When *version* of *name* was first uploaded to PyPI (ISO), or None."""
    request = urllib.request.Request(f"https://pypi.org/pypi/{name}/{version}/json",
                                     headers={"User-Agent": "build-release-facts"})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            files = json.load(response).get("urls") or []
    except (OSError, ValueError):
        return None
    times = [f.get("upload_time_iso_8601") for f in files if f.get("upload_time_iso_8601")]
    return min(times) if times else None


def _git(*args) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


# ---- the report ----

def report_workflows(out) -> None:
    out("== The workflows (from this checkout) ==")
    total = pinned = 0
    distinct = set()
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        rights = workflow_permissions(text)
        out(f"\n{path.name}: default token rights {rights.get('') or 'not set (the repository default)'}")
        for job in sorted({j for j, *_ in workflow_uses(text)}):
            out(f"  job {job}: token rights {rights.get(job) or 'the default'}")
            for _job, action, ref, is_pinned in (u for u in workflow_uses(text) if u[0] == job):
                total += 1
                pinned += is_pinned
                distinct.add(action)
                out(f"    {action}@{ref[:12]}  {'pinned to a commit' if is_pinned else 'FOLLOWS ' + ref}")
        for job, package in unversioned_installs(text):
            out(f"  job {job}: pip installs {package} with no version")
    out(f"\n{len(distinct)} actions, in {total} references; {pinned} of the references are "
        f"pinned to a commit.")
    out("\nRequirements:")
    for path in sorted(ROOT.glob("requirements*.txt")):
        for name, spec in requirements(path.read_text(encoding="utf-8")):
            out(f"  {path.name}: {name} {spec}")


def _count(path: str) -> str:
    reply = gh_json(path)
    if isinstance(reply, dict):
        reply = reply.get("total_count", next((v for v in reply.values() if isinstance(v, list)), None))
    if isinstance(reply, list):
        return str(len(reply))
    return str(reply) if isinstance(reply, int) else "not read"


def report_settings(out) -> None:
    out("\n== The repository's settings (GitHub CLI) ==")
    base = f"repos/{REPO}"
    repo = gh_json(base)
    if repo is None:
        out("not read: the GitHub CLI is missing, not logged in, or may not see this repository")
        return
    out(f"visibility {repo.get('visibility')}, default branch {repo.get('default_branch')}")
    for name, value in sorted((repo.get("security_and_analysis") or {}).items()):
        out(f"  {name}: {value.get('status')}")
    alerts = gh("api", f"{base}/vulnerability-alerts", "-i")
    out(f"  dependabot alerts: {'on' if alerts and ' 204' in alerts.splitlines()[0] else 'off or not read'}")
    for label, path in (("private vulnerability reporting", "private-vulnerability-reporting"),
                        ("immutable releases", "immutable-releases"),
                        ("actions policy", "actions/permissions"),
                        ("workflow token default", "actions/permissions/workflow"),
                        ("fork pull request approval", "actions/permissions/fork-pr-contributor-approval")):
        reply = gh_json(f"{base}/{path}")
        out(f"  {label}: {json.dumps(reply, sort_keys=True) if reply is not None else 'not read'}")
    out("Rulesets:")
    for item in gh_json(f"{base}/rulesets") or []:
        rules = gh_json(f"{base}/rulesets/{item['id']}") or {}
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
    out("Environments:")
    for env in (gh_json(f"{base}/environments") or {}).get("environments") or []:
        kinds = [r.get("type") for r in env.get("protection_rules") or []]
        out(f"  {env.get('name')}: rules {kinds or 'none'}; "
            f"branch policy {json.dumps(env.get('deployment_branch_policy'), sort_keys=True)}")
    out("Counts: " + ", ".join(f"{label} {_count(f'{base}/{path}')}" for label, path in (
        ("collaborators", "collaborators"), ("deploy keys", "keys"), ("webhooks", "hooks"),
        ("actions secrets", "actions/secrets"), ("actions variables", "actions/variables"))))


def report_tag(tag: str, out) -> None:
    out(f"\n== What the build of {tag} installed ==")
    runs = gh("run", "list", "--repo", REPO, "--workflow", RELEASE_WORKFLOW, "--event", "push",
              "--branch", tag, "--limit", "1", "--json", "databaseId,createdAt,conclusion")
    runs = json.loads(runs) if runs else []
    if not runs:
        out("not read: no run of the release workflow for that tag, or no GitHub CLI")
        return
    run = runs[0]
    out(f"run {run['databaseId']}, started {run['createdAt']}, {run['conclusion']}")
    log = gh("run", "view", str(run["databaseId"]), "--repo", REPO, "--log") or ""
    tools, actions, installed = tools_from_log(log), actions_from_log(log), installed_from_log(log)
    ages = {}
    for job in sorted(set(tools) | set(actions) | set(installed)):
        out(f"\n  job {job}: " + ", ".join(f"{k} {v}" for k, v in sorted(tools.get(job, {}).items())))
        for action, ref, commit in actions.get(job, []):
            out(f"    {action}@{ref[:12]} was commit {commit[:12]}")
        for name, version in installed.get(job, []):
            if (name, version) not in ages:
                uploaded = pypi_upload_time(name, version)
                ages[(name, version)] = age_days(uploaded, run["createdAt"]) if uploaded else None
            age = ages[(name, version)]
            out(f"    {name} {version}: " + (f"{age:.1f} days old at the build" if age is not None
                                             else "age not read"))
    known = sorted((age, name, version) for (name, version), age in ages.items() if age is not None)
    if known:
        young = [k for k in known if k[0] < 7]
        out(f"\n  {len(ages)} package versions; the youngest was {known[0][1]} {known[0][2]} at "
            f"{known[0][0]:.1f} days; {len(young)} were under 7 days old: "
            + (", ".join(f"{n} {v} ({a:.1f})" for a, n, v in young) or "none"))


_NOT_ALL = " (NOT all of them: a page was not read)"


def _look_back_releases(out, detail: int) -> None:
    listed, whole = gh_pages(f"repos/{REPO}/releases")
    if not listed:
        out("releases: not read")
        return
    latest = (gh_json(f"repos/{REPO}/releases/latest") or {}).get("tag_name")
    if latest is None:
        out("GitHub's latest release: not read")
    for index, release in enumerate(listed):
        tag = release.get("tag_name") or ""
        if index >= detail and tag != latest and _TAG_RE.fullmatch(tag):
            continue
        kind = "draft" if release.get("draft") else "beta" if release.get("prerelease") else "stable"
        out(f"  {tag} ({kind}{', the latest' if tag == latest else ''}, "
            f"{'immutable' if release.get('immutable') else 'can be edited'}, "
            f"published {release.get('published_at')}, by {(release.get('author') or {}).get('login')})")
        for asset in release.get("assets") or []:
            out(f"    {asset['name']} by {(asset.get('uploader') or {}).get('login')}")
    late = [f"{release.get('tag_name')}: {name} ({minutes:.0f} min)"
            for release in listed for name, minutes in late_files(release)]
    out(f"{len(listed)} releases{'' if whole else _NOT_ALL}, "
        f"{sum(bool(release.get('immutable')) for release in listed)} of them immutable; files that "
        f"arrived more than 10 minutes after publishing: {', '.join(late) or 'none'}")


def _look_back_runs(out) -> None:
    runs, whole = [], True
    for event in ("push", "workflow_dispatch"):
        found, all_read = gh_pages(
            f"repos/{REPO}/actions/workflows/{RELEASE_WORKFLOW}/runs?event={event}", "workflow_runs")
        runs += found
        whole = whole and all_read
    if not runs and not whole:
        out("builds of release tags: not read")
        return
    repeated = repeated_tag_runs(runs)
    out(f"release tags built more than once, run again or started by hand, in {len(runs)} runs "
        f"of the release workflow{'' if whole else _NOT_ALL}: " + ("" if repeated else "none"))
    for tag, why in repeated:
        out(f"  {tag}: {why}")


def _look_back_advisories(out) -> None:
    out("advisories in GitHub's database for the actions in use:")
    actions = sorted({action for path in WORKFLOW_DIR.glob("*.yml")
                      for _job, action, _ref, _pinned in workflow_uses(path.read_text(encoding="utf-8"))
                      if not action.startswith(".")})
    for action in actions:
        reply = gh_json(f"advisories?ecosystem=actions&affects={action}&per_page=100")
        if not isinstance(reply, list):
            out(f"  {action}: not read")
            continue
        out(f"  {action}: {len(reply) or 'none'}")
        for note in advisory_notes(action, reply):
            out(f"    {note}")


def report_look_back(out, releases: int = 8) -> None:
    out("\n== Looking back ==")
    heads = [line.split("refs/heads/")[1] for line in _git("ls-remote", "--heads", "origin").splitlines()
             if "refs/heads/" in line]
    out(f"remote branches: {len(heads)}")
    stray = stray_tags(_git("ls-remote", "--tags", "origin", "v*"),
                       set(_git("rev-list", "origin/main").split()))
    out("v* tags of the remote whose commit is not on this clone's origin/main (fetch first, or a "
        f"new tag is listed): {', '.join(stray) or 'none'}")
    _look_back_releases(out, releases)
    _look_back_runs(out)
    _look_back_advisories(out)
    changed = _git("log", "--since=30.days", "--format=%h %ad %s", "--date=short", "origin/main",
                   "--", ".github", "requirements.txt", "requirements-build.txt",
                   "scripts/release.py", "scripts/release_guard.py", "scripts/promote_release.py",
                   "installer", "esolog-tail.spec", "AGENTS.md", "CLAUDE.md", ".claude")
    out("commits on main in 30 days that touch the build, the release scripts or the instruction files:")
    for line in changed.splitlines() or ["  none"]:
        out(f"  {line.strip()}")
    try:
        request = urllib.request.Request(HOME_PAGE, headers={"User-Agent": "build-release-facts"})
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            links = download_links(response.read().decode("utf-8", errors="replace"))
    except OSError:
        out("home page: not read")
        return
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

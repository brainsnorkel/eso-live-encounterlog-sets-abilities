#!/usr/bin/env python3
"""Print the facts about the project's upkeep that are not in the code's
shape (issue #390, part 4). It reads and prints. It changes nothing.

Design: the shape of the code is ``scripts/code_shape.py``. What wears a
project down besides its code is what it keeps that nobody uses, a backlog
nobody sorts, choices nobody confirmed, a process that costs more than it
finds, and dates that force a change on their own schedule. Each of those
can be counted, and counted the same way next time:

- ``unused``: the tracked folders #390 names (``.beads/``, ``openspec/``,
  ``docs/archive/``), with their files and the last commit that touched
  them, and every script under ``scripts/``, with the places outside
  itself that name it (workflows, docs, tests, skills, other scripts, the
  app) and its last commit. A script nothing names and nobody has touched
  for weeks is a candidate for removal, not a verdict: a script for a
  release or a game patch is run by hand, rarely, and on purpose.
- ``branches``: every remote branch, whether ``origin/main`` holds its last
  commit, how many commits it has that ``main`` does not, and its last
  commit's date; and every worktree of this checkout with its branch.
- ``issues``: the open issues with their labels, age and last change.
- ``pulls``: for the merged pull requests, the hours from opening to
  merging; how many say a change was "not tried"; how many list choices
  their author made without the maintainer's word; and the on-open
  review's inline findings (a top-level review comment) with how each was
  answered (a reply that starts "Fixed" or "Declined"). ``--choices``
  prints each such list, for gathering them in one place.
- ``calendar``: what the build pins that has an end date of its own: the
  runner images and Python versions the workflows ask for, the actions'
  major versions, the requirements' floors and the Python the project
  says it needs. The dates themselves are other projects' and are looked
  up where they are announced, not kept here.
- ``docs``: links in the tracked Markdown that lead to no tracked file,
  scripts ``docs/development.md`` does not name, and pictures
  under ``docs/`` that no Markdown file uses, or that a Markdown file uses
  and nobody tracks, with the date each tracked picture was last taken.

``issues`` and ``pulls`` need the GitHub CLI, logged in. A section that
could not be read says "not read", never none.

Measured on 2026-12-21, main 42e57ffb (v0.72.1): see the comment of
#390's part 4.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = (".beads", "openspec", "docs/archive")
SECTIONS = ("unused", "branches", "issues", "pulls", "calendar", "docs")

# A pull request lists its author's own choices under a heading that names
# choices or decisions: "Choices not yet confirmed by the maintainer",
# "Choices made for Chris", "Choices the issue left open", "Decisions you may
# want to flip" and 40 other wordings in this repository's pull requests on
# 2026-12-21. A heading that records the maintainer's own decisions ("Chris's
# decisions for #134", "Decisions (Chris, 2026-11-11)", "Choices you made")
# is not one.
CHOICES = re.compile(
    r"^#{1,4}[^\n]*\b(?:choices?|decisions?)\b[^\n]*$"
    # a lead line of its own, such as "Choices to confirm:" (#511)
    r"|^\**[^\n#]{0,40}\bchoices?\b[^\n]{0,60}:\**\s*$",
    re.IGNORECASE | re.MULTILINE,
)
MAINTAINERS_OWN = re.compile(
    r"\(Chris\b|(?<!not\s)\bChris's\b|\byou\s+made\b|\basked\s+on\b|maintainer\s+(?:decided|answered)"
    r"|kept\s+all\s+as\s+built",
    re.IGNORECASE,
)
# ...unless the same lines say part of it is not confirmed (#470: "The
# maintainer decided that the size goes in Show. The rest are ... not
# confirmed").
STILL_OPEN = re.compile(r"\bnot\s+(?:yet\s+)?confirmed\b|\bunconfirmed\b|\bnone\s+confirmed\b", re.IGNORECASE)
ITEM = re.compile(r"^(?:[-*]|\d+\.)\s|^\|(?!\s*:?-{3})", re.MULTILINE)


def choice_items(block: str) -> int:
    """The top-level list items and table rows of a list of choices (a
    table's header and rule left out)."""
    lines = block.splitlines()[1:]
    rows = [line for line in lines if ITEM.match(line)]
    table = [line for line in rows if line.startswith("|")]
    # a table's first row is its header
    return len(rows) - (1 if table else 0)
NOT_TRIED = re.compile(r"\bnot\s+(?:yet\s+)?(?:tried|hand-tested|tested\s+live|played)\b", re.IGNORECASE)
SEVERITY = re.compile(r"^\W*(important|major|minor|nit|pre-existing|bug|suggestion)\b", re.IGNORECASE)
# How a reply answers a finding, by its opening words, read from this
# repository's 1,858 review comments on 2026-12-21. Checked in this order.
ANSWERS = (
    ("filed", re.compile(r"^\W*(?:confirmed\s+and\s+)?filed\b", re.IGNORECASE)),
    ("not changed", re.compile(
        r"^\W*(?:declin\w*|not\s+changed|no\s+change|left\b|kept\b|won't\s+fix|not\s+fixed"
        r"|measured\s+and\s+left|out\s+of\s+scope|not\s+in\s+this|moot\b|agreed\s+and\s+not)",
        re.IGNORECASE,
    )),
    ("changed", re.compile(
        r"^\W*(?:fixed|done|(?:confirmed|right|agreed),?\s+(?:and\s+)?(?:fixed|done)|agreed,?\s+done"
        r"|partly\s+(?:fixed|done|taken)|taken\b|added\s+in|docs\s+fixed|answered\s+in"
        r"|in\s+[0-9a-f]{7,40}\b)",
        re.IGNORECASE,
    )),
)


# A reply that opens with something else ("Confirmed, and filed as #272",
# "Agreed, reworded in f6866c4", "Measured, and left as it is") says what
# was done in its first sentences. Read on 2026-12-21 from the 49 replies
# the opening words above did not sort.
LATER = (
    ("filed", re.compile(r"\bfiled\s+(?:it\s+)?as\s+#\d+", re.IGNORECASE)),
    ("changed", re.compile(
        r"\b(?:fixed|reworded|renamed|addressed|clarified|resolved|replaced|corrected|narrowed|taken|stated)"
        r"\b[^.\n]{0,40}?\bin\s+[0-9a-f]{7,40}\b|\b(?:is|are)\s+corrected\b",
        re.IGNORECASE,
    )),
    ("not changed", re.compile(
        r"\bleft\s+(?:as\s+it\s+is|to\s+#\d+)|\band\s+left\b|\bnot\s+changed\b|\bdeclined\b",
        re.IGNORECASE,
    )),
)


SENT_TO_ISSUE = re.compile(r"#\d+")
CITED_DECISION = re.compile(r"\bdecision", re.IGNORECASE)
COMMIT = re.compile(r"\b[0-9a-f]{7,40}\b")


def answer_kind(reply: str) -> str:
    """How a reply answers a finding: changed, filed, not changed or other
    (checked or measured with nothing done, or words the rules do not know).
    A first sentence that names an issue and no commit ("Taken up in #531.")
    sends the finding to that issue, whatever its opening word, unless it
    cites a decision taken there ("Out of scope by decision 15 of #159.").
    Measured on the 930 replies to the review up to 21 December 2026: 28
    begin with an issue and no commit, all read as "not changed" by their
    opening words. 27 of them file the finding ("Declined here, filed as
    #389."); the 28th is the decision case."""
    text = reply or ""
    first = re.split(r"(?<=[.!?:])\s", text, maxsplit=1)[0]
    if SENT_TO_ISSUE.search(first) and not COMMIT.search(first) and not CITED_DECISION.search(first):
        return "filed"
    for kind, pattern in ANSWERS:
        if pattern.match(text):
            return kind
    head = text[:400]
    for kind, pattern in LATER:
        if pattern.search(head):
            return kind
    return "other"


def _run(args, cwd=ROOT):
    """A command's output, or None when it cannot be run or fails."""
    try:
        done = subprocess.run(
            args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=600, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def git(*args):
    return _run(["git", *args])


def gh_json(*args):
    out = _run(["gh", *args])
    if out is None:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def gh_pages(path: str):
    """Every item of a paged list from GitHub's API, or None."""
    out = _run(["gh", "api", "--paginate", "--slurp", path])
    if out is None:
        return None
    try:
        pages = json.loads(out)
    except json.JSONDecodeError:
        return None
    return [item for page in pages for item in page]


def when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def days_between(earlier: str, later: datetime) -> float:
    return (later - when(earlier)).total_seconds() / 86400


# ---------------------------------------------------------------- unused


def mentions(stem: str, texts: dict, itself: str) -> list:
    """The files, other than ``itself``, that name the script ``stem``: by
    its file name (``release.py``, ``scripts/release.py``) anywhere, and by
    its bare name only in Python, where it is an import. In prose a bare
    stem is often an ordinary word ("a release"), and ``release_guard`` or
    ``promote_release.py`` never counts for ``release``."""
    by_file = re.compile(rf"(?<![\w-]){re.escape(stem)}\.py(?![\w-])")
    by_word = re.compile(rf"(?<![\w.-]){re.escape(stem)}(?![\w-])")
    return sorted(
        path for path, text in texts.items()
        if path != itself
        and (by_file.search(text) or (path.endswith(".py") and by_word.search(text)))
    )


PLACES = (
    ("workflows", lambda p: p.startswith(".github/")),
    ("docs", lambda p: p.startswith("docs/") or p.endswith(".md") and "/" not in p),
    ("tests", lambda p: p.startswith("tests/")),
    ("skills", lambda p: p.startswith(".claude/")),
    ("scripts", lambda p: p.startswith("scripts/")),
    ("app", lambda p: p.startswith(("src/", "installer/")) or p in ("esolog-tail.spec", "pyproject.toml")),
)


def place_counts(paths: list) -> dict:
    counts = {}
    for name, test in PLACES:
        n = sum(1 for p in paths if test(p))
        if n:
            counts[name] = n
    return counts


def tracked_texts() -> dict:
    listed = git("ls-files", "-z")
    if listed is None:
        return {}
    texts = {}
    for path in listed.split("\0"):
        if not path or path.startswith(("data/", "site/assets", "openspec/", ".beads/")):
            continue
        if not path.endswith((".py", ".md", ".yml", ".yaml", ".toml", ".spec", ".iss", ".txt", ".json")):
            continue
        try:
            with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
                texts[path] = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
    return texts


def report_unused(out, now: datetime) -> None:
    print("== tracked folders ==", file=out)
    for folder in FOLDERS:
        listed = git("ls-files", "--", folder)
        last = git("log", "-1", "--format=%cI %h %s", "--", folder)
        if listed is None or last is None:
            print(f"{folder}: not read", file=out)
            continue
        files = [f for f in listed.splitlines() if f]
        stamp = last.strip()
        age = f"{days_between(stamp.split()[0], now):.0f} days ago" if stamp else "never"
        print(f"{folder}: {len(files)} files; last commit {age}: {stamp[:100]}", file=out)

    texts = tracked_texts()
    print("\n== scripts: who names each, and its last commit ==", file=out)
    if not texts:
        print("not read", file=out)
        return
    scripts = sorted(p for p in texts if re.fullmatch(r"scripts/[^/]+\.py", p))
    for path in scripts:
        stem = os.path.basename(path)[:-3]
        named = place_counts(mentions(stem, texts, path))
        last = git("log", "-1", "--format=%cI", "--", path)
        commits = git("rev-list", "--count", "HEAD", "--", path)
        age = f"{days_between(last.strip(), now):5.0f} d" if last and last.strip() else "  not read"
        where = ", ".join(f"{k} {v}" for k, v in named.items()) or "NOTHING"
        print(f"{age}  {(commits or '?').strip():>3} commits  {stem:<30} {where}", file=out)


# ---------------------------------------------------------------- branches


def report_branches(out, now: datetime) -> None:
    listing = git(
        "for-each-ref", "refs/remotes/origin", "--format=%(refname:short)\t%(committerdate:iso-strict)",
    )
    merged = git("branch", "-r", "--merged", "origin/main")
    # A branch deleted on GitHub keeps its local ref until a pruning fetch,
    # so the list is cut to the branches the remote has now.
    remote = git("ls-remote", "--heads", "origin")
    print("== remote branches ==", file=out)
    if listing is None or merged is None or remote is None:
        print("not read", file=out)
    else:
        held = {line.strip() for line in merged.splitlines()}
        live = {
            "origin/" + line.split("refs/heads/", 1)[1].strip()
            for line in remote.splitlines() if "refs/heads/" in line
        }
        stale = 0
        rows = []
        for line in listing.splitlines():
            name, _, stamp = line.partition("\t")
            if name in ("origin", "origin/HEAD", "origin/main"):
                continue
            if name not in live:
                stale += 1
                continue
            ahead = git("rev-list", "--count", f"origin/main..{name}")
            rows.append((days_between(stamp, now), name, name in held, (ahead or "?").strip()))
        rows.sort()
        in_main = sum(1 for r in rows if r[2])
        print(f"{len(rows)} branches besides main; main holds the last commit of {in_main}", file=out)
        unfetched = sorted(live - {r[1] for r in rows} - {"origin/main"})
        if unfetched:
            print(f"on the remote and not fetched here: {', '.join(unfetched)}", file=out)
        if stale:
            print(f"left out: {stale} local refs of branches the remote no longer has", file=out)
        for age, name, is_held, ahead in rows:
            state = "in main" if is_held else f"{ahead} commits not in main"
            print(f"{age:5.0f} d  {state:<24} {name}", file=out)

    print("\n== worktrees of this checkout ==", file=out)
    porcelain = git("worktree", "list", "--porcelain")
    if porcelain is None:
        print("not read", file=out)
        return
    trees = [block for block in porcelain.strip().split("\n\n") if block]
    in_main = git("branch", "--merged", "origin/main", "--format=%(refname:short)")
    held = set((in_main or "").split())
    rows = []
    for block in trees:
        fields = dict(
            (line.split(" ", 1) + [""])[:2] for line in block.splitlines()
        )
        branch = fields.get("branch", "(detached)").replace("refs/heads/", "")
        state = "not read" if in_main is None else ("in main" if branch in held else "not in main")
        rows.append((os.path.basename(fields.get("worktree", "?")), branch, state))
    print(
        f"{len(trees)} worktrees, the main checkout included; "
        f"on a branch main holds: {sum(1 for r in rows if r[2] == 'in main')}",
        file=out,
    )
    for name, branch, state in rows:
        print(f"  {name:<32} {branch:<34} {state}", file=out)


# ---------------------------------------------------------------- issues


def report_issues(out, now: datetime) -> None:
    issues = gh_json(
        "issue", "list", "--state", "open", "--limit", "1000",
        "--json", "number,title,labels,createdAt,updatedAt,comments",
    )
    print("== open issues ==", file=out)
    if issues is None:
        print("not read", file=out)
        return
    by_label: dict = {}
    for issue in issues:
        for label in issue["labels"] or [{"name": "(none)"}]:
            by_label[label["name"]] = by_label.get(label["name"], 0) + 1
    ages = [days_between(i["createdAt"], now) for i in issues]
    print(
        f"{len(issues)} open; by label: "
        + ", ".join(f"{k} {v}" for k, v in sorted(by_label.items(), key=lambda kv: (-kv[1], kv[0]))),
        file=out,
    )
    if ages:
        print(f"age in days: median {statistics.median(ages):.0f}, oldest {max(ages):.0f}", file=out)
    for issue in sorted(issues, key=lambda i: i["number"]):
        labels = ",".join(label["name"] for label in issue["labels"])
        print(
            f"#{issue['number']:<4} {days_between(issue['createdAt'], now):4.0f} d old, "
            f"changed {days_between(issue['updatedAt'], now):4.0f} d ago, "
            f"{len(issue['comments']):2d} comments  [{labels}]  {issue['title']}",
            file=out,
        )


# ---------------------------------------------------------------- pulls


def choices_block(body: str) -> str:
    """The list of the author's own choices in a pull request's text, from
    its heading or lead line to the next heading or blank line after a
    list, or ''."""
    text = body or ""
    match = next((m for m in CHOICES.finditer(text) if _open_list(text[m.start():])), None)
    if not match:
        return ""
    lines = body[match.start():].splitlines()
    kept = [lines[0]]
    seen_item = False
    for i, line in enumerate(lines[1:], start=1):
        if line.startswith("#"):
            break
        if not line.strip():
            if seen_item:
                # a loose list goes on after a blank line, with an item or an
                # indented line; anything else ends it
                following = next((n for n in lines[i + 1:] if n.strip()), "")
                if not (ITEM.match(following) or following.startswith((" ", "\t"))):
                    break
            continue
        if ITEM.match(line):
            seen_item = True
        kept.append(line)
    return "\n".join(kept).strip()


def _open_list(text: str) -> bool:
    """Whether a heading starts a list of the author's own choices: not when
    the heading, or a lead line under it that is not an item, records the
    maintainer's own decisions, unless those lines say part is not
    confirmed. The items themselves are not read for this: an item that
    names the maintainer ("follows Chris's mock-up") is still a choice."""
    lines = text.splitlines()
    head = [lines[0]]
    for line in lines[1:3]:
        if not line.strip() or ITEM.match(line):
            break
        head.append(line)
    words = "\n".join(head)
    return not MAINTAINERS_OWN.search(words) or bool(STILL_OPEN.search(words))


def review_findings(comments: list) -> dict:
    """Per pull request number: the inline findings (top-level review
    comments) with their severity word, and how the first reply answers
    it: changed, filed, not changed, other, or none."""
    replies: dict = {}
    for c in comments:
        parent = c.get("in_reply_to_id")
        if parent and parent not in replies:
            replies[parent] = c
    per_pull: dict = {}
    for c in comments:
        if c.get("in_reply_to_id"):
            continue
        number = int(c["pull_request_url"].rsplit("/", 1)[1])
        severity = SEVERITY.match(c.get("body") or "")
        answer = replies.get(c["id"])
        per_pull.setdefault(number, []).append({
            "severity": severity.group(1).lower() if severity else "no word",
            "answer": answer_kind(answer["body"]) if answer else "none",
        })
    return per_pull


def report_pulls(out, show_choices: bool, since: str) -> None:
    # Listed, not searched: GitHub's search stops at 1,000 results without
    # a word, and the list does not. The date is applied here.
    listed = gh_json(
        "pr", "list", "--state", "merged", "--limit", "10000",
        "--json", "number,title,createdAt,mergedAt,body,labels,author",
    )
    pulls = None if listed is None else [p for p in listed if p["mergedAt"][:10] >= since]
    print(f"== merged pull requests since {since} ==", file=out)
    if pulls is None:
        print("not read", file=out)
        return
    hours = sorted((when(p["mergedAt"]) - when(p["createdAt"])).total_seconds() / 3600 for p in pulls)
    print(f"{len(pulls)} merged", file=out)
    if hours:
        def q(f):
            return hours[min(len(hours) - 1, int(f * len(hours)))]

        print(
            f"hours from opening to merging: median {statistics.median(hours):.1f}, "
            f"90th percentile {q(0.9):.1f}, longest {hours[-1]:.1f}; "
            f"merged within an hour {sum(1 for h in hours if h <= 1)}, "
            f"after a day or more {sum(1 for h in hours if h >= 24)}",
            file=out,
        )
    not_tried = [p for p in pulls if NOT_TRIED.search(p["body"] or "")]
    with_choices = [(p, choices_block(p["body"])) for p in pulls]
    with_choices = [(p, block) for p, block in with_choices if block]
    print(f"say a change was not tried: {len(not_tried)}", file=out)
    print(
        f"list choices made without the maintainer's word: {len(with_choices)}, "
        f"{sum(choice_items(block) for _, block in with_choices)} items (top-level list items and table rows)",
        file=out,
    )

    comments = gh_pages("repos/{owner}/{repo}/pulls/comments?per_page=100")
    print("\n== the on-open review's inline findings, on these pull requests ==", file=out)
    if comments is None:
        print("not read", file=out)
    else:
        merged = {p["number"] for p in pulls}
        found = {n: f for n, f in review_findings(comments).items() if n in merged}
        every = [f for fs in found.values() for f in fs]
        print(f"{len(every)} findings on {len(found)} of {len(pulls)} pull requests", file=out)
        for key in ("severity", "answer"):
            counts: dict = {}
            for f in every:
                counts[f[key]] = counts.get(f[key], 0) + 1
            print(
                f"by {key}: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])),
                file=out,
            )
        pairs: dict = {}
        for f in every:
            pairs[(f["severity"], f["answer"])] = pairs.get((f["severity"], f["answer"]), 0) + 1
        for (severity, answer), n in sorted(pairs.items(), key=lambda kv: -kv[1]):
            print(f"  {severity:<12} answered {answer:<10} {n}", file=out)

    if show_choices:
        print("\n== the choices each pull request lists ==", file=out)
        for p, block in sorted(with_choices, key=lambda pb: pb[0]["number"]):
            print(f"\n--- #{p['number']} {p['title']} (merged {p['mergedAt'][:10]})", file=out)
            print(block, file=out)


# ---------------------------------------------------------------- calendar


def pins(texts: dict) -> dict:
    """What the workflows and requirements name that has an end date."""
    found: dict = {"runner": set(), "python": set(), "action": set(), "floor": set(), "requires-python": set()}
    for path, text in texts.items():
        if path.startswith(".github/workflows/"):
            for m in re.finditer(r"runs-on:\s*(.+)", text):
                found["runner"].update(re.findall(r"[\w.-]+-(?:latest|\d[\w.]*)", m.group(1)))
            for m in re.finditer(r"\b(?:os|runner|image):\s*\[([^\]]+)\]", text):
                found["runner"].update(x.strip().strip("'\"") for x in m.group(1).split(","))
            for m in re.finditer(r"python-version:\s*['\"]?([\d.x]+)", text):
                found["python"].add(m.group(1))
            for m in re.finditer(r"uses:\s*([\w.-]+/[\w./-]+)@([\w.-]+)", text):
                ref = m.group(2)
                found["action"].add(f"{m.group(1)}@{ref if len(ref) < 40 else ref[:12] + '…'}")
        elif re.fullmatch(r"requirements[\w-]*\.txt", path):
            for line in text.splitlines():
                line = line.split("#", 1)[0].strip()
                if line:
                    found["floor"].add(f"{line}  ({path})")
        elif path == "pyproject.toml":
            for m in re.finditer(r"requires-python\s*=\s*['\"]([^'\"]+)", text):
                found["requires-python"].add(m.group(1))
    return found


def report_calendar(out) -> None:
    texts = tracked_texts()
    print("== what the build pins that has an end date ==", file=out)
    if not texts:
        print("not read", file=out)
        return
    for key, values in pins(texts).items():
        print(f"{key}: " + (", ".join(sorted(values)) or "none found"), file=out)


# ---------------------------------------------------------------- docs

LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|<img[^>]+src=\"([^\"]+)\"", re.IGNORECASE)
PICTURE = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")


def doc_links(path: str, text: str) -> list:
    """The repository paths a Markdown file links to, resolved from its own
    folder, without anchors; web, mail and anchor-only links left out."""
    found = []
    folder = os.path.dirname(path)
    # code is not a link: fenced blocks and inline code spans are left out
    text = re.sub(r"^```.*?^```", "", text, flags=re.MULTILINE | re.DOTALL)
    text = re.sub(r"`[^`\n]*`", "", text)
    for m in LINK.finditer(text):
        target = (m.group(1) or m.group(2) or "").split("#", 1)[0]
        if not target or re.match(r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
            continue
        if target.startswith("/"):
            resolved = target.lstrip("/")
        else:
            resolved = os.path.normpath(os.path.join(folder, target)).replace("\\", "/")
        found.append(resolved)
    return found


def report_docs(out, now: datetime) -> None:
    listed = git("ls-files", "-z")
    print("== the docs against the files ==", file=out)
    if listed is None:
        print("not read", file=out)
        return
    tracked = {p for p in listed.split("\0") if p}
    folders = {os.path.dirname(p) for p in tracked}
    while "" in folders:
        folders.discard("")
    for p in list(folders):
        while "/" in p:
            p = p.rsplit("/", 1)[0]
            folders.add(p)
    broken = []
    used = set()
    for path in sorted(p for p in tracked if p.endswith(".md") and not p.startswith(("openspec/", ".beads/"))):
        try:
            with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        for target in doc_links(path, text):
            used.add(target)
            if target not in tracked and target.rstrip("/") not in folders and target != ".":
                broken.append((path, target))
    print(f"links to no tracked file: {len(broken)}", file=out)
    for path, target in broken:
        print(f"  {path} -> {target}", file=out)

    table = ""
    try:
        with open(os.path.join(ROOT, "docs", "development.md"), encoding="utf-8") as handle:
            table = handle.read()
    except OSError:
        print("scripts docs/development.md does not name: not read", file=out)
    else:
        scripts = sorted(p for p in tracked if re.fullmatch(r"scripts/[^/]+\.py", p))
        missing = [
            p for p in scripts
            if not re.search(rf"(?<![\w.-]){re.escape(os.path.basename(p))}(?![\w-])", table)
        ]
        print(f"scripts docs/development.md does not name: {len(missing)} of {len(scripts)}", file=out)
        for p in missing:
            print(f"  {p}", file=out)

    pictures = sorted(p for p in tracked if p.startswith("docs/") and p.lower().endswith(PICTURE))
    unused = [p for p in pictures if p not in used]
    print(f"pictures under docs/: {len(pictures)}; used by no Markdown file: {len(unused)}", file=out)
    for p in unused:
        print(f"  {p}", file=out)
    ages = []
    for p in pictures:
        last = git("log", "-1", "--format=%cI", "--", p)
        if last and last.strip():
            ages.append((days_between(last.strip(), now), p))
    if ages:
        ages.sort(reverse=True)
        print(
            f"days since each picture was last committed: median {statistics.median(a for a, _ in ages):.0f}, "
            f"oldest {ages[0][0]:.0f}",
            file=out,
        )
        for age, p in ages:
            print(f"  {age:4.0f} d  {p}", file=out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "sections", nargs="*", default=list(SECTIONS),
        help=f"which to print (default all): {', '.join(SECTIONS)}",
    )
    parser.add_argument("--since", default="2025-01-01", help="merged pull requests from this date (default all)")
    parser.add_argument("--choices", action="store_true", help="print each pull request's list of choices")
    args = parser.parse_args(argv)
    unknown = [s for s in args.sections if s not in SECTIONS]
    if unknown:
        print(f"maintenance_facts: no section {', '.join(unknown)}; choose from {', '.join(SECTIONS)}", file=sys.stderr)
        return 2
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        print("maintenance_facts: --since takes a date as YYYY-MM-DD", file=sys.stderr)
        return 2
    now = datetime.now(timezone.utc)
    out = sys.stdout
    for i, section in enumerate(args.sections):
        if i:
            print(file=out)
        if section == "unused":
            report_unused(out, now)
        elif section == "branches":
            report_branches(out, now)
        elif section == "issues":
            report_issues(out, now)
        elif section == "pulls":
            report_pulls(out, args.choices, args.since)
        elif section == "calendar":
            report_calendar(out)
        elif section == "docs":
            report_docs(out, now)
    return 0


if __name__ == "__main__":
    sys.exit(main())

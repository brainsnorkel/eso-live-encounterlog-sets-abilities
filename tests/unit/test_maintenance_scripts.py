"""The measuring scripts of the maintainability review (issue #390, part 4):
scripts/code_shape.py and scripts/maintenance_facts.py. Each test checks a
figure the script would get wrong if it counted the wrong thing. Nothing
here touches the network or the GitHub CLI."""

import contextlib
import importlib.util
import io
import json
import sys
import textwrap
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def _script(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


code_shape = _script("code_shape")
facts = _script("maintenance_facts")


def _said(call, *args, **kwargs):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = call(*args, **kwargs)
    return code, out.getvalue()


def _tree(root: Path, files: dict) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return root


# ---------------------------------------------------------------- code_shape


ENGINE = '''
"""The module's docstring,
on two lines."""
import pieces


# a comment
def handle(fields):
    """One line of docstring."""
    if fields[0] and fields[-1]:
        for x in fields:
            if x:
                return x
    return None


def unused_helper():
    return 1
'''

PIECES = '''
def piece():
    from engine import handle  # inside a function: still a cycle
    return handle


def tested_only():
    return 2
'''


def test_a_function_s_body_leaves_out_its_docstring_and_counts_its_branches(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {"src/engine.py": ENGINE, "src/pieces.py": PIECES})))
    handle = next(f for f in shape["functions"] if f["name"] == "handle")
    # def line to its end is 7 lines, one of them the docstring
    assert handle["body"] == 6
    # 1 + if + and + for + if
    assert handle["branches"] == 5
    assert handle["nesting"] == 3
    assert handle["args"] == 1


def test_a_file_s_code_lines_leave_out_blanks_comments_and_docstrings(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {"src/engine.py": ENGINE})))
    facts_ = shape["files"]["engine.py"]
    assert facts_["lines"] == 17
    assert facts_["doc"] == 3       # the module's two and the function's one
    assert facts_["comment"] == 1
    assert facts_["blank"] == 4
    assert facts_["code"] == 17 - 3 - 1 - 4


def test_an_import_inside_a_function_still_makes_a_cycle(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {"src/engine.py": ENGINE, "src/pieces.py": PIECES})))
    assert shape["cycles"] == [["engine", "pieces"]]
    assert shape["lazy"]["pieces"] == {"engine"}
    assert "pieces" not in shape["lazy"].get("engine", set())


def test_a_relative_import_in_a_package_is_resolved(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/gui/__init__.py": "",
        "src/gui/a.py": "from .b import thing\n",
        "src/gui/b.py": "from . import a\nthing = 1\n",
    })))
    assert shape["graph"]["gui.a"] == {"gui.b"}
    # "from . import a" loads the package too
    assert shape["graph"]["gui.b"] == {"gui", "gui.a"}
    assert shape["cycles"] == [["gui.a", "gui.b"]]


def test_names_written_once_are_never_referred_to_and_names_only_tests_use_are_told_apart(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/engine.py": ENGINE,
        "src/pieces.py": PIECES,
        "tests/test_pieces.py": "from pieces import tested_only\n",
    })))
    # piece's name is written only at its def; handle's is imported
    assert sorted(f["name"] for f in shape["never"]) == ["piece", "unused_helper"]
    assert [f["name"] for f in shape["tests_only"]] == ["tested_only"]


def test_two_functions_with_the_same_body_are_one_group_and_a_short_one_is_not(tmp_path):
    body = "    a = 1\n    b = 2\n    c = a + b\n    d = c * 2\n    return d\n"
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/one.py": "def first():\n" + body + "\n\ndef tiny():\n    return 0\n",
        "src/two.py": "def second():\n" + body + "\n\ndef tiny2():\n    return 0\n",
    })))
    assert [sorted(g["name"] for g in group) for group in shape["repeated"]] == [["first", "second"]]


def test_the_counts_take_fields_colours_console_and_broad_handlers(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/esolog_tail.py": """
            def f(fields):
                print(Fore.RED + Style.RESET, fields[1], fields[-2])
                _console("x")
                try:
                    pass
                except Exception:
                    pass
                try:
                    pass
                except:
                    pass
                try:
                    pass
                except ValueError:
                    pass
        """,
    })))
    counts = shape["counts"]
    assert counts["fields[<number>] in esolog_tail.py"] == 2
    assert counts["lines using the terminal colours (Fore. and Style.)"] == 1
    assert counts["_console( calls"] == 1
    assert counts["broad handlers (except Exception, bare except)"] == 2


def test_the_report_prints_every_section(tmp_path):
    _tree(tmp_path, {"src/engine.py": ENGINE, "src/pieces.py": PIECES})
    code, out = _said(code_shape.main, [str(tmp_path), "--top", "3"])
    assert code == 0
    for heading in ("totals over src/", "longest functions", "import cycles: [['engine', 'pieces']]",
                    "functions never referred to: 3", "== counts =="):
        assert heading in out


def test_code_shape_refuses_a_folder_with_no_src_and_a_top_below_one(tmp_path):
    code, out = _said(code_shape.main, [str(tmp_path)])
    assert code == 2 and "no src folder" in out
    _tree(tmp_path, {"src/a.py": "x = 1\n"})
    code, out = _said(code_shape.main, [str(tmp_path), "--top", "0"])
    assert code == 2 and "--top" in out


# ---------------------------------------------------------------- maintenance_facts


def test_a_script_is_named_by_its_stem_as_a_word_and_not_inside_a_longer_name():
    texts = {
        "docs/development.md": "Run `scripts/release.py` first.",
        "tests/unit/test_guard.py": "import release_guard",
        "scripts/other.py": "pre-release notes",
        "scripts/release.py": "release itself",
    }
    assert facts.mentions("release", texts, "scripts/release.py") == ["docs/development.md"]


def test_the_places_that_name_a_script_are_counted_by_kind():
    counts = facts.place_counts([
        ".github/workflows/build.yml", "docs/a.md", "README.md", "tests/unit/t.py",
        ".claude/skills/x/SKILL.md", "scripts/y.py", "src/z.py", "esolog-tail.spec",
    ])
    assert counts == {"workflows": 1, "docs": 2, "tests": 1, "skills": 1, "scripts": 1, "app": 2}


CHOICE_BODY = """## Summary
Text.

## Choices not yet confirmed by the maintainer
1. One.
2. Two,
   carried on.

After the list.

## Test plan
- not this
"""


def test_a_list_of_choices_runs_from_its_heading_to_the_end_of_its_list():
    block = facts.choices_block(CHOICE_BODY)
    assert block.splitlines()[0] == "## Choices not yet confirmed by the maintainer"
    assert "carried on." in block
    assert "After the list" not in block and "not this" not in block


def test_a_heading_that_records_the_maintainer_s_own_decisions_is_not_a_list_of_choices():
    assert facts.choices_block("## Chris's decisions for #134 (2026-10-29)\n- a\n") == ""
    assert facts.choices_block("## Decisions\nThe maintainer decided:\n1. a\n") == ""
    assert facts.choices_block("## Decisions (Chris, 2026-11-11, on the issue)\n- a\n") == ""
    # the maintainer's heading first, an open list after it
    body = "## Decisions (Chris, 2026-11-11)\n- a\n\n## Choices that are mine\n- b\n"
    assert facts.choices_block(body).startswith("## Choices that are mine")


def test_a_reply_is_read_as_changed_filed_not_changed_or_other():
    assert facts.answer_kind("Fixed in 6c119d54: the loop") == "changed"
    assert facts.answer_kind("Taken up in 141f3d9. The view") == "changed"
    assert facts.answer_kind("In 7cf68bbe the wait is gone") == "changed"
    assert facts.answer_kind("Partly fixed in abc1234") == "changed"
    assert facts.answer_kind("Confirmed and filed as #211") == "filed"
    assert facts.answer_kind("Declined, after checking real logs.") == "not changed"
    assert facts.answer_kind("Not changed here: the rule") == "not changed"
    assert facts.answer_kind("No change. The reason") == "not changed"
    assert facts.answer_kind("Interesting point, see below") == "other"


def test_each_finding_takes_its_severity_and_the_first_reply_to_it():
    url = "https://api.github.com/repos/o/r/pulls/"
    comments = [
        {"id": 1, "in_reply_to_id": None, "pull_request_url": url + "7", "body": "Important: a bug"},
        {"id": 2, "in_reply_to_id": None, "pull_request_url": url + "7", "body": "Nit (optional): a word"},
        {"id": 3, "in_reply_to_id": None, "pull_request_url": url + "8", "body": "The label moved"},
        {"id": 4, "in_reply_to_id": 1, "pull_request_url": url + "7", "body": "Fixed in abcdef1"},
        {"id": 5, "in_reply_to_id": 1, "pull_request_url": url + "7", "body": "Declined after all"},
        {"id": 6, "in_reply_to_id": 3, "pull_request_url": url + "8", "body": "Declined: as the issue says"},
    ]
    found = facts.review_findings(comments)
    assert found[7] == [
        {"severity": "important", "answer": "changed"},
        {"severity": "nit", "answer": "none"},
    ]
    assert found[8] == [{"severity": "no word", "answer": "not changed"}]


def test_the_pins_are_read_from_workflows_requirements_and_pyproject():
    texts = {
        ".github/workflows/b.yml": textwrap.dedent("""
            jobs:
              a:
                runs-on: ubuntu-22.04
                strategy:
                  matrix:
                    os: [macos-15, 'xcode-27']
                steps:
                  - uses: actions/checkout@v7
                  - uses: softprops/action-gh-release@efb35369e0ad2afab669f228072c1b0d510eae64
                  - uses: actions/setup-python@v7
                    with:
                      python-version: '3.14'
        """),
        "requirements.txt": "# floors\nPySide6-Essentials>=6.12.1\n",
        "pyproject.toml": 'requires-python = ">=3.12"\n',
    }
    found = facts.pins(texts)
    assert found["runner"] == {"ubuntu-22.04", "macos-15", "xcode-27"}
    assert found["python"] == {"3.14"}
    assert "actions/checkout@v7" in found["action"]
    assert "softprops/action-gh-release@efb35369e0ad…" in found["action"]
    assert found["floor"] == {"PySide6-Essentials>=6.12.1  (requirements.txt)"}
    assert found["requires-python"] == {">=3.12"}


def test_what_github_would_not_answer_is_printed_as_not_read():
    with mock.patch.object(facts, "_run", return_value=None):
        code, out = _said(facts.main, ["issues", "pulls"])
    assert code == 0
    assert out.count("not read") == 2
    assert "0 open" not in out and "0 merged" not in out


def test_what_git_would_not_answer_is_printed_as_not_read():
    with mock.patch.object(facts, "_run", return_value=None):
        code, out = _said(facts.main, ["unused", "branches", "calendar"])
    assert code == 0
    assert "none found" not in out
    assert out.count("not read") >= 5


def test_an_unknown_section_and_a_bad_date_are_refused():
    code, out = _said(facts.main, ["backlog"])
    assert code == 2 and "no section backlog" in out
    code, out = _said(facts.main, ["pulls", "--since", "last week"])
    assert code == 2 and "YYYY-MM-DD" in out


def test_a_doc_s_links_are_resolved_from_its_folder_and_code_web_and_anchors_are_left_out():
    text = (
        "See [the guide](user-guide.md#start), [up](../README.md), ![pic](screencaps/a.png),\n"
        '<img src="screencaps/b.png">, [web](https://example.com/x), [anchor](#here),\n'
        "and `[not a link](nowhere.md)`.\n\n```\n[also not](nowhere2.md)\n```\n"
    )
    assert facts.doc_links("docs/development.md", text) == [
        "docs/user-guide.md", "README.md", "docs/screencaps/a.png", "docs/screencaps/b.png",
    ]


def test_the_docs_section_finds_a_broken_link_an_unnamed_script_and_an_unused_picture(tmp_path):
    _tree(tmp_path, {
        "docs/development.md": "Run `scripts/named.py`. See [gone](gone.md) and ![p](used.png).\n",
        "docs/used.png": "x",
        "docs/spare.png": "x",
        "scripts/named.py": "",
        "scripts/unnamed.py": "",
    })
    paths = ["docs/development.md", "docs/used.png", "docs/spare.png", "scripts/named.py", "scripts/unnamed.py"]
    listed = "\0".join(paths)

    def fake_git(*args):
        return listed if args[0] == "ls-files" else "2026-12-01T00:00:00+00:00\n"

    with mock.patch.object(facts, "ROOT", str(tmp_path)), mock.patch.object(facts, "git", fake_git):
        out = io.StringIO()
        facts.report_docs(out, facts.when("2026-12-21T00:00:00Z"))
    text = out.getvalue()
    assert "links to no tracked file: 1" in text and "docs/development.md -> docs/gone.md" in text
    assert "does not name: 1 of 2" in text and "scripts/unnamed.py" in text
    assert "used by no Markdown file: 1" in text and "docs/spare.png" in text
    assert "median 20" in text


def test_a_reply_that_opens_otherwise_is_read_from_its_first_sentences():
    assert facts.answer_kind("Confirmed, and filed as #272 instead of changed here.") == "filed"
    assert facts.answer_kind("Agreed, reworded in f6866c4: the comment now says") == "changed"
    assert facts.answer_kind("The description was wrong and is corrected: 545 of 2,733") == "changed"
    assert facts.answer_kind("Measured, and left as it is: the rule holds") == "not changed"
    assert facts.answer_kind("Checked; it does not happen. I measured the ascent") == "other"


def test_a_lead_line_and_a_partly_decided_list_are_lists_of_choices_and_my_calls_are_mine():
    assert facts.choices_block("Text.\n\nChoices to confirm:\n- a\n- b\n").startswith("Choices to confirm:")
    body = "## Choices to confirm\nThese were my calls, not Chris's:\n1. a\n"
    assert facts.choices_block(body).startswith("## Choices to confirm")
    body = "## Choices the issue left open\nThe maintainer decided the size. The rest are not confirmed:\n- a\n"
    assert facts.choices_block(body).startswith("## Choices the issue left open")


def test_the_items_of_a_list_of_choices_are_its_top_level_items_and_table_rows():
    listed = "## Choices\n1. a\n   - not counted\n2. b\n"
    assert facts.choice_items(facts.choices_block(listed)) == 2
    table = "## Choices taken\n| Question | Taken |\n| --- | --- |\n| one | x |\n| two | y |\n"
    assert facts.choice_items(facts.choices_block(table)) == 2


# ---------------------------------------------------------------- the on-open review of #526


def test_a_package_s_init_is_its_package_and_a_cycle_through_it_is_found(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/gui/__init__.py": "from . import a\n",
        "src/gui/a.py": "from gui import X\n",
    })))
    assert code_shape.module_name("gui/__init__.py") == "gui"
    assert shape["graph"]["gui"] == {"gui.a"}
    assert "gui" in shape["graph"]["gui.a"]
    assert shape["cycles"] == [["gui", "gui.a"]]


def test_an_import_under_try_at_module_level_is_not_inside_a_function(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/a.py": "try:\n    import b\nexcept ImportError:\n    b = None\n",
        "src/b.py": "def f():\n    import a\n    return a\n",
    })))
    assert "a" not in shape["lazy"]
    assert shape["lazy"]["b"] == {"a"}


def test_the_measuring_scripts_own_words_do_not_mask_a_function_in_src(tmp_path):
    shape = code_shape.measure(str(_tree(tmp_path, {
        "src/one.py": "def report():\n    return 1\n",
        "scripts/code_shape.py": "def report():\n    report()\n",
        "tests/unit/test_maintenance_scripts.py": "report\n",
    })))
    assert [f["name"] for f in shape["never"]] == ["report"]


def test_a_bare_stem_names_a_script_in_python_only_and_a_longer_file_name_never_does():
    texts = {
        "docs/guide.md": "Cut a release from main; see release.yml.",
        "docs/development.md": "`scripts/promote_release.py` promotes.",
        "tests/unit/test_release.py": "import release\n",
    }
    assert facts.mentions("release", texts, "scripts/release.py") == ["tests/unit/test_release.py"]


def test_a_script_inside_a_longer_name_is_not_named_by_the_development_table(tmp_path):
    _tree(tmp_path, {
        "docs/development.md": "`scripts/promote_release.py` promotes.\n",
        "scripts/promote_release.py": "",
        "scripts/release.py": "",
    })
    paths = ["docs/development.md", "scripts/promote_release.py", "scripts/release.py"]
    listed = "\0".join(paths)

    def fake_git(*args):
        return listed if args[0] == "ls-files" else ""

    with mock.patch.object(facts, "ROOT", str(tmp_path)), mock.patch.object(facts, "git", fake_git):
        out = io.StringIO()
        facts.report_docs(out, facts.when("2026-12-21T00:00:00Z"))
    assert "does not name: 1 of 2" in out.getvalue() and "  scripts/release.py" in out.getvalue()


def test_a_table_of_choices_ends_at_the_blank_line_after_it():
    body = "## Choices taken\n| Q | Taken |\n| --- | --- |\n| one | x |\n\nNotes.\n- unrelated\n\n## Test plan\n"
    block = facts.choices_block(body)
    assert "Notes." not in block and facts.choice_items(block) == 1


def test_a_loose_list_of_choices_keeps_every_item():
    body = "## Choices not yet confirmed\n1. First.\n\n2. Second.\n\n   Still the second.\n\n3. Third.\n\nAfter.\n"
    block = facts.choices_block(body)
    assert facts.choice_items(block) == 3 and "Still the second" in block and "After." not in block


def test_an_item_that_names_the_maintainer_does_not_drop_the_list():
    body = "## Choices made for you\n1. The tab order follows Chris's mock-up.\n2. Two.\n"
    assert facts.choice_items(facts.choices_block(body)) == 2


def test_a_reply_that_sends_the_finding_to_an_issue_is_filed():
    assert facts.answer_kind("Taken up in #531.") == "filed"
    assert facts.answer_kind("Done in #531, the follow-up.") == "filed"
    assert facts.answer_kind("Fixed in 6c119d54: as #390 asks.") == "changed"
    # an issue cited for a decision taken there sends nothing to it
    assert facts.answer_kind("Out of scope by decision 15 of #159.") != "filed"


def test_merged_pull_requests_are_listed_and_cut_by_date_here_not_searched():
    calls = []

    def fake_run(args, cwd=None):
        calls.append(args)
        if args[:3] == ["gh", "pr", "list"]:
            return json.dumps([
                {"number": 1, "title": "a", "createdAt": "2026-01-01T00:00:00Z",
                 "mergedAt": "2026-01-01T01:00:00Z", "body": "", "labels": [], "author": {}},
                {"number": 2, "title": "b", "createdAt": "2026-12-01T00:00:00Z",
                 "mergedAt": "2026-12-01T02:00:00Z", "body": "", "labels": [], "author": {}},
            ])
        return None

    with mock.patch.object(facts, "_run", fake_run):
        _, out = _said(facts.main, ["pulls", "--since", "2026-06-01"])
    assert "--search" not in calls[0]
    assert "1 merged" in out

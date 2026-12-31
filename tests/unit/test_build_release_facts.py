#!/usr/bin/env python3
"""scripts/build_release_facts.py (issue #390, part 1.3): what it reads out
of a workflow file, a requirements file, a build's log, the lists of
releases and runs and the home page, and what it prints when something
could not be read. Nothing here touches the network or the GitHub CLI."""

import contextlib
import importlib.util
import json
import re
import subprocess
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _load(script: str):
    path = REPO_ROOT / 'scripts' / script
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


facts = _load('build_release_facts.py')

SHA = 'efb35369e0ad2afab669f228072c1b0d510eae64'

WORKFLOW = f'''name: Example

on:
  push:

permissions:
  contents: read

jobs:
  build:
    runs-on: windows-latest
    steps:
    - name: Checkout
      uses: actions/checkout@v7
    - uses: actions/setup-python@v7
      with:
        python-version: '3.14'
    - name: Install
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install "wheel>=0.45" pytest  # the test runner
  release:
    runs-on: ubuntu-24.04
    permissions:
      contents: write
      # attestations come later
      id-token: write
    steps:
    - name: Publish
      uses: softprops/action-gh-release@{SHA} # v3.0.3
  docs:
    permissions: read-all
    steps:
    - run: echo no actions here
'''

# Valid YAML of a shape the repository's own files do not have
ODD_WORKFLOW = f'''name: Odd
jobs:  # all of them
    first: # the one that builds
        permissions: {{ contents: write, id-token: write }}
        steps:
            - uses: "x/y@{SHA}"
            - uses: 'x/z@v1'
              with:
                  permissions: not-the-jobs-own
    second:
        permissions: {{}}
        steps:
            - run: gh release upload v1 file
    third:
        steps:
            - run: echo
              env:
                  permissions: not-the-jobs-own-either
    fourth:
        permissions:   # what it needs
            contents: write
        steps:
            - run: echo
    fifth:
        permissions: "read-all"  # quoted
        steps:
            - run: echo
permissions: write-all
'''

_T = '2026-12-13T23:30:00.0000000Z '
_LOG_LINES = [
    'build\tUNKNOWN STEP\t2026-12-13T23:29:39.5802562Z Image: windows-2025-vs2026',
    ("build\tUNKNOWN STEP\t2026-12-13T23:29:39.9188089Z Download action repository "
     "'actions/checkout@v7' (SHA:3d3c42e5aac5ba805825da76410c181273ba90b1)"),
    f'build\tUNKNOWN STEP\t{_T}Downloading pip-26.3.1-py3-none-any.whl.metadata (4.6 kB)',
    f'build\tUNKNOWN STEP\t{_T}Downloading pip-26.3.1-py3-none-any.whl (2.0 MB)',
    'build\tUNKNOWN STEP\t2026-12-13T23:30:38.3257183Z Successfully installed pip-26.3.1',
    'build\tUNKNOWN STEP\t2026-12-13T23:30:00.3230970Z Successfully set up CPython (3.14.11)',
    f'build\tUNKNOWN STEP\t{_T}Downloading pyside6_essentials-6.12.1-cp39-abi3-win_amd64.whl (75 MB)',
    f'build\tUNKNOWN STEP\t{_T}Using cached platformdirs-4.14.10-py3-none-any.whl (20 kB)',
    f'build\tUNKNOWN STEP\t{_T}Downloading https://example.invalid/a/b/Send2Trash-2.2.0.tar.gz (17 kB)',
    ('build\tUNKNOWN STEP\t2026-12-13T23:30:47.3985838Z Successfully installed '
     'PySide6-Essentials-6.12.1 platformdirs-4.14.10 pyinstaller-hooks-contrib-2026.11'),
    'build\tUNKNOWN STEP\t2026-12-13T23:34:40.0000000Z Compiler engine version: Inno Setup 6.7.1',
    'release\tUNKNOWN STEP\t2026-12-13T23:35:21.0000000Z Image: ubuntu-24.04',
    ('release\tUNKNOWN STEP\t2026-12-13T23:35:22.0000000Z Requirement already satisfied: pip in '
     '/opt/hostedtoolcache/Python/3.14.10/x64/lib/python3.14/site-packages (26.3)'),
    ('release\tUNKNOWN STEP\t2026-12-13T23:35:23.0000000Z Requirement already satisfied: pip in '
     '/somewhere/else (99.0)'),
    'a line with no tabs is not a log line',
]
LOG = '\n'.join(_LOG_LINES)


def _job_line(command: str) -> str:
    return f'jobs:\n  a:\n    steps:\n    - run: {command}\n'


class WorkflowTests(unittest.TestCase):
    def test_every_action_with_its_job_and_whether_it_is_pinned(self):
        self.assertEqual(facts.workflow_uses(WORKFLOW), [
            ('build', 'actions/checkout', 'v7', False),
            ('build', 'actions/setup-python', 'v7', False),
            ('release', 'softprops/action-gh-release', SHA, True),
        ])

    def test_a_short_or_tag_like_reference_is_not_pinned(self):
        text = 'jobs:\n  a:\n    steps:\n    - uses: x/y@efb35369e0ad\n    - uses: x/z@v3.0.3\n'
        self.assertEqual([pinned for *_rest, pinned in facts.workflow_uses(text)], [False, False])

    def test_token_rights_of_the_workflow_and_of_each_job_that_sets_them(self):
        rights = facts.workflow_permissions(WORKFLOW)
        self.assertEqual(rights[''], {'contents': 'read'})
        self.assertEqual(rights['release'], {'contents': 'write', 'id-token': 'write'})
        self.assertEqual(rights['docs'], {'*': 'read-all'})
        self.assertNotIn('build', rights)  # it gets the workflow's default

    def test_a_job_that_uses_no_action_is_still_a_job(self):
        # It can hold a writing token and publish with a run: step alone
        self.assertEqual(facts.workflow_jobs(WORKFLOW), ['build', 'release', 'docs'])

    def test_comments_after_keys_a_deeper_indent_and_quoted_references(self):
        self.assertEqual(facts.workflow_jobs(ODD_WORKFLOW),
                         ['first', 'second', 'third', 'fourth', 'fifth'])
        self.assertEqual(facts.workflow_uses(ODD_WORKFLOW), [
            ('first', 'x/y', SHA, True), ('first', 'x/z', 'v1', False)])

    def test_rights_written_on_one_line_and_a_key_after_the_jobs(self):
        rights = facts.workflow_permissions(ODD_WORKFLOW)
        # A step's input named permissions is not the job's own
        self.assertEqual(rights['first'], {'contents': 'write', 'id-token': 'write'})
        self.assertEqual(rights['second'], {})  # asks for no rights at all, not for the default
        self.assertNotIn('third', rights)
        # The key after the jobs is the workflow's, not the last job's
        self.assertEqual(rights[''], {'*': 'write-all'})

    def test_a_comment_after_the_permissions_key_does_not_hide_the_rights_below_it(self):
        rights = facts.workflow_permissions(ODD_WORKFLOW)
        # Read as the value, the comment would stand where "contents: write" is
        self.assertEqual(rights['fourth'], {'contents': 'write'})
        self.assertEqual(rights['fifth'], {'*': 'read-all'})  # quoted in the file
        text = ('permissions: # the default\n  contents: read\njobs:\n  a:\n'
                '    permissions: { contents: write } # for the release\n    steps:\n    - run: echo\n')
        self.assertEqual(facts.workflow_permissions(text),
                         {'': {'contents': 'read'}, 'a': {'contents': 'write'}})

    def test_packages_installed_with_no_version(self):
        # -r files carry their own floors, and "wheel>=0.45" has one
        self.assertEqual(facts.unversioned_installs(WORKFLOW),
                         [('build', 'pip'), ('build', 'pytest')])

    def test_an_install_line_is_read_as_a_shell_would_read_it(self):
        for command, expected in (
                ('pip install pytest && python -m pytest tests', ['pytest']),
                ('pip install a; pip3 install b | tee log', ['a', 'b']),
                ('pip install --index-url https://example.invalid/simple "baz"', ['baz']),
                ('pip install -c constraints.txt --only-binary :all: qux', ['qux']),
                ('pip install . ./dist/app-1.0-py3-none-any.whl', []),
                ('uv pip install ruff', ['ruff']),
                ('python -m pip install "wheel>=0.45" extra[all]', ['extra[all]']),
                ('echo pip is not installed here', []),
        ):
            with self.subTest(command=command):
                self.assertEqual([name for _job, name in facts.unversioned_installs(_job_line(command))],
                                 expected)

    def test_an_install_continued_over_lines(self):
        text = ('jobs:\n  a:\n    steps:\n    - run: |\n'
                '        pip install \\\n          first \\\n          "second>=2"\n        echo done\n')
        self.assertEqual(facts.unversioned_installs(text), [('a', 'first')])

    def test_the_scripts_a_workflow_names(self):
        text = _job_line('python3 scripts/release_guard.py "$TAG" && python scripts/build_site.py')
        self.assertEqual(facts.workflow_scripts(text),
                         ['scripts/build_site.py', 'scripts/release_guard.py'])

    def test_a_script_of_powershell_and_one_named_with_backslashes(self):
        text = _job_line('.\\scripts\\check_signatures.ps1 a.exe; python scripts\\sub\\one.py')
        self.assertEqual(facts.workflow_scripts(text),
                         ['scripts/check_signatures.ps1', 'scripts/sub/one.py'])

    def test_requirements_lines(self):
        text = '# a comment\nPillow>=13.0.0\n\nSend2Trash>=2.1.0; sys_platform != "win32"  # note\n'
        self.assertEqual(facts.requirements(text), [
            ('Pillow', '>=13.0.0'), ('Send2Trash', '>=2.1.0; sys_platform != "win32"')])

    def test_an_option_line_of_a_requirements_file_is_not_a_package(self):
        self.assertEqual(facts.requirements('-r base.txt\n--hash=sha256:abc\nopenpyxl\n'), [
            ('-r base.txt', '(an option, not a package)'),
            ('--hash=sha256:abc', '(an option, not a package)'),
            ('openpyxl', '')])


class RepositoryWorkflowTests(unittest.TestCase):
    """The repository's own workflow files, as they are."""

    def setUp(self):
        self.files = facts.workflow_files()
        self.assertTrue(self.files)

    def test_workflow_files_of_either_ending_are_read(self):
        on_disk = {path.name for path in (REPO_ROOT / '.github' / 'workflows').iterdir()
                   if path.suffix in ('.yml', '.yaml')}
        self.assertEqual({path.name for path in self.files}, on_disk)

    def test_a_yaml_ending_is_a_workflow_too(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            for name in ('b.yaml', 'a.yml', 'notes.txt'):
                (Path(folder) / name).write_text('jobs:\n', encoding='utf-8')
            with _stubbed(WORKFLOW_DIR=Path(folder)):
                self.assertEqual([path.name for path in facts.workflow_files()], ['a.yml', 'b.yaml'])

    def test_no_uses_line_is_missed(self):
        for path in self.files:
            text = path.read_text(encoding='utf-8')
            lines = [line for line in text.splitlines()
                     if re.match(r'\s*(-\s*)?uses:', line)]
            self.assertEqual(len(facts.workflow_uses(text)), len(lines), path.name)

    def test_no_permissions_line_is_missed(self):
        # Every permissions: key of a file belongs to the workflow or to one job
        for path in self.files:
            text = path.read_text(encoding='utf-8')
            lines = [line for line in text.splitlines() if re.match(r'\s*permissions:', line)]
            self.assertEqual(len(facts.workflow_permissions(text)), len(lines), path.name)

    def test_every_job_of_the_release_workflow_is_found(self):
        text = (REPO_ROOT / '.github' / 'workflows' / facts.RELEASE_WORKFLOW).read_text(
            encoding='utf-8')
        self.assertEqual(set(facts.workflow_jobs(text)),
                         {'build-windows', 'build-linux', 'build-macos', 'smoke-macos',
                          'sign-windows', 'check-signed-windows', 'release'})

    def test_the_action_that_publishes_a_release_is_pinned_to_a_commit(self):
        # It holds the token that publishes what the update check offers
        text = (REPO_ROOT / '.github' / 'workflows' / facts.RELEASE_WORKFLOW).read_text(
            encoding='utf-8')
        publishing = [use for use in facts.workflow_uses(text) if 'gh-release' in use[1]]
        self.assertEqual(len(publishing), 1)
        self.assertTrue(publishing[0][3], publishing[0])

    def test_only_the_release_job_may_write_to_the_repository(self):
        writers = []
        for path in self.files:
            for job, rights in facts.workflow_permissions(path.read_text(encoding='utf-8')).items():
                if rights.get('contents') == 'write' or rights.get('*') == 'write-all':
                    writers.append((path.name, job))
        self.assertEqual(writers, [(facts.RELEASE_WORKFLOW, 'release')])

    def test_a_script_a_workflow_runs_counts_as_the_build(self):
        paths = facts.build_paths()
        for expected in ('scripts/release_guard.py', 'scripts/build_site.py',
                         'scripts/changelog_check.py', 'scripts/build_release_facts.py',
                         'scripts/check_signatures.ps1', 'scripts/check_version_details.ps1',
                         '.github', 'AGENTS.md', 'requirements.txt'):
            self.assertIn(expected, paths)


class LogTests(unittest.TestCase):
    def test_what_pip_installed_per_job(self):
        self.assertEqual(facts.installed_from_log(LOG), {'build': [
            ('pip', '26.3.1'), ('PySide6-Essentials', '6.12.1'), ('platformdirs', '4.14.10'),
            ('pyinstaller-hooks-contrib', '2026.11')]})

    def test_the_files_pip_downloaded_or_took_from_its_cache(self):
        self.assertEqual(facts.downloads_from_log(LOG), {'build': [
            'pip-26.3.1-py3-none-any.whl', 'pyside6_essentials-6.12.1-cp39-abi3-win_amd64.whl',
            'platformdirs-4.14.10-py3-none-any.whl', 'Send2Trash-2.2.0.tar.gz']})

    def test_the_file_that_holds_an_installed_version(self):
        files = facts.downloads_from_log(LOG)['build']
        self.assertEqual(facts.installed_file('PySide6-Essentials', '6.12.1', files),
                         'pyside6_essentials-6.12.1-cp39-abi3-win_amd64.whl')
        self.assertEqual(facts.installed_file('send2trash', '2.2.0', files), 'Send2Trash-2.2.0.tar.gz')
        self.assertIsNone(facts.installed_file('platformdirs', '4.14.9', files))
        self.assertIsNone(facts.installed_file('pyinstaller-hooks-contrib', '2026.11', files))

    def test_the_commit_an_action_reference_resolved_to(self):
        self.assertEqual(facts.actions_from_log(LOG), {'build': [
            ('actions/checkout', 'v7', '3d3c42e5aac5ba805825da76410c181273ba90b1')]})

    def test_python_image_inno_setup_and_the_first_pip_that_was_already_there(self):
        self.assertEqual(facts.tools_from_log(LOG), {
            'build': {'image': 'windows-2025-vs2026', 'python': '3.14.11', 'inno setup': '6.7.1'},
            'release': {'image': 'ubuntu-24.04', 'pip': '26.3'}})

    def test_age_in_days_between_an_upload_and_a_build(self):
        self.assertAlmostEqual(
            facts.age_days('2026-12-10T05:29:34.000000Z', '2026-12-13T23:29:34Z'), 3.75)

    def test_an_age_is_the_installed_files_own_and_the_newest_files_when_it_is_not_known(self):
        # A wheel added to an old version would otherwise read as old
        times = {'a-1.0-py3-none-any.whl': '2026-12-01T00:00:00Z', 'a-1.0.tar.gz': '2026-12-11T00:00:00Z'}
        at = '2026-12-13T00:00:00Z'
        self.assertEqual(facts.file_age(times, 'a-1.0-py3-none-any.whl', at), (12.0, True))
        self.assertEqual(facts.file_age(times, None, at), (2.0, False))


class LookBackTests(unittest.TestCase):
    def test_a_tag_whose_commit_is_not_on_main(self):
        on_main = {'a' * 40, 'b' * 40}
        ls_remote = '\n'.join([
            f"{'a' * 40}\trefs/tags/v0.1.0",                 # a plain tag on main
            f"{'9' * 40}\trefs/tags/v0.2.0",                 # an annotated tag: its own object,
            f"{'b' * 40}\trefs/tags/v0.2.0^{{}}",             # then the commit it names
            f"{'c' * 40}\trefs/tags/v0.3.0",                 # a plain tag off main
            f"{'8' * 40}\trefs/tags/v0.4.0",
            f"{'d' * 40}\trefs/tags/v0.4.0^{{}}",             # an annotated tag off main
            f"{'e' * 40}\trefs/heads/main"])
        self.assertEqual(facts.stray_tags(ls_remote, on_main), ['v0.3.0', 'v0.4.0'])

    def test_a_file_that_arrived_long_after_its_release_was_published(self):
        release = {'published_at': '2026-12-13T23:35:30Z', 'assets': [
            {'name': 'setup.exe', 'updated_at': '2026-12-13T23:35:33Z'},
            {'name': 'portable.zip', 'updated_at': '2026-12-13T23:39:36Z'},
            {'name': 'on-the-line.zip', 'updated_at': '2026-12-13T23:45:30Z'},
            {'name': 'linux.tar.gz', 'updated_at': '2026-12-14T01:35:30Z'}]}
        self.assertEqual(facts.late_files(release), [('linux.tar.gz', 120.0)])

    def test_a_draft_has_no_publishing_time_and_no_late_file(self):
        self.assertEqual(facts.late_files({'published_at': None, 'assets': [
            {'name': 'setup.exe', 'updated_at': '2026-12-13T23:35:33Z'}]}), [])

    def test_tags_built_twice_run_again_or_started_by_hand(self):
        def run(tag, when, sha, conclusion, event='push', attempt=1):
            return {'id': int(when), 'head_branch': tag, 'created_at': f'2026-10-{when}T00:00:00Z',
                    'head_sha': sha * 40, 'conclusion': conclusion, 'event': event, 'run_attempt': attempt}

        runs = [
            run('v0.59.0', '20', 'a', 'success'),
            run('v0.11.0', '15', 'c', 'success'),           # listed newest first, as the API does
            run('v0.11.0', '14', 'b', 'failure', attempt=2),
            run('v0.53.0', '18', 'd', 'success'),
            run('v0.53.0', '19', 'd', 'success', event='workflow_dispatch', attempt=2),
            run('v0.60.0', '21', 'e', 'failure', attempt=3),
            run('v0.61.0', '26', 'g', 'success', attempt=2),  # a success, run again to a success
            run('v1.0.0-rc1', '22', 'f', 'success'),         # not a release tag
            run('v1.0.0-rc1', '23', 'f', 'success'),
            run('v2-rewrite', '24', 'f', 'success', event='workflow_dispatch'),   # a branch
            run(None, '25', 'f', 'success', event='workflow_dispatch'),
        ]
        self.assertEqual(sorted(facts.tag_builds(runs)),
                         ['v0.11.0', 'v0.53.0', 'v0.59.0', 'v0.60.0', 'v0.61.0'])
        # The outcome of each attempt before a run's last, by the run's id.
        # v0.60.0's second attempt is missing: it could not be read
        earlier = {14: ['failure'], 19: ['cancelled'], 21: ['success'], 26: ['success']}
        # (tag, attempts, how many succeeded, earlier attempts not read, a line per build)
        self.assertEqual(sorted(facts.repeated_tag_runs(runs, earlier)), [
            ('v0.11.0', 3, 1, 0, ['pushed 2026-10-14, commit bbbbbbb, failure, attempt 2; attempt 1: failure',
                                  'pushed 2026-10-15, commit ccccccc, success']),
            ('v0.53.0', 3, 2, 0, ['pushed 2026-10-18, commit ddddddd, success',
                                  ('started by hand 2026-10-19, commit ddddddd, success, attempt 2; '
                                   'attempt 1: cancelled')]),
            ('v0.60.0', 3, 1, 1, [('pushed 2026-10-21, commit eeeeeee, failure, attempt 3; '
                                   'attempt 1: success; attempt 2: not read')]),
            # The list of runs shows this one once, as a success: its first attempt makes two
            ('v0.61.0', 2, 2, 0, [('pushed 2026-10-26, commit ggggggg, success, attempt 2; '
                                   'attempt 1: success')])])

    def test_an_earlier_attempt_nobody_read_is_not_read_and_not_a_failure(self):
        runs = [{'id': 26, 'head_branch': 'v0.61.0', 'created_at': '2026-10-26T00:00:00Z',
                 'head_sha': 'g' * 40, 'conclusion': 'success', 'event': 'push', 'run_attempt': 2}]
        self.assertEqual(facts.repeated_tag_runs(runs), [
            ('v0.61.0', 2, 1, 1, [('pushed 2026-10-26, commit ggggggg, success, attempt 2; '
                                   'attempt 1: not read')])])

    def test_the_attempts_before_a_runs_last_are_read_one_by_one(self):
        asked = []

        def gh_json(path):
            asked.append(path.split('/actions/')[1])
            return {'conclusion': 'success'} if path.endswith('/runs/7/attempts/1') else None

        runs = [{'id': 7, 'run_attempt': 3}, {'id': 8, 'run_attempt': 1}, {'id': 9}]
        with _stubbed(gh_json=gh_json):
            self.assertEqual(facts.earlier_attempts(runs), {7: ['success', None]})
        self.assertEqual(asked, ['runs/7/attempts/1', 'runs/7/attempts/2'])

    def test_the_name_an_action_has_in_the_advisory_database(self):
        self.assertEqual(facts.advisory_package('actions/checkout'), 'actions/checkout')
        self.assertEqual(facts.advisory_package('github/codeql-action/init'), 'github/codeql-action')
        self.assertEqual(facts.advisory_package('org/repo/.github/workflows/build.yml'), 'org/repo')
        self.assertIsNone(facts.advisory_package('./.github/actions/local'))
        self.assertIsNone(facts.advisory_package('docker://alpine:3.20'))

    def test_an_advisory_line_names_only_the_action_asked_about(self):
        advisories = [{'ghsa_id': 'GHSA-cxww-7g56-2vh6', 'severity': 'high', 'vulnerabilities': [
            {'package': {'ecosystem': 'actions', 'name': 'actions/download-artifact'},
             'vulnerable_version_range': '>= 4.0.0, < 4.1.3', 'first_patched_version': '4.1.3'},
            {'package': {'ecosystem': 'npm', 'name': 'something-else'},
             'vulnerable_version_range': '< 1.0.0', 'first_patched_version': None}]}]
        self.assertEqual(facts.advisory_notes('actions/download-artifact', advisories), [
            'GHSA-cxww-7g56-2vh6 high: >= 4.0.0, < 4.1.3 (fixed in 4.1.3)'])
        self.assertEqual(facts.advisory_notes('actions/checkout', advisories), [
            'GHSA-cxww-7g56-2vh6 high: versions not given'])

    def test_a_paged_list_is_read_to_its_short_page_and_says_when_it_was_cut(self):
        pages = {1: [{'n': i} for i in range(100)], 2: [{'n': 100}]}
        asked = []

        def reply(path):
            asked.append(path)
            return pages.get(int(path.rsplit('page=', 1)[1]))

        with _stubbed(gh_json=reply):
            found, whole = facts.gh_pages('repos/x/y/releases')
            self.assertEqual((len(found), whole), (101, True))
            self.assertEqual(asked, ['repos/x/y/releases?per_page=100&page=1',
                                     'repos/x/y/releases?per_page=100&page=2'])
            del pages[2]
            self.assertEqual([len(part) if isinstance(part, list) else part
                              for part in facts.gh_pages('repos/x/y/runs?event=push')], [100, False])
            self.assertIn('repos/x/y/runs?event=push&per_page=100&page=1', asked)
        with _stubbed(gh_json=lambda path: {'total_count': 1, 'workflow_runs': [{'id': 7}]}):
            self.assertEqual(facts.gh_pages('repos/x/y/runs', 'workflow_runs'), ([{'id': 7}], True))


@contextlib.contextmanager
def _stubbed(**replacements):
    """The script's own functions replaced by name for the length of a test."""
    real = {name: getattr(facts, name) for name in replacements}
    for name, replacement in replacements.items():
        setattr(facts, name, replacement)
    try:
        yield
    finally:
        for name, original in real.items():
            setattr(facts, name, original)


def _printed(report, *args) -> list:
    lines = []
    report(*args, lines.append) if args else report(lines.append)
    return [part for line in lines for part in line.split('\n')]


def _nothing(*_args, **_kwargs):
    return None


class NotReadTests(unittest.TestCase):
    """What could not be read is printed as "not read", never as none: "no
    rulesets" from a login that may not see them would be a false comfort."""

    def test_settings_the_login_may_not_see(self):
        def only_the_repository(path):
            return {'visibility': 'public', 'default_branch': 'main'} if path == f'repos/{facts.REPO}' else None

        with _stubbed(gh=_nothing, gh_json=only_the_repository):
            lines = _printed(facts.report_settings)
        for expected in (('  the security switches: not read (GitHub shows them only to a login '
                          'that may change them)'),
                         '  dependabot alerts: off, or not read', '  immutable releases: not read',
                         'Rulesets: not read', 'Environments: not read',
                         ('Counts: collaborators not read, deploy keys not read, webhooks not read, '
                          'actions secrets not read, actions variables not read')):
            self.assertIn(expected, lines)
        self.assertFalse([line for line in lines if 'none' in line.lower()])

    def test_settings_that_are_there_and_empty_say_none(self):
        replies = {f'repos/{facts.REPO}': {'visibility': 'public', 'default_branch': 'main',
                                           'security_and_analysis': {'secret_scanning': {'status': 'enabled'}}},
                   f'repos/{facts.REPO}/rulesets': [],
                   f'repos/{facts.REPO}/immutable-releases': {'enabled': False},
                   f'repos/{facts.REPO}/environments': {'total_count': 0, 'environments': []}}
        with _stubbed(gh=_nothing, gh_json=replies.get):
            lines = _printed(facts.report_settings)
        self.assertIn('  immutable releases: {"enabled": false}', lines)
        self.assertIn('  actions policy: not read', lines)
        self.assertIn('Rulesets: none', lines)
        self.assertIn('Environments: none', lines)
        self.assertIn('  secret_scanning: enabled', lines)

    def test_what_an_environment_is_open_to_and_what_it_holds(self):
        """The secrets of an environment are not among the repository's."""
        environment = f'repos/{facts.REPO}/environments/release-signing'
        replies = {f'repos/{facts.REPO}': {'visibility': 'public'},
                   f'repos/{facts.REPO}/environments': {'environments': [
                       {'name': 'release-signing', 'protection_rules': [{'type': 'branch_policy'}],
                        'deployment_branch_policy': {'custom_branch_policies': True}},
                       {'name': 'open to all', 'deployment_branch_policy': None}]},
                   f'{environment}/deployment-branch-policies?per_page=100': {'branch_policies': [
                       {'type': 'tag', 'name': 'v*'}, {'type': 'branch', 'name': 'main'}]},
                   f'{environment}/secrets?per_page=1': {'total_count': 2, 'secrets': [{}]}}
        with _stubbed(gh=_nothing, gh_json=replies.get):
            lines = _printed(facts.report_settings)
        at = lines.index('    open to: tag v*, branch main')
        self.assertEqual(lines[at + 1], '    secrets 2, variables not read')
        self.assertEqual(lines[at + 3], '    secrets not read, variables not read')
        del replies[f'{environment}/deployment-branch-policies?per_page=100']
        with _stubbed(gh=_nothing, gh_json=replies.get):
            self.assertIn('    open to: not read', _printed(facts.report_settings))

    def test_a_ruleset_whose_rules_could_not_be_read(self):
        replies = {f'repos/{facts.REPO}': {'visibility': 'public'},
                   f'repos/{facts.REPO}/rulesets': [{'id': 7, 'name': 'release tags'}]}
        with _stubbed(gh=_nothing, gh_json=replies.get):
            lines = _printed(facts.report_settings)
        self.assertIn('Rulesets:', lines)
        self.assertIn('  release tags: not read', lines)

    def test_a_count_is_read_to_the_last_page_or_not_given(self):
        pages = {'x?per_page=1': [{}], 'x?per_page=100&page=1': [{}] * 100, 'x?per_page=100&page=2': [{}] * 5,
                 'secrets?per_page=1': {'total_count': 3, 'secrets': [{}]},
                 'cut?per_page=1': [{}], 'cut?per_page=100&page=1': [{}] * 100}
        with _stubbed(gh_json=pages.get):
            self.assertEqual(facts._count('x'), '105')
            self.assertEqual(facts._count('secrets'), '3')
            self.assertEqual(facts._count('cut'), 'not read')
            self.assertEqual(facts._count('absent'), 'not read')

    def test_nothing_of_the_look_back_reads_as_none_when_nothing_could_be_read(self):
        with _stubbed(gh=_nothing, gh_json=_nothing, _git=_nothing, _fetch=_nothing):
            lines = _printed(facts.report_look_back)
        self.assertIn('remote branches: not read', lines)
        self.assertIn('releases: not read', lines)
        self.assertIn('builds of release tags: not read', lines)
        self.assertIn('  actions/checkout: not read', lines)
        self.assertIn('home page: not read', lines)
        self.assertTrue(any(line.startswith('v* tags') and line.endswith(': not read') for line in lines))
        self.assertTrue(any(line.startswith('commits on main') and line.endswith(': not read')
                            for line in lines))
        self.assertFalse([line for line in lines if 'none' in line.lower() or ': 0' in line])

    def test_a_build_whose_log_is_gone(self):
        def gh(*args):
            if args[:2] == ('run', 'list'):
                return json.dumps([{'databaseId': 1, 'createdAt': '2026-12-13T00:00:00Z',
                                    'conclusion': 'success'}])
            return None

        with _stubbed(gh=gh):
            lines = _printed(facts.report_tag, 'v0.2.6')
        self.assertEqual(lines[2], 'run 1, started 2026-12-13T00:00:00Z, success')
        self.assertTrue(lines[3].startswith('its log: not read'), lines[3])
        with _stubbed(gh=_nothing):
            self.assertIn('not read', _printed(facts.report_tag, 'v0.2.6')[-1])

    def test_a_git_command_that_failed_gives_nothing_not_an_empty_answer(self):
        def done(code, stdout=''):
            return subprocess.CompletedProcess(['git'], code, stdout=stdout, stderr='')

        with mock.patch.object(facts.subprocess, 'run', return_value=done(128)):
            self.assertIsNone(facts._git('ls-remote', '--heads', 'origin'))
        with mock.patch.object(facts.subprocess, 'run', return_value=done(0)):
            self.assertEqual(facts._git('log'), '')  # ran, and found nothing
        with mock.patch.object(facts.subprocess, 'run', side_effect=OSError):
            self.assertIsNone(facts._git('log'))

    def test_a_refusal_is_not_asked_twice_and_a_failure_is(self):
        def done(code, stderr='', stdout=''):
            return subprocess.CompletedProcess(['gh'], code, stdout=stdout, stderr=stderr)

        with mock.patch.object(facts.subprocess, 'run', return_value=done(1, 'gh: Not Found (HTTP 404)')) as run:
            self.assertIsNone(facts.gh('api', 'x'))
            self.assertEqual(run.call_count, 1)
        with mock.patch.object(facts.subprocess, 'run', return_value=done(1, 'tls: handshake failure')) as run:
            self.assertIsNone(facts.gh('api', 'x'))
            self.assertEqual(run.call_count, 2)
        slow = subprocess.TimeoutExpired(['gh'], 45)
        with mock.patch.object(facts.subprocess, 'run', side_effect=[slow, done(0, stdout='[]')]) as run:
            self.assertEqual(facts.gh('api', 'x'), '[]')
            self.assertEqual(run.call_count, 2)
        with mock.patch.object(facts.subprocess, 'run', side_effect=FileNotFoundError) as run:
            self.assertIsNone(facts.gh('api', 'x'))
            self.assertEqual(run.call_count, 1)


class ReportTests(unittest.TestCase):
    def test_every_job_is_printed_with_its_rights_whether_or_not_it_uses_an_action(self):
        with _stubbed(workflow_files=lambda: [_Text('odd.yaml', ODD_WORKFLOW)]):
            lines = _printed(facts.report_workflows)
        self.assertIn("odd.yaml: default token rights {'*': 'write-all'}", lines)
        self.assertIn("  job first: token rights {'contents': 'write', 'id-token': 'write'}", lines)
        self.assertIn('  job second: token rights none at all', lines)
        self.assertIn('  job third: token rights the default', lines)
        self.assertIn('2 actions, in 2 references; 1 of them pinned to a commit.', lines)

    def test_the_age_of_each_installed_file_and_which_are_young(self):
        day = '2026-12-{:02d}T23:30:00Z'
        uploads = {
            ('pip', '26.3.1'): {'pip-26.3.1-py3-none-any.whl': day.format(5)},
            # The wheel the build took is 12 days old; a file added to the version yesterday
            ('PySide6-Essentials', '6.12.1'): {
                'pyside6_essentials-6.12.1-cp39-abi3-win_amd64.whl': day.format(1),
                'pyside6_essentials-6.12.1-cp39-abi3-other.whl': day.format(12)},
            ('platformdirs', '4.14.10'): {'platformdirs-4.14.10-py3-none-any.whl': day.format(8)},
            # Not named in the log: the version's newest file is the cautious reading
            ('pyinstaller-hooks-contrib', '2026.11'): {'a.whl': day.format(1), 'b.tar.gz': day.format(11)},
        }

        def gh(*args):
            if args[:2] == ('run', 'list'):
                return json.dumps([{'databaseId': 1, 'createdAt': day.format(13), 'conclusion': 'success'}])
            return LOG

        with _stubbed(gh=gh, pypi_upload_times=lambda name, version: uploads.get((name, version))):
            lines = _printed(facts.report_tag, 'v0.59.0')
        self.assertIn('    pip 26.3.1: 8.0 days old at the build', lines)
        self.assertIn('    PySide6-Essentials 6.12.1: 12.0 days old at the build', lines)
        self.assertIn('    platformdirs 4.14.10: 5.0 days old at the build', lines)
        self.assertIn('    pyinstaller-hooks-contrib 2026.11: 2.0 days old at the build '
                      "(its file is not named in the log: the version's newest file)", lines)
        self.assertEqual(lines[-1], '  4 package versions; the youngest was pyinstaller-hooks-contrib '
                         '2026.11 at 2.0 days; 2 were under 7 days old: '
                         'pyinstaller-hooks-contrib 2026.11 (2.0), platformdirs 4.14.10 (5.0)')

    def test_the_ages_of_a_build_that_was_run_again_are_counted_to_its_last_attempt(self):
        day = '2026-12-{:02d}T23:30:00Z'

        def gh(*args):
            if args[:2] == ('run', 'list'):
                # createdAt is the first attempt's time; the log is the last attempt's
                return json.dumps([{'databaseId': 1, 'createdAt': day.format(3), 'startedAt': day.format(13),
                                    'conclusion': 'success', 'attempt': 2}])
            return LOG

        uploads = {'pip-26.3.1-py3-none-any.whl': day.format(5)}
        with _stubbed(gh=gh, pypi_upload_times=lambda name, version: uploads if name == 'pip' else None):
            lines = _printed(facts.report_tag, 'v0.59.0')
        self.assertEqual(lines[2], f'run 1, started {day.format(13)}, success, attempt 2: '
                         "the log and the ages below are that attempt's")
        # From the first attempt's time it would read as uploaded two days after the build
        self.assertIn('    pip 26.3.1: 8.0 days old at the build', lines)

    def test_a_success_run_again_to_a_second_success_stands_out(self):
        def run(number, tag):
            return {'id': number, 'head_branch': tag, 'event': 'push', 'run_attempt': 2,
                    'conclusion': 'success', 'created_at': '2026-12-11T00:00:00Z', 'head_sha': 'a' * 40}

        def gh_json(path):
            if path.endswith('/runs/7/attempts/1'):
                return {'conclusion': 'success'}
            if 'event=push' in path:
                return {'workflow_runs': [run(7, 'v0.2.0'), run(8, 'v0.3.0')]}
            if 'event=workflow_dispatch' in path:
                return {'workflow_runs': []}
            return None  # the first attempt of run 8 cannot be read

        with _stubbed(gh_json=gh_json):
            lines = _printed(facts._look_back_runs)
        self.assertIn("  v0.2.0: 1 builds in 2 attempts, 2 succeeded: ITS RELEASE'S FILES WERE REPLACED", lines)
        self.assertIn('    pushed 2026-12-11, commit aaaaaaa, success, attempt 2; attempt 1: success', lines)
        self.assertIn('  v0.3.0: 1 builds in 2 attempts, 1 succeeded; 1 earlier attempts not read, '
                      'any of which may have succeeded', lines)

    def test_a_package_whose_age_could_not_be_read(self):
        def gh(*args):
            if args[:2] == ('run', 'list'):
                return json.dumps([{'databaseId': 1, 'createdAt': '2026-12-13T00:00:00Z',
                                    'conclusion': 'success'}])
            return LOG

        with _stubbed(gh=gh, pypi_upload_times=_nothing):
            lines = _printed(facts.report_tag, 'v0.59.0')
        self.assertIn('    platformdirs 4.14.10: age not read', lines)
        self.assertFalse([line for line in lines if 'package versions' in line])

    def test_a_draft_and_a_tag_built_twice_stand_out(self):
        def release(tag, **more):
            return {'tag_name': tag, 'published_at': '2026-12-13T00:00:00Z', 'prerelease': True,
                    'author': {'login': 'github-actions[bot]'}, 'assets': [], **more}

        releases = [release('v0.3.0'), release('v0.2.0'), release('v0.1.0', draft=True, published_at=None),
                    release('data-1', prerelease=False)]
        runs = [{'head_branch': 'v0.2.0', 'event': 'push', 'run_attempt': 1, 'conclusion': 'success',
                 'created_at': f'2026-12-1{n}T00:00:00Z', 'head_sha': 'a' * 40} for n in (1, 2)]

        def gh_json(path):
            if path.endswith('/releases/latest'):
                return {'tag_name': 'v0.2.0'}
            if '/releases?' in path:
                return releases
            if 'event=push' in path:
                return {'workflow_runs': runs}
            if 'event=workflow_dispatch' in path:
                return {'workflow_runs': []}
            return []

        with _stubbed(gh=_nothing, gh_json=gh_json, _git=lambda *args: '', _fetch=lambda address: ''):
            lines = _printed(lambda out: facts.report_look_back(out, 1))
        shown = [line.split(' (')[0].strip() for line in lines if ', published ' in line]
        # The newest one, GitHub's latest, the draft and the release that is not a version
        self.assertEqual(shown, ['v0.3.0', 'v0.2.0', 'v0.1.0', 'data-1'])
        self.assertTrue(any(line.startswith('  v0.1.0 (DRAFT, ') for line in lines))
        self.assertTrue(any(line.startswith('  v0.2.0 (beta, the latest, ') for line in lines))
        self.assertIn('4 releases, 0 of them immutable; drafts: v0.1.0; files that arrived more than '
                      '10 minutes after publishing: none', lines)
        self.assertIn("  v0.2.0: 2 builds, 2 succeeded: ITS RELEASE'S FILES WERE REPLACED", lines)
        self.assertTrue(any(line.startswith('2 builds of 1 release tags, among 2 runs') for line in lines))
        self.assertIn('home page: 0 download links, all to this repository\'s releases', lines)


class _Text:
    """A stand-in for a workflow file on disk."""

    def __init__(self, name: str, text: str):
        self.name, self._text = name, text

    def read_text(self, encoding=None):
        return self._text


class HomePageTests(unittest.TestCase):
    def test_download_links_and_whether_each_is_one_of_our_release_files(self):
        ours = f'https://github.com/{facts.REPO}/releases/download/v0.53.0/esolog-tail-windows-setup-0.53.0.exe'
        html = (f'<a href="{ours}">Windows</a> <a href="https://example.invalid/setup.EXE?x=1">x</a> '
                '<a href="https://github.com/other/repo/releases/download/v1/a.zip">y</a> '
                '<a href="https://eso-hub.com/en/sets">not a download</a>')
        self.assertEqual(facts.download_links(html), [
            (ours, True),
            ('https://example.invalid/setup.EXE?x=1', False),
            ('https://github.com/other/repo/releases/download/v1/a.zip', False)])

    def test_the_home_page_address_is_the_one_the_site_is_built_for(self):
        text = (REPO_ROOT / 'scripts' / 'build_site.py').read_text(encoding='utf-8')
        self.assertIn(f'SITE_URL = "{facts.HOME_PAGE}"', text)
        self.assertIn(f'GITHUB_REPO = "{facts.REPO}"', text)

    def test_a_reply_cut_short_reads_as_not_read(self):
        import http.client
        with mock.patch.object(facts.urllib.request, 'urlopen', side_effect=http.client.IncompleteRead(b'')):
            self.assertIsNone(facts._fetch('https://example.invalid/'))
            self.assertIsNone(facts.pypi_upload_times('a', '1.0'))


if __name__ == '__main__':
    unittest.main()

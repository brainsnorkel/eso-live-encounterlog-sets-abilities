#!/usr/bin/env python3
"""scripts/build_release_facts.py (issue #390, part 1.3): what it reads out
of a workflow file, a requirements file, a build's log and the home page.
Nothing here touches the network or the GitHub CLI."""

import importlib.util
import re
import unittest
from pathlib import Path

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

_LOG_LINES = [
    'build\tUNKNOWN STEP\t2026-12-13T23:29:39.5802562Z Image: windows-2025-vs2026',
    ("build\tUNKNOWN STEP\t2026-12-13T23:29:39.9188089Z Download action repository "
     "'actions/checkout@v7' (SHA:3d3c42e5aac5ba805825da76410c181273ba90b1)"),
    'build\tUNKNOWN STEP\t2026-12-13T23:30:00.3230970Z Successfully set up CPython (3.14.11)',
    'build\tUNKNOWN STEP\t2026-12-13T23:30:38.3257183Z Successfully installed pip-26.3.1',
    ('build\tUNKNOWN STEP\t2026-12-13T23:30:47.3985838Z Successfully installed '
     'PySide6-Essentials-6.12.1 platformdirs-4.14.10 pyinstaller-hooks-contrib-2026.11'),
    'build\tUNKNOWN STEP\t2026-12-13T23:34:40.0000000Z Compiler engine version: Inno Setup 6.7.1',
    'release\tUNKNOWN STEP\t2026-12-13T23:35:21.0000000Z Image: ubuntu-24.04',
    ('release\tUNKNOWN STEP\t2026-12-13T23:35:22.0000000Z Requirement already satisfied: pip in '
     '/opt/hostedtoolcache/Python/3.14.10/x64/lib/python3.14/site-packages (26.3)'),
    'a line with no tabs is not a log line',
]
LOG = '\n'.join(_LOG_LINES)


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

    def test_packages_installed_with_no_version(self):
        # -r files carry their own floors, and "wheel>=0.45" has one
        self.assertEqual(facts.unversioned_installs(WORKFLOW),
                         [('build', 'pip'), ('build', 'pytest')])

    def test_requirements_lines(self):
        text = '# a comment\nPillow>=13.0.0\n\nSend2Trash>=2.1.0; sys_platform != "win32"  # note\n'
        self.assertEqual(facts.requirements(text), [
            ('Pillow', '>=13.0.0'), ('Send2Trash', '>=2.1.0; sys_platform != "win32"')])


class RepositoryWorkflowTests(unittest.TestCase):
    """The repository's own workflow files, as they are."""

    def setUp(self):
        self.files = sorted((REPO_ROOT / '.github' / 'workflows').glob('*.yml'))
        self.assertTrue(self.files)

    def test_no_uses_line_is_missed(self):
        for path in self.files:
            text = path.read_text(encoding='utf-8')
            lines = [line for line in text.splitlines()
                     if re.match(r'\s*(-\s*)?uses:', line)]
            self.assertEqual(len(facts.workflow_uses(text)), len(lines), path.name)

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


class LogTests(unittest.TestCase):
    def test_what_pip_installed_per_job(self):
        self.assertEqual(facts.installed_from_log(LOG), {'build': [
            ('pip', '26.3.1'), ('PySide6-Essentials', '6.12.1'), ('platformdirs', '4.14.10'),
            ('pyinstaller-hooks-contrib', '2026.11')]})

    def test_the_commit_an_action_reference_resolved_to(self):
        self.assertEqual(facts.actions_from_log(LOG), {'build': [
            ('actions/checkout', 'v7', '3d3c42e5aac5ba805825da76410c181273ba90b1')]})

    def test_python_image_inno_setup_and_a_pip_that_was_already_there(self):
        self.assertEqual(facts.tools_from_log(LOG), {
            'build': {'image': 'windows-2025-vs2026', 'python': '3.14.11', 'inno setup': '6.7.1'},
            'release': {'image': 'ubuntu-24.04', 'pip': '26.3'}})

    def test_age_in_days_between_an_upload_and_a_build(self):
        self.assertAlmostEqual(
            facts.age_days('2026-12-10T05:29:34.000000Z', '2026-12-13T23:29:34Z'), 3.75)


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
            {'name': 'linux.tar.gz', 'updated_at': '2026-12-14T01:35:30Z'}]}
        self.assertEqual(facts.late_files(release), [('linux.tar.gz', 120.0)])

    def test_a_draft_has_no_publishing_time_and_no_late_file(self):
        self.assertEqual(facts.late_files({'published_at': None, 'assets': [
            {'name': 'setup.exe', 'updated_at': '2026-12-13T23:35:33Z'}]}), [])

    def test_tags_built_twice_run_again_or_started_by_hand(self):
        runs = [
            {'head_branch': 'v0.59.0', 'event': 'push', 'run_attempt': 1, 'conclusion': 'success'},
            {'head_branch': 'v0.11.0', 'event': 'push', 'run_attempt': 2, 'conclusion': 'failure'},
            {'head_branch': 'v0.3.2', 'event': 'push', 'run_attempt': 1, 'conclusion': 'success'},
            {'head_branch': 'v0.3.2', 'event': 'push', 'run_attempt': 1, 'conclusion': 'success'},
            {'head_branch': 'v0.53.0', 'event': 'push', 'run_attempt': 1, 'conclusion': 'success'},
            {'head_branch': 'v0.53.0', 'event': 'workflow_dispatch', 'run_attempt': 1,
             'conclusion': 'success', 'created_at': '2026-12-14T00:00:00Z'},
            # A branch a run was started on by hand is not a release tag
            {'head_branch': 'v2-rewrite', 'event': 'workflow_dispatch', 'run_attempt': 1},
            {'head_branch': 'main', 'event': 'workflow_dispatch', 'run_attempt': 3},
        ]
        self.assertEqual(facts.repeated_tag_runs(runs), [
            ('v0.11.0', '2 attempts (failure)'),
            ('v0.3.2', '2 runs'),
            ('v0.53.0', '2 runs, started by hand 2026-12-14T00:00:00Z (success)')])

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

        real, facts.gh_json = facts.gh_json, reply
        try:
            found, whole = facts.gh_pages('repos/x/y/releases')
            self.assertEqual((len(found), whole), (101, True))
            self.assertEqual(asked, ['repos/x/y/releases?per_page=100&page=1',
                                     'repos/x/y/releases?per_page=100&page=2'])
            del pages[2]
            self.assertEqual([len(part) if isinstance(part, list) else part
                              for part in facts.gh_pages('repos/x/y/runs?event=push')], [100, False])
            self.assertIn('repos/x/y/runs?event=push&per_page=100&page=1', asked)
            facts.gh_json = lambda path: {'total_count': 1, 'workflow_runs': [{'id': 7}]}
            self.assertEqual(facts.gh_pages('repos/x/y/runs', 'workflow_runs'), ([{'id': 7}], True))
        finally:
            facts.gh_json = real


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


if __name__ == '__main__':
    unittest.main()

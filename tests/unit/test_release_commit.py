#!/usr/bin/env python3
"""Cutting a release (issue #134, task 2.5): the changelog fragments and
the release commit (scripts/release.py, run against throwaway git
repositories), the tag on the merged release, the pull request check
(scripts/changelog_check.py) and the design notes' check at a tag
(scripts/build_design_doc.py --check)."""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _load(script: str):
    path = REPO_ROOT / 'scripts' / script
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = _load('release.py')
check = _load('changelog_check.py')
design = _load('build_design_doc.py')

# Stands in for gh: writes a ⓘ and the arguments it was given, as the UTF-8
# gh writes whatever the code page
GH_ECHO = ("import json, sys; sys.stdout.buffer.write("
           "json.dumps(['\\u24d8', *sys.argv[1:]], ensure_ascii=False).encode('utf-8'))")

CHANGELOG = """# Changelog

All notable changes are documented in this file.

## [0.2.0] - 2026-10-01

### Added
- Something old
"""


def _git(repo, *args):
    done = subprocess.run(['git', *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


_made = []


def tearDownModule():
    # Emptied as it is removed: pytest can leave this file and come back
    # to it (tests picked from several files, a random order), and the
    # next test then makes the repository again
    while _made:
        _made.pop().cleanup()


def _repo(tmp: str) -> Path:
    """A repository on main at 0.2.0 with a changelog and a fragment guide:
    a copy of one made once for the file, since making it takes seven git
    calls and nine tests start from it."""
    if not _made:
        folder = tempfile.TemporaryDirectory()
        try:
            _make_repo(Path(folder.name))
        except BaseException:
            folder.cleanup()  # or every later test would copy one half made
            raise
        _made.append(folder)
    return Path(shutil.copytree(_made[0].name, tmp, dirs_exist_ok=True))


def _make_repo(repo: Path):
    (repo / 'src').mkdir()
    (repo / 'docs').mkdir()
    (repo / 'changelog.d').mkdir()
    (repo / 'src' / 'version.py').write_text(
        '"""Version"""\n\n__version__ = "0.2.0"\n__version_info__ = (0, 2, 0)\n', encoding='utf-8')
    (repo / 'CHANGELOG.md').write_text(CHANGELOG, encoding='utf-8')
    (repo / 'changelog.d' / 'README.md').write_text('# Fragments\n', encoding='utf-8')
    (repo / 'docs' / 'design.md').write_text('old\n', encoding='utf-8')
    _git(repo, 'init', '-q')
    _git(repo, 'config', 'user.name', 'Test')
    _git(repo, 'config', 'user.email', 'test@example.invalid')
    _git(repo, 'config', 'core.autocrlf', 'false')
    # No tidying after a commit: git starts it in the background, and its
    # objects/maintenance.lock came and went under a copy of this
    # repository on the macOS runner, which failed the copy. The copies
    # carry the setting, so nothing is tidying one as its folder is removed
    _git(repo, 'config', 'maintenance.auto', 'false')
    _git(repo, 'config', 'gc.auto', '0')
    _git(repo, 'checkout', '-q', '-b', 'main')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'start')


def _fragment(repo: Path, name: str, text: str):
    (repo / 'changelog.d' / name).write_text(text, encoding='utf-8')


class FragmentTests(unittest.TestCase):

    def test_sections_and_their_entries(self):
        notes = release.parse_notes('### Added\n- One\n- Two\n\n### Fixed\n- Three\n', 'f.md')
        self.assertEqual(notes, {'Added': ['- One\n- Two'], 'Fixed': ['- Three']})

    def test_unreadable_fragments_are_refused(self):
        for text, why in (('- loose\n### Added\n- x\n', 'before the first'),
                          ('### Improved\n- x\n', 'unknown section'),
                          ('### Added\n\n', 'no entries'),
                          ('', 'no entries')):
            with self.assertRaises(release.ReleaseError) as caught:
                release.parse_notes(text, 'f.md')
            self.assertIn(why, str(caught.exception))
            self.assertIn('f.md', str(caught.exception))

    def test_fragments_gather_in_file_name_order_without_the_guide(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _repo(tmp)
            _fragment(repo, '140-b.md', '### Fixed\n- B fixed\n')
            _fragment(repo, '139-a.md', '### Added\n- A added\n\n### Fixed\n- A fixed\n')
            notes, files = release.gather(repo)
        self.assertEqual([p.name for p in files], ['139-a.md', '140-b.md'])
        self.assertEqual(notes, {'Added': ['- A added'], 'Fixed': ['- A fixed', '- B fixed']})

    def test_the_section_goes_above_the_newest_release(self):
        section = release.release_section('0.3.0', '2026-11-01',
                                          {'Fixed': ['- F'], 'Added': ['- A']})
        # Keep a Changelog's order, whatever order the notes came in
        self.assertEqual(section, '## [0.3.0] - 2026-11-01\n\n### Added\n- A\n\n### Fixed\n- F\n')
        text = release.add_release(CHANGELOG, section)
        self.assertLess(text.index('## [0.3.0]'), text.index('## [0.2.0]'))
        self.assertIn('### Fixed\n- F\n\n## [0.2.0] - 2026-10-01', text)
        self.assertTrue(text.startswith('# Changelog\n'))

    def test_an_unreleased_section_is_folded_in(self):
        old = CHANGELOG.replace('## [0.2.0]', '## [Unreleased]\n\n### Fixed\n- Left over\n\n## [0.2.0]')
        rest, notes = release.split_unreleased(old)
        self.assertEqual(notes, {'Fixed': ['- Left over']})
        self.assertEqual(rest, CHANGELOG)
        self.assertEqual(release.split_unreleased(CHANGELOG), (CHANGELOG, {}))
        # The real changelog's history keeps an old '[Unreleased] - 2025-01-22'
        # far below the releases, with headings of its own: left alone
        history = CHANGELOG + '\n## [Unreleased] - 2025-01-22\n\n### Major Optimization\n- x\n'
        self.assertEqual(release.split_unreleased(history), (history, {}))

    def test_versions(self):
        self.assertEqual(release.next_version('0.27.0', 'minor'), '0.28.0')
        self.assertEqual(release.next_version('0.27.3', 'patch'), '0.27.4')
        self.assertEqual(release.next_version('0.27.3', 'major'), '1.0.0')
        self.assertEqual(release.next_version('0.27.0', '0.30.0'), '0.30.0')
        for wanted in ('0.27.0', '0.26.9', 'v0.28.0', 'next'):
            with self.assertRaises(release.ReleaseError):
                release.next_version('0.27.0', wanted)
        self.assertEqual(release.suggested_bump({'Fixed': ['- x']}), 'patch')
        self.assertEqual(release.suggested_bump({'Fixed': ['- x'], 'Changed': ['- y']}), 'minor')

    def test_both_version_lines_are_set(self):
        text = '"""v"""\n\n__version__ = "0.27.0"\n__version_info__ = (0, 27, 0)\n'
        self.assertEqual(release.set_version(text, '0.28.1'),
                         '"""v"""\n\n__version__ = "0.28.1"\n__version_info__ = (0, 28, 1)\n')
        with self.assertRaises(release.ReleaseError):
            release.set_version('__version__ = "1.0.0"\n', '1.0.1')

    def test_every_fragment_on_this_branch_reads(self):
        # What the release commit will gather: a malformed fragment fails
        # here, in the pull request that adds it, not at the release
        notes, _files = release.gather(REPO_ROOT)
        for section in notes:
            self.assertIn(section, release.SECTIONS)


@unittest.skipUnless(shutil.which('git'), 'git not installed')
class ReleaseCommitTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = _repo(self.tmp.name)
        self.rebuilt = []

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self):
        self.rebuilt.append(True)
        return 'rebuilt\n'

    def _prepare(self, wanted='minor', **kwargs):
        from unittest.mock import patch
        kwargs.setdefault('build_design', self._build)
        with patch('builtins.print'):
            return release.prepare(wanted, '2026-11-01', root=self.repo, **kwargs)

    def _untouched(self):
        self.assertEqual(_git(self.repo, 'status', '--porcelain', '--untracked-files=no'), '')
        self.assertIn('__version__ = "0.2.0"',
                      (self.repo / 'src' / 'version.py').read_text(encoding='utf-8'))

    def _on_branch_with_fragments(self):
        _git(self.repo, 'checkout', '-q', '-b', 'release')
        _fragment(self.repo, '139-a.md', '### Fixed\n- A fixed\n')
        _fragment(self.repo, '140-b.md', '### Added\n- B added\n')
        _git(self.repo, 'add', '-A')
        _git(self.repo, 'commit', '-q', '-m', 'work')

    def test_the_release_commit(self):
        self._on_branch_with_fragments()
        self.assertEqual(self._prepare(trailers=['Co-Authored-By: Someone <s@example.invalid>']),
                         '0.3.0')
        version = (self.repo / 'src' / 'version.py').read_text(encoding='utf-8')
        self.assertIn('__version__ = "0.3.0"\n__version_info__ = (0, 3, 0)', version)
        changelog = (self.repo / 'CHANGELOG.md').read_text(encoding='utf-8')
        self.assertIn('## [0.3.0] - 2026-11-01\n\n### Added\n- B added\n\n### Fixed\n- A fixed\n\n'
                      '## [0.2.0]', changelog)
        # The fragments are gone, the guide stays, the design notes rebuilt
        self.assertEqual(sorted(p.name for p in (self.repo / 'changelog.d').iterdir()),
                         ['README.md'])
        self.assertEqual(self.rebuilt, [True])
        self.assertEqual(_git(self.repo, 'log', '-1', '--format=%B'),
                         'chore: release 0.3.0\n\nCo-Authored-By: Someone <s@example.invalid>')
        self.assertEqual(_git(self.repo, 'status', '--porcelain'), '')
        changed = _git(self.repo, 'show', '--name-status', '--format=', 'HEAD').splitlines()
        self.assertEqual(sorted(changed), ['D\tchangelog.d/139-a.md', 'D\tchangelog.d/140-b.md',
                                           'M\tCHANGELOG.md', 'M\tdocs/design.md',
                                           'M\tsrc/version.py'])

    def test_a_dry_run_changes_nothing(self):
        self._on_branch_with_fragments()
        head = _git(self.repo, 'rev-parse', 'HEAD')
        self.assertEqual(self._prepare('patch', dry_run=True), '0.2.1')
        self.assertEqual(_git(self.repo, 'rev-parse', 'HEAD'), head)
        self.assertEqual(_git(self.repo, 'status', '--porcelain'), '')
        self.assertEqual(self.rebuilt, [])

    def test_refusals(self):
        # On main
        _fragment(self.repo, '139-a.md', '### Fixed\n- A fixed\n')
        _git(self.repo, 'add', '-A')
        _git(self.repo, 'commit', '-q', '-m', 'work on main')
        with self.assertRaisesRegex(release.ReleaseError, "on main"):
            self._prepare()
        _git(self.repo, 'checkout', '-q', '-b', 'release')
        # Uncommitted changes
        (self.repo / 'src' / 'version.py').write_text('changed\n', encoding='utf-8')
        with self.assertRaisesRegex(release.ReleaseError, 'uncommitted'):
            self._prepare()
        _git(self.repo, 'checkout', '--', 'src/version.py')
        # Not higher
        with self.assertRaisesRegex(release.ReleaseError, 'not higher'):
            self._prepare('0.2.0')
        # Nothing to release
        _git(self.repo, 'rm', '-q', 'changelog.d/139-a.md')
        _git(self.repo, 'commit', '-q', '-m', 'no notes')
        with self.assertRaisesRegex(release.ReleaseError, 'nothing to release'):
            self._prepare()
        self.assertEqual(self.rebuilt, [])

    def test_a_refusal_never_leaves_a_release_half_made(self):
        self._on_branch_with_fragments()
        # A fragment written but not committed: the release would gather it
        # and git rm would then fail on it
        _fragment(self.repo, '141-new.md', '### Fixed\n- Not added yet\n')
        with self.assertRaisesRegex(release.ReleaseError, 'does not track yet'):
            self._prepare()
        self._untouched()
        (self.repo / 'changelog.d' / '141-new.md').unlink()

        # A design note that cannot be built (build_design_doc exits)
        def broken():
            raise release.ReleaseError('the design notes cannot be built: no docstring')
        with self.assertRaisesRegex(release.ReleaseError, 'cannot be built'):
            self._prepare(build_design=broken)
        self._untouched()

    def test_build_design_doc_exits_become_a_refusal(self):
        from unittest.mock import patch
        with (patch.object(release.build_design_doc, 'build',
                           side_effect=SystemExit('x has no docstring')),
              self.assertRaisesRegex(release.ReleaseError, 'x has no docstring')):
            release.build_design_text()

    def test_a_leftover_unreleased_section_joins_the_fragments(self):
        _git(self.repo, 'checkout', '-q', '-b', 'release')
        (self.repo / 'CHANGELOG.md').write_text(
            CHANGELOG.replace('## [0.2.0]', '## [Unreleased]\n\n### Fixed\n- Old style\n\n## [0.2.0]'),
            encoding='utf-8')
        _fragment(self.repo, '141-c.md', '### Fixed\n- New style\n')
        _git(self.repo, 'add', '-A')
        _git(self.repo, 'commit', '-q', '-m', 'both')
        self._prepare('patch')
        changelog = (self.repo / 'CHANGELOG.md').read_text(encoding='utf-8')
        self.assertNotIn('Unreleased', changelog)
        self.assertIn('## [0.2.1] - 2026-11-01\n\n### Fixed\n- Old style\n- New style\n', changelog)


@unittest.skipUnless(shutil.which('git'), 'git not installed')
class TagTests(unittest.TestCase):
    """main: 0.2.0 -> merge of a release branch (0.3.0) -> a later commit
    still at 0.3.0 -> a merged 0.5.0 that still holds a fragment -> a merged
    0.6.0 whose design notes lag; a branch at 0.4.0 that main never took.
    The repository's build_design_doc.py is a stand-in whose --check passes
    while docs/design.md reads 'old', so the real archive-and-run check is
    exercised."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        repo = cls.repo = _repo(cls.tmp.name)
        (repo / 'scripts').mkdir()
        (repo / 'scripts' / 'build_design_doc.py').write_text(
            'import sys\nfrom pathlib import Path\n'
            'doc = Path(__file__).resolve().parent.parent / "docs" / "design.md"\n'
            'sys.exit(0 if sys.argv[1:] == ["--check"] and doc.read_text() == "old\\n" else 1)\n',
            encoding='utf-8')
        _git(repo, 'add', '-A')
        _git(repo, 'commit', '-q', '-m', 'tools')

        def merged_release(version, branch, extra=None):
            _git(repo, 'checkout', '-q', '-b', branch)
            (repo / 'src' / 'version.py').write_text(f'__version__ = "{version}"\n',
                                                     encoding='utf-8')
            for path, text in (extra or {}).items():
                (repo / path).write_text(text, encoding='utf-8')
            _git(repo, 'add', '-A')
            _git(repo, 'commit', '-q', '-m', f'chore: release {version}')
            _git(repo, 'checkout', '-q', 'main')
            _git(repo, 'merge', '-q', '--no-ff', '-m', f'Merge {branch}', branch)
            return _git(repo, 'rev-parse', 'HEAD')

        cls.merge = merged_release('0.3.0', 'feature')
        (repo / 'README.md').write_text('later\n', encoding='utf-8')
        _git(repo, 'add', '-A')
        _git(repo, 'commit', '-q', '-m', 'later work')
        merged_release('0.5.0', 'late-notes', {'changelog.d/150-late.md': '### Fixed\n- Late\n'})
        _git(repo, 'rm', '-q', 'changelog.d/150-late.md')
        _git(repo, 'commit', '-q', '-m', 'notes gathered')
        merged_release('0.6.0', 'stale-design', {'docs/design.md': 'changed\n'})
        _git(repo, 'checkout', '-q', '-b', 'unmerged')
        (repo / 'src' / 'version.py').write_text('__version__ = "0.4.0"\n', encoding='utf-8')
        _git(repo, 'commit', '-q', '-am', 'chore: release 0.4.0')
        _git(repo, 'checkout', '-q', 'main')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _tag(self, version, **kwargs):
        from unittest.mock import patch
        with patch('builtins.print'):
            return release.make_tag(version, ref='main', fetch=False, root=self.repo, **kwargs)

    def test_the_merge_commit_carries_the_release(self):
        # Not the release commit on the branch, not the later commit on main
        self.assertEqual(release.merge_commit_of('0.3.0', 'main', self.repo), self.merge)
        self.assertEqual(release.merge_commit_of('0.4.0', 'main', self.repo), '')

    def test_tag_the_merged_release_once(self):
        try:
            self.assertEqual(self._tag('0.3.0'), self.merge)
            self.assertEqual(_git(self.repo, 'rev-parse', 'v0.3.0^{commit}'), self.merge)
            self.assertEqual(_git(self.repo, 'cat-file', '-t', 'v0.3.0'), 'tag')
            self.assertEqual(_git(self.repo, 'tag', '-l', '--format=%(contents:subject)', 'v0.3.0'),
                             'ESO Log Tail 0.3.0')
            # The script's own refusal, made before its other checks: git
            # would refuse the tag too, in its own words
            with self.assertRaisesRegex(release.ReleaseError, r'^v0\.3\.0 already exists$'):
                self._tag('0.3.0')
        finally:
            _git(self.repo, 'tag', '-d', 'v0.3.0')

    def test_a_dry_run_checks_and_makes_no_tag(self):
        self.assertEqual(self._tag('0.3.0', dry_run=True), self.merge)
        self.assertEqual(_git(self.repo, 'tag', '-l', 'v0.3.0'), '')

    def test_an_unmerged_release_is_not_tagged(self):
        with self.assertRaisesRegex(release.ReleaseError, 'is the release pull request merged'):
            self._tag('0.4.0')
        self.assertEqual(_git(self.repo, 'tag', '-l', 'v0.4.0'), '')

    def test_fragments_merged_after_the_release_commit_stop_the_tag(self):
        with self.assertRaisesRegex(release.ReleaseError, 'still holds 150-late.md'):
            self._tag('0.5.0')
        self.assertEqual(_git(self.repo, 'tag', '-l', 'v0.5.0'), '')

    def test_stale_design_notes_stop_the_tag(self):
        with self.assertRaisesRegex(release.ReleaseError, 'not what its code builds'):
            self._tag('0.6.0')
        self.assertEqual(_git(self.repo, 'tag', '-l', 'v0.6.0'), '')

    def test_what_a_published_beta_must_be(self):
        names = [{'name': n} for n in ('esolog-tail-windows-setup-0.3.0.exe',
                                        'esolog-tail-windows-portable-0.3.0.zip',
                                        'esolog-tail-linux-x86_64-0.3.0.tar.gz')]
        good = {'isPrerelease': True, 'isDraft': False, 'assets': names}
        self.assertEqual(release.published_problems(good, 'v0.2.0', 'v0.3.0'), [])
        bad = {'isPrerelease': False, 'isDraft': False, 'assets': names[:2]}
        problems = release.published_problems(bad, 'v0.3.0', 'v0.3.0')
        self.assertEqual(len(problems), 3, problems)
        self.assertTrue(any('not a pre-release' in p for p in problems))
        self.assertTrue(any('linux' in p for p in problems))
        self.assertTrue(any('Stable moved' in p for p in problems))


def _beta(version: str, **changes) -> dict:
    """What gh release view says of a beta that came out as it should."""
    names = [{'name': f'{prefix}{version}{suffix}'} for prefix, suffix in release.ASSETS]
    return {'isPrerelease': True, 'isDraft': False, 'assets': names, **changes}


class _Github:
    """Stands in for gh while the script follows a tag's run: the exit
    status of each `gh run watch` in turn, what each look at the run's own
    state answers (None for a request GitHub did not answer, a string for
    text printed as it is), the release the run published, and the one call
    that fails if any does, with what gh says of it."""

    def __init__(self, watcher, states=(), shown=None, latest='v0.2.0', failing='',
                 error='HTTP 502: Server Error'):
        self.watcher = list(watcher)
        self.states = list(states)
        self.failing = failing
        self.error = error
        self.shown = _beta('0.3.0') if shown is None else shown
        self.latest = latest
        self.asked = []    # every call made, by its first words
        self.pauses = []
        self.said = []     # every line the script printed

    def gh(self, *args):
        call = 'api' if args[0] == 'api' else ' '.join(args[:2])
        self.asked.append(call)
        if call == self.failing:
            raise release.ReleaseError(f'gh {call} failed: {self.error}')
        if call == 'api':
            return self.latest + '\n'
        if args[:2] == ('run', 'list'):
            return json.dumps([{'databaseId': 77}])
        if args[:2] == ('run', 'view'):
            state = self.states.pop(0)
            if state is None:
                raise release.ReleaseError('gh run view failed: HTTP 502: Server Error')
            if isinstance(state, str):
                return state
            return json.dumps({'status': state[0], 'conclusion': state[1]})
        if args[:2] == ('release', 'view'):
            return json.dumps(self.shown)
        raise AssertionError(f'a gh call the script should not make: {args}')

    def run(self, argv, **kwargs):
        if argv[:3] != ['gh', 'run', 'watch']:
            raise AssertionError(f'a program the script should not start: {argv}')
        self.asked.append('run watch')
        return subprocess.CompletedProcess(argv, self.watcher.pop(0))

    def patched(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        stack = ExitStack()
        stack.enter_context(patch.object(release, 'gh', side_effect=self.gh))
        stack.enter_context(patch.object(release.subprocess, 'run', side_effect=self.run))
        stack.enter_context(patch.object(release.time, 'sleep', side_effect=self.pauses.append))
        return stack

    def watch(self, version='0.3.0'):
        from unittest.mock import patch
        with self.patched(), patch('builtins.print') as printed:
            try:
                return release.watch(version)
            finally:
                self.said = [str(call.args[0]) for call in printed.call_args_list if call.args]


class WatchTests(unittest.TestCase):
    """Following the tag's run (issue #502). `gh run watch` ends with a
    status that is not 0 when the run failed and also when a request of its
    own did, as it did on v0.69.0's run, which went on to publish."""

    def test_a_run_the_watcher_saw_succeed_has_its_release_checked(self):
        github = _Github(watcher=[0])
        self.assertEqual(github.watch(), [])
        self.assertEqual(github.asked, ['run list', 'run watch', 'release view', 'api'])

    def test_what_is_wrong_with_the_release_is_returned(self):
        github = _Github(watcher=[0], shown=_beta('0.3.0', isPrerelease=False), latest='v0.3.0')
        problems = github.watch()
        self.assertEqual(len(problems), 2, problems)

    def test_a_dead_watcher_on_a_run_that_succeeded_still_checks_the_release(self):
        github = _Github(watcher=[1], states=[('completed', 'success')])
        self.assertEqual(github.watch(), [])
        self.assertEqual(github.asked, ['run list', 'run watch', 'run view', 'release view', 'api'])

    def test_a_run_that_failed_is_an_error_naming_how_it_ended(self):
        for conclusion in ('failure', 'cancelled'):
            with self.subTest(conclusion=conclusion):
                github = _Github(watcher=[1], states=[('completed', conclusion)])
                with self.assertRaisesRegex(
                        release.ReleaseError,
                        f'run 77 ended as {conclusion}; nothing was published'):
                    github.watch()
                self.assertNotIn('release view', github.asked)

    def test_a_watcher_that_dies_while_the_run_goes_on_follows_it_again(self):
        # None: the look at the run's state got no answer either
        for state in (('in_progress', ''), ('queued', ''), None):
            with self.subTest(state=state):
                github = _Github(watcher=[1, 0], states=[state])
                self.assertEqual(github.watch(), [])
                self.assertEqual(github.asked.count('run watch'), 2)
                self.assertEqual(github.pauses, [release.WATCH_RETRY_S])
                # The line between the two watchers says how the run stands
                stands = state[0] if state else 'not answering'
                line = (f'The watcher of run 77 stopped while the run is {stands}; '
                        f'following it again in {release.WATCH_RETRY_S} s')
                self.assertEqual([said for said in github.said if 'watcher' in said], [line])

    def test_a_watcher_that_keeps_dying_does_not_end_a_run_that_answers(self):
        # More deaths than there are tries: only a look that gets no answer
        # uses one
        deaths = release.WATCH_TRIES + 3
        github = _Github(watcher=[1] * deaths + [0], states=[('in_progress', '')] * deaths)
        self.assertEqual(github.watch(), [])
        self.assertEqual(github.asked.count('run watch'), deaths + 1)
        self.assertEqual(github.pauses, [release.WATCH_RETRY_S] * deaths)

    def test_a_look_that_answers_gives_the_tries_back(self):
        misses = release.WATCH_TRIES - 1
        states = [None] * misses + [('in_progress', '')] + [None] * misses
        github = _Github(watcher=[1] * len(states) + [0], states=states)
        self.assertEqual(github.watch(), [])
        self.assertEqual(github.asked.count('run watch'), len(states) + 1)

    def test_a_request_that_fails_beside_the_run_says_how_to_check_again(self):
        for failing in ('run list', 'release view', 'api'):
            with self.subTest(failing=failing):
                github = _Github(watcher=[0], failing=failing)
                with self.assertRaises(release.ReleaseError) as refused:
                    github.watch()
                message = str(refused.exception)
                self.assertIn(f'gh {failing} failed: HTTP 502', message)
                self.assertIn('release.py --tag 0.3.0 --watch', message)
                self.assertNotIn('nothing was published', message)

    def test_a_tag_with_no_release_after_its_run_succeeded_is_said_so(self):
        # What gh says of a tag with no release. It is an answer and not a
        # request that failed: asking again gives it again
        github = _Github(watcher=[0], failing='release view', error='release not found')
        with self.assertRaises(release.ReleaseError) as refused:
            github.watch()
        message = str(refused.exception)
        self.assertIn('v0.3.0 has no release', message)
        self.assertIn('run 77 ended in success', message)
        self.assertNotIn('says nothing', message)
        self.assertNotIn('checks the release again', message)
        self.assertNotIn('api', github.asked)

    def test_a_run_that_cannot_be_followed_is_not_called_failed(self):
        tries = release.WATCH_TRIES
        # No answer, nothing printed, and text that is not a run's state
        for state in (None, '', '[]', 'not json'):
            with self.subTest(state=state):
                github = _Github(watcher=[1] * tries, states=[state] * tries)
                with self.assertRaises(release.ReleaseError) as refused:
                    github.watch()
                message = str(refused.exception)
                self.assertIn('run 77 could not be followed to its end', message)
                self.assertIn('may still be running', message)
                self.assertIn('release.py --tag 0.3.0 --watch', message)
                self.assertNotIn('failed', message)
                self.assertNotIn('nothing was published', message)
                self.assertEqual(github.asked.count('run watch'), tries)
                self.assertEqual(github.pauses, [release.WATCH_RETRY_S] * (tries - 1))
                self.assertNotIn('release view', github.asked)


class WatchAloneTests(unittest.TestCase):
    """--tag X.Y.Z --watch without --push (issue #502): the checks of a
    release whose tag is already on origin, for a watcher that died or a
    terminal that was closed during the build."""

    def _main(self, argv, github, on_origin, here=False):
        from unittest.mock import patch
        with (github.patched(),
              patch.object(release, 'tag_on_origin', return_value=on_origin),
              patch.object(release, 'tag_here', return_value=here),
              patch.object(release, 'make_tag') as make_tag,
              patch('builtins.print') as printed):
            status = release.main(argv)
        said = ' '.join(str(call.args[0]) for call in printed.call_args_list if call.args)
        return status, make_tag, said

    def test_a_tag_on_origin_has_its_run_followed_and_its_release_checked(self):
        github = _Github(watcher=[0])
        status, make_tag, said = self._main(['--tag', '0.3.0', '--watch'], github, on_origin=True)
        self.assertEqual(status, 0)
        make_tag.assert_not_called()
        self.assertEqual(github.asked, ['run list', 'run watch', 'release view', 'api'])
        self.assertIn('v0.3.0 is published as a beta', said)

    def test_a_tag_that_is_not_on_origin_is_refused_and_not_made(self):
        github = _Github(watcher=[0])
        status, make_tag, said = self._main(['--tag', '0.3.0', '--watch'], github, on_origin=False)
        self.assertEqual(status, 1)
        make_tag.assert_not_called()
        self.assertEqual(github.asked, [])
        self.assertIn('v0.3.0 is not on origin', said)
        self.assertIn('--push', said)

    def test_a_tag_here_and_not_on_origin_is_not_to_be_pushed_as_it_is(self):
        # Never pushed, or deleted on origin after a run that failed: the
        # two look the same from here, and a push of the second puts a
        # withdrawn tag back with none of the tag's checks. Making it again
        # runs them all
        github = _Github(watcher=[0])
        status, make_tag, said = self._main(['--tag', '0.3.0', '--watch'], github,
                                            on_origin=False, here=True)
        self.assertEqual(status, 1)
        make_tag.assert_not_called()
        self.assertEqual(github.asked, [])
        self.assertIn('v0.3.0 is here and not on origin', said)
        self.assertIn('deleted on origin', said)
        self.assertIn('git tag -d v0.3.0', said)
        self.assertIn('release.py --tag 0.3.0 --push --watch', said)
        self.assertNotIn('git push', said)
        self.assertNotIn('add --push', said)

    def test_a_release_with_a_problem_ends_with_status_1(self):
        github = _Github(watcher=[0], shown=_beta('0.3.0', isDraft=True))
        status, _make_tag, said = self._main(['--tag', '0.3.0', '--watch'], github, on_origin=True)
        self.assertEqual(status, 1)
        self.assertIn('problem: v0.3.0 is a draft', said)

    def test_with_push_the_tag_is_made_first(self):
        github = _Github(watcher=[0])
        status, make_tag, _said = self._main(['--tag', '0.3.0', '--push', '--watch'], github,
                                              on_origin=False)
        self.assertEqual(status, 0)
        make_tag.assert_called_once_with('0.3.0', push=True, dry_run=False)
        self.assertIn('release view', github.asked)

    def test_a_version_that_is_not_one_is_refused_before_anything_is_asked(self):
        github = _Github(watcher=[0])
        status, _make_tag, said = self._main(['--tag', 'next', '--watch'], github, on_origin=True)
        self.assertEqual(status, 1)
        self.assertEqual(github.asked, [])
        self.assertIn('next', said)

    @unittest.skipUnless(shutil.which('git'), 'git not installed')
    def test_the_tag_is_looked_for_on_origin_and_not_here(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _repo(str(Path(tmp) / 'work'))
            _git(tmp, 'init', '-q', '--bare', 'origin.git')
            _git(repo, 'remote', 'add', 'origin', str(Path(tmp) / 'origin.git'))
            _git(repo, 'tag', 'v0.2.0')
            _git(repo, 'push', '-q', 'origin', 'v0.2.0')
            _git(repo, 'tag', '-d', 'v0.2.0')
            _git(repo, 'tag', 'v0.1.0')
            self.assertTrue(release.tag_on_origin('v0.2.0', repo))
            self.assertFalse(release.tag_on_origin('v0.1.0', repo))
            self.assertTrue(release.tag_here('v0.1.0', repo))
            self.assertFalse(release.tag_here('v0.2.0', repo))
            # Pushed and then deleted on origin: a fetch of the tags keeps
            # the tag here, so it reads as one that was never pushed
            _git(repo, 'tag', 'v0.3.0')
            _git(repo, 'push', '-q', 'origin', 'v0.3.0')
            _git(repo, 'push', '-q', 'origin', ':refs/tags/v0.3.0')
            _git(repo, 'fetch', '-q', '--tags', 'origin')
            self.assertTrue(release.tag_here('v0.3.0', repo))
            self.assertFalse(release.tag_on_origin('v0.3.0', repo))


class GhTests(unittest.TestCase):
    """The script's gh calls, with gh replaced by GH_ECHO."""

    def _gh(self, *args, script=GH_ECHO):
        from unittest.mock import patch
        run = subprocess.run

        def fake(argv, **kwargs):
            self.assertEqual(argv[0], 'gh')
            return run([sys.executable, '-c', script, *argv[1:]], **kwargs)
        with patch.object(release.subprocess, 'run', side_effect=fake):
            return json.loads(release.gh(*args))

    def test_an_api_call_names_the_repository_in_its_path(self):
        # gh api refuses --repo: the Stable check after --watch failed on it
        self.assertEqual(self._gh('api', 'repos/o/r/releases/latest'),
                         ['ⓘ', 'api', 'repos/o/r/releases/latest'])

    def test_other_calls_name_it_with_the_flag(self):
        self.assertEqual(self._gh('release', 'view', 'v0.3.0'),
                         ['ⓘ', 'release', 'view', 'v0.3.0', '--repo', release.REPO])

    def test_a_failure_that_is_not_utf8_is_still_a_refusal(self):
        fails = "import sys; sys.stderr.buffer.write(b'no \\xff such tag'); sys.exit(1)"
        with self.assertRaisesRegex(release.ReleaseError, 'gh release view failed: no .* such tag'):
            self._gh('release', 'view', 'v9.9.9', script=fails)


class ChangelogCheckTests(unittest.TestCase):

    def test_a_change_with_a_fragment_passes(self):
        self.assertEqual(check.problems([('M', 'src/esolog_tail.py'),
                                         ('A', 'changelog.d/140-thing.md')]), [])

    def test_a_change_without_one_of_its_own_is_refused(self):
        found = check.problems([('M', 'src/esolog_tail.py')])
        self.assertEqual(len(found), 1)
        self.assertIn('no changelog fragment', found[0])
        # Not fragments of this change: the guide, someone else's fragment
        # edited, a file in a subfolder the release script never reads
        for other in (('M', 'changelog.d/README.md'), ('M', 'changelog.d/139-a.md'),
                      ('A', 'changelog.d/2026/143-x.md'), ('A', 'docs/changelog.d/1.md')):
            self.assertEqual(len(check.problems([('M', 'src/a.py'), other])), 1, other)
        # A renamed fragment counts
        self.assertEqual(check.problems([('M', 'src/a.py'), ('R100', 'changelog.d/140-b.md')]), [])

    def test_the_shared_files_are_the_release_commits(self):
        found = check.problems([('A', 'changelog.d/140-thing.md'), ('M', 'CHANGELOG.md'),
                                ('M', 'docs/design.md')])
        self.assertEqual(len(found), 2)
        self.assertTrue(any('CHANGELOG.md' in p for p in found))
        self.assertTrue(any('docs/design.md' in p for p in found))

    def test_the_label_waives_the_fragment_only(self):
        self.assertEqual(check.problems([('M', 'src/a.py')], labels=['no-changelog']), [])
        found = check.problems([('M', 'CHANGELOG.md'), ('M', 'docs/design.md')],
                               labels=['no-changelog'])
        self.assertEqual(len(found), 2, found)

    def test_a_release_passes_unless_fragments_came_in_after_it(self):
        release_pr = [('M', 'src/version.py'), ('M', 'CHANGELOG.md'), ('M', 'docs/design.md'),
                      ('D', 'changelog.d/140-thing.md')]
        self.assertEqual(check.problems(release_pr, release=True), [])
        found = check.problems(release_pr, release=True, left=['150-late.md'])
        self.assertEqual(len(found), 1)
        self.assertIn('150-late.md', found[0])

    @unittest.skipUnless(shutil.which('git'), 'git not installed')
    def test_a_release_is_a_version_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _repo(tmp)
            base = _git(repo, 'rev-parse', 'HEAD')
            _git(repo, 'checkout', '-q', '-b', 'docstring')
            text = (repo / 'src' / 'version.py').read_text(encoding='utf-8')
            (repo / 'src' / 'version.py').write_text(text.replace('"""Version"""', '"""V."""'),
                                                     encoding='utf-8')
            _git(repo, 'commit', '-q', '-am', 'docstring only')
            self.assertFalse(check.is_release(base, 'HEAD', repo))
            (repo / 'src' / 'version.py').write_text(text.replace('0.2.0', '0.3.0'),
                                                     encoding='utf-8')
            _fragment(repo, '150-late.md', '### Fixed\n- Late\n')
            _git(repo, 'add', '-A')
            _git(repo, 'commit', '-q', '-m', 'release')
            self.assertTrue(check.is_release(base, 'HEAD', repo))
            self.assertEqual(check.fragments_at('HEAD', repo), ['150-late.md'])


class DesignCheckTests(unittest.TestCase):

    def test_the_check_compares_with_what_the_code_builds(self):
        from unittest.mock import patch
        # Built twice from the real code, half a second each: the check is
        # of one build against a later one. The comparisons after that are
        # with the same text
        built = design.build()
        self.assertTrue(built.startswith('# Design notes'))
        self.assertEqual(design.build(), built)
        with tempfile.TemporaryDirectory() as tmp, patch.object(design, 'build', return_value=built):
            path = Path(tmp) / 'design.md'
            self.assertFalse(design.is_current(path))
            path.write_text(built, encoding='utf-8')
            self.assertTrue(design.is_current(path))
            path.write_text(built + 'stale\n', encoding='utf-8')
            self.assertFalse(design.is_current(path))


if __name__ == '__main__':
    unittest.main()

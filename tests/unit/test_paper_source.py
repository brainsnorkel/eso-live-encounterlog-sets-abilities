#!/usr/bin/env python3
"""The buff paper's source (research/group-buff-values/): what it builds is
the published page, and nothing in it is private.

The folder holds the paper's text, the scripts that build it and the survey's
tools and results. Two things can go wrong with it without any other test
noticing. A revision can change the source and leave the published page as it
was, or the other way round. And a file from the survey's working folder can
be committed that names a player's key, a log or a folder on the machine the
survey ran on: the logs hold other people's names, and the tools were written
beside them."""

import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SURVEY = REPO_ROOT / 'research' / 'group-buff-values'
PAPER = SURVEY / 'paper'
PUBLISHED = REPO_ROOT / 'site' / 'research' / 'group-buff-values' / 'index.html'

# Kinds of file that hold a row per player, per fight or per log, and the
# built page and PDF, whose only copies in the repository are the site's
PRIVATE_SUFFIXES = {'.pkl', '.npy', '.npz', '.log', '.err', '.pdf', '.html'}
PRIVATE_FOLDERS = {'data', 'data_knife', 'inc_data', 'logs', 'ev'}
PRIVATE_NAMES = {'inc_logs.txt', 'out_aab.json', '_scanned.json', '_salt'}
SCRIPTS = {'.py', '.sh', '.ps1'}

# A split log's name: its start as twelve digits, then the zone
LOG_NAME = re.compile(r'(?<![0-9A-Za-z])2[0-9]{11}-[A-Z]')
# A folder on somebody's machine
LOCAL_PATH = re.compile(r'[A-Za-z]:[\\/](?:Users|esologs)|/Users/[A-Za-z]|/home/[a-z]|esologs/')
# A player's key as scan.py writes it: twelve hexadecimal characters. The
# letter and the digit keep a long number or a word from being taken for one
PLAYER_KEY = re.compile(r'(?<![0-9A-Za-z_.])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{12}(?![0-9A-Za-z_])')
# A salt written into a script, as scan.py had it until the tools came here
SALT_CONSTANT = re.compile(r'SALT\s*=\s*b?["\']')


def _tracked():
    """The survey folder's files that git tracks, or None where that cannot
    be asked (a copy of the source without its repository).

    Not the files on disk: on the machine that holds the logs the scans lie
    in the same folder, ignored."""
    try:
        done = subprocess.run(['git', 'ls-files', '-z', '--', 'research'], cwd=REPO_ROOT,
                              capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [REPO_ROOT / name for name in done.stdout.decode('utf-8').split('\0') if name]


def _lf(path: Path) -> str:
    """A file's text with LF line ends, as the repository keeps it (a
    checkout on Windows may have written CRLF)."""
    return path.read_bytes().decode('utf-8').replace('\r\n', '\n')


class NothingPrivateTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.files = _tracked()
        if not cls.files:
            raise unittest.SkipTest('git does not list the folder here')

    def test_the_folder_is_there(self):
        names = {path.relative_to(SURVEY).as_posix() for path in self.files}
        for name in ('README.md', 'scan.py', 'local_inputs.py', 'paper/paper.src.md',
                     'paper/build_paper.py', 'out/uplift.csv'):
            self.assertIn(name, names)

    def test_no_file_of_a_private_kind(self):
        for path in self.files:
            with self.subTest(path=path.relative_to(REPO_ROOT).as_posix()):
                self.assertNotIn(path.suffix.lower(), PRIVATE_SUFFIXES)
                self.assertNotIn(path.name, PRIVATE_NAMES)
                self.assertFalse(PRIVATE_FOLDERS & set(path.relative_to(SURVEY).parts[:-1]))

    def test_no_file_names_a_log_a_key_or_a_folder_of_a_machine(self):
        for path in self.files:
            with self.subTest(path=path.relative_to(REPO_ROOT).as_posix()):
                text = path.read_bytes().decode('utf-8')     # every file is text
                self.assertIsNone(LOG_NAME.search(text))
                self.assertIsNone(LOCAL_PATH.search(text))
                self.assertIsNone(SALT_CONSTANT.search(text))
                if path.suffix not in SCRIPTS:
                    self.assertIsNone(PLAYER_KEY.search(text))

    def test_only_scripts_hold_an_at_sign(self):
        """A handle starts with an at sign. Scripts need the sign (a copy of
        an effect is keyed 'ability@caster', a page's style rules have
        '@media') and paper/README.md quotes one such rule; a table, a report
        or the paper's text never does."""
        for path in self.files:
            if path.suffix in SCRIPTS or path == PAPER / 'README.md':
                continue
            with self.subTest(path=path.relative_to(REPO_ROOT).as_posix()):
                self.assertNotIn('@', path.read_bytes().decode('utf-8'))

    def test_the_patterns_find_what_they_are_for(self):
        self.assertTrue(LOG_NAME.search('data/260112192756-Maw-of-Lorkhaj-vet.json'))
        self.assertTrue(LOCAL_PATH.search('SPLITS = "D:/esologs/splits"'))
        self.assertTrue(LOCAL_PATH.search(r'C:\Users\somebody\logs'))
        self.assertTrue(PLAYER_KEY.search('"players": ["3fa40e91b7c2", 4]'))
        self.assertTrue(SALT_CONSTANT.search('SALT = b"a salt"'))
        for harmless in ('0.123456789012', '123456789012', 'deadbeefdeadbeefdeadbeef', 'acceded'):
            self.assertIsNone(PLAYER_KEY.search(harmless), harmless)


class SourceAndPublishedPageTest(unittest.TestCase):

    def test_the_same_version(self):
        """Needs nothing but the two files, so it runs everywhere."""
        versions = [line for line in _lf(PAPER / 'paper.src.md').split('\n---\n')[0].splitlines()
                    if line.startswith('version:')]
        self.assertEqual(len(versions), 1)
        version = versions[0].split(':', 1)[1].strip()
        self.assertRegex(version, r'^Version \d+\.\d+')
        self.assertIn(version, _lf(PUBLISHED))

    @unittest.skipUnless(importlib.util.find_spec('numpy') and importlib.util.find_spec('pandas'),
                         'the paper is built with numpy and pandas')
    def test_the_source_builds_the_published_page(self):
        """In a copy, since the build writes beside its source."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copytree(SURVEY / 'out', tmp / 'out')
            shutil.copyfile(SURVEY / 'watch.py', tmp / 'watch.py')    # the effects' names, for the figures
            (tmp / 'paper' / 'figures').mkdir(parents=True)
            for name in ('paper.src.md', 'make_figures.py', 'build_paper.py'):
                shutil.copyfile(PAPER / name, tmp / 'paper' / name)
            for script in ('make_figures.py', 'build_paper.py'):
                done = subprocess.run([sys.executable, '-X', 'utf8', script], cwd=tmp / 'paper',
                                      capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            figures = sorted(path.name for path in (PAPER / 'figures').glob('*.svg'))
            self.assertEqual(figures, sorted(path.name for path in (tmp / 'paper' / 'figures').iterdir()))
            for name in figures:
                with self.subTest(figure=name):
                    self.assertEqual(_lf(tmp / 'paper' / 'figures' / name), _lf(PAPER / 'figures' / name))
            self.assertEqual(_lf(tmp / 'paper' / 'paper.md'), _lf(PAPER / 'paper.md'))
            self.assertEqual(_lf(tmp / 'paper' / 'paper.site.html'), _lf(PUBLISHED))


if __name__ == '__main__':
    unittest.main()

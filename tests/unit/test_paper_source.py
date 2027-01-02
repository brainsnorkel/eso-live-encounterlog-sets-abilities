#!/usr/bin/env python3
"""A paper's source (research/): what it builds is the published page, and
nothing in it is private.

research/group-buff-values/ holds the buff paper's text, the scripts that
build it and the survey's tools and results. Two things can go wrong with it
without any other test noticing. A revision can change the source and leave
the published page as it was, or the other way round. And a file from the
survey's working folder can be committed that names a player's key, a log or
a folder on the machine the survey ran on: the logs hold other people's
names, and the tools were written beside them.

The patterns below catch the forms such things had in that working folder.
They are a second guard, behind .gitignore and behind reading what is added:
a name typed into a script in plain words passes every one of them."""

import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RESEARCH = REPO_ROOT / 'research'
SURVEY = RESEARCH / 'group-buff-values'
PAPER = SURVEY / 'paper'
PUBLISHED = REPO_ROOT / 'site' / 'research' / 'group-buff-values' / 'index.html'
# What the published page was built with (research/group-buff-values/README.md)
BUILT_WITH = 'numpy 2.4.4 and pandas 3.0.2'

# Kinds of file that hold a row per player, per fight or per log, and the
# built page and PDF, whose only copies in the repository are the site's
PRIVATE_SUFFIXES = {'.pkl', '.npy', '.npz', '.parquet', '.log', '.err', '.pdf', '.html'}
PRIVATE_FOLDERS = re.compile(r'^(data.*|inc_data|logs|ev|fixed)$')
PRIVATE_NAMES = {'inc_logs.txt', 'out_aab.json', '_scanned.json', '_salt'}
SCRIPTS = {'.py', '.sh', '.ps1'}

# A log's start as its file name has it, twelve digits from the year to the
# second, whatever follows, and the other form a log's name was seen with
LOG_NAME = re.compile(r'(?<![0-9.])2[5-9](?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9](?![0-9])'
                      r'|(?<![0-9])20[0-9]{6}T[0-9]{6}(?![0-9])')
# A folder on somebody's machine
LOCAL_PATH = re.compile(r'(?<![A-Za-z])[A-Za-z]:[\\/]+[A-Za-z]|/Users/|/home/|/Volumes/|~[\\/]|esologs')
# The one such folder a script may name: where a browser is installed
# (paper/print_pdf.ps1's default for the browser that prints the PDF)
KNOWN_PATHS = (r'C:\Program Files\Google\Chrome\Application\chrome.exe',)
# A player's key: twelve hexadecimal characters in scan.py, sixteen in the
# blind pass. The letter and the digit keep a number or a word from being
# taken for one; a key of digits only, or of letters only, passes
PLAYER_KEY = re.compile(r'(?<![0-9A-Za-z.])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{12,64}(?![0-9A-Za-z])')
# A salt written into a script, as scan.py had it until the tools came here,
# under that name or straight into the hash's call
SALT_CONSTANT = re.compile(r'(?i)(?<![A-Za-z_])salt\s*=\s*b?["\']|sha[0-9]+\(\s*b["\']')
# A word straight after an at sign. Scripts have these: a copy of an effect
# is keyed 'ability@caster', a report's column is headed 'fade@dth', a page's
# style rules start '@media', a test is marked '@pytest', and test_scan.py
# writes logs for players called '@handle1' and '@handle2'
AT_WORD = re.compile(r'@([A-Za-z][A-Za-z0-9_]*)')
AT_WORDS = {'caster', 'dth', 'media', 'page', 'bottom', 'pytest', 'handle'}


def _tracked():
    """(path, git's mode) of every file under research/ that git tracks, or
    None in a copy of the source that has no repository.

    Not the files on disk: on the machine that holds the logs the scans lie
    in the same folder, ignored."""
    if not (REPO_ROOT / '.git').exists():
        return None
    done = subprocess.run(['git', 'ls-files', '-s', '-z', '--', 'research'], cwd=REPO_ROOT,
                          capture_output=True, check=True)
    files = []
    for entry in done.stdout.decode('utf-8').split('\0'):
        if entry:
            about, name = entry.split('\t', 1)
            files.append((REPO_ROOT / name, about.split()[0]))
    return files


def _lf(path: Path) -> str:
    """A file's text with LF line ends, as the repository keeps it (a
    checkout on Windows may have written CRLF)."""
    return path.read_bytes().decode('utf-8').replace('\r\n', '\n')


class NothingPrivateTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        tracked = _tracked()
        if tracked is None:
            raise unittest.SkipTest('no repository here to list the files')
        cls.modes = dict(tracked)
        cls.files = [path for path, _ in tracked]

    def name(self, path):
        return path.relative_to(REPO_ROOT).as_posix()

    def test_the_folder_is_there(self):
        names = {self.name(path) for path in self.files}
        for name in ('README.md', 'scan.py', 'local_inputs.py', 'paper/paper.src.md',
                     'paper/build_paper.py', 'out/uplift.csv'):
            self.assertIn('research/group-buff-values/' + name, names)

    def test_no_file_of_a_private_kind(self):
        for path in self.files:
            with self.subTest(path=self.name(path)):
                self.assertNotIn(path.suffix.lower(), PRIVATE_SUFFIXES)
                self.assertNotIn(path.name, PRIVATE_NAMES)
                for folder in path.relative_to(RESEARCH).parts[1:-1]:
                    self.assertIsNone(PRIVATE_FOLDERS.match(folder), folder)

    def test_no_link(self):
        """A link is committed as the place it points to: a folder on the
        machine it was made on. The scans can be linked into the survey's
        folder, and .gitignore keeps such a link out."""
        for path in self.files:
            with self.subTest(path=self.name(path)):
                self.assertIn(self.modes[path], ('100644', '100755'))

    def test_no_file_names_a_log_a_key_or_a_folder_of_a_machine(self):
        for path in self.files:
            with self.subTest(path=self.name(path)):
                text = path.read_bytes().decode('utf-8')     # every file is text
                for known in KNOWN_PATHS:
                    text = text.replace(known, '')
                self.assertIsNone(LOG_NAME.search(self.name(path)))
                self.assertIsNone(LOG_NAME.search(text))
                self.assertIsNone(LOCAL_PATH.search(text))
                self.assertIsNone(SALT_CONSTANT.search(text))
                self.assertIsNone(PLAYER_KEY.search(text))

    def test_no_at_sign_but_in_code(self):
        """A handle starts with an at sign. A table, a report and the paper's
        text hold none at all. A script and the paper's README (it quotes a
        style rule) may hold one, but a word straight after it only from
        AT_WORDS."""
        for path in self.files:
            with self.subTest(path=self.name(path)):
                text = path.read_bytes().decode('utf-8')
                if path.suffix in SCRIPTS or path.name == 'README.md':
                    self.assertEqual(set(AT_WORD.findall(text)) - AT_WORDS, set())
                else:
                    self.assertNotIn('@', text)

    def test_the_patterns_find_what_they_are_for(self):
        for log in ('data/260229235959-Some-Trial-vet.json', '260229235959-some.log', 'began 260229235959',
                    'Archive-20260229T235959Z-Some Trial'):
            self.assertTrue(LOG_NAME.search(log), log)
        for path in ('SPLITS = "D:/esologs/splits"', r'C:\Users\somebody\logs', r'"E:\\logs\\splits"',
                     '/Users/somebody/logs', '/home/Somebody/logs', '/Volumes/disk/logs', '~/logs'):
            self.assertTrue(LOCAL_PATH.search(path), path)
        for key in ('"players": ["3fa40e91b7c2", 4]', 'key_3fa40e91b7c2d455', '3fa40e91b7c2d4553fa40e91b7c2d4553fa40e91'):
            self.assertTrue(PLAYER_KEY.search(key), key)
        for salt in ('SALT = b"a salt"', "salt = 'a salt'", 'hashlib.sha1(b"a salt" + text)'):
            self.assertTrue(SALT_CONSTANT.search(salt), salt)
        self.assertEqual(AT_WORD.findall('"@somebody" and b"@" and fade@dth'), ['somebody', 'dth'])
        for harmless in ('0.123456789012', '123456789012', 'acceded', '264501123456 damage', 'x1.260229235959'):
            self.assertIsNone(PLAYER_KEY.search(harmless), harmless)
            self.assertIsNone(LOG_NAME.search(harmless), harmless)
        for harmless in ('salt()', 'SALT_VARIABLE = "BUFF_SURVEY_SALT"', 'hashlib.sha1(salt() + text)', 'the ratio a:b/c'):
            self.assertIsNone(SALT_CONSTANT.search(harmless), harmless)
            self.assertIsNone(LOCAL_PATH.search(harmless), harmless)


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
        import numpy
        import pandas
        here = (f'built here with numpy {numpy.__version__} and pandas {pandas.__version__}; '
                f'the published page with {BUILT_WITH}')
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
                    self.assertTrue(_lf(tmp / 'paper' / 'figures' / name) == _lf(PAPER / 'figures' / name), here)
            self.assertTrue(_lf(tmp / 'paper' / 'paper.md') == _lf(PAPER / 'paper.md'),
                            'paper.md is not what the source builds; ' + here)
            self.assertTrue(_lf(tmp / 'paper' / 'paper.site.html') == _lf(PUBLISHED),
                            'the published page is not what the source builds; ' + here)


if __name__ == '__main__':
    unittest.main()

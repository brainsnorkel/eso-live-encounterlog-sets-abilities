#!/usr/bin/env python3
"""The app's own change history (change_history, issue #290): the bundled
changelog read into releases, an entry cut to its headline, issue numbers
made links, and the markdown the Recent changes window shows."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import change_history
from change_history import (
    ISSUE_URL, RECENT_RELEASES, Entry, Release, headline, link_issues, parse, to_markdown,
)
from update_check import format_release_date
from version import __version__

SAMPLE = """# Changelog

All notable changes are documented in this file.

## [Unreleased]

### Added
- Not a release yet

## [0.3.0] - 2026-12-05

### Added
- **A Healing tab for the fight** (#278): a sixth tab in the main window (Alt+H).
- **Two versions of a build are judged together** (#16, #39): the rules read both
  - a set worn in both versions is judged once;
  - `Set#12` is named as the log names it.

### Fixed
- **`banner.log` no longer keeps other windows' text** (#268): lines with a digit went in.

## [0.2.1] - 2026-11-XX

### Changed
- The update check counts a release only when its tag is exactly `vX.Y.Z`. A data release is not one.

## [0.2.0]

Rewritten from the ground up.

### Removed
* The terminal view
"""


class TestParse(unittest.TestCase):

    def setUp(self):
        self.releases = parse(SAMPLE)

    def test_only_a_heading_that_names_a_version_is_a_release(self):
        self.assertEqual([r.version for r in self.releases], ['0.3.0', '0.2.1', '0.2.0'])
        self.assertNotIn('Not a release yet', repr(self.releases))
        self.assertNotIn('All notable changes', repr(self.releases))

    def test_the_date_is_kept_as_written(self):
        self.assertEqual([r.date for r in self.releases], ['2026-12-05', '2026-11-XX', ''])

    def test_sections_and_entries_keep_the_files_order(self):
        newest = self.releases[0]
        self.assertEqual([name for name, _entries in newest.sections], ['Added', 'Fixed'])
        added = newest.sections[0][1]
        self.assertEqual(len(added), 2)
        self.assertEqual(added[0], Entry('**A Healing tab for the fight** (#278): a sixth tab '
                                         'in the main window (Alt+H).'))

    def test_the_lines_under_an_entry_stay_with_it(self):
        entry = self.releases[0].sections[0][1][1]
        self.assertTrue(entry.text.startswith('**Two versions of a build'))
        self.assertEqual(entry.more, ('  - a set worn in both versions is judged once;',
                                      '  - `Set#12` is named as the log names it.'))

    def test_text_with_no_bullet_and_a_star_bullet_are_entries(self):
        oldest = self.releases[2]
        self.assertEqual(oldest.sections, (('', (Entry('Rewritten from the ground up.'),)),
                                           ('Removed', (Entry('The terminal view'),))))

    def test_crlf_and_an_empty_text(self):
        self.assertEqual(parse(SAMPLE.replace('\n', '\r\n')), self.releases)
        self.assertEqual(parse(''), ())
        self.assertEqual(parse('# Changelog\n\nNothing yet.\n'), ())

    def test_a_release_with_no_entries_is_still_listed(self):
        self.assertEqual(parse('## [1.0.0] - 2027-01-01\n\n## [0.9.0] - 2026-12-31\n- x\n'),
                         (Release('1.0.0', '2027-01-01'),
                          Release('0.9.0', '2026-12-31', (('', (Entry('x'),)),))))


class TestHeadline(unittest.TestCase):

    def test_the_bold_lead_with_its_issue_numbers(self):
        self.assertEqual(headline('**A Healing tab for the fight** (#278): a sixth tab.'),
                         'A Healing tab for the fight (#278)')
        self.assertEqual(headline('**Two versions are judged together** (#16, #39): the rules'),
                         'Two versions are judged together (#16, #39)')

    def test_a_lead_with_no_issue_or_with_other_words_after_it(self):
        self.assertEqual(headline('**Dependency floor**: `PySide6-Essentials` 6.12.1 or newer'),
                         'Dependency floor')
        self.assertEqual(headline('**Full subclass names** in the fight pane (#216), and more'),
                         'Full subclass names')
        self.assertEqual(headline('**The floor is raised.** Six advisories closed.'),
                         'The floor is raised')

    def test_a_lead_keeps_its_code_span(self):
        self.assertEqual(headline('**`banner.log` keeps no text** (#268): lines with a digit'),
                         '`banner.log` keeps no text (#268)')

    def test_an_entry_with_no_lead_gives_its_first_sentence(self):
        self.assertEqual(headline('The update check counts a release only when its tag is '
                                  'exactly `vX.Y.Z`. A data release is not one.'),
                         'The update check counts a release only when its tag is exactly `vX.Y.Z`')
        self.assertEqual(headline('For the maintainer (#134): `scripts/release.py` makes it'),
                         'For the maintainer (#134)')
        self.assertEqual(headline('The terminal view'), 'The terminal view')
        self.assertEqual(headline('Rewritten from the ground up.'), 'Rewritten from the ground up')

    def test_a_full_stop_inside_a_code_span_or_a_number_ends_nothing(self):
        self.assertEqual(headline('Reads `Encounter.log: 3` at 0.5 s steps. Then stops.'),
                         'Reads `Encounter.log: 3` at 0.5 s steps')

    def test_a_long_first_sentence_is_cut_at_a_word(self):
        text = 'The window ' + 'keeps going on and on ' * 12 + 'until it ends.'
        cut = headline(text)
        self.assertTrue(cut.endswith('…'))
        self.assertLessEqual(len(cut), change_history.HEADLINE_MAX + 1)
        self.assertTrue(text.startswith(cut[:-1]))
        self.assertEqual(text[len(cut) - 1], ' ')   # at a word's end

    def test_a_cut_inside_a_code_span_closes_it(self):
        text = 'A setting named `' + 'very_long_name ' * 12 + '` is read'
        cut = headline(text)
        self.assertTrue(cut.endswith('…`'))
        self.assertEqual(cut.count('`') % 2, 0)


class TestLinkIssues(unittest.TestCase):

    def test_an_issue_number_becomes_a_link(self):
        self.assertEqual(link_issues('A tab (#278): new'),
                         f'A tab ([#278]({ISSUE_URL}278)): new')
        self.assertEqual(link_issues('(#16, #39)'),
                         f'([#16]({ISSUE_URL}16), [#39]({ISSUE_URL}39))')
        self.assertTrue(ISSUE_URL.startswith('https://github.com/'))
        self.assertTrue(ISSUE_URL.endswith('/issues/'))

    def test_a_code_span_is_left_alone(self):
        self.assertEqual(link_issues('shows `Set#12` and `#3` (#45)'),
                         f'shows `Set#12` and `#3` ([#45]({ISSUE_URL}45))')
        self.assertEqual(link_issues('``a ` #7`` then #8'), f'``a ` #7`` then [#8]({ISSUE_URL}8)')

    def test_what_is_no_issue_number_is_left_alone(self):
        for text in ('Set#12 by name', 'the colour #1a2b3c', 'an entity &#39; here',
                     'https://example.com/page/#12', '[#12](https://example.com/12)',
                     'number # 12', '#twelve'):
            self.assertEqual(link_issues(text), text)


class TestPlainAngles(unittest.TestCase):

    def test_an_angle_bracket_is_escaped_outside_code_spans(self):
        from change_history import plain_angles
        self.assertEqual(plain_angles("raw <owner> and under <1% of fights"),
                         "raw \\<owner> and under \\<1% of fights")
        self.assertEqual(plain_angles("named `<owner>'s Companion`, 3 > 2 & more"),
                         "named `<owner>'s Companion`, 3 > 2 & more")
        self.assertEqual(plain_angles("no brackets"), "no brackets")

    def test_both_forms_of_the_page_escape_them_nested_lines_too(self):
        releases = parse("## [1.0.0] - 2027-01-01\n### Fixed\n"
                         "- **A row reads <none>** (#5): it read <owner>, `<kept>` as written\n"
                         "  - under <1% of fights (#7)\n")
        self.assertIn(f"- A row reads \\<none> ([#5]({ISSUE_URL}5))\n", to_markdown(releases))
        full = to_markdown(releases, details=True)
        self.assertIn(f"- **A row reads \\<none>** ([#5]({ISSUE_URL}5)): it read \\<owner>, "
                      "`<kept>` as written\n", full)
        self.assertIn(f"\n  - under \\<1% of fights ([#7]({ISSUE_URL}7))\n", full)


class TestMarkdown(unittest.TestCase):

    def setUp(self):
        self.releases = parse(SAMPLE)

    def test_headlines(self):
        text = to_markdown(self.releases)
        self.assertEqual(text.splitlines()[:8], [
            '## 0.3.0 · 5 December 2026',
            '',
            '### Added',
            '',
            f'- A Healing tab for the fight ([#278]({ISSUE_URL}278))',
            (f'- Two versions of a build are judged together ([#16]({ISSUE_URL}16), '
             f'[#39]({ISSUE_URL}39))'),
            '',
            '### Fixed',
        ])
        self.assertNotIn('a sixth tab', text)
        self.assertNotIn('a set worn in both versions', text)
        self.assertNotIn('**', text)

    def test_details_are_the_entries_as_written_with_their_nested_lines(self):
        text = to_markdown(self.releases, details=True)
        self.assertIn(f'- **A Healing tab for the fight** ([#278]({ISSUE_URL}278)): a sixth tab '
                      'in the main window (Alt+H).', text)
        self.assertIn('\n  - a set worn in both versions is judged once;\n'
                      '  - `Set#12` is named as the log names it.\n', text)

    def test_a_release_with_no_readable_date_has_none(self):
        text = to_markdown(self.releases)
        self.assertIn('\n## 0.2.1\n', text)
        self.assertIn('\n## 0.2.0\n', text)
        # A section with no heading has none on the page
        self.assertIn('## 0.2.0\n\n- Rewritten from the ground up\n\n### Removed\n', text)

    def test_the_running_version_is_marked(self):
        text = to_markdown(self.releases, running='0.2.1')
        self.assertIn('## 0.2.1 · the version you have\n', text)
        self.assertIn('## 0.3.0 · 5 December 2026\n', text)
        self.assertEqual(text.count('the version you have'), 1)
        self.assertNotIn('the version you have', to_markdown(self.releases, running='9.9.9'))

    def test_no_releases_no_text(self):
        self.assertEqual(to_markdown(()), '')
        self.assertTrue(to_markdown(self.releases).endswith('### Removed\n\n- The terminal view\n'))


class TestTheBundledChangelog(unittest.TestCase):

    def setUp(self):
        change_history.load.cache_clear()
        self.addCleanup(change_history.load.cache_clear)

    def test_the_repositorys_changelog_opens_with_the_running_version(self):
        """What the window promises: the release commit writes the version
        and its heading together (scripts/release.py)."""
        releases = change_history.load()
        self.assertGreater(len(releases), 100)
        self.assertEqual(releases[0].version, __version__)
        self.assertTrue(releases[0].sections)

    def test_the_recent_releases_are_the_newest_each_dated_and_with_entries(self):
        recent = change_history.recent()
        self.assertEqual(len(recent), RECENT_RELEASES)
        self.assertEqual(recent, change_history.load()[:RECENT_RELEASES])
        for release in recent:
            self.assertTrue(format_release_date(release.date), release)
            self.assertTrue(any(entries for _name, entries in release.sections), release)
        self.assertEqual(change_history.recent(limit=3), recent[:3])
        self.assertEqual(change_history.recent(recent[:2], limit=5), recent[:2])

    def test_it_is_read_beside_data_in_a_build(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(sys, '_MEIPASS', tmp, create=True):
            self.assertEqual(change_history.changelog_path(), Path(tmp) / 'CHANGELOG.md')
            self.assertEqual(change_history.load(), ())   # a bundle without it
            change_history.load.cache_clear()
            (Path(tmp) / 'CHANGELOG.md').write_text(SAMPLE, encoding='utf-8')
            self.assertEqual([r.version for r in change_history.load()],
                             ['0.3.0', '0.2.1', '0.2.0'])

    def test_bytes_that_are_not_utf8_do_not_stop_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'CHANGELOG.md').write_bytes(b'## [1.0.0] - 2027-01-01\n- caf\xe9\n')
            with mock.patch.object(sys, '_MEIPASS', tmp, create=True):
                self.assertEqual(change_history.load()[0].version, '1.0.0')

    def test_the_full_changelog_link_is_the_newest_releases(self):
        url = change_history.full_changelog_url(parse(SAMPLE))
        self.assertTrue(url.endswith('/blob/v0.3.0/CHANGELOG.md'), url)
        self.assertTrue(change_history.full_changelog_url(()).endswith('/blob/main/CHANGELOG.md'))


if __name__ == '__main__':
    unittest.main()

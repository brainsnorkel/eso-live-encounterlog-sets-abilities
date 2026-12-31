#!/usr/bin/env python3
"""The home page build (scripts/build_site.py): the release's version and
asset links fill the page, every placeholder is known, the screenshots the
page uses exist, and a release that cannot serve the page stops the build.
The site's other pages, in folders of their own under site/, are built with
the same placeholders and their files copied beside them."""

import importlib.util
import json
import re
import tempfile
import unittest
import zlib
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _load(script: str):
    path = REPO_ROOT / 'scripts' / script
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_site = _load('build_site.py')


def _release(tag='v0.13.3', assets=None, **extra):
    """A release as the GitHub API returns it, cut down to what the build
    reads; the three assets of a real release unless *assets* is given."""
    if assets is None:
        version = tag.lstrip('v')
        base = f'https://github.com/x/y/releases/download/{tag}/'
        assets = [
            {'name': f'esolog-tail-windows-setup-{version}.exe',
             'browser_download_url': base + f'esolog-tail-windows-setup-{version}.exe'},
            {'name': f'esolog-tail-windows-portable-{version}.zip',
             'browser_download_url': base + f'esolog-tail-windows-portable-{version}.zip'},
            {'name': f'esolog-tail-linux-x86_64-{version}.tar.gz',
             'browser_download_url': base + f'esolog-tail-linux-x86_64-{version}.tar.gz'},
        ]
    release = {'tag_name': tag, 'draft': False, 'prerelease': False,
               'html_url': f'https://github.com/x/y/releases/tag/{tag}',
               'assets': assets}
    release.update(extra)
    return release


class ReleaseValuesTests(unittest.TestCase):

    def test_version_and_three_asset_urls(self):
        values = build_site.release_values(_release('v0.13.3'))
        self.assertEqual(values['version'], '0.13.3')
        self.assertEqual(values['release_url'],
                         'https://github.com/x/y/releases/tag/v0.13.3')
        self.assertTrue(values['windows_setup_url'].endswith('-0.13.3.exe'))
        self.assertTrue(values['windows_portable_url'].endswith('-0.13.3.zip'))
        self.assertTrue(values['linux_url'].endswith('-0.13.3.tar.gz'))

    def test_missing_asset_stops_the_build(self):
        release = _release()
        release['assets'] = release['assets'][:2]  # no Linux tarball
        with self.assertRaises(build_site.SiteBuildError) as caught:
            build_site.release_values(release)
        self.assertIn('linux', str(caught.exception))

    def test_draft_prerelease_and_odd_tag_stop_the_build(self):
        for bad in (_release(draft=True), _release(prerelease=True),
                    _release(tag='v1.0'), {'tag_name': 'nightly'}, []):
            with self.subTest(bad=bad), \
                    self.assertRaises(build_site.SiteBuildError):
                build_site.release_values(bad)


class RenderTests(unittest.TestCase):

    def test_fills_placeholders(self):
        out = build_site.render('<a href="{{linux_url}}">{{version}}</a>',
                                {'linux_url': 'u', 'version': '1.2.3'})
        self.assertEqual(out, '<a href="u">1.2.3</a>')

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(build_site.SiteBuildError) as caught:
            build_site.render('{{version}} {{typo}}', {'version': '1'})
        self.assertIn('typo', str(caught.exception))

    def test_page_uses_only_known_placeholders(self):
        html = (REPO_ROOT / 'site' / 'index.html').read_text(encoding='utf-8')
        known = set(build_site.release_values(_release())) | {'site_url', 'beta_line'}
        used = set(build_site._PLACEHOLDER_RE.findall(html))
        self.assertTrue(used <= known, used - known)
        # The buttons and the card need these; a page without them is wrong
        self.assertTrue({'version', 'windows_setup_url', 'site_url'} <= used)

    def test_unknown_placeholder_names_its_page(self):
        with self.assertRaises(build_site.SiteBuildError) as caught:
            build_site.render('{{typo}}', {}, 'research/paper/index.html')
        self.assertIn('research/paper/index.html has placeholders', str(caught.exception))
        # The home page is the page when none is named
        with self.assertRaises(build_site.SiteBuildError) as caught:
            build_site.render('{{typo}}', {})
        self.assertIn('index.html has placeholders', str(caught.exception))

    def test_two_braces_written_as_references_are_left_alone(self):
        """How a page shows a placeholder's own spelling as text."""
        page = '<code>&#123;&#123;version}}</code> is {{version}}'
        self.assertEqual(build_site.render(page, {'version': '1.2.3'}),
                         '<code>&#123;&#123;version}}</code> is 1.2.3')

    def test_every_page_uses_only_known_placeholders(self):
        """A page in a folder of its own is rendered like the home page, so a
        stray pair of braces in one (a paper's text or its styles) would
        stop the whole site's build: caught here, not in the Pages job."""
        known = set(build_site.release_values(_release())) | {'site_url', 'beta_line'}
        pages = [p for p in build_site.site_files(REPO_ROOT / 'site')
                 if p.suffix == '.html']
        self.assertTrue(pages, 'the site has a page besides the home page')
        for page in pages:
            with self.subTest(page=page.as_posix()):
                html = (REPO_ROOT / 'site' / page).read_text(encoding='utf-8')
                used = set(build_site._PLACEHOLDER_RE.findall(html))
                self.assertTrue(used <= known, used - known)


def _small_site(folder: Path, files: dict) -> Path:
    """A site folder holding *files* (relative path -> text or bytes)."""
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding='utf-8')
    return folder


class BuildTests(unittest.TestCase):

    def test_builds_the_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release('v0.13.3'))
            html = (out / 'index.html').read_text(encoding='utf-8')
            self.assertNotIn('{{', html)
            self.assertIn('version 0.13.3', html)
            self.assertIn('esolog-tail-windows-setup-0.13.3.exe', html)
            self.assertIn('esolog-tail-windows-portable-0.13.3.zip', html)
            self.assertIn('esolog-tail-linux-x86_64-0.13.3.tar.gz', html)
            # Absolute URLs for the link unfurl, under the page's own URL
            self.assertIn(f'content="{build_site.SITE_URL}social-card.png"', html)
            # The whole element: the page also links to its own address, to share
            self.assertIn(f'<link rel="canonical" href="{build_site.SITE_URL}">', html)
            self.assertTrue((out / '.nojekyll').is_file())
            self.assertTrue((out / 'social-card.png').is_file())
            self.assertTrue((out / 'favicon.png').is_file())
            for name in build_site.page_images(html):
                self.assertTrue((out / 'img' / name).is_file(), name)
            self.assertIn('main-window.png', build_site.page_images(html))

    def test_the_home_page_finds_every_file_of_its_own(self):
        """The film (issue #677) and the papers are files of site/, which the
        build copies without looking whether the page names them rightly."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release())
            html = (out / 'index.html').read_text(encoding='utf-8')
            named = re.findall(r'(?:src|href|poster)="([^":#]+)"', html)
            self.assertIn('replay-film.mp4', named)
            self.assertIn('replay-film.webp', named)
            for name in named:
                self.assertTrue((out / name).exists(), name)
            self.assertEqual(_other_servers(html).found, [])

    def test_the_film_waits_for_the_visitor(self):
        """It is fetched only once it is seen, starts by itself only through
        the page's script, which asks about reduced motion first, and can be
        stopped by a button."""
        html = (REPO_ROOT / 'site' / 'index.html').read_text(encoding='utf-8')
        film = re.search(r'<video\b[^>]*>', html).group(0)
        for wanted in ('preload="none"', ' muted', ' loop', ' playsinline', ' controls',
                       'poster="replay-film.webp"', 'aria-label="'):
            self.assertIn(wanted, film)
        self.assertNotIn('autoplay', film)
        self.assertIn('prefers-reduced-motion: reduce', html)
        self.assertLess((REPO_ROOT / 'site' / 'replay-film.mp4').stat().st_size, 2_000_000)

    def test_the_beta_line_names_the_newest_beta_newer_than_stable(self):
        releases = [_release('v0.27.1', prerelease=True),
                    _release('v0.27.2', prerelease=True),
                    _release('v0.28.0', prerelease=True, draft=True),
                    _release('v0.27.0'),
                    _release('esobuild-assets-9.9.9', prerelease=True),
                    _release('v0.29.0', prerelease=True, assets=[])]   # no installer
        line = build_site.beta_line(releases, '0.27.0')
        self.assertIn('beta 0.27.2</a> for Windows', line)
        self.assertIn('esolog-tail-windows-setup-0.27.2.exe', line)
        self.assertIn('releases/tag/v0.27.2', line)
        self.assertIn('choose Beta under Settings', line)
        # Nothing newer than Stable, or nothing at all: no line
        self.assertEqual(build_site.beta_line(releases, '0.27.2'), '')
        self.assertEqual(build_site.beta_line([], '0.27.0'), '')
        self.assertEqual(build_site.beta_line(None, '0.27.0'), '')

    def test_the_page_carries_the_beta_line_only_when_there_is_a_beta(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'a', _release('v0.27.0'),
                                   releases=[_release('v0.27.1', prerelease=True)])
            html = (out / 'index.html').read_text(encoding='utf-8')
            self.assertIn('beta 0.27.1</a>', html)
            out = build_site.build(Path(tmp) / 'b', _release('v0.27.0'))
            html = (out / 'index.html').read_text(encoding='utf-8')
            self.assertNotIn('still being tried out', html)
            self.assertNotIn('{{', html)

    def test_main_reads_a_saved_release_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / 'release.json'
            saved.write_text(json.dumps(_release('v0.27.0')), encoding='utf-8')
            listed = Path(tmp) / 'releases.json'
            listed.write_text(json.dumps([_release('v0.27.3', prerelease=True)]),
                              encoding='utf-8')
            out = Path(tmp) / 'site'
            self.assertEqual(build_site.main(['--out', str(out), '--release-json', str(saved),
                                              '--releases-json', str(listed)]), 0)
            self.assertIn('beta 0.27.3', (out / 'index.html').read_text(encoding='utf-8'))

    def test_site_url_override_gets_a_trailing_slash(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release(),
                                   site_url='https://example.invalid/tail')
            html = (out / 'index.html').read_text(encoding='utf-8')
            self.assertIn('content="https://example.invalid/tail/social-card.png"', html)

    def test_main_builds_from_a_saved_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / 'release.json'
            saved.write_text(json.dumps(_release('v9.8.7')), encoding='utf-8')
            out = Path(tmp) / 'site'
            self.assertEqual(build_site.main(['--out', str(out),
                                              '--release-json', str(saved)]), 0)
            self.assertIn('9.8.7', (out / 'index.html').read_text(encoding='utf-8'))

    def test_main_reports_a_bad_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / 'release.json'
            saved.write_text(json.dumps(_release(draft=True)), encoding='utf-8')
            self.assertEqual(build_site.main(['--out', str(Path(tmp) / 'site'),
                                              '--release-json', str(saved)]), 1)


_ELSEWHERE_RE = re.compile(r'(?i)(?:https?:)?//[a-z0-9]')
_SHEET_ELSEWHERE_RE = re.compile(r'(?i)@import|url\(\s*["\']?(?:https?:)?//')
# Attributes that are words for a reader, never an address to fetch
_WORDS = {'title', 'alt', 'aria-label', 'aria-description', 'datetime'}


class _OtherServers(HTMLParser):
    """What a page would ask another server for by itself, and its scripts.

    Any attribute that names another server counts, whatever the tag (an
    icon, a srcset, an SVG image, an object, a form, a base), but for the
    ones that fetch nothing: a link the reader follows, the canonical link,
    the content of a meta tag that is not a refresh, an XML namespace, and
    attributes that are words. Style rules count when they import a sheet
    or name a url() elsewhere."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = []
        self.scripts = 0
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        attrs = [(name.lower(), value or '') for name, value in attrs]
        named = dict(attrs)
        if tag == 'script':
            self.scripts += 1
        if tag == 'style':
            self._in_style = True
        for name, value in attrs:
            if name.startswith('xmlns') or name in _WORDS:
                continue
            if tag == 'a' and name == 'href':
                continue
            if (tag == 'link' and name == 'href'
                    and named.get('rel', '').lower().split() == ['canonical']):
                continue
            if (tag == 'meta' and name == 'content'
                    and named.get('http-equiv', '').lower() != 'refresh'):
                continue
            if _ELSEWHERE_RE.search(value):
                self.found.append(f'<{tag} {name}="{value}">')

    def handle_endtag(self, tag):
        if tag == 'style':
            self._in_style = False

    def handle_data(self, data):
        if self._in_style and _SHEET_ELSEWHERE_RE.search(data):
            self.found.append('<style> ' + ' '.join(data.split())[:80])


def _other_servers(html: str) -> _OtherServers:
    seen = _OtherServers()
    seen.feed(html)
    seen.close()
    return seen


class PagesInFoldersTests(unittest.TestCase):
    """The pages besides the home page: site/<folder>/.../<page>.html."""

    def test_a_page_in_a_folder_is_built_and_its_files_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = _small_site(Path(tmp) / 'site', {
                'index.html': '<a href="{{site_url}}">home {{version}}</a>',
                'favicon.png': b'\x89PNG top',
                'papers/one/index.html':
                    '<link rel="canonical" href="{{site_url}}papers/one/">'
                    '<a href="one.pdf">PDF</a>',
                'papers/one/one.pdf': b'%PDF-1.7 \x00\xff not text',
                'papers/index.html': '<a href="../#papers">{{version}}</a>',
                # Left out, with everything under a dotted folder
                '.DS_Store': b'junk',
                'papers/.drafts/index.html': '{{not_a_placeholder}}',
                'papers/one/.notes.txt': 'private',
            })
            out = build_site.build(Path(tmp) / 'out', _release('v0.13.3'),
                                   site_url='https://example.invalid/tail',
                                   site_dir=site, screencaps_dir=Path(tmp) / 'none')
            page = (out / 'papers' / 'one' / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(
                page, '<link rel="canonical" href="https://example.invalid/tail/papers/one/">'
                      '<a href="one.pdf">PDF</a>')
            self.assertEqual((out / 'papers' / 'index.html').read_text(encoding='utf-8'),
                             '<a href="../#papers">0.13.3</a>')
            # Bytes as they were: a PDF is not text to fill in
            self.assertEqual((out / 'papers' / 'one' / 'one.pdf').read_bytes(),
                             b'%PDF-1.7 \x00\xff not text')
            self.assertEqual((out / 'favicon.png').read_bytes(), b'\x89PNG top')
            self.assertEqual((out / 'index.html').read_text(encoding='utf-8'),
                             '<a href="https://example.invalid/tail/">home 0.13.3</a>')
            built = sorted(p.relative_to(out).as_posix()
                           for p in out.rglob('*') if p.is_file())
            self.assertEqual(built, ['.nojekyll', 'favicon.png', 'index.html',
                                     'papers/index.html', 'papers/one/index.html',
                                     'papers/one/one.pdf'])

    def test_site_files_lists_everything_but_the_home_page_and_dotted_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = _small_site(Path(tmp), {
                'index.html': '', 'b.png': b'', 'a/index.html': '', 'a/z.pdf': b'',
                '.hidden/x.html': '', 'a/.keep': ''})
            self.assertEqual([p.as_posix() for p in build_site.site_files(site)],
                             ['a/index.html', 'a/z.pdf', 'b.png'])

    def test_an_unknown_placeholder_in_a_page_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = _small_site(Path(tmp) / 'site', {
                'index.html': '{{version}}',
                'papers/one/index.html': '<p>{{typo}}</p>'})
            with self.assertRaises(build_site.SiteBuildError) as caught:
                build_site.build(Path(tmp) / 'out', _release(), site_dir=site,
                                 screencaps_dir=Path(tmp) / 'none')
            self.assertIn('papers/one/index.html', str(caught.exception))
            self.assertIn('typo', str(caught.exception))

    def test_a_folder_named_img_in_the_site_does_not_stop_the_build(self):
        """The home page's screenshots go to img/; a site that brings an
        img/ folder of its own keeps its files beside them."""
        with tempfile.TemporaryDirectory() as tmp:
            site = _small_site(Path(tmp) / 'site', {
                'index.html': '<img src="img/shot.png">', 'img/own.png': b'own'})
            shots = _small_site(Path(tmp) / 'shots', {'shot.png': b'shot'})
            out = build_site.build(Path(tmp) / 'out', _release(), site_dir=site,
                                   screencaps_dir=shots)
            self.assertEqual((out / 'img' / 'own.png').read_bytes(), b'own')
            self.assertEqual((out / 'img' / 'shot.png').read_bytes(), b'shot')

    def test_a_site_file_with_a_screenshots_name_stops_the_build(self):
        """Both would be img/shot.png, and the screenshot would replace the
        site's own file without a word."""
        with tempfile.TemporaryDirectory() as tmp:
            site = _small_site(Path(tmp) / 'site', {
                'index.html': '<img src="img/shot.png">', 'img/shot.png': b'own'})
            shots = _small_site(Path(tmp) / 'shots', {'shot.png': b'shot'})
            with self.assertRaises(build_site.SiteBuildError) as caught:
                build_site.build(Path(tmp) / 'out', _release(), site_dir=site,
                                 screencaps_dir=shots)
            self.assertIn('img/shot.png', str(caught.exception))
            self.assertFalse((Path(tmp) / 'out').exists())

    def test_a_refused_build_leaves_the_last_one_whole(self):
        """A local server may still be serving the last build: a page with a
        wrong placeholder, a missing screenshot or a clash of names in img/
        is found before the folder is emptied."""
        with tempfile.TemporaryDirectory() as tmp:
            good = {'index.html': '<img src="img/shot.png"> {{version}}',
                    'a/index.html': '{{version}}', 'a/a.pdf': b'%PDF-'}
            shots = _small_site(Path(tmp) / 'shots', {'shot.png': b'shot'})
            out = build_site.build(Path(tmp) / 'out', _release('v0.13.3'),
                                   site_dir=_small_site(Path(tmp) / 'site', good),
                                   screencaps_dir=shots)

            def built():
                return {p.relative_to(out).as_posix(): p.read_bytes()
                        for p in out.rglob('*') if p.is_file()}

            before = built()
            self.assertEqual(sorted(before), ['.nojekyll', 'a/a.pdf', 'a/index.html',
                                              'img/shot.png', 'index.html'])
            refused = {
                'a page with a wrong placeholder': (
                    {**good, 'z/index.html': '{{typo}}'}, shots),
                'a missing screenshot': (
                    {**good, 'index.html': '<img src="img/gone.png">'}, shots),
                'a clash of names in img/': (
                    {**good, 'img/shot.png': b'own'}, shots),
            }
            for number, (case, (files, screencaps)) in enumerate(refused.items()):
                with self.subTest(case=case):
                    site = _small_site(Path(tmp) / f'site{number}', files)
                    with self.assertRaises(build_site.SiteBuildError):
                        build_site.build(out, _release('v0.14.0'), site_dir=site,
                                         screencaps_dir=screencaps)
                    self.assertEqual(built(), before)

    def test_the_research_paper_is_published(self):
        """The working paper on group buffs: its page under research/ with
        its own address filled in, the PDF beside it, and the way to both
        from the home page."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release())
            folder = out / 'research' / 'group-buff-values'
            page = (folder / 'index.html').read_text(encoding='utf-8')
            here = f'{build_site.SITE_URL}research/group-buff-values/'
            self.assertNotIn('{{', page)
            self.assertIn(f'<link rel="canonical" href="{here}">', page)
            self.assertIn(f'<meta property="og:url" content="{here}">', page)
            self.assertIn(f'content="{build_site.SITE_URL}social-card.png"', page)
            # The link preview is the large card, as the home page's is, and
            # the line a print of the page carries has the address too
            self.assertIn('<meta name="twitter:card" content="summary_large_image">', page)
            self.assertIn(f'<meta name="twitter:image" content="{build_site.SITE_URL}'
                          'social-card.png">', page)
            self.assertIn(f'Online at {here}.', page)
            # Back to the home page, and its own PDF, by relative links
            self.assertIn('href="../../"', page)
            self.assertIn('href="group-buff-values.pdf"', page)
            pdf = (folder / 'group-buff-values.pdf').read_bytes()
            self.assertTrue(pdf.startswith(b'%PDF-'))
            self.assertTrue(pdf.rstrip().endswith(b'%%EOF'))
            # Byte for byte the file in site/: a PDF is not text to fill in
            self.assertEqual(pdf, (REPO_ROOT / 'site' / 'research' / 'group-buff-values'
                                   / 'group-buff-values.pdf').read_bytes())
            home = (out / 'index.html').read_text(encoding='utf-8')
            self.assertIn('href="research/group-buff-values/"', home)
            self.assertIn('href="research/group-buff-values/group-buff-values.pdf"', home)
            # research/ itself leads to the home page's list of papers
            self.assertIn('../#research', (out / 'research' / 'index.html')
                          .read_text(encoding='utf-8'))
            self.assertIn('id="research"', home)

    def test_the_paper_on_support_builds_is_published(self):
        """The second working paper: its page with its own address filled in,
        the PDF and the picture beside it, byte for byte, and the way to it
        from the home page."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release())
            folder = out / 'research' / 'trial-support-builds'
            page = (folder / 'index.html').read_text(encoding='utf-8')
            here = f'{build_site.SITE_URL}research/trial-support-builds/'
            self.assertNotIn('{{', page)
            for part in (
                    f'<link rel="canonical" href="{here}">',
                    f'<meta property="og:url" content="{here}">',
                    f'<meta property="og:image" content="{here}illustration.png">',
                    '<meta name="twitter:card" content="summary_large_image">',
                    f'<meta name="twitter:image" content="{here}illustration.png">',
                    f'Online at {here}.',
                    'href="../../"',
                    'href="trial-support-builds.pdf"',
                    'href="illustration.png"',
                    f'href="{build_site.SITE_URL}research/group-buff-values/"'):
                with self.subTest(part=part):
                    self.assertIn(part, page)
            source = REPO_ROOT / 'site' / 'research' / 'trial-support-builds'
            for name in ('trial-support-builds.pdf', 'illustration.png'):
                self.assertEqual((folder / name).read_bytes(), (source / name).read_bytes())
            pdf = (folder / 'trial-support-builds.pdf').read_bytes()
            self.assertTrue(pdf.startswith(b'%PDF-'))
            self.assertTrue(pdf.rstrip().endswith(b'%%EOF'))
            self.assertTrue((folder / 'illustration.png').read_bytes().startswith(b'\x89PNG'))
            home = (out / 'index.html').read_text(encoding='utf-8')
            self.assertIn('href="research/trial-support-builds/"', home)
            self.assertIn('href="research/trial-support-builds/trial-support-builds.pdf"', home)

    def test_a_paper_built_for_another_address_names_the_usual_one_nowhere(self):
        """Every address of the site in a paper's page comes from the build
        (--site-url), the one in the line it prints with included."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release(),
                                   site_url='https://example.invalid/tail/')
            for path in sorted((out / 'research').rglob('*.html')):
                with self.subTest(page=path.relative_to(out).as_posix()):
                    page = path.read_text(encoding='utf-8')
                    self.assertNotIn(build_site.SITE_URL.split('//', 1)[1].split('/', 1)[0], page)
            page = (out / 'research' / 'group-buff-values' / 'index.html').read_text(
                encoding='utf-8')
            self.assertIn('Online at https://example.invalid/tail/research/group-buff-values/.',
                          page)

    def test_the_check_of_other_servers_sees_what_a_browser_would_fetch(self):
        """The checker the next test relies on, on the ways a page can
        fetch from elsewhere and on the mentions that fetch nothing."""
        fetched = {
            'a script': '<script src="https://cdn.example/x.js"></script>',
            'an icon': '<link rel="icon" href="https://cdn.example/x.png">',
            'a style sheet': '<link rel="stylesheet" href="//cdn.example/x.css">',
            'a srcset': '<img src="a.png" srcset="b.png 1x, https://cdn.example/c.png 2x">',
            'an SVG image': '<svg><image href="https://cdn.example/x.png"/></svg>',
            'an object': '<object data="https://cdn.example/x.pdf"></object>',
            'an inline style': '<p style="background:url(//cdn.example/x.png)">',
            'a base': '<base href="https://cdn.example/">',
            'a refresh to elsewhere':
                '<meta http-equiv="refresh" content="0; url=https://example.invalid/">',
            'an imported sheet': '<style>@import "more.css";</style>',
            'a font from elsewhere':
                '<style>@font-face{src:url("https://cdn.example/f.woff2")}</style>',
        }
        for case, html in fetched.items():
            with self.subTest(fetched=case):
                self.assertTrue(_other_servers(html).found, html)
        self.assertEqual(_other_servers(fetched['a script']).scripts, 1)
        nothing = (
            '<link rel="canonical" href="https://example.invalid/paper/">'
            '<meta property="og:image" content="https://example.invalid/card.png">'
            '<meta http-equiv="refresh" content="0; url=../#research">'
            '<a href="https://example.invalid/issues/1">an issue</a>'
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<a href="https://example.invalid/"><title>see https://example.invalid/</title></a></svg>'
            '<img src="img/a.png" alt="https://example.invalid/ as text">'
            '<style>@media print{p{background:url(img/a.png)}}</style>'
            '<p>Online at https://example.invalid/paper/</p>')
        seen = _other_servers(nothing)
        self.assertEqual(seen.found, [])
        self.assertEqual(seen.scripts, 0)

    def test_the_published_papers_ask_no_other_server_for_anything(self):
        """The site's promise is that nothing is fetched from a third party
        and no script runs: every page under research/ keeps it, as built.
        Links to other sites are fine; what the browser would load by
        itself is not."""
        with tempfile.TemporaryDirectory() as tmp:
            out = build_site.build(Path(tmp) / 'out', _release())
            pages = sorted((out / 'research').rglob('*.html'))
            self.assertIn(out / 'research' / 'group-buff-values' / 'index.html', pages)
            for path in pages:
                with self.subTest(page=path.relative_to(out).as_posix()):
                    page = path.read_text(encoding='utf-8')
                    seen = _other_servers(page)
                    self.assertEqual(seen.found, [])
                    self.assertEqual(seen.scripts, 0)
                    # No player is named: a handle would carry an at sign,
                    # which a page otherwise has only in its style rules
                    # (@media, @page)
                    text = re.sub(r'(?s)<style\b.*?</style>', '', page)
                    self.assertNotIn('@', text)

    def test_no_published_pdf_links_to_a_file_on_the_authors_computer(self):
        """A relative link in a page that is printed from a folder comes out
        as a file:/// address, which names that folder and leads nowhere for
        a reader. The buff paper's PDF had four of them until version 0.6. A
        text search of the PDF does not show a link, so this reads the file's
        own bytes, and what its compressed streams hold."""
        pdfs = sorted((REPO_ROOT / 'site').rglob('*.pdf'))
        self.assertTrue(pdfs)
        for path in pdfs:
            with self.subTest(pdf=path.relative_to(REPO_ROOT).as_posix()):
                data = path.read_bytes()
                parts = [data]
                for found in re.finditer(rb'stream\r?\n', data):
                    try:
                        parts.append(zlib.decompressobj().decompress(data[found.end():]))
                    except zlib.error:
                        pass  # not a compressed stream: its bytes are in data
                self.assertGreater(len(parts), 1)
                self.assertFalse([part for part in parts if b'file:' in part.lower()],
                                 'a link to a file on the computer it was printed on')


if __name__ == '__main__':
    unittest.main()

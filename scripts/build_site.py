#!/usr/bin/env python3
"""Build the home page (site/) into _site/ for GitHub Pages.

The page is a hand-written index.html whose download buttons need the
current release: the release assets carry the version in their names
(esolog-tail-windows-setup-0.13.3.exe), so no fixed link can point at the
latest installer. This script reads the latest release from the GitHub API,
fills the page's placeholders, and copies the page, its favicon and social
card, and the screenshots it uses from docs/screencaps/ into _site/.
.github/workflows/pages.yml runs it and publishes _site/.

Placeholders in index.html are {{name}} for the names in release_values()
plus {{site_url}} and {{beta_line}}. A placeholder left unfilled, a missing
asset or an unreadable release fails the build: a page with holes must not
be published.

site/ may hold more pages in folders of their own (site/research/ has the
project's working papers). Every other .html file under site/ has the same
placeholders filled, which is how such a page gets its absolute address
({{site_url}}) for the canonical link and the link preview; every other
file is copied as it is, at the same path. Such a page brings what it needs
with it: only the home page's img/ files are fetched from docs/screencaps/,
and a file of site/img/ with the name of one of them stops the build, since
one would replace the other. Files and folders whose names start with a dot
are left out. A page that has to show two opening braces as text writes
them as ``&#123;&#123;``, which the build leaves alone.

Everything that can refuse a build (a placeholder without a value in any
page, a missing screenshot, a clash of names in img/) is checked before the
output folder is touched, so a refused build leaves the last one whole.

The buttons name the latest release, which is the Stable one: every release
is published as a pre-release, a beta, and only a promotion makes one the
latest (issue #134). {{beta_line}} is a smaller line under them naming the
newest beta when one is newer than Stable (the maintainer's choice of
2026-10-29), and nothing otherwise. It is a nicety: if the release list
cannot be read, the page is built without it rather than not at all. It
says to choose Beta in Settings, since the app starts on Stable whichever
installer it came from. The beta is picked by the app's own
``update_check.newest_release`` (src/, standard library only), so the page
and the app's Beta channel cannot disagree on which release is the beta.

Standard library only, so the Pages job installs nothing.
"""

import argparse
import html as html_lib
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import update_check  # src/, standard library only

SITE_DIR = ROOT / "site"
SCREENCAPS_DIR = ROOT / "docs" / "screencaps"
DEFAULT_OUT = ROOT / "_site"

GITHUB_REPO = "brainsnorkel/eso-live-encounterlog-sets-abilities"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=20"
# Where the page is served: the custom domain in the repository's Pages
# settings (issue #676). It is a setting and not a CNAME file, which GitHub
# ignores for a site that a workflow publishes. The site's first address,
# xop.co/eso-live-encounterlog-sets-abilities/, redirects here, path and query
# kept. Absolute URLs (canonical, og:image) must use this one; --site-url
# overrides it. "The home page's address" in docs/development.md has the
# settings behind it.
SITE_URL = "https://esologtail.com/"

# Placeholder name -> (asset name prefix, suffix), as src/update_check.py
# picks the update asset for each platform
ASSETS = {
    "windows_setup_url": ("esolog-tail-windows-setup", ".exe"),
    "windows_portable_url": ("esolog-tail-windows-portable", ".zip"),
    "linux_url": ("esolog-tail-linux-x86_64", ".tar.gz"),
}
_PLACEHOLDER_RE = re.compile(r"\{\{(\w+)\}\}")
_IMG_RE = re.compile(r"""(?:src|href)=["']img/([^"']+)["']""")
_TIMEOUT_S = 20


class SiteBuildError(Exception):
    """Anything that must stop the build rather than publish a wrong page."""


def fetch_json(url: str):
    """One GitHub API reply as JSON; GITHUB_TOKEN raises the rate limit when
    set (the Pages job passes the workflow token)."""
    headers = {"User-Agent": "esolog-tail-site-build",
               "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # the caller decides whether this stops the build
        raise SiteBuildError(f"could not read {url}: {exc}") from exc


def fetch_latest_release() -> dict:
    """The latest release, the Stable one; any failure stops the build."""
    return fetch_json(LATEST_RELEASE_URL)


def release_values(release: dict) -> dict:
    """The placeholder values a release provides: version, release_url and
    one URL per entry of ASSETS. Raises SiteBuildError when the release is
    a draft or prerelease, has no version tag, or lacks an asset."""
    if not isinstance(release, dict):
        raise SiteBuildError("the release is not a JSON object")
    if release.get("draft") or release.get("prerelease"):
        raise SiteBuildError("the latest release is a draft or prerelease")
    tag = release.get("tag_name") or ""
    match = re.fullmatch(r"v?(\d+\.\d+\.\d+)", tag)
    if not match:
        raise SiteBuildError(f"release tag {tag!r} is not vX.Y.Z")
    values = {
        "version": match.group(1),
        "release_url": release.get("html_url")
        or f"https://github.com/{GITHUB_REPO}/releases/tag/{tag}",
    }
    assets = release.get("assets") or []
    for key, (prefix, suffix) in ASSETS.items():
        for asset in assets:
            name = asset.get("name") or ""
            if name.startswith(prefix) and name.endswith(suffix):
                url = asset.get("browser_download_url")
                if not url:
                    raise SiteBuildError(f"asset {name} has no download URL")
                values[key] = url
                break
        else:
            raise SiteBuildError(
                f"release {tag} has no asset {prefix}*{suffix}")
    return values


def beta_line(releases, stable_version: str) -> str:
    """The page's line for the newest release newer than *stable_version*
    with a Windows installer (a beta: only a promotion makes a release the
    latest), as the app's Beta channel picks it; '' when there is none."""
    beta = update_check.newest_release(releases, platform="win32")
    if beta is None or not update_check.is_newer(beta.version, stable_version):
        return ""
    notes = (f' (<a href="{html_lib.escape(beta.page_url)}">release notes</a>)'
             if beta.page_url else "")
    return (f'<p class="also">Newer, still being tried out: '
            f'<a href="{html_lib.escape(beta.installer_url)}">beta {beta.version}</a> for '
            f'Windows{notes}. To keep getting betas, choose Beta under Settings → Updates.</p>')


def render(template: str, values: dict, page: str = "index.html") -> str:
    """Fill every {{name}} in *template*; an unknown name is an error that
    names *page*, the file the template came from."""
    missing = sorted(set(_PLACEHOLDER_RE.findall(template)) - set(values))
    if missing:
        raise SiteBuildError(
            f"{page} has placeholders without a value: " + ", ".join(missing))
    return _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], template)


def site_files(site_dir: Path) -> list:
    """Every file under *site_dir* but the home page, as paths relative to
    it in a stable order; a file or folder whose name starts with a dot is
    left out with everything in it."""
    found = []
    for path in sorted(site_dir.rglob("*")):
        relative = path.relative_to(site_dir)
        if not path.is_file() or relative == Path("index.html"):
            continue
        if any(part.startswith(".") for part in relative.parts):
            continue
        found.append(relative)
    return found


def page_images(html: str) -> list:
    """The img/<name> files the page refers to, in order, without repeats."""
    seen = []
    for name in _IMG_RE.findall(html):
        if name not in seen:
            seen.append(name)
    return seen


def build(out_dir: Path, release: dict, site_url: str = SITE_URL,
          site_dir: Path = SITE_DIR,
          screencaps_dir: Path = SCREENCAPS_DIR, releases=None) -> Path:
    """Write the finished site to *out_dir* (emptied first) and return it;
    *releases* (the newest releases) gives the beta line."""
    if not site_url.endswith("/"):
        site_url += "/"
    values = release_values(release)
    values["site_url"] = site_url
    values["beta_line"] = beta_line(releases, values["version"])
    html = render((site_dir / "index.html").read_text(encoding="utf-8"), values)
    # Everything that can refuse the build comes before the output folder is
    # touched: the other pages are filled, and the screenshots looked for
    files = site_files(site_dir)
    pages = {relative: render((site_dir / relative).read_text(encoding="utf-8"),
                              values, relative.as_posix())
             for relative in files if relative.suffix == ".html"}
    images = page_images(html)
    for name in images:
        if not (screencaps_dir / name).is_file():
            raise SiteBuildError(f"index.html uses img/{name}, "
                                 f"not found in {screencaps_dir}")
        if Path("img", name) in files:
            raise SiteBuildError(
                f"site/img/{name} has the name of a screenshot index.html uses: "
                f"the copy from {screencaps_dir} would replace it")

    # Empty the folder rather than remove it: a local server left serving
    # it (python -m http.server in _site/) holds the folder open on Windows
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in out_dir.iterdir():
        if stale.is_dir():
            shutil.rmtree(stale)
        else:
            stale.unlink()
    for relative in files:
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if relative in pages:
            # Another page of the site: the same placeholders, most of all
            # {{site_url}} for its canonical link and link preview
            target.write_text(pages[relative], encoding="utf-8", newline="\n")
        else:
            shutil.copy2(site_dir / relative, target)
    (out_dir / "index.html").write_text(html, encoding="utf-8", newline="\n")
    # Pages is deployed from an Actions artifact, which skips Jekyll anyway;
    # the marker keeps it that way if the source is ever switched to a branch
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    img_dir = out_dir / "img"
    img_dir.mkdir(exist_ok=True)
    for name in images:
        shutil.copy2(screencaps_dir / name, img_dir / name)
    return out_dir


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="output folder (default: _site/)")
    parser.add_argument("--release-json", type=Path,
                        help="build from a saved release JSON instead of "
                             "asking the GitHub API")
    parser.add_argument("--releases-json", type=Path,
                        help="the newest releases (for the beta line) from a saved "
                             "list instead of asking the GitHub API")
    parser.add_argument("--site-url", default=SITE_URL,
                        help=f"the page's absolute URL (default: {SITE_URL})")
    args = parser.parse_args(argv)
    try:
        if args.release_json:
            release = json.loads(args.release_json.read_text(encoding="utf-8"))
        else:
            release = fetch_latest_release()
        if args.releases_json:
            releases = json.loads(args.releases_json.read_text(encoding="utf-8"))
        elif args.release_json:
            releases = []
        else:
            try:
                releases = fetch_json(RELEASES_URL)
            except SiteBuildError as exc:
                print(f"warning: no beta line: {exc}", file=sys.stderr)
                releases = []
        out = build(args.out, release, args.site_url, releases=releases)
    except SiteBuildError as exc:
        print(f"site build failed: {exc}", file=sys.stderr)
        return 1
    values = release_values(release)
    print(f"Site built in {out} for release {values['version']} "
          f"at {args.site_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

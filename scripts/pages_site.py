"""Put the documentation site and the browser pages together as the GitHub Pages site.

The documentation (`make docs`, build/site) is the site's root. The pages
(`make web`, web/dist/fmri-qa.html and web/dist/fmri-qa-phantom.html) go under
`app/`, where their footers say the latest version is (web-kit's
build/build-info.mjs). `app/index.html` is a short page that names the build and
offers to open or save each, with links to the documentation and the source.

Usage: python scripts/pages_site.py DOCS_SITE DIST OUT
"""

import html
import re
import shutil
import sys
from pathlib import Path

APP = "app"
# The source, as the page's footer names it (web-kit's build/build-info.mjs).
REPOSITORY = "https://github.com/jstorrs/fmri-qa"
PAGE_NAME = "fmri-qa.html"
PHANTOM_NAME = "fmri-qa-phantom.html"

# The footer line the build writes, which starts
# <p id="build-info" data-version=".." data-commit="..">
_BUILD_INFO = re.compile(
    r'<p id="build-info" data-version="([^"]*)" data-commit="([^"]*)">'
)


def build_info(page: str) -> tuple[str, str]:
    """Return the page's (version, commit) from its footer.

    Raises ValueError when the page has no footer line, which means it was not
    built by `make web`.
    """
    match = _BUILD_INFO.search(page)
    if match is None:
        raise ValueError(
            'the page has no <p id="build-info">; build it with `make web`'
        )
    return html.unescape(match[1]), html.unescape(match[2])


def app_index(version: str, commit: str, size: int, phantom_size: int) -> str:
    """Return the `app/` landing page: which build is here, and how to open or save it.

    `size` and `phantom_size` are the QA page's and the simulator's, in bytes.
    """
    built = f", built from {commit[:7]}" if commit else ""
    name = html.escape(f"fmri-qa {version}{built}")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>fmri-qa in the browser</title>
<style>
body {{
  font: 16px/1.5 system-ui, sans-serif;
  max-width: 40rem; margin: 2rem auto; padding: 0 16px;
}}
</style>
</head>
<body>
<h1>fmri-qa in the browser</h1>
<p>{name}. The tool is one HTML file of {size / 1_000_000:.0f} MB.
It runs in your browser, offline, and sends nothing anywhere.</p>
<ul>
<li><a href="{PAGE_NAME}">Open it here</a></li>
<li><a href="{PAGE_NAME}" download="{PAGE_NAME}">Save it</a>
  to run from your own disk, with no network</li>
</ul>
<h2>Simulated FBIRN scans</h2>
<p>A separate page of {phantom_size / 1_000_000:.0f} MB that simulates FBIRN protocol
scans of the FBIRN phantom with faults you choose, to test the analysis against
known answers.</p>
<ul>
<li><a href="{PHANTOM_NAME}">Open it here</a></li>
<li><a href="{PHANTOM_NAME}" download="{PHANTOM_NAME}">Save it</a>
  to run from your own disk, with no network</li>
</ul>
<h2>More</h2>
<ul>
<li><a href="../">Documentation</a></li>
<li><a href="{REPOSITORY}">Source code on GitHub</a></li>
</ul>
</body>
</html>
"""


def assemble(docs: Path, dist: Path, out: Path) -> None:
    """Write the site to `out`, which must not exist yet.

    Raises ValueError when the documentation is not built, a page has no footer
    line, or the two pages come from different builds.
    """
    if not (docs / "index.html").is_file():
        raise ValueError(
            f"{docs}: no index.html; build the documentation with `make docs`"
        )
    if (docs / APP).exists():
        raise ValueError(f"{docs}: already has {APP}/, where the pages go")
    page, phantom = dist / PAGE_NAME, dist / PHANTOM_NAME
    version, commit = build_info(page.read_text(encoding="utf-8"))
    if build_info(phantom.read_text(encoding="utf-8")) != (version, commit):
        raise ValueError(
            f"{PAGE_NAME} and {PHANTOM_NAME} have different build-info; "
            "build both with `make web`"
        )
    shutil.copytree(docs, out)
    (out / APP).mkdir()
    shutil.copyfile(page, out / APP / PAGE_NAME)
    shutil.copyfile(phantom, out / APP / PHANTOM_NAME)
    (out / APP / "index.html").write_text(
        app_index(version, commit, page.stat().st_size, phantom.stat().st_size),
        encoding="utf-8",
    )


def main(argv: list[str]) -> None:
    """Assemble the site; exit non-zero, saying why, if it cannot."""
    if len(argv) != 3:
        sys.exit(__doc__)
    docs, dist, out = map(Path, argv)
    if out.exists():
        sys.exit(f"{out}: already exists")
    try:
        assemble(docs, dist, out)
    except ValueError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main(sys.argv[1:])

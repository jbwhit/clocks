"""The rendered Reproducibility page that the claim-check tests edit.

The fixture, ``tests/data/reproducibility-render.html``, is cut from a real
Quarto 1.11.9 render of Reproducibility, in whole and unchanged lines: the
head's default styles and stylesheet links, the table of contents, and
``<main>`` without the sections and cells that hold no claim. The tests run
the real manifest (``EXPECTED_CLAIMS``) on that page, edited as a change to
the page's source would change its render, and name every failure the check
then reports.
"""

import importlib.util
from collections.abc import Callable
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_figures.py"
_SPEC = importlib.util.spec_from_file_location("check_site_figures", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_figures)

PAGE = "reproduce/reproducibility.html"
RENDERED = (Path(__file__).parent / "data" / "reproducibility-render.html").read_text(
    encoding="utf-8"
)
# The real manifests, read before any test replaces the figures. None
# replaces the claims.
REAL_FIGURES = check_site_figures.EXPECTED_FIGURES
CLAIMS = check_site_figures.EXPECTED_CLAIMS[PAGE]

# The compiled stylesheets the fixture page links, as the render that it was
# cut from named them.
COMPILED = (
    "site_libs/bootstrap/bootstrap-8b2e57488213ae5aed4f787bdc9a59d7.min.css",
    "site_libs/bootstrap/bootstrap-dark-a0cc6becab31b0a2b02d45fa9e6cc140.min.css",
    "site_libs/quarto-html/"
    "quarto-syntax-highlighting-9eb7c5ff91dacd4d06762522877cb2e2.css",
    "site_libs/quarto-html/"
    "quarto-syntax-highlighting-dark-c1e846e70897ed58ce45a31d9d26d1ab.css",
)

# Each claim as a failure names it: its phrase, shortened.
DEPLOY = "site.yml is triggered by each push to main and re- [...]"
REDRAWN = "redrawn at deploy time"
REPLAY = "The twin-profile figure on Point or Blob? computes [...]"
SURVIVING = "surviving-worlds"
TWIN = "twin"
RIDGE = "ridge"
LABELS = "label-switching"
POINT_COMPARISON = "point-comparison"
DEPARTURES = "The implementation departs from the August design. One [...]"
DEPARTS = "the implementation departs"
AUGUST = "August design"
DIRECTION = "direction-and-distance figure"
POPULATION_CLAIMS = (DEPARTURES, DEPARTS, AUGUST, DIRECTION)
UNCERTAINTY = "The four-file population release above is unchanged, [...]"
POST_RELEASE = "post-release diagnostic"
UNCERTAINTY_CLAIMS = (UNCERTAINTY, POST_RELEASE)

# The homes, as a failure names them, and their sections' start tags.
ITEMS = "list items of #ci"
FIGURES = "paragraphs of #sec-figures"
POPULATION = "paragraphs of #sec-population-study"
UNCERTAINTY_HOME = "paragraphs of #sec-population-uncertainty"
CI_SECTION = '<section id="ci" class="level2">'
FIGURES_SECTION = '<section id="sec-figures" class="level2">'
POPULATION_SECTION = '<section id="sec-population-study" class="level3">'
UNCERTAINTY_SECTION = '<section id="sec-population-uncertainty" class="level3">'

# Where the edits below take hold of the page; each is found once.
CI_LIST = "<p>Four workflows run on GitHub Actions:</p>\n<ul>"
SITE_YML_ITEM = (
    '<li><a href="https://github.com/jbwhit/clocks/blob/main/.github/workflows/'
    'site.yml">'
)
REDRAWN_AT = "is redrawn at deploy time: the six"
REPLAY_PARAGRAPH = "<p><strong>Replay data.</strong>"
REPLAY_END = " and its reflection.</p>"
DEPARTURES_START = "<p>The implementation departs from the"
TIMING_PARAGRAPH = "<p>Before the manifest was frozen"


def edited(*swaps: tuple[str, str]) -> str:
    """The rendered page with each ``old`` text, found once, replaced."""
    page = RENDERED
    for old, new in swaps:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


def before(anchor: str, added: str) -> tuple[str, str]:
    return anchor, added + anchor


def not_once(claim: str, home: str, count: int = 0, *places: str) -> str:
    """The failure for a claim read ``count`` times in its home, with each
    place outside it where the page's text has the claim. Its home reads
    "twin" three times, and every other claim once."""
    expected = 3 if claim == TWIN else 1
    return (
        f"{PAGE}: claim {claim!r}: read {count} times in the {home}, not {expected}"
        + "".join(f"; it is in {place}" for place in places)
    )


def in_all(claim: str, count: int, expected: int = 1) -> str:
    return (
        f"{PAGE}: claim {claim!r}: read {count} times in all the page's text, "
        f"not {expected}"
    )


def unread(claims: tuple[str, ...], home: str, place: str) -> list[str]:
    """The failures when ``place`` holds each of the claims, and is no home."""
    return [not_once(claim, home, 0, place) for claim in claims]


def replay_unread(place: str) -> list[str]:
    """The same for the Replay data paragraph. A failure lists every place
    whose text has the claim outside its home, and the CI list's item names
    four of the five subjects too."""
    item = f"{CI_SECTION} <ul> <li>"
    return [
        not_once(REPLAY, FIGURES, 0, place),
        not_once(SURVIVING, FIGURES, 0, place),
        *(
            not_once(name, FIGURES, 0, item, place)
            for name in (TWIN, RIDGE, LABELS, POINT_COMPARISON)
        ),
    ]


def site_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], list[str]]:
    """A function giving the site check's failures for a site whose one page
    is the text it is given, under the real claims."""
    monkeypatch.setattr(check_site_figures, "EXPECTED_FIGURES", {PAGE: ()})
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {})
    monkeypatch.setattr(check_site_figures, "EXPECTED_PROSE", {})
    for name in COMPILED:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"")

    def check(rendered: str) -> list[str]:
        (tmp_path / PAGE).parent.mkdir(exist_ok=True)
        (tmp_path / PAGE).write_text(rendered, encoding="utf-8")
        return check_site_figures.figure_failures(tmp_path)

    return check

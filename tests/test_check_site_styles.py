"""Tests of the rendered-site claim check: the styles and stylesheets of a
page with claims (``KNOWN_STYLES``, ``SITE_STYLESHEETS`` and the output's
compiled stylesheets, in ``scripts/check_site_figures.py``).

The page is the rendered one of ``tests/_rendered_claims.py``, which holds
Pandoc's real default styles and links the site's real stylesheets.
"""

import hashlib
from collections.abc import Callable
from pathlib import Path

import pytest
from _rendered_claims import (
    CI_SECTION,
    COMPILED,
    PAGE,
    RENDERED,
    before,
    check_site_figures,
    edited,
    site_failures,
)


@pytest.fixture
def failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], list[str]]:
    return site_failures(tmp_path, monkeypatch)


# --- no style or stylesheet but the site's ------------------------------------

HIDE_CI = "#ci {\n  display: none;\n}"


def _style_failure(text: str) -> str:
    digest = hashlib.sha256(" ".join(text.split()).encode()).hexdigest()
    return (
        f"{PAGE}: a <style> element that is not in KNOWN_STYLES "
        f"(SHA-256 {digest}): '#ci {{ display: none; }}'"
    )


@pytest.mark.parametrize(
    "anchor", ["</head>", CI_SECTION], ids=["in_the_head", "in_the_body"]
)
def test_a_style_element_the_site_does_not_have_is_refused(
    failures: Callable[[str], list[str]], anchor: str
) -> None:
    page = edited(before(anchor, f"<style>{HIDE_CI}</style>\n"))
    assert failures(page) == [_style_failure(HIDE_CI)]


def test_a_known_style_is_known_by_its_text_whatever_its_spacing(
    failures: Callable[[str], list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fixture page holds Pandoc's real default styles, which pass
    (``test_the_rendered_page_passes``). Here the known set is another:
    then those styles are refused, and the one known is accepted however
    its white space runs."""
    digest = hashlib.sha256(b"#ci { display: none; }").hexdigest()
    monkeypatch.setattr(check_site_figures, "KNOWN_STYLES", frozenset({digest}))
    page = edited(before(CI_SECTION, f"<style>\n{HIDE_CI}\n\n</style>\n"))
    (failure,) = failures(page)
    pandocs = "e21e5ab4f1fc2034f1b869570ad463985ed11c031ea298e835d4ad2266440a67"
    assert failure.startswith(
        f"{PAGE}: a <style> element that is not in KNOWN_STYLES (SHA-256 {pandocs}): "
        "'/* Default styles provided by pandoc."
    )


STYLESHEETS = {
    "beside_the_page": "hide.css",
    "the_sites_name_beside_the_page": "styles.css",
    "on_another_site": "https://example.org/styles.css",
    "with_a_query": "../styles.css?v=2",
    "another_theme": "../site_libs/bootstrap/bootstrap-custom.min.css",
    "outside_the_site": "../../styles.css",
}


@pytest.mark.parametrize("href", list(STYLESHEETS.values()), ids=list(STYLESHEETS))
def test_a_stylesheet_the_site_does_not_have_is_refused(
    failures: Callable[[str], list[str]], href: str
) -> None:
    page = edited(before("</head>", f'<link rel="stylesheet" href="{href}">\n'))
    assert failures(page) == [f"{PAGE}: a stylesheet that is not the site's: {href!r}"]


def test_the_fixture_page_links_the_compiled_stylesheets() -> None:
    for name in COMPILED:
        assert f'<link href="../{name}" rel="stylesheet"' in RENDERED, name


# The themes a page of its own adds to the output (measured: Quarto 1.11.9
# wrote these two beside the site's for a page whose front matter set
# ``theme``, and the page linked them in place of the site's).
OWN_THEME = "site_libs/bootstrap/bootstrap-2be1bafa0eef6020bf31f371f877bf0d.min.css"
OWN_DARK_THEME = (
    "site_libs/bootstrap/bootstrap-dark-c2883bb37c64e82147c7120443355bc3.min.css"
)
OWN_HIGHLIGHTING = (
    "site_libs/quarto-html/"
    "quarto-syntax-highlighting-0123456789abcdef0123456789abcdef.css"
)


def _two(directory: str, like: str, *files: str) -> str:
    names = sorted(Path(name).name for name in files)
    return f"{directory}: 2 files named {like}, not the site's one: {names}"


TWO_THEMES = _two(
    "site_libs/bootstrap", "bootstrap-<hash>.min.css", COMPILED[0], OWN_THEME
)
TWO_DARK_THEMES = _two(
    "site_libs/bootstrap", "bootstrap-dark-<hash>.min.css", COMPILED[1], OWN_DARK_THEME
)
TWO_HIGHLIGHTINGS = _two(
    "site_libs/quarto-html",
    "quarto-syntax-highlighting-<hash>.css",
    COMPILED[2],
    OWN_HIGHLIGHTING,
)


def test_a_page_with_a_theme_of_its_own_is_refused(
    failures: Callable[[str], list[str]], tmp_path: Path
) -> None:
    """A page that sets its own theme links compiled stylesheets with the
    site's names but for the hash, so its links pass: what fails is the
    second file of each name in the output."""
    page = RENDERED
    for site, own in ((COMPILED[0], OWN_THEME), (COMPILED[1], OWN_DARK_THEME)):
        (tmp_path / own).write_bytes(b"")
        page = page.replace(Path(site).name, Path(own).name)
    assert Path(OWN_THEME).name in page and Path(COMPILED[0]).name not in page
    assert failures(page) == [TWO_THEMES, TWO_DARK_THEMES]


@pytest.mark.parametrize(
    ("added", "failure"),
    [
        (OWN_THEME, TWO_THEMES),
        (OWN_DARK_THEME, TWO_DARK_THEMES),
        (OWN_HIGHLIGHTING, TWO_HIGHLIGHTINGS),
    ],
    ids=["a_theme", "a_dark_theme", "a_highlighting_style"],
)
def test_a_second_compiled_stylesheet_in_the_output_is_refused(
    failures: Callable[[str], list[str]], tmp_path: Path, added: str, failure: str
) -> None:
    (tmp_path / added).write_bytes(b"")
    assert failures(RENDERED) == [failure]


def test_other_files_beside_the_compiled_stylesheets_are_no_second(
    failures: Callable[[str], list[str]], tmp_path: Path
) -> None:
    for name in ("bootstrap-icons.css", "bootstrap.min.js", "bootstrap-dark.min.css"):
        (tmp_path / "site_libs/bootstrap" / name).write_bytes(b"")
    assert failures(RENDERED) == []


def test_a_compiled_stylesheet_missing_from_the_output_is_refused(
    failures: Callable[[str], list[str]], tmp_path: Path
) -> None:
    (tmp_path / COMPILED[3]).unlink()
    assert failures(RENDERED) == [
        "site_libs/quarto-html: 0 files named quarto-syntax-highlighting-dark-"
        "<hash>.css, not the site's one: []"
    ]

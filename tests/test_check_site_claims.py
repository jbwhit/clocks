"""Tests of the rendered-site claim check (``EXPECTED_CLAIMS``).

The fixture, ``tests/data/reproducibility-render.html``, is cut from a real
Quarto 1.11.9 render of Reproducibility, in whole and unchanged lines: the
head's default styles and stylesheet links, the table of contents, and
``<main>`` without the sections and cells that hold no claim. Every case here
runs the real manifest on that page, edited as a change to the page's source
would change its render, and names every failure the check then reports.

What the check does not see is its module doc's limit: a rule in one of the
site's own stylesheets, or a script, can hide a claim it reads as shown.
"""

import hashlib
import importlib.util
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from test_generated_assets import REPLAY_DATA_ENDING, _deploy_item
from test_site_figure_style import POPULATION_DEPARTURES

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_figures.py"
_SPEC = importlib.util.spec_from_file_location("check_site_figures", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_figures)

PAGE = "reproduce/reproducibility.html"
RENDERED = (Path(__file__).parent / "data" / "reproducibility-render.html").read_text(
    encoding="utf-8"
)
# The real manifests: no fixture of this file replaces the claims.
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
TWIN = "twin-profile figure"
RIDGE = "ridge figure"
LABELS = "label-switching figure"
DEPARTURES = "The implementation departs from the August design. One [...]"
DEPARTS = "the implementation departs"
AUGUST = "August design"
DIRECTION = "direction-and-distance figure"
POPULATION_CLAIMS = (DEPARTURES, DEPARTS, AUGUST, DIRECTION)

# The homes, as a failure names them, and their sections' start tags.
ITEMS = "list items of #ci"
FIGURES = "paragraphs of #sec-figures"
POPULATION = "paragraphs of #sec-population-study"
CI_SECTION = '<section id="ci" class="level2">'
FIGURES_SECTION = '<section id="sec-figures" class="level2">'
POPULATION_SECTION = '<section id="sec-population-study" class="level3">'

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


def _edited(*swaps: tuple[str, str]) -> str:
    """The rendered page with each ``old`` text, found once, replaced."""
    page = RENDERED
    for old, new in swaps:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


def _before(anchor: str, added: str) -> tuple[str, str]:
    return anchor, added + anchor


def _not_once(claim: str, home: str, count: int = 0, *places: str) -> str:
    """The failure for a claim read ``count`` times in its home, with each
    place outside it where the page's text has the claim."""
    return (
        f"{PAGE}: claim {claim!r}: read {count} times in the {home}, not 1"
        + "".join(f"; it is in {place}" for place in places)
    )


def _in_all(claim: str, count: int, expected: int = 1) -> str:
    return (
        f"{PAGE}: claim {claim!r}: read {count} times in all the page's text, "
        f"not {expected}"
    )


def _unread(claims: tuple[str, ...], home: str, place: str) -> list[str]:
    """The failures when ``place`` holds each of the claims, and is no home."""
    return [_not_once(claim, home, 0, place) for claim in claims]


def _replay_unread(place: str) -> list[str]:
    """The same for the Replay data paragraph. A failure lists every place
    whose text has the claim outside its home, and the CI list's item names
    the three figures too."""
    item = f"{CI_SECTION} <ul> <li>"
    return [
        _not_once(REPLAY, FIGURES, 0, place),
        *(_not_once(name, FIGURES, 0, item, place) for name in (TWIN, RIDGE, LABELS)),
    ]


@pytest.fixture
def failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], list[str]]:
    """The site check's failures for a site whose one page is the text given,
    under the real claims."""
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


def test_the_rendered_page_passes(failures: Callable[[str], list[str]]) -> None:
    assert failures(RENDERED) == []


def test_the_real_claims_are_of_a_listed_page() -> None:
    """The manifest read here is the real one: this file has no fixture that
    empties it."""
    claims = check_site_figures.EXPECTED_CLAIMS
    assert set(claims) == {PAGE} and set(claims) <= set(REAL_FIGURES)
    assert len(CLAIMS) == 10
    for claim in CLAIMS:
        assert check_site_figures._CLAIM_WORD.findall(claim.phrase), claim
        assert claim.home and claim.shown >= 1, claim
        assert claim.element in check_site_figures._ELEMENT_PATHS, claim


def _words(text: str) -> list[str]:
    """The words of a source passage as the rendered page reads them: a
    link's destination is not text."""
    shown = re.sub(r"\]\([^()\s]*\)", "]", text)
    return check_site_figures._CLAIM_WORD.findall(shown.casefold())


def test_the_rendered_passages_are_the_source_passages() -> None:
    """Only this catches a passage of the rendered-site check that is not,
    word for word, the passage the source tests pin: the site check would
    then hold the page to other words than the brief's. And each shorter
    claim is read in the passages alone as often as the page must show it,
    once in its own home's."""
    deploy, replay, departures = CLAIMS[0], CLAIMS[2], CLAIMS[6]
    assert (deploy.home, replay.home, departures.home) == (
        "ci",
        "sec-figures",
        "sec-population-study",
    )
    assert _words(deploy.phrase) == _words(_deploy_item())
    ending = _words(REPLAY_DATA_ENDING)
    assert _words(replay.phrase) == ending[-len(_words(replay.phrase)) :]
    assert _words(replay.phrase)[:3] == ["the", "twin", "profile"]
    assert _words(departures.phrase) == _words(POPULATION_DEPARTURES)
    passages = {claim.home: claim.phrase for claim in (deploy, replay, departures)}
    for claim in CLAIMS:
        times = {
            home: check_site_figures._times_read(passage, claim)
            for home, passage in passages.items()
        }
        assert times[claim.home] == 1, claim
        assert sum(times.values()) == claim.shown, claim


# --- one element holds a claim, whole ----------------------------------------

HEADERS = (
    '<table class="caption-top table">\n<thead>\n<tr class="header">\n'
    "<th>Redrawn at</th>\n<th>Deploy time</th>\n</tr>\n</thead>\n<tbody>\n"
    '<tr class="odd">\n<td>Each push</td>\n<td>A few minutes</td>\n</tr>\n'
    "</tbody>\n</table>\n"
)
GONE = [
    _not_once(DEPLOY, ITEMS),
    _in_all(DEPLOY, 0),
    _not_once(REDRAWN, ITEMS),
    _in_all(REDRAWN, 0),
]


def test_a_claim_split_across_two_list_items_is_read_nowhere(
    failures: Callable[[str], list[str]],
) -> None:
    page = _edited((REDRAWN_AT, "is redrawn at </li>\n<li>deploy time: the six"))
    assert failures(page) == GONE


def test_a_claim_split_across_two_table_headers_is_read_nowhere(
    failures: Callable[[str], list[str]],
) -> None:
    """Only this catches a claim put together from neighbouring cells: the
    item no longer makes it, and the two headers together would."""
    on_demand = (REDRAWN_AT, "is redrawn on demand: the six")
    assert failures(_edited(on_demand, _before(CI_SECTION, HEADERS))) == GONE
    # Beside the claim itself, the two headers are no second copy of it.
    assert failures(_edited(_before(CI_SECTION, HEADERS))) == []


def test_a_claim_is_read_through_inline_tags_capitals_and_line_breaks(
    failures: Callable[[str], list[str]],
) -> None:
    marked_up = "is RE<b>DRAWN</b>\nat <em>deploy</em><br>time: the&nbsp;six"
    assert failures(_edited((REDRAWN_AT, marked_up))) == []


def test_a_loose_lists_item_is_its_paragraph(
    failures: Callable[[str], list[str]],
) -> None:
    page = _edited(
        (SITE_YML_ITEM, SITE_YML_ITEM.replace("<li>", "<li><p>")),
        ("again from source.</li>", "again from source.</p></li>"),
    )
    assert failures(page) == []


# --- a claim is read only where a reader is known to be shown it --------------

# Start tags for the CI section, each carrying something Quarto does not
# write there: the hiding marks the dispatch names, and marks that hide
# nothing, which the check refuses as well because it cannot tell.
MARKED_SECTIONS = {
    "d_none": '<section id="ci" class="level2 d-none">',
    "visually_hidden": '<section id="ci" class="level2 visually-hidden">',
    "sr_only": '<section id="ci" class="level2 sr-only">',
    "the_class_hidden": '<section id="ci" class="hidden level2">',
    "d_md_none": '<section id="ci" class="level2 d-md-none">',
    "a_tab_not_open": '<section id="ci" class="level2 tab-pane">',
    "a_harmless_class": '<section id="ci" class="level2 unnumbered">',
    "the_hidden_attribute": '<section id="ci" class="level2" hidden="">',
    "aria_hidden": '<section id="ci" class="level2" aria-hidden="true">',
    "an_inline_display": '<section id="ci" class="level2" style="display:none">',
    "an_inline_visibility": (
        '<section id="ci" class="level2" style="visibility: hidden">'
    ),
    "another_inline_style": '<section id="ci" class="level2" style="opacity: 0">',
    "another_attribute": '<section id="ci" class="level2" data-collapse="true">',
}


@pytest.mark.parametrize(
    "tag", list(MARKED_SECTIONS.values()), ids=list(MARKED_SECTIONS)
)
def test_a_claim_under_a_marked_section_is_not_read(
    failures: Callable[[str], list[str]], tag: str
) -> None:
    assert failures(_edited((CI_SECTION, tag))) == _unread(
        (DEPLOY, REDRAWN), ITEMS, f"{tag} <ul> <li>"
    )


@pytest.mark.parametrize(
    ("old", "new", "place"),
    [
        (CI_LIST, f"{CI_LIST[:-4]}<ul hidden>", f"{CI_SECTION} <ul hidden> <li>"),
        (
            SITE_YML_ITEM,
            SITE_YML_ITEM.replace("<li>", '<li class="d-none">'),
            f'{CI_SECTION} <ul> <li class="d-none">',
        ),
        (
            SITE_YML_ITEM,
            SITE_YML_ITEM.replace("<li>", '<li aria-hidden="true">'),
            f'{CI_SECTION} <ul> <li aria-hidden="true">',
        ),
    ],
    ids=["a_hidden_list", "a_d_none_item", "an_aria_hidden_item"],
)
def test_a_claim_in_a_marked_list_or_item_is_not_read(
    failures: Callable[[str], list[str]], old: str, new: str, place: str
) -> None:
    assert failures(_edited((old, new))) == _unread((DEPLOY, REDRAWN), ITEMS, place)


def test_a_claim_under_a_section_with_an_inline_display_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """The mark is on the section around the claim's own: every claim of
    the page below it goes unread."""
    tag = '<section id="sec-figures" class="level2" style="display: none">'
    assert failures(_edited((FIGURES_SECTION, tag))) == [
        *_replay_unread(f"{tag} <p>"),
        *_unread(POPULATION_CLAIMS, POPULATION, f"{tag} {POPULATION_SECTION} <p>"),
    ]


def test_a_claim_through_a_marked_inline_element_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """All the page's text still has the claim once; its home does not show
    it, because one of its words is inside an inline element that carries a
    class."""
    span = '<span class="d-none">'
    page = _edited((REDRAWN_AT, f"is redrawn at {span}deploy</span> time: the six"))
    assert failures(page) == _unread(
        (DEPLOY, REDRAWN), ITEMS, f"{CI_SECTION} <ul> <li> {span}"
    )


MAIN = '<main class="content" id="quarto-document-content" tabindex="-1">'


def test_quartos_layout_classes_for_a_margin_note_leave_a_claim_read(
    failures: Callable[[str], list[str]],
) -> None:
    """As Quarto renders a note in the margin of the CI section (measured):
    ``<main>`` and that section gain two layout classes."""
    page = _edited(
        (MAIN, MAIN.replace('"content"', '"content page-columns page-full"')),
        (CI_SECTION, '<section id="ci" class="level2 page-columns page-full">'),
    )
    assert failures(page) == []


def test_a_claim_under_a_marked_main_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    tag = MAIN.replace('"content"', '"content d-none"')
    item = f"{tag} {CI_SECTION} <ul> <li>"
    figures = f"{tag} {FIGURES_SECTION}"
    assert failures(_edited((MAIN, tag))) == [
        *_unread((DEPLOY, REDRAWN), ITEMS, item),
        _not_once(REPLAY, FIGURES, 0, f"{figures} <p>"),
        *(
            _not_once(name, FIGURES, 0, item, f"{figures} <p>")
            for name in (TWIN, RIDGE, LABELS)
        ),
        *_unread(POPULATION_CLAIMS, POPULATION, f"{figures} {POPULATION_SECTION} <p>"),
    ]


WRAPPERS = {
    "a_callout": '<div class="callout callout-style-default callout-note">',
    "a_plain_div": "<div>",
    "a_block_quote": "<blockquote>",
    "a_closed_details": "<details>",
}


@pytest.mark.parametrize("tag", list(WRAPPERS.values()), ids=list(WRAPPERS))
def test_a_claim_inside_another_element_is_not_its_sections_paragraph(
    failures: Callable[[str], list[str]], tag: str
) -> None:
    close = f"</{tag[1:].split()[0].rstrip('>')}>"
    page = _edited(
        _before(REPLAY_PARAGRAPH, f"{tag}\n"), (REPLAY_END, f"{REPLAY_END}\n{close}")
    )
    assert failures(page) == _replay_unread(f"{FIGURES_SECTION} {tag} <p>")


# --- a claim is read in its own section ---------------------------------------


def _heading(level: int, identifier: str, title: str, classes: str = "") -> str:
    """A section's start and heading as Quarto writes them."""
    return (
        f'<section id="{identifier}" class="level{level}{classes}">\n'
        f'<h{level} class="anchored" data-anchor-id="{identifier}">{title}</h{level}>\n'
    )


def test_a_replay_data_paragraph_under_another_heading_has_left_its_section(
    failures: Callable[[str], list[str]],
) -> None:
    """As Quarto renders a second-level heading put above the paragraph: the
    section of the figures ends there."""
    heading = _heading(2, "archived-notes", "Archived notes")
    page = _edited(_before(REPLAY_PARAGRAPH, f"</section>\n{heading}"))
    notes = '<section id="archived-notes" class="level2">'
    assert failures(page) == _replay_unread(f"{notes} <p>")


def test_the_deploy_item_under_another_heading_has_left_ci(
    failures: Callable[[str], list[str]],
) -> None:
    heading = _heading(2, "local-runs", "Local runs")
    page = _edited((CI_LIST, f"{CI_LIST[:-4]}</section>\n{heading}<ul>"))
    runs = '<section id="local-runs" class="level2">'
    assert failures(page) == _unread((DEPLOY, REDRAWN), ITEMS, f"{runs} <ul> <li>")


def test_a_population_paragraph_in_a_hidden_subsection_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """As Quarto renders ``#### Implementation notes {.d-none}`` above the
    departures paragraph and ``#### Timing`` under it."""
    page = _edited(
        _before(
            DEPARTURES_START,
            _heading(4, "implementation-notes", "Implementation notes", " d-none"),
        ),
        _before(TIMING_PARAGRAPH, f"</section>\n{_heading(4, 'timing', 'Timing')}"),
        ("</section>\n</section>\n", "</section>\n</section>\n</section>\n"),
    )
    notes = '<section id="implementation-notes" class="level4 d-none">'
    place = f"{FIGURES_SECTION} {POPULATION_SECTION} {notes} <p>"
    assert failures(page) == _unread(POPULATION_CLAIMS, POPULATION, place)


@pytest.mark.parametrize(
    ("old", "new", "count"),
    [
        (CI_SECTION, f'<div id="ci"></div>\n{CI_SECTION}', 2),
        (CI_SECTION, '<section id="workflows" class="level2">', 0),
    ],
    ids=["two", "none"],
)
def test_a_home_is_the_one_element_with_its_id(
    failures: Callable[[str], list[str]], old: str, new: str, count: int
) -> None:
    assert failures(_edited((old, new))) == [
        f"{PAGE}: claim {claim!r}: {count} elements with the id 'ci'"
        for claim in (DEPLOY, REDRAWN)
    ]


# --- a claim is read a set number of times in all the page's text -------------


def _departures_paragraph() -> str:
    found = re.search(r"<p>The implementation departs.*?</p>\n", RENDERED, re.S)
    assert found is not None
    return found.group()


def test_a_population_paragraph_shown_twice_is_one_too_many(
    failures: Callable[[str], list[str]],
) -> None:
    page = _edited(_before(TIMING_PARAGRAPH, _departures_paragraph()))
    assert failures(page) == [
        failure
        for claim in POPULATION_CLAIMS
        for failure in (_not_once(claim, POPULATION, 2), _in_all(claim, 2))
    ]


def test_a_second_paragraph_on_the_departures_is_one_too_many(
    failures: Callable[[str], list[str]],
) -> None:
    """A contradiction in the same words: the passage is still there, whole
    and once, and the words that name its subject are read twice."""
    second = (
        "<p>In the current release, the implementation departs from the August "
        "design only in file paths: each case stores its posterior median.</p>\n"
    )
    assert failures(_edited(_before(TIMING_PARAGRAPH, second))) == [
        _not_once(DEPARTS, POPULATION, 2),
        _in_all(DEPARTS, 2),
        _not_once(AUGUST, POPULATION, 2),
        _in_all(AUGUST, 2),
    ]


# A second "redrawn at deploy time", each put before the CI section. The
# first two are read through a footnote's mark and through hiding: all the
# page's text is read, whatever hides it.
FOOTNOTE = (
    '<a href="#fn1" class="footnote-ref" id="fnref1" role="doc-noteref">'
    "<sup>1</sup></a>"
)
SECOND_COPIES = {
    "with_a_footnote_mark": f"<p>Redrawn at deploy{FOOTNOTE} time, by hand.</p>",
    "hidden": "<p hidden>Redrawn at deploy time, by hand.</p>",
    "in_a_caption": (
        "<figure><figcaption>Redrawn at deploy time.</figcaption></figure>"
    ),
    "in_a_table_cell": "<table><tr><td>Redrawn at deploy time.</td></tr></table>",
    "in_a_code_block": "<pre><code>- redrawn at deploy time</code></pre>",
    "in_a_heading": "<h2>Redrawn at deploy time</h2>",
}


@pytest.mark.parametrize("copy", list(SECOND_COPIES.values()), ids=list(SECOND_COPIES))
def test_a_second_copy_anywhere_is_one_too_many(
    failures: Callable[[str], list[str]], copy: str
) -> None:
    page = _edited(_before(CI_SECTION, f"{copy}\n"))
    assert failures(page) == [_in_all(REDRAWN, 2)]


def test_a_script_is_code_and_no_copy(failures: Callable[[str], list[str]]) -> None:
    script = '<script>const note = "redrawn at deploy time";</script>\n'
    assert failures(_edited(_before(CI_SECTION, script))) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (REPLAY_END, ".</p>", [_not_once(REPLAY, FIGURES), _in_all(REPLAY, 0)]),
        (
            "the ridge figure on Point or Blob? and the label-switching",
            "the label-switching",
            [_not_once(DEPLOY, ITEMS), _in_all(DEPLOY, 0), _in_all(RIDGE, 1, 2)],
        ),
        (
            " Fisher diagnostics,",
            "",
            [_not_once(DEPARTURES, POPULATION), _in_all(DEPARTURES, 0)],
        ),
    ],
    ids=["of_the_replay_passage", "of_the_deploy_item", "of_the_departures"],
)
def test_a_clause_gone_from_a_passage_fails_it(
    failures: Callable[[str], list[str]], old: str, new: str, expected: list[str]
) -> None:
    assert failures(_edited((old, new))) == expected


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
    page = _edited(_before(anchor, f"<style>{HIDE_CI}</style>\n"))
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
    page = _edited(_before(CI_SECTION, f"<style>\n{HIDE_CI}\n\n</style>\n"))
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
    page = _edited(_before("</head>", f'<link rel="stylesheet" href="{href}">\n'))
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
    """Only this catches a page that sets its own theme: its compiled
    stylesheets have the site's names but for the hash, so its links pass."""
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

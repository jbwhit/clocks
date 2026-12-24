"""Tests of the rendered-site claim check: where a claim is read
(``EXPECTED_CLAIMS`` in ``scripts/check_site_figures.py``).

Every case runs the real manifest on the rendered page of
``tests/_rendered_claims.py``, edited as a change to the page's source would
change its render, and names every failure the check then reports. How often
all the page's text reads a claim is in ``tests/test_check_site_copies.py``,
and the styles and stylesheets of such a page are in
``tests/test_check_site_styles.py``.

What the check does not see is its module doc's limit: a rule in one of the
site's own stylesheets, or a script, can hide a claim it reads as shown.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from _rendered_claims import (
    CI_LIST,
    CI_SECTION,
    CLAIMS,
    DEPARTURES_START,
    DEPLOY,
    FIGURES,
    FIGURES_SECTION,
    ITEMS,
    LABELS,
    PAGE,
    POINT_COMPARISON,
    POPULATION,
    POPULATION_CLAIMS,
    POPULATION_SECTION,
    REAL_FIGURES,
    REDRAWN,
    REDRAWN_AT,
    RENDERED,
    REPLAY,
    REPLAY_END,
    REPLAY_PARAGRAPH,
    RIDGE,
    SITE_YML_ITEM,
    SURVIVING,
    TIMING_PARAGRAPH,
    TWIN,
    UNCERTAINTY_CLAIMS,
    UNCERTAINTY_HOME,
    UNCERTAINTY_SECTION,
    before,
    check_site_figures,
    edited,
    in_all,
    not_once,
    replay_unread,
    site_failures,
    unread,
)
from test_generated_assets import (
    REPLAY_DATA_ENDING,
    UNCERTAINTY_DIAGNOSTIC,
    _deploy_item,
)
from test_site_figure_style import POPULATION_DEPARTURES


@pytest.fixture
def failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], list[str]]:
    return site_failures(tmp_path, monkeypatch)


def test_the_rendered_page_passes(failures: Callable[[str], list[str]]) -> None:
    assert failures(RENDERED) == []


def test_the_real_claims_are_of_a_listed_page() -> None:
    """The manifest read here is the real one: no fixture of this file, or of
    ``tests/_rendered_claims.py``, replaces it."""
    claims = check_site_figures.EXPECTED_CLAIMS
    assert set(claims) == {PAGE} and set(claims) <= set(REAL_FIGURES)
    assert len(CLAIMS) == 14
    for claim in CLAIMS:
        assert check_site_figures._CLAIM_WORD.findall(claim.phrase), claim
        assert claim.home and 1 <= claim.inside <= claim.shown, claim
        assert claim.element in check_site_figures._ELEMENT_PATHS, claim


def _shown(text: str) -> str:
    """A source passage as the rendered page shows it: a link's destination
    is not text."""
    return re.sub(r"\]\([^()\s]*\)", "]", text)


def _words(text: str) -> list[str]:
    return check_site_figures._CLAIM_WORD.findall(_shown(text).casefold())


def test_the_rendered_passages_are_the_source_passages() -> None:
    """Each passage of the rendered-site check is, word for word, the passage
    the source tests pin, with no rendered page in between: otherwise the
    site check would hold the page to other words than the brief's. And the
    pinned source passages alone read every claim as often as the page must
    show it, and its own home's passage as often as its home must: so no
    count leaves room for a mention the passages do not make."""
    passages = {c.home: c for c in CLAIMS if len(_words(c.phrase)) > 20}
    deploy, replay, departures, uncertainty = (
        passages[home]
        for home in (
            "ci",
            "sec-figures",
            "sec-population-study",
            "sec-population-uncertainty",
        )
    )
    assert _words(deploy.phrase) == _words(_deploy_item())
    ending = _words(REPLAY_DATA_ENDING)
    assert _words(replay.phrase) == ending[-len(_words(replay.phrase)) :]
    assert _words(replay.phrase)[:3] == ["the", "twin", "profile"]
    assert _words(departures.phrase) == _words(POPULATION_DEPARTURES)
    assert _words(uncertainty.phrase) == _words(UNCERTAINTY_DIAGNOSTIC)
    pinned = {
        "ci": _deploy_item(),
        "sec-figures": REPLAY_DATA_ENDING,
        "sec-population-study": POPULATION_DEPARTURES,
        "sec-population-uncertainty": UNCERTAINTY_DIAGNOSTIC,
    }
    for claim in CLAIMS:
        times = {
            home: check_site_figures._times_read(_shown(passage), claim)
            for home, passage in pinned.items()
        }
        assert times[claim.home] == claim.inside, claim
        assert sum(times.values()) == claim.shown, claim


# --- one element holds a claim, whole ----------------------------------------

HEADERS = (
    '<table class="caption-top table">\n<thead>\n<tr class="header">\n'
    "<th>Redrawn at</th>\n<th>Deploy time</th>\n</tr>\n</thead>\n<tbody>\n"
    '<tr class="odd">\n<td>Each push</td>\n<td>A few minutes</td>\n</tr>\n'
    "</tbody>\n</table>\n"
)
GONE = [
    not_once(DEPLOY, ITEMS),
    in_all(DEPLOY, 0),
    not_once(REDRAWN, ITEMS),
    in_all(REDRAWN, 0),
]


def test_a_claim_split_across_two_list_items_is_read_nowhere(
    failures: Callable[[str], list[str]],
) -> None:
    page = edited((REDRAWN_AT, "is redrawn at </li>\n<li>deploy time: the six"))
    assert failures(page) == GONE


def test_a_claim_split_across_two_table_headers_is_read_nowhere(
    failures: Callable[[str], list[str]],
) -> None:
    """The item no longer makes the claim, and the two headers together
    would: read across cells, all the page's text would have it once."""
    on_demand = (REDRAWN_AT, "is redrawn on demand: the six")
    assert failures(edited(on_demand, before(CI_SECTION, HEADERS))) == GONE
    # Beside the claim itself, the two headers are no second copy of it.
    assert failures(edited(before(CI_SECTION, HEADERS))) == []


def test_a_claim_is_read_through_inline_tags_capitals_and_line_breaks(
    failures: Callable[[str], list[str]],
) -> None:
    marked_up = "is RE<b>DRAWN</b>\nat <em>deploy</em><br>time: the&nbsp;six"
    assert failures(edited((REDRAWN_AT, marked_up))) == []


def test_a_loose_lists_item_is_its_paragraph(
    failures: Callable[[str], list[str]],
) -> None:
    page = edited(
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
    assert failures(edited((CI_SECTION, tag))) == unread(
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
    assert failures(edited((old, new))) == unread((DEPLOY, REDRAWN), ITEMS, place)


def test_a_claim_under_a_section_with_an_inline_display_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """The mark is on the section around the claim's own: every claim of
    the page below it goes unread."""
    tag = '<section id="sec-figures" class="level2" style="display: none">'
    assert failures(edited((FIGURES_SECTION, tag))) == [
        *replay_unread(f"{tag} <p>"),
        *unread(POPULATION_CLAIMS, POPULATION, f"{tag} {POPULATION_SECTION} <p>"),
        *unread(
            UNCERTAINTY_CLAIMS, UNCERTAINTY_HOME, f"{tag} {UNCERTAINTY_SECTION} <p>"
        ),
    ]


def test_a_claim_through_a_marked_inline_element_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """All the page's text still has the claim once; its home does not show
    it, because one of its words is inside an inline element that carries a
    class."""
    span = '<span class="d-none">'
    page = edited((REDRAWN_AT, f"is redrawn at {span}deploy</span> time: the six"))
    assert failures(page) == unread(
        (DEPLOY, REDRAWN), ITEMS, f"{CI_SECTION} <ul> <li> {span}"
    )


@pytest.mark.parametrize("tag", ["del", "s"])
def test_a_claim_struck_through_is_not_read(
    failures: Callable[[str], list[str]], tag: str
) -> None:
    """As Pandoc renders ``~~redrawn at deploy time~~``, with ``<del>``: the
    item has the words, and takes them back. All the page's text still has
    the claim once."""
    struck = f"is <{tag}>redrawn at deploy time</{tag}>: the six"
    assert failures(edited((REDRAWN_AT, struck))) == unread(
        (DEPLOY, REDRAWN), ITEMS, f"{CI_SECTION} <ul> <li> <{tag}>"
    )


MAIN = '<main class="content" id="quarto-document-content" tabindex="-1">'


def test_quartos_layout_classes_for_a_margin_note_leave_a_claim_read(
    failures: Callable[[str], list[str]],
) -> None:
    """As Quarto renders a note in the margin of the CI section (measured):
    ``<main>`` and that section gain two layout classes."""
    page = edited(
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
    assert failures(edited((MAIN, tag))) == [
        *unread((DEPLOY, REDRAWN), ITEMS, item),
        not_once(REPLAY, FIGURES, 0, f"{figures} <p>"),
        not_once(SURVIVING, FIGURES, 0, f"{figures} <p>"),
        *(
            not_once(name, FIGURES, 0, item, f"{figures} <p>")
            for name in (TWIN, RIDGE, LABELS, POINT_COMPARISON)
        ),
        *unread(POPULATION_CLAIMS, POPULATION, f"{figures} {POPULATION_SECTION} <p>"),
        *unread(
            UNCERTAINTY_CLAIMS,
            UNCERTAINTY_HOME,
            f"{figures} {UNCERTAINTY_SECTION} <p>",
        ),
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
    page = edited(
        before(REPLAY_PARAGRAPH, f"{tag}\n"), (REPLAY_END, f"{REPLAY_END}\n{close}")
    )
    assert failures(page) == replay_unread(f"{FIGURES_SECTION} {tag} <p>")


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
    page = edited(before(REPLAY_PARAGRAPH, f"</section>\n{heading}"))
    notes = '<section id="archived-notes" class="level2">'
    assert failures(page) == replay_unread(f"{notes} <p>")


def test_the_deploy_item_under_another_heading_has_left_ci(
    failures: Callable[[str], list[str]],
) -> None:
    heading = _heading(2, "local-runs", "Local runs")
    page = edited((CI_LIST, f"{CI_LIST[:-4]}</section>\n{heading}<ul>"))
    runs = '<section id="local-runs" class="level2">'
    assert failures(page) == unread((DEPLOY, REDRAWN), ITEMS, f"{runs} <ul> <li>")


def test_a_population_paragraph_in_a_hidden_subsection_is_not_read(
    failures: Callable[[str], list[str]],
) -> None:
    """As Quarto renders ``#### Implementation notes {.d-none}`` above the
    departures paragraph and ``#### Timing`` under it."""
    page = edited(
        before(
            DEPARTURES_START,
            _heading(4, "implementation-notes", "Implementation notes", " d-none"),
        ),
        before(TIMING_PARAGRAPH, f"</section>\n{_heading(4, 'timing', 'Timing')}"),
        (
            f"</section>\n{UNCERTAINTY_SECTION}",
            f"</section>\n</section>\n{UNCERTAINTY_SECTION}",
        ),
    )
    notes = '<section id="implementation-notes" class="level4 d-none">'
    place = f"{FIGURES_SECTION} {POPULATION_SECTION} {notes} <p>"
    assert failures(page) == unread(POPULATION_CLAIMS, POPULATION, place)


def test_an_uncertainty_diagnostic_section_hidden_leaves_its_claims_unread(
    failures: Callable[[str], list[str]],
) -> None:
    tag = '<section id="sec-population-uncertainty" class="level3 d-none">'
    assert failures(edited((UNCERTAINTY_SECTION, tag))) == unread(
        UNCERTAINTY_CLAIMS, UNCERTAINTY_HOME, f"{FIGURES_SECTION} {tag} <p>"
    )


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
    assert failures(edited((old, new))) == [
        f"{PAGE}: claim {claim!r}: {count} elements with the id 'ci'"
        for claim in (DEPLOY, REDRAWN)
    ]

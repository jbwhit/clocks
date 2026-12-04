"""Tests of the rendered-site claim check: where a claim is read, and how
often (``EXPECTED_CLAIMS`` in ``scripts/check_site_figures.py``).

Every case runs the real manifest on the rendered page of
``tests/_rendered_claims.py``, edited as a change to the page's source would
change its render, and names every failure the check then reports. The
styles and stylesheets of such a page are in
``tests/test_check_site_styles.py``.

What the check does not see is its module doc's limit: a rule in one of the
site's own stylesheets, or a script, can hide a claim it reads as shown.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from _rendered_claims import (
    AUGUST,
    CI_LIST,
    CI_SECTION,
    CLAIMS,
    DEPARTS,
    DEPARTURES,
    DEPARTURES_START,
    DEPLOY,
    FIGURES,
    FIGURES_SECTION,
    ITEMS,
    LABELS,
    PAGE,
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
    TIMING_PARAGRAPH,
    TWIN,
    before,
    check_site_figures,
    edited,
    in_all,
    not_once,
    replay_unread,
    site_failures,
    unread,
)
from test_generated_assets import REPLAY_DATA_ENDING, _deploy_item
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
    """Each passage of the rendered-site check is, word for word, the passage
    the source tests pin, with no rendered page in between: otherwise the
    site check would hold the page to other words than the brief's. And each
    shorter claim is read in the passages alone as often as the page must
    show it, once in its own home's."""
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
        *(
            not_once(name, FIGURES, 0, item, f"{figures} <p>")
            for name in (TWIN, RIDGE, LABELS)
        ),
        *unread(POPULATION_CLAIMS, POPULATION, f"{figures} {POPULATION_SECTION} <p>"),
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
        ("</section>\n</section>\n", "</section>\n</section>\n</section>\n"),
    )
    notes = '<section id="implementation-notes" class="level4 d-none">'
    place = f"{FIGURES_SECTION} {POPULATION_SECTION} {notes} <p>"
    assert failures(page) == unread(POPULATION_CLAIMS, POPULATION, place)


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


# --- a claim is read a set number of times in all the page's text -------------


def _departures_paragraph() -> str:
    found = re.search(r"<p>The implementation departs.*?</p>\n", RENDERED, re.S)
    assert found is not None
    return found.group()


def test_a_population_paragraph_shown_twice_is_one_too_many(
    failures: Callable[[str], list[str]],
) -> None:
    page = edited(before(TIMING_PARAGRAPH, _departures_paragraph()))
    assert failures(page) == [
        failure
        for claim in POPULATION_CLAIMS
        for failure in (not_once(claim, POPULATION, 2), in_all(claim, 2))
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
    assert failures(edited(before(TIMING_PARAGRAPH, second))) == [
        not_once(DEPARTS, POPULATION, 2),
        in_all(DEPARTS, 2),
        not_once(AUGUST, POPULATION, 2),
        in_all(AUGUST, 2),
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
    page = edited(before(CI_SECTION, f"{copy}\n"))
    assert failures(page) == [in_all(REDRAWN, 2)]


def test_a_script_is_code_and_no_copy(failures: Callable[[str], list[str]]) -> None:
    script = '<script>const note = "redrawn at deploy time";</script>\n'
    assert failures(edited(before(CI_SECTION, script))) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (REPLAY_END, ".</p>", [not_once(REPLAY, FIGURES), in_all(REPLAY, 0)]),
        (
            "the ridge figure on Point or Blob? and the label-switching",
            "the label-switching",
            [not_once(DEPLOY, ITEMS), in_all(DEPLOY, 0), in_all(RIDGE, 1, 2)],
        ),
        (
            " Fisher diagnostics,",
            "",
            [not_once(DEPARTURES, POPULATION), in_all(DEPARTURES, 0)],
        ),
    ],
    ids=["of_the_replay_passage", "of_the_deploy_item", "of_the_departures"],
)
def test_a_clause_gone_from_a_passage_fails_it(
    failures: Callable[[str], list[str]], old: str, new: str, expected: list[str]
) -> None:
    assert failures(edited((old, new))) == expected

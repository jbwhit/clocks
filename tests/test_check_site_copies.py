"""Tests of the rendered-site claim check: how often all a page's text reads
a claim (``Claim.shown`` in ``scripts/check_site_figures.py``).

A second copy of a claim, a second sentence on a claim's subject and a clause
gone from a passage each change a count. Every case runs the real manifest on
the rendered page of ``tests/_rendered_claims.py`` and names every failure.
Where a claim is read is in ``tests/test_check_site_claims.py``.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from _rendered_claims import (
    AUGUST,
    CI_SECTION,
    DEPARTS,
    DEPARTURES,
    DEPLOY,
    FIGURES,
    ITEMS,
    LABELS,
    POINT_COMPARISON,
    POPULATION,
    POPULATION_CLAIMS,
    POST_RELEASE,
    REDRAWN,
    RENDERED,
    REPLAY,
    REPLAY_END,
    RIDGE,
    SURVIVING,
    TIMING_PARAGRAPH,
    TWIN,
    UNCERTAINTY,
    UNCERTAINTY_HOME,
    before,
    edited,
    in_all,
    not_once,
    site_failures,
)


@pytest.fixture
def failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], list[str]]:
    return site_failures(tmp_path, monkeypatch)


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
# first two are read through a footnote's mark and through hiding, and the
# last though it is struck through: all the page's text is read, whatever
# hides it or takes it back.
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
    "struck_through": "<p><del>Redrawn at deploy time</del>, by hand.</p>",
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
        (
            ", where cross-platform drift is unmeasured",
            "",
            [not_once(UNCERTAINTY, UNCERTAINTY_HOME), in_all(UNCERTAINTY, 0)],
        ),
    ],
    ids=[
        "of_the_replay_passage",
        "of_the_deploy_item",
        "of_the_departures",
        "of_the_uncertainty_diagnostic",
    ],
)
def test_a_clause_gone_from_a_passage_fails_it(
    failures: Callable[[str], list[str]], old: str, new: str, expected: list[str]
) -> None:
    assert failures(edited((old, new))) == expected


# A second sentence on a subject of the Replay data paragraph. The pinned
# passage stays whole and is read once, so only the count of the word that
# names the subject can tell: each as the paragraph says it, and how often
# the page reads it as rendered (measured).
SECOND_SENTENCES = {
    "on_the_ridge": ("The ridge is drawn by hand.", RIDGE, 1, 2),
    "on_label_switching": ("Label switching is drawn by hand.", LABELS, 1, 2),
    "on_the_twin_profile": ("The twin profile is set by hand.", TWIN, 3, 4),
    "on_the_point_comparison": (
        "The point comparison is drawn by hand.",
        POINT_COMPARISON,
        1,
        2,
    ),
    "on_the_surviving_worlds": (
        "The surviving worlds are drawn from a sketch.",
        SURVIVING,
        1,
        1,
    ),
}
AFTER_REPLAY_DATA = "<p>Taken together:"


@pytest.mark.parametrize(
    ("sentence", "subject", "in_home", "shown"),
    list(SECOND_SENTENCES.values()),
    ids=list(SECOND_SENTENCES),
)
def test_a_second_sentence_on_a_replay_data_subject_is_one_too_many(
    failures: Callable[[str], list[str]],
    sentence: str,
    subject: str,
    in_home: int,
    shown: int,
) -> None:
    """Beside the intact passage, as a paragraph of the same section, it is
    one more reading in the subject's home and in all; anywhere else on the
    page, one more in all. A home failure also names the CI list's item,
    which names every subject but the surviving worlds."""
    item = () if subject == SURVIVING else (f"{CI_SECTION} <ul> <li>",)
    beside = edited(before(AFTER_REPLAY_DATA, f"<p>{sentence}</p>\n"))
    assert failures(beside) == [
        not_once(subject, FIGURES, in_home + 1, *item),
        in_all(subject, shown + 1, shown),
    ]
    elsewhere = edited(before(CI_SECTION, f"<p>{sentence}</p>\n"))
    assert failures(elsewhere) == [in_all(subject, shown + 1, shown)]


def test_a_second_mention_of_the_post_release_diagnostic_is_one_too_many(
    failures: Callable[[str], list[str]],
) -> None:
    sentence = "<p>The post-release diagnostic proves the clouds match.</p>\n"
    beside = edited(before("<p>From the release’s posterior means,", sentence))
    assert failures(beside) == [
        not_once(POST_RELEASE, UNCERTAINTY_HOME, 2),
        in_all(POST_RELEASE, 2),
    ]
    elsewhere = edited(before(CI_SECTION, sentence))
    assert failures(elsewhere) == [in_all(POST_RELEASE, 2)]

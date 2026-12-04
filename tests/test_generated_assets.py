"""Contracts for the corrected generated evidence shipped by Task 11."""

import importlib.util
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from statistics import median

import pytest
from test_site_figure_style import (
    _ATX_HEADING,
    _plain_section_blocks,
    _raw_blocks,
    _read_count,
)

from clocks import _blob_figures
from clocks._demos import demo_model_comparison
from clocks._model_study import (
    MAIN_PARTICLES,
    MAIN_SEEDS,
    ONE_MASS_M,
    ONE_MASS_X,
    TENFOLD_PARTICLES,
    TENFOLD_SEEDS,
)
from clocks._replay import DEMOS, load_replay

ROOT = Path(__file__).parents[1]
ASSETS = ROOT / "assets"
SITE_ASSETS = ROOT / "site/assets"
# The rendered-site check, loaded by path as tests/test_site_figure_style.py
# loads it, for its REPLAY_CSS.
_CHECKER = ROOT / "scripts" / "check_site_figures.py"
_CHECKER_SPEC = importlib.util.spec_from_file_location("check_site_figures", _CHECKER)
assert _CHECKER_SPEC is not None and _CHECKER_SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_CHECKER_SPEC)
_CHECKER_SPEC.loader.exec_module(check_site_figures)

RETIRED_VISUALS = {
    "demo_density.png": (
        "a7a6e6e9628640ac08e89152b8471d37db981c264380ba567634032a0f59dc7a"
    ),
    "echolocation_range_study.png": (
        "6d62a1c88c78837299bb434e66574d6930eef24c6cf9805e42ec66e141dd86bc"
    ),
    "demo_1d.gif": "417ae3523e95e85e91feca7f67e2a8bc7347006883ea27b1101f0cc164477483",
    "demo_2d.gif": "eb581e327d950d7bedce87f28c383c35aa38e99792291d5ace2291ae090e1a3b",
    "demo_multi_mass.gif": (
        "bb2a3a2a74270114a516133cf2b8ef9484eb1bbc2d40b542d42d54013e30f8ad"
    ),
    "demo_multi_mass_2d.gif": (
        "ecce3ca3187010d73f5ea651826f43a1e2057ad24a45f8ad040d14979cdaa967"
    ),
    "demo_model_comparison.gif": (
        "27af99630edf6578e635d60cfd2f085442f8429ca008ce25afc935b823c6c9f2"
    ),
    "demo_echolocation_3d.gif": (
        "5df30d7c052c3e366216866c9b0ecc991cc777467515dd1c7699de743413d34f"
    ),
}
ECHO_CERT_SOURCE_HASH = (
    "a4c6b1b7c3c2fce273aaa19f01289e6ca34de2ed8d633f827e798e1af4f47941"
)


def test_certified_range_json_matches_raw_hash_and_tracked_records() -> None:
    shipped_path = ASSETS / "echolocation_range_study.json"
    tracked_path = ROOT / "docs/calibration/echolocation_range_certification.json"
    shipped_bytes = shipped_path.read_bytes()
    shipped = json.loads(shipped_bytes)
    tracked = json.loads(tracked_path.read_text())

    assert sha256(shipped_bytes).hexdigest() == ECHO_CERT_SOURCE_HASH
    assert shipped["seed_block"] == 400
    assert shipped["seed_role"] == "protected"
    assert shipped["seeds"] == list(range(400, 412))
    assert len(shipped["results"]) == 72
    assert shipped["results"] == tracked["results"]
    assert tracked["source"] == {
        "format": "schema_v1",
        "sha256": ECHO_CERT_SOURCE_HASH,
    }


def _certified_range_summary() -> tuple[str, str, str]:
    """Pass counts by range, overall total, and far/close median std ratio."""
    study = json.loads(
        (ROOT / "docs/calibration/echolocation_range_certification.json").read_text()
    )
    runs_by_range = [
        [run for run in study["results"] if run["range_r"] == range_r]
        for range_r in study["ranges"]
    ]
    counts = [sum(run["passed"] for run in runs) for runs in runs_by_range]
    close_std = median(run["pos_std"] for run in runs_by_range[0])
    far_std = median(run["pos_std"] for run in runs_by_range[-1])
    return (
        ", ".join(str(count) for count in counts),
        f"{sum(counts)}/{len(study['results'])}",
        f"{far_std / close_std:.3f}",
    )


def test_current_prose_identifies_corrected_assets_and_honest_model_results() -> None:
    report = (ROOT / "docs/2026-08-16-development-calibration.md").read_text()
    echo_story = " ".join(
        (ROOT / "site/story/gravitational-echolocation.qmd").read_text().split()
    )
    model_story = (ROOT / "site/story/how-many-masses.qmd").read_text()
    provenance = " ".join(
        (ROOT / "site/reproduce/reproducibility.qmd").read_text().split()
    )
    current_asset_pages = [
        ROOT / "README.md",
        ROOT / "site/index.qmd",
        ROOT / "site/reproduce/reproducibility.qmd",
        ROOT / "site/story/the-search.qmd",
        ROOT / "site/story/where-to-put-the-clocks.qmd",
        ROOT / "site/story/two-hidden-masses.qmd",
        ROOT / "site/story/how-many-masses.qmd",
        ROOT / "site/story/point-or-blob.qmd",
        ROOT / "site/story/gravitational-echolocation.qmd",
    ]

    assert "a1b016b" in report
    # The exact protocol record lives on the Reproducibility page; the story
    # pages state the results in plain words and link there. The test
    # searches whitespace-normalized prose for the passages below. The pass
    # counts, the overall total and the std ratio are computed from the
    # certification artifact; the 12/12 figures and factor 20 are literals.
    pass_counts, total, std_ratio = _certified_range_summary()
    assert pass_counts == "12, 12, 11, 8, 3, 0"
    # The story page no longer types the range study's pass counts: the
    # figure draws them, and the Reproducibility record below states them.
    assert "Pass counts out of twelve" not in echo_story
    assert pass_counts not in echo_story
    assert (
        f"The frozen cell passed {total} cases overall; pass counts from close "
        f"to far were {pass_counts}. The close range passed 12/12. The far/close "
        f"median position-standard-deviation ratio was {std_ratio}, above the "
        "frozen factor 20 gate, and the 12/12 far-range three-standard-deviation "
        "coverage is retained as a diagnostic rather than promoted after "
        "inspection into a new gate."
    ) in provenance
    assert (
        "It does not estimate population reliability or justify a universal "
        "pass probability."
    ) in provenance
    model = load_replay(ASSETS / "replays/demo_model_comparison.npz")
    meta = model.meta
    ks = [int(k) for k in model.arrays["model_ks"]]
    final = model.arrays["model_posterior"][-1]
    p2, p3 = final[ks.index(2)], final[ks.index(3)]
    assert (
        "The animation on [How Many Masses?](../story/how-many-masses.qmd) replays "
        f"the packaged default run: {meta['n_observations']} observations, "
        f"{meta['n_particles']:,} particles per candidate, and seed {meta['seed']}. "
    ) in provenance
    assert (
        f"With K={meta['true_k']} truth, its final estimate is K=2: {p2:.4f} and "
        f"K=3: {p3:.4f}. "
    ) in provenance
    data = demo_model_comparison.scenario()
    assert (
        "The page's two figures and their spread summaries come from two "
        "fixed-data studies. The summaries are computed at each build, on a "
        "fixed simulated dataset per case. The two-mass study uses the "
        "animation's truth; the one-mass study places a single mass at "
        f"x = {ONE_MASS_X} with M = {ONE_MASS_M}. For each case, "
        f"{data.n_observations} observations are simulated once, with data seed "
        f"{data.seed}, and the comparison is run {len(MAIN_SEEDS)} times at "
        f"{MAIN_PARTICLES:,} particles per candidate (inference seeds "
        f"{MAIN_SEEDS[0]}–{MAIN_SEEDS[-1]}) and {len(TENFOLD_SEEDS)} times at "
        f"{TENFOLD_PARTICLES:,} (seeds {TENFOLD_SEEDS[0]}–{TENFOLD_SEEDS[-1]}). "
        "A run counts as led by the count with the highest estimated "
        "probability, a tie going to the smaller count. "
    ) in provenance
    assert MAIN_SEEDS == tuple(range(MAIN_SEEDS[0], MAIN_SEEDS[-1] + 1))
    assert TENFOLD_SEEDS == tuple(range(TENFOLD_SEEDS[0], TENFOLD_SEEDS[-1] + 1))
    assert (
        "so neither the clip's endpoint nor any run's estimate is a claim about "
        "which model generated the data."
    ) in provenance
    assert "25-observation" not in provenance
    assert "400-particle" not in provenance
    assert (
        "A different finite data horizon changes the evidence supplied by the "
        "noisy realization, and a different finite-particle budget changes the "
        "Monte Carlo estimate of that evidence."
    ) in provenance
    assert "as the verdict shows" not in model_story
    for page in current_asset_pages:
        text = page.read_text().casefold()
        assert "pre-remediation" not in text
        assert "pending task 11" not in text
        assert "asset regeneration remains pending" not in text


PROVENANCE_VOCABULARY = (
    "committed gif",
    "committed png",
    "packaged default",
    "one-shot",
    "certif",
    "seed-block 400",
    "400–411",
    "population reliability",
    "committed replay",
    "replay file",
)


@pytest.mark.parametrize(
    "page",
    sorted([ROOT / "site/index.qmd", *(ROOT / "site/story").glob("*.qmd")]),
    ids=lambda page: page.name,
)
def test_story_pages_leave_provenance_to_the_reproducibility_page(
    page: Path,
) -> None:
    text = " ".join(page.read_text().casefold().split())

    for phrase in PROVENANCE_VOCABULARY:
        assert phrase not in text, f"{page.name} carries provenance text: {phrase!r}"


def test_landing_page_links_to_the_figure_provenance_section() -> None:
    landing = (ROOT / "site/index.qmd").read_text()
    provenance = (ROOT / "site/reproduce/reproducibility.qmd").read_text()

    assert "reproduce/reproducibility.qmd#sec-figures" in landing
    assert "{#sec-figures}" in provenance


def test_echolocation_links_to_the_population_study_section() -> None:
    story = (ROOT / "site/story/gravitational-echolocation.qmd").read_text()
    link = "../reproduce/reproducibility.qmd#sec-population-study"
    assert story.count(f"]({link})") == 1
    assert "../reproduce/reproducibility.qmd#sec-figures" in story


@pytest.mark.parametrize(
    ("name", "expected_hash"), RETIRED_VISUALS.items(), ids=list(RETIRED_VISUALS)
)
def test_retired_visuals_are_gone_but_recorded(name: str, expected_hash: str) -> None:
    report = (ROOT / "docs/2026-08-16-development-calibration.md").read_text()

    assert not (ASSETS / name).exists()
    assert not (SITE_ASSETS / name).exists()
    assert f"| `{name}` | `{expected_hash}` |" in report.splitlines()
    assert re.search(
        rf"`{re.escape(name)}` was removed from both trees on \d{{4}}-\d{{2}}-\d{{2}};",
        report,
    )


def _reproducibility_page() -> str:
    return (ROOT / "site/reproduce/reproducibility.qmd").read_text()


def test_density_provenance_names_its_run() -> None:
    meta = load_replay(ROOT / "assets/replays/demo_density.npz").meta
    page = " ".join(_reproducibility_page().split())

    assert (
        "**Replay data.** Each animation, and the density figure on "
        "[Point or Blob?](../story/point-or-blob.qmd), is drawn when the "
        "site is built, from `assets/replays/<name>.npz`, the recorder's archive of "
        "that demo's packaged run. "
    ) in page
    assert (
        f"For the density demo that is {meta['n_observations']} observations, "
        f"{meta['n_particles']:,} particles and seed {meta['seed']}. "
    ) in page
    assert "density PNG" not in page


def test_the_cloud_size_in_the_prose_is_the_archives() -> None:
    meta = load_replay(ROOT / "assets/replays/demo_density.npz").meta
    size = meta["cloud_size"]
    reproducibility = " ".join(_reproducibility_page().split())
    page = (ROOT / "site/story/point-or-blob.qmd").read_text()
    story = " ".join(page.split())
    caption = f"from {size} particles sampled from the final posterior"
    # The trace the builder draws (test_traces_follow_the_archive): a mean, not
    # a median, with a one-standard-deviation band.
    trace = (
        "posterior mean after each observation, with a band of one standard deviation"
    )

    assert f"a {size}-particle sample for display" in reproducibility
    assert story.count(caption) == 2
    captions = [line for line in page.splitlines() if caption in line]
    assert len(captions) == 2
    assert all(trace in line for line in captions)
    # The density cell's two alt entries describe the same trace.
    alts = [line for line in page.splitlines() if "A wide panel above three" in line]
    assert len(alts) == 2
    assert all(trace in line for line in alts)
    for archive in sorted((ASSETS / "replays").glob("*.npz")):
        replay = load_replay(archive)
        if "cloud" in replay.arrays:
            assert replay.meta["cloud_size"] == 500, archive.name
    model = load_replay(ASSETS / "replays/demo_model_comparison.npz")
    assert "cloud" not in model.arrays
    assert (
        "An archive of a filter run holds the configuration, seed and observations, "
        "a summary of the cloud before any observation and after each, and a "
        "500-particle sample for display. The model-comparison archive holds no "
        "cloud: it records each candidate's posterior probability, evidence and "
        "effective sample size after each observation, and each candidate's final "
        "estimate."
    ) in reproducibility


def test_range_study_provenance_names_its_source() -> None:
    page = " ".join(_reproducibility_page().split())

    assert (
        "The figure is drawn when the site is built, from the certified "
        "block-400 records in `assets/echolocation_range_study.json`. "
        "The frozen cell passed "
    ) in page
    assert "range-study PNG" not in page


# The readers of tests/test_site_figure_style.py, imported so that both files
# read the page one way. ``_plain_section_blocks`` is the body prose under one
# heading, outside every fenced block, of a page that is plain throughout, and
# ``_read_count`` counts a phrase as it is read, whatever its capitals,
# emphasis, entities or links.
CI_HEADING = "## CI"
FIGURES_HEADING = "## Where the figures come from {#sec-figures}"
SITE_YML_ITEM = "- [`site.yml`]"
REPLAY_DATA = "**Replay data.**"


def _own_block(page: str, heading: str, start: str) -> str:
    """The one block of the page's body prose under ``heading`` that starts
    with ``start``: a copy in another section, in a fenced example or in a
    cell's options is none, and neither is one on a page that hides text."""
    blocks = _plain_section_blocks(page, heading)
    found = [block for block in blocks if block.startswith(start)]
    assert len(found) == 1, f"{len(found)} blocks under {heading!r} start {start!r}"
    return found[0]


def _check_read(page: str, phrase: str, times: int) -> None:
    """``phrase`` must be read ``times`` times on the whole page, in or out
    of a fence (``_raw_blocks``), in any capitals or emphasis, with a word of
    it a link or not."""
    count = _read_count(_raw_blocks(page), phrase)
    assert count == times, f"{phrase!r} is read {count} times, not {times}"


def _edited(page: str, *swaps: tuple[str, str]) -> str:
    """``page`` with each ``old`` text, found once, replaced by its ``new``."""
    for old, new in swaps:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


def _in_an_example(passage: str) -> str:
    return f"~~~markdown\n\n{passage.strip()}\n\n~~~\n"


def _listed_plots() -> dict[str, int]:
    """Page -> how many plots the figure manifest lists for it, if any."""
    counts = {
        page: sum(figure.kind == "plot" for figure in figures)
        for page, figures in check_site_figures.EXPECTED_FIGURES.items()
    }
    return {page: count for page, count in counts.items() if count}


def _deploy_item() -> str:
    """The ``site.yml`` list item, whole, its count of animations read from
    the figure manifest's distinct clips."""
    clips = {
        figure.clip
        for figures in check_site_figures.EXPECTED_FIGURES.values()
        for figure in figures
        if figure.kind == "clip"
    }
    return (
        "- [`site.yml`](https://github.com/jbwhit/clocks/blob/main/.github/"
        "workflows/site.yml) is triggered by each push to `main` and re-renders "
        "and redeploys this site, "
        "so every figure and animation is redrawn at deploy time: the "
        f"{_NUMBER_WORDS[len(clips)]} "
        "animations and the density, range-study, population-study and "
        "direction-and-distance figures from committed data files; the figures "
        "on One Clock Is Not Enough and The Search, the ridge figure on Point or "
        "Blob? and the label-switching figure on Two Hidden Masses from the "
        "committed replay archives; the figure on Where to Put the Clocks and "
        "the twin-profile figure on Point or Blob? from a committed replay "
        "archive and the library; and the rest by running the model again from "
        "source."
    )


def _check_deploy_item(page: str) -> None:
    """The CI section's one ``site.yml`` item is the pinned text, whole, and
    no other text on the page says what is redrawn at deploy time."""
    item = _own_block(page, CI_HEADING, SITE_YML_ITEM)
    assert item == _deploy_item(), f"the site.yml item is {item!r}"
    _check_read(page, "redrawn at deploy time", 1)


def test_deploy_sentence_says_how_each_figure_is_redrawn() -> None:
    """Only this catches the deploy bullet filing a figure under the wrong
    source or miscounting the animations (``_check_deploy_item``)."""
    raw = _reproducibility_page()
    page = " ".join(raw.split())

    _check_deploy_item(raw)
    assert "most figures" not in page
    assert "demo GIFs" not in page
    assert "committed images" not in page
    assert "regenerated from source at deploy time" not in page
    assert "range-study PNG" not in page


def _raw_site_yml_item(page: str) -> str:
    """The ``site.yml`` item as the page writes it, lines and all."""
    found = re.search(r"^- \[`site\.yml`\].*?\n(?=- \[`site-check)", page, re.M | re.S)
    assert found is not None
    return found.group(0)


DEPLOY_EDITS = (
    "shown_only_in_an_example",
    "wrong_beside_a_right_example",
    "moved_out_of_its_section",
    "a_second_item",
    "a_second_claim_in_bold",
    "a_second_claim_in_a_reference_link",
    "a_second_claim_in_a_collapsed_link",
    "a_second_claim_in_a_shortcut_link",
    "a_second_claim_in_a_titled_link",
    "its_section_in_a_comment",
    "its_section_in_an_example",
)


@pytest.mark.parametrize("edit", DEPLOY_EDITS)
def test_the_deploy_item_must_be_the_pages_own_text(edit: str) -> None:
    """Only this catches the deploy binder accepting the pinned item from an
    example fence or from another section while the CI list says something
    else, or missing a second item or a second claim that differs in capitals
    and emphasis or has a link among its words, or reading the item from a
    section that a comment or an example opened above its heading hides."""
    page = _reproducibility_page()
    item = _raw_site_yml_item(page)
    figures = f"\n{FIGURES_HEADING}\n"
    with_example = (figures, f"\n{_in_an_example(item)}{figures}")
    copied = "- The `site.yml` workflow copies every figure from a committed image.\n"
    second_item = f"{SITE_YML_ITEM}(site.yml) copies every figure from an image.\n"
    ci = f"\n{CI_HEADING}\n"
    twice = "'redrawn at deploy time' is read 2 times, not 1"

    def second(deploy: str, label: str) -> tuple[str, str]:
        """A second claim under the CI list, its "deploy" written ``deploy``,
        with a definition for ``label`` under it."""
        claim = f"**Redrawn at {deploy} time**, every figure is copied."
        definition = f"{label}: https://github.com/jbwhit/clocks/actions"
        return figures, f"\n{claim}\n\n{definition}\n{figures}"

    no_item = f"0 blocks under {CI_HEADING!r} start {SITE_YML_ITEM!r}"
    edited, message = {
        "shown_only_in_an_example": (
            _edited(page, (item, copied), with_example),
            no_item,
        ),
        "wrong_beside_a_right_example": (
            _edited(page, ("the six animations", "the seven animations"), with_example),
            "the site.yml item is ",
        ),
        "moved_out_of_its_section": (
            _edited(
                page, (item, copied), (f"\n{CI_HEADING}\n", f"\n{item}\n{CI_HEADING}\n")
            ),
            no_item,
        ),
        "a_second_item": (
            _edited(page, (item, f"{item}{second_item}")),
            f"2 blocks under {CI_HEADING!r} start {SITE_YML_ITEM!r}",
        ),
        "a_second_claim_in_bold": (
            _edited(
                page,
                (
                    figures,
                    f"\n**Redrawn at deploy time**, every figure is copied.\n{figures}",
                ),
            ),
            twice,
        ),
        "a_second_claim_in_a_reference_link": (
            _edited(page, second("[deploy][workflow]", "[workflow]")),
            twice,
        ),
        "a_second_claim_in_a_collapsed_link": (
            _edited(page, second("[deploy][]", "[deploy]")),
            twice,
        ),
        "a_second_claim_in_a_shortcut_link": (
            _edited(page, second("[deploy]", "[deploy]")),
            twice,
        ),
        "a_second_claim_in_a_titled_link": (
            _edited(page, second('[deploy](https://example.org "Actions")', "[x]")),
            twice,
        ),
        "its_section_in_a_comment": (
            _edited(page, (ci, f"\n<!--\n{ci}"), (figures, f"\n-->\n{figures}")),
            "an HTML comment hides text from the reader",
        ),
        "its_section_in_an_example": (
            _edited(page, (ci, f"\n~~~markdown\n{ci}"), (figures, f"\n~~~\n{figures}")),
            f"0 heading lines {CI_HEADING!r}",
        ),
    }[edit]

    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_deploy_item(edited)


# A second claim whose "deploy" is a link with a title or destination that
# holds a closing bracket. Pandoc shows only "deploy" for each (measured).
LINKS_WITH_A_BRACKET = {
    "a_quoted_title": '[deploy](https://example.org "Step 1) Build")',
    "a_single_quoted_title": "[deploy](https://example.org 'Step 1) Build')",
    "a_bracketed_title": "[deploy](https://example.org (Step 1\\) Build))",
    "an_angled_destination": '[deploy](<https://example.org/a)b> "Build")',
    "a_title_on_the_next_line": '[deploy](https://example.org\n"Step 1) Build")',
    "quotes_in_a_title": '[deploy](https://example.org "a "b" c) d")',
}


@pytest.mark.parametrize(
    "deploy", list(LINKS_WITH_A_BRACKET.values()), ids=list(LINKS_WITH_A_BRACKET)
)
def test_a_second_deploy_claim_is_read_through_a_links_title(deploy: str) -> None:
    """Only this catches a second claim passing because the link among its
    words has a closing bracket inside its title or destination, where a
    reader that stops at the first bracket leaves the rest of the title
    between the words."""
    page = _reproducibility_page()
    figures = f"\n{FIGURES_HEADING}\n"
    claim = f"**Redrawn at {deploy} time**, every figure is copied."
    edited = _edited(page, (figures, f"\n{claim}\n{figures}"))

    message = "'redrawn at deploy time' is read 2 times, not 1"
    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_deploy_item(edited)


# A heading put above the pinned item, in each way Pandoc reads one (measured):
# the item then belongs to that heading's section and has left CI.
HEADINGS_ABOVE_THE_ITEM = {
    "one_space": "## Local runs",
    "two_spaces": "##  Local runs",
    "a_tab": "##\tLocal runs",
    "closing_hashes": "## Local runs ##",
    "no_title": "##",
    "a_higher_level": "# Local runs",
}


@pytest.mark.parametrize(
    "heading",
    list(HEADINGS_ABOVE_THE_ITEM.values()),
    ids=list(HEADINGS_ABOVE_THE_ITEM),
)
def test_the_deploy_item_under_another_heading_has_left_ci(heading: str) -> None:
    """Only this catches the deploy binder reading the pinned item as CI's
    when a heading above it, however its hashes are spaced, has started
    another section."""
    assert _ATX_HEADING.fullmatch(heading)
    page = _reproducibility_page()
    item = _raw_site_yml_item(page)
    edited = _edited(page, (item, f"\n{heading}\n\n{item}"))

    message = f"0 blocks under {CI_HEADING!r} start {SITE_YML_ITEM!r}"
    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_deploy_item(edited)


def test_the_rendered_claims_are_the_source_pages() -> None:
    """Only this catches a phrase of the rendered-site check
    (``EXPECTED_CLAIMS``) that the page's source does not hold where the
    check will look: it would fail no test here, only the site check after
    the next render. Each phrase is read in the source as often as the
    rendered page must show it, and once in its home."""
    page = _reproducibility_page()
    claims = check_site_figures.EXPECTED_CLAIMS["reproduce/reproducibility.html"]
    assert {claim.home for claim in claims} == {"", "ci"}
    ci = _plain_section_blocks(page, CI_HEADING)
    homes = {
        "ci": [block for block in ci if block.startswith("- ")],
        "": [_own_block(page, FIGURES_HEADING, REPLAY_DATA)],
    }
    for claim in claims:
        _check_read(page, claim.phrase, claim.shown)
        assert _read_count(homes[claim.home], claim.phrase) == 1, claim.phrase


# How many of each page's plots the deploy bullet files under each source, in
# the bullet's order: from committed data files; from the committed replay
# archives; from a committed replay archive and the library; and "the rest",
# by running the model again.
DEPLOY_SOURCE_COUNTS = {
    "story/clocks-as-gravimeters.html": (0, 0, 0, 1),  # the curve
    "story/one-clock-is-not-enough.html": (0, 1, 0, 0),
    "story/the-search.html": (0, 2, 0, 0),
    "story/where-to-put-the-clocks.html": (0, 0, 1, 0),
    # density; ridge; twin profiles; the spreading plot
    "story/point-or-blob.html": (1, 1, 1, 1),
    "story/two-hidden-masses.html": (0, 1, 0, 1),  # labels; superposition
    "story/how-many-masses.html": (0, 0, 0, 2),  # the two study plots
    # direction and distance, and the range study; the signal plot
    "story/gravitational-echolocation.html": (2, 0, 0, 1),
    "method/the-particle-filter.html": (0, 0, 0, 1),
    "reproduce/reproducibility.html": (1, 0, 0, 0),  # the population study
}


def test_deploy_source_counts_add_up_to_each_pages_plots() -> None:
    """A plot added to a page, or dropped from one, fails here until the
    counts are brought up to date and the deploy bullet is read again.

    It checks counts only. The filing is by hand: nothing here reads a cell
    to see what it loads, and two plots of one page changing places between
    sources leave every count as it was. Which archive reaches which plot is
    pinned by the cell pins of tests/test_site_figure_style.py. The totals
    are the figures the bullet names under each source: four from data files,
    five from the replay archives (One Clock Is Not Enough has one and The
    Search two), two from an archive and the library, and the rest.
    """
    counts = DEPLOY_SOURCE_COUNTS
    assert {page: sum(row) for page, row in counts.items()} == _listed_plots()
    totals = tuple(sum(column) for column in zip(*counts.values(), strict=True))
    assert totals == (4, 5, 2, 7)


REPLAY_DATA_ENDING = (
    "The surviving-worlds figure on "
    "[One Clock Is Not Enough](../story/one-clock-is-not-enough.qmd) and "
    "the search-frames figure on [The Search](../story/the-search.qmd) "
    "evaluate the model's own posterior directly on a grid for the "
    "`demo_1d` archive's readings, and the search-frames figure also draws "
    "that archive's cloud. The convergence plot on The Search is drawn from "
    "the archive's summaries and true parameter values. The figure on "
    "[Where to Put the Clocks](../story/where-to-put-the-clocks.qmd) is "
    "computed in closed form. Its left panel uses the `demo_2d` archive's "
    "clocks and truth. Its right panel uses that truth and a row of clocks "
    "set in the library (`ROW_X` in `src/clocks/_circles.py`). The pairs of "
    "clocks on both panels are library constants. The twin-profile figure on "
    "[Point or Blob?](../story/point-or-blob.qmd) computes noise-free rates "
    "by quadrature at the `demo_density` archive's clocks, for its truth and "
    "for a twin profile set in the library (`TWIN_PROFILE` in "
    "`src/clocks/_blob_figures.py`); the ridge figure there draws that "
    "archive's final cloud. The label-switching figure on "
    "[Two Hidden Masses](../story/two-hidden-masses.qmd) draws the "
    "`demo_multi_mass` archive's final cloud and its reflection."
)
# How often the page reads each figure's name. The pinned ending names the
# surviving-worlds, ridge and label-switching figures once each and reads
# "twin" three times ("twin-profile", "a twin profile", ``TWIN_PROFILE``); the
# deploy item, pinned whole by its own test, names the last three once more.
# A sentence about one of them anywhere else on the page, the start of the
# Replay data paragraph included, makes its count one too many.
REPLAY_DATA_READINGS = (
    ("surviving-worlds", 1),
    ("twin", 4),
    ("ridge", 2),
    ("label-switching", 2),
)


def _check_replay_data(page: str) -> None:
    """The figure-provenance section's one paragraph that starts "**Replay
    data.**" ends with the pinned passage, so nothing after it can take it
    back, and no other text on the page speaks of the figures it adds."""
    paragraph = _own_block(page, FIGURES_HEADING, REPLAY_DATA)
    ending = paragraph[-len(REPLAY_DATA_ENDING) :]
    assert ending == REPLAY_DATA_ENDING, f"the Replay data paragraph ends {ending!r}"
    for phrase, times in REPLAY_DATA_READINGS:
        _check_read(page, phrase, times)


def test_replay_data_paragraph_names_the_story_page_figures() -> None:
    """Only this catches the Replay data paragraph naming the wrong archive or
    constant for a story-page figure (``_check_replay_data``). The constant
    it names is in the library file it names."""
    raw = _reproducibility_page()
    page = " ".join(raw.split())

    _check_replay_data(raw)
    assert (ROOT / "src/clocks/_blob_figures.py").is_file()
    assert isinstance(_blob_figures.TWIN_PROFILE, tuple)
    assert "smaller example in an executed cell" not in page
    assert "exact posterior" not in page


def _raw_replay_data_paragraph(page: str) -> str:
    """The Replay data paragraph as the page writes it, lines and all."""
    found = re.search(r"^\*\*Replay data\.\*\*.*?\n(?=\n)", page, re.M | re.S)
    assert found is not None
    return found.group(0)


REPLAY_DATA_EDITS = (
    "shown_only_in_an_example",
    "wrong_beside_a_right_example",
    "a_second_twin_profile_claim",
    "a_ridge_sentence_before_the_ending",
    "a_second_label_switching_claim",
    "a_ridge_claim_in_a_caption",
    "a_label_switching_claim_in_a_reference_link",
    "its_section_in_a_comment",
)


@pytest.mark.parametrize("edit", REPLAY_DATA_EDITS)
def test_the_replay_data_passage_must_be_the_pages_own_text(edit: str) -> None:
    """Only this catches the Replay data binder accepting the pinned passage
    from an example fence while the paragraph says something else, or missing
    a second, conflicting sentence about one of the three figures it adds, in
    the body or in a caption, or with a link among its words, or reading the
    paragraph from a section that a comment opened above its heading hides."""
    page = _reproducibility_page()
    paragraph = _raw_replay_data_paragraph(page)
    after = "\nThe density demo samples a uniform box"
    figures = f"\n{FIGURES_HEADING}\n"
    population = "\n### Echolocation population study {#sec-population-study}\n"
    with_example = (after, f"\n{_in_an_example(paragraph)}{after}")
    wrong_archive = (
        "`demo_multi_mass` archive's final cloud and its reflection.",
        "`demo_multi_mass_2d` archive's final cloud.",
    )
    edited, message = {
        "shown_only_in_an_example": (
            _edited(
                page, (REPLAY_DATA, "**Replay files.**"), wrong_archive, with_example
            ),
            f"0 blocks under {FIGURES_HEADING!r} start {REPLAY_DATA!r}",
        ),
        "wrong_beside_a_right_example": (
            _edited(page, wrong_archive, with_example),
            "the Replay data paragraph ends ",
        ),
        "a_second_twin_profile_claim": (
            _edited(
                page,
                (after, f"\nThe **Twin-profile figure** reads no archive.\n{after}"),
            ),
            "'twin' is read 5 times, not 4",
        ),
        "a_ridge_sentence_before_the_ending": (
            _edited(
                page,
                (
                    "rate. The surviving-worlds figure on\n",
                    "rate. The ridge's first cloud is drawn before any observation.\n"
                    "The surviving-worlds figure on\n",
                ),
            ),
            "'ridge' is read 3 times, not 2",
        ),
        "a_second_label_switching_claim": (
            _edited(page, (after, f"\n*Label switching* is drawn by hand.\n{after}")),
            "'label-switching' is read 3 times, not 2",
        ),
        "a_ridge_claim_in_a_caption": (
            _edited(
                page,
                (
                    "#| fig-cap:\n",
                    '#| fig-cap:\n#|   - "The ridge is drawn by hand."\n',
                ),
            ),
            "'ridge' is read 3 times, not 2",
        ),
        "a_label_switching_claim_in_a_reference_link": (
            _edited(
                page,
                (
                    after,
                    "\n[Label][plots] switching is drawn by hand.\n\n"
                    f"[plots]: https://example.org\n{after}",
                ),
            ),
            "'label-switching' is read 3 times, not 2",
        ),
        "its_section_in_a_comment": (
            _edited(
                page,
                (figures, f"\n<!--\n{figures}"),
                (population, f"\n-->\n{population}"),
            ),
            "an HTML comment hides text from the reader",
        ),
    }[edit]

    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_replay_data(edited)


def test_provenance_section_describes_figures_drawn_at_build_time() -> None:
    raw = _reproducibility_page()
    page = " ".join(raw.split())

    assert "## Where the figures come from {#sec-figures}" in raw
    assert (
        "[development calibration report]"
        "(https://github.com/jbwhit/clocks/blob/main/"
        "docs/2026-08-16-development-calibration.md) "
        "is the record of the August 2026 release"
    ) in page


def test_site_check_description_names_the_figure_data() -> None:
    page = " ".join(_reproducibility_page().split())
    assert (
        "touch the site, the library, or the data the site's figures are drawn from"
        in page
    )


def test_the_seed_sentence_covers_only_cells_that_draw_random_numbers() -> None:
    page = " ".join(_reproducibility_page().split())
    assert (
        "Every demo, and every executed cell on this site that draws random "
        "numbers, fixes its RNG seed."
    ) in page


def test_the_ci_bullets_link_exactly_the_workflow_files() -> None:
    raw = _reproducibility_page()
    page = " ".join(raw.split())
    section = raw.split("Four workflows run on GitHub Actions:")[1]
    section = section.split("\n## ")[0]
    links = re.findall(
        r"^- \[`([\w-]+\.yml)`\]\((\S+)\)",
        section,
        re.MULTILINE,
    )
    files = {path.name for path in (ROOT / ".github/workflows").glob("*.yml")}

    assert "Four workflows run on GitHub Actions:" in page
    assert len(links) == 4
    assert len({text for text, _ in links}) == 4
    base = "https://github.com/jbwhit/clocks/blob/main/.github/workflows/"
    assert all(target == f"{base}{text}" for text, target in links)
    assert {text for text, _ in links} == files


def test_the_replay_report_bullet_claims_only_what_the_workflow_guarantees() -> None:
    page = " ".join(_reproducibility_page().split())
    assert (
        "It is a diagnostic: every step is allowed to fail without failing the run."
    ) in page
    assert "never fails a pull request" not in page


_NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
_NUMBER_WORDS |= {7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven"}
_NUMBER_WORDS |= {12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen"}


def test_the_range_caption_counts_the_studys_runs_and_ranges() -> None:
    study = json.loads((ASSETS / "echolocation_range_study.json").read_text())
    ranges = study["ranges"]
    per_range = {
        sum(run["range_r"] == range_r for run in study["results"]) for range_r in ranges
    }
    assert len(per_range) == 1
    phrase = (
        f"{_NUMBER_WORDS[per_range.pop()]} runs at each of "
        f"{_NUMBER_WORDS[len(ranges)]} ranges"
    )
    # The captions of the one cell that draws the range study, so the counts
    # cannot travel with a caption moved onto another figure.
    from test_site_figure_style import _facade_builders, _option_entries, _plot_cells

    cells = [
        cell
        for cell in _plot_cells(ROOT / "site/story/gravitational-echolocation.qmd")
        if "range_study_figure" in _facade_builders(cell)
    ]
    assert len(cells) == 1
    captions = _option_entries(cells[0], "fig-cap")

    assert len(captions) == 2
    assert all(caption.startswith("Resolution against range,") for caption in captions)
    for caption in captions:
        assert phrase in caption
        assert (
            "the median posterior standard deviation (for position, the three "
            "coordinates' standard deviations combined in quadrature);"
        ) in caption


def test_video_files_are_called_build_products() -> None:
    page = " ".join(_reproducibility_page().split())
    assert (
        "The video files are build products: they are not committed, and their "
        "bytes are not pinned."
    ) in page


def test_echolocation_animation_provenance() -> None:
    page = " ".join(_reproducibility_page().split())
    assert (
        "**Echolocation animation.** The animation places the mass at two "
        "circumradii along a fixed off-axis direction, and is one fixed-seed "
        "visualization at the closest, most favorable range, not a reliability "
        "measurement."
    ) in page
    for stale in (
        "will change when the assets are next regenerated",
        "not a re-render of the current code",
        "committed GIF",
    ):
        assert stale not in page


def test_readme_describes_the_site_and_the_commands_as_they_are() -> None:
    """Only this catches the README's paragraphs on the commands and on what is
    committed losing a sentence, or linking the site twice."""
    readme = (ROOT / "README.md").read_text()
    flat = " ".join(readme.split())
    for sentence in (
        "Each command records its run, prints the truth and its final estimate "
        "from the recording, and writes a replay archive and a PNG: the final "
        "frame of the animation for six of them, the density figure for "
        "`demo-density`.",
        "The six animated demos also take `--video`, which writes the animation "
        "as an MP4 and needs an FFmpeg encoder (`uv sync` provides one in a "
        "checkout).",
        "`--theme dark` draws the dark version, and `--output-dir` chooses the "
        "directory (`output/` by default).",
        "A run of one of the six without `--video` leaves an MP4 from an earlier "
        "run where it is and says that it was not updated.",
        "The site animates six of the demos and draws the density figure, all "
        "from replay data",
        "The site's clips and posters are build products and are not committed.",
        "What is committed is replay data, `assets/replays/<demo>.npz`: what each "
        "packaged run produced, in numbers, tied to the code by tests of its "
        "inputs and of bounded summaries.",
    ):
        assert sentence in flat
    section = readme.split("## Run the demos", 1)[1].split("## Run tests", 1)[0]
    assert section.count("](https://jbwhit.github.io/clocks/)") == 1
    for stale in (
        "still write GIFs",
        "assets/demo_2d.gif",
        "commits no rendered media",
    ):
        assert stale not in flat


def test_the_commands_are_described_as_they_are() -> None:
    """Only this catches the Reproducibility page describing the commands as they
    were before pull request 4."""
    page = " ".join(_reproducibility_page().split())
    assert (
        "Each `uv run demo-*` command records its configured scenario again and "
        "writes its own archive and a PNG drawn from it: the final frame for the "
        "six animated demos, the density figure for `demo-density`. With "
        "`--video`, the six also write the clip, drawn as the site's are."
    ) in page
    assert "still write GIFs" not in page
    assert "records the same configured scenario and draws its result" not in page


FENCE = "`" * 3


def _command_block() -> str:
    """The command list README and Getting Started both show (decision C14)."""
    lines = [
        f"uv run {name.replace('_', '-'):<25}# → output/{name}.npz, output/{name}.png"
        for name in DEMOS
    ]
    lines.append(f"uv run {'demo-2d --video':<25}# also → output/demo_2d.mp4")
    return (
        "Seven demos. Each writes a replay archive and a PNG; the six animated\n"
        "ones also write an MP4 with `--video`:\n\n"
        f"{FENCE}bash\n" + "\n".join(lines) + f"\n{FENCE}\n"
    )


@pytest.mark.parametrize(
    "relative", ["README.md", "site/reproduce/getting-started.qmd"]
)
def test_the_command_block_is_the_commands(relative: str) -> None:
    """Only this catches a command list that still promises GIFs, offers
    `--video` to the density demo, or names a file the commands do not write
    other than an MP4; a Getting Started comment naming another MP4 it catches
    with the stray-video scan, which reads video markup (`.mp4` and the like)
    and nothing else."""
    text = (ROOT / relative).read_text(encoding="utf-8")
    assert text.count(_command_block()) == 1
    assert ".gif" not in text


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _block(lines: list[str], header: str) -> list[str]:
    """The lines under the one line ``header``, up to the next non-blank line
    indented no deeper than it (blank lines are kept)."""
    assert lines.count(header) == 1, header
    start = lines.index(header) + 1
    depth = _indent(header)
    end = start
    while end < len(lines) and (not lines[end].strip() or _indent(lines[end]) > depth):
        end += 1
    return lines[start:end]


def test_quarto_config_text_names_the_script_the_media_and_the_css() -> None:
    """Pins the text of ``_quarto.yml``: the pre-render line, the two media
    globs under ``project.resources`` and ``replay.css`` after ``styles.css``
    in the HTML ``css`` list.

    The file is read as text (the tests have no YAML reader: decision D45), and
    each pin is anchored to its block, so the same lines under another key do
    not pass. It does not show that Quarto runs the script or copies the files:
    the rendered-site check, which requires the output's ``media/`` to hold
    exactly the expected clips and posters and each clip page to link
    ``replay.css``, is what shows they arrived.
    """
    lines = (ROOT / "site" / "_quarto.yml").read_text().split("\n")

    project = _block(lines, "project:")
    assert "  pre-render: prerender.py" in project
    resources = _block(project, "  resources:")
    assert resources == ['    - "media/*.mp4"', '    - "media/*.png"']

    html = _block(_block(lines, "format:"), "  html:")
    css = [index for index, line in enumerate(html) if line.startswith("    css:")]
    assert len(css) == 1
    at = css[0]
    assert html[at] == "    css:"
    assert html[at + 1 : at + 3] == ["      - styles.css", "      - replay.css"]
    assert not html[at + 3].lstrip().startswith("-")
    assert sum(line.lstrip().startswith("css:") for line in lines) == 1


def test_replay_css_is_the_canonical_rule() -> None:
    """Only this catches the rule edited, extended or commented out in the source."""
    rule = b"figure.replay video { max-width: 100%; height: auto; }\n"
    assert (ROOT / "site" / "replay.css").read_bytes() == rule
    assert rule == check_site_figures.REPLAY_CSS


def test_someday_maybe_no_longer_says_static_gifs() -> None:
    """Only this catches a live note still describing the site as it was."""
    note = " ".join((ROOT / "docs" / "someday-maybe.md").read_text().split())
    assert "static GIFs" not in note
    assert "pre-rendered video drawn from committed replay data" in note


# The five current-facing places that once said the reserved block was "run
# exactly once" (decision D33). The repository records the run; it cannot
# enforce that there was only one, so each place states the rule as protocol.
_PROTOCOL_FILES = (
    "site/reproduce/reproducibility.qmd",
    "site/reproduce/getting-started.qmd",
    "site/method/the-particle-filter.qmd",
    "README.md",
    "docs/someday-maybe.md",
)
# Records of what was decided or attested at the time, which keep the phrase.
_HISTORICAL_PREFIXES = ("docs/audits/", "docs/superpowers/", "docs/plans/")
_HISTORICAL_FILES = {"docs/2026-08-16-development-calibration.md"}
_SPEC_URL = "https://github.com/jbwhit/clocks/blob/main/"
# Each earlier seed block's design record, with the phrase that supports the
# disclosure sentence citing it.
_EARLIER_BLOCK_RECORDS = {
    "docs/superpowers/specs/2026-07-03-clone-freeze-diagnosis.md": (
        "holdout seeds 100–111"
    ),
    "docs/superpowers/specs/2026-07-02-annealed-jitter-design.md": (
        "seeds 200-211, run exactly once"
    ),
    "docs/superpowers/specs/2026-07-19-3d-echolocation-design.md": (
        "seeds 300-311, run once"
    ),
}


def _normalised(relative: str) -> str:
    return " ".join((ROOT / relative).read_text(encoding="utf-8").split())


@pytest.mark.parametrize("relative", _PROTOCOL_FILES, ids=_PROTOCOL_FILES)
def test_run_once_is_stated_as_protocol(relative: str) -> None:
    """Only this catches the attestation coming back in any of the five places."""
    text = _normalised(relative).casefold()
    assert "exactly once" not in text
    assert "by protocol" in text


def test_only_historical_records_still_say_exactly_once() -> None:
    """Only this catches the phrase returning in a current-facing document that
    is not one of the five (decision D33)."""
    tracked = subprocess.run(
        ["git", "ls-files", "*.md", "*.qmd"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\n")
    saying_it = [
        relative
        for relative in tracked
        if relative and "exactly once" in _normalised(relative).casefold()
    ]
    assert saying_it, "the historical records were expected to keep the phrase"
    current = [
        relative
        for relative in saying_it
        if not relative.startswith(_HISTORICAL_PREFIXES)
        and relative not in _HISTORICAL_FILES
    ]
    assert current == []


def test_the_protocol_sentences() -> None:
    expected = {
        "site/reproduce/reproducibility.qmd": (
            "By protocol each reserved block is for one run: block 400–411 was run "
            "under the frozen settings, using the scenario-default cell via "
            "`--seed-block 400`, and protected blocks reject control overrides. "
            "The repository records that run; it does not enforce that there was "
            "only one."
        ),
        "site/reproduce/getting-started.qmd": (
            "By protocol the 400–411 block is reserved for one run, made under "
            "those frozen settings;"
        ),
        "README.md": (
            "which by protocol is for one run and was run under those frozen settings."
        ),
        "site/method/the-particle-filter.qmd": (
            "and the reserved 400–411 block, which by protocol is for one run, was "
            "run under those frozen settings."
        ),
    }
    for relative, sentence in expected.items():
        assert sentence in _normalised(relative), relative


def test_the_earlier_seed_blocks_are_disclosed_with_their_records() -> None:
    """Only this catches a disclosure whose citation has gone."""
    page = " ".join(_reproducibility_page().split())
    clone_freeze, annealed_jitter, echolocation = (
        f"{_SPEC_URL}{relative}" for relative in _EARLIER_BLOCK_RECORDS
    )
    assert (
        "Earlier implementations used three earlier blocks, as their design "
        "records state: seeds 100–111 and 200–211 were the multi-mass 2D "
        "filter's holdout and certification blocks "
        f"([clone-freeze diagnosis]({clone_freeze}), "
        f"[annealed-jitter design]({annealed_jitter})), and seeds 300–311 were "
        "this range study's own earlier certification block "
        f"([3D echolocation design]({echolocation}))."
    ) in page
    for relative, phrase in _EARLIER_BLOCK_RECORDS.items():
        assert f"]({_SPEC_URL}{relative})" in page, relative
        assert (ROOT / relative).is_file(), relative
        assert phrase in _normalised(relative), relative


# The parts of the Architecture page this plan changes (decision C14): the
# Visualization subgraph, the replay archive's node line in the Scenario tooling
# subgraph, every edge to or from a node of the Visualization subgraph, the
# replay archive or the demos (dotted edges included), and two sentences. Every
# line of the diagram must be in one of the forms the parse below reads, so an
# edge spelt another way cannot slip past the edge set. The rest of the
# diagram's content is not pinned.
ARCHITECTURE_VIS_SUBGRAPH = "\n".join(
    (
        '    subgraph vis["Visualization"]',
        "        viz",
        '        figures["_figures"]',
        '        clips["_clips, _clip_*"]',
        '        video["_video"]',
        '        sitemedia["_site_media, _sources"]',
        '        figstyle["_style, _fonts/"]',
        "    end",
    )
)
ARCHITECTURE_EDGES = {
    ("viz", "figures"), ("viz", "clips"), ("viz", "echo"), ("viz", "replay"),
    ("viz", "figstyle"), ("figures", "replay"), ("figures", "figstyle"),
    ("clips", "figures"), ("clips", "replay"), ("clips", "video"),
    ("clips", "figstyle"), ("sitemedia", "clips"), ("sitemedia", "replay"),
    ("sitemedia", "video"), ("sitemedia", "figstyle"), ("replay", "api"),
    ("replay", "config"), ("replay", "types"), ("echo", "figstyle"),
    ("demos", "api"), ("demos", "scenario"), ("demos", "replay"),
    ("demos", "figures"), ("demos", "clips"), ("demos", "video"),
    ("demos", "figstyle"),
}  # fmt: skip
ARCHITECTURE_DOTTED_EDGES = {
    ("console", "pyproject entry points", "demos"),
    ("wrappers", "thin imports", "demos"),
}
ARCHITECTURE_REPLAY_NODE = '        replay["_replay"]'
_CHANGED_NODES = {
    "viz", "figures", "clips", "video", "sitemedia", "figstyle", "replay", "demos",
}  # fmt: skip
_EDGE = r"\s+(\w+) --> (\w+)"
_DOTTED_EDGE = r'\s+(\w+) -\. "([^"]+)" \.-> (\w+)'
_MERMAID_LINE_FORMS = (
    r"(?:flowchart|graph) (?:TB|TD|BT|LR|RL)",  # the header
    r"\s*",  # a blank line
    r"\s*%%.*",  # a comment
    r'\s+subgraph \w+\["[^"]+"\]',
    r"\s+end",
    r'\s+\w+(?:\["[^"]+"\])?',  # a node declaration
    _DOTTED_EDGE,
    _EDGE,
)
ARCHITECTURE_SENTENCES = (
    "`viz` is the public facade over the private figure and clip modules "
    "(`_figures`, `_echo_study` for the range-study figure, and `_clips` with "
    "its `_clip_*` builders), the replay archive "
    "(`_replay`) and the shared figure style (`_style`, with its bundled fonts); "
    "`_video` encodes and checks the clips, and `_site_media` draws the site's "
    "clips and posters before Quarto renders.",
    "Modules whose names begin with an underscore, including `_support`, "
    "`_scenarios`, `_echo_study`, `_replay`, `_figures`, `_clips` and `_demos`, "
    "are internal; library callers import from `clocks`, and the figure, clip "
    "and style names from `clocks.viz`.",
)
_NOT_MODULES = {"console", "wrappers", "end"}


def _mermaid(page: str) -> str:
    return page.split("```{mermaid}\n", 1)[1].split("\n```", 1)[0]


def _diagram_modules(block: str) -> list[str]:
    """Each module a node of ``block`` names: its label split on ``, ``."""
    names = []
    for line in block.splitlines():
        match = re.fullmatch(r'\s+(\w+)(?:\["([^"]+)"\])?', line)
        if match and match.group(1) not in _NOT_MODULES:
            names += (match.group(2) or match.group(1)).split(", ")
    return names


def _subgraph_lines(block: str, name: str) -> list[str]:
    """The lines between ``subgraph <name>[...]`` and its ``end``."""
    lines = block.splitlines()
    [start] = [
        i for i, line in enumerate(lines) if line.startswith(f"    subgraph {name}[")
    ]
    end = lines.index("    end", start)
    return lines[start + 1 : end]


def _in_package(name: str) -> bool:
    package = ROOT / "src" / "clocks"
    if name.endswith("/"):
        return (package / name.rstrip("/")).is_dir()
    if name.endswith("/*"):
        return (package / name.removesuffix("/*")).is_dir()
    if name.endswith("*"):
        return any(package.glob(f"{name}.py"))
    return (package / f"{name}.py").is_file()


def test_the_architecture_page_maps_the_drawing_modules_as_they_are() -> None:
    """Only this catches the module map's visualization part or the demos'
    imports drawn otherwise than this plan pins them, any node naming a
    module the package does not have, or a diagram line in a form the edge
    parse does not read (an edge spelt `demos-->viz`, say)."""
    page = (ROOT / "site/reproduce/architecture.qmd").read_text(encoding="utf-8")
    block = _mermaid(page)
    unread = [
        line
        for line in block.splitlines()
        if not any(re.fullmatch(form, line) for form in _MERMAID_LINE_FORMS)
    ]
    assert unread == []
    assert block.count(ARCHITECTURE_VIS_SUBGRAPH) == 1
    lines = block.splitlines()
    declarations = [x for x in lines if re.fullmatch(r"\s+replay(?:\[.*)?", x)]
    assert declarations == [ARCHITECTURE_REPLAY_NODE]
    assert ARCHITECTURE_REPLAY_NODE in _subgraph_lines(block, "scenarios")
    edges = {m.groups() for x in lines if (m := re.fullmatch(_EDGE, x))}
    assert {e for e in edges if _CHANGED_NODES & set(e)} == ARCHITECTURE_EDGES
    dotted = {m.groups() for x in lines if (m := re.fullmatch(_DOTTED_EDGE, x))}
    changed = {e for e in dotted if _CHANGED_NODES & {e[0], e[2]}}
    assert changed == ARCHITECTURE_DOTTED_EDGES
    names = _diagram_modules(block)
    assert "_figures" in names
    assert [name for name in names if not _in_package(name)] == []
    flat = " ".join(page.split())
    for sentence in ARCHITECTURE_SENTENCES:
        assert sentence in flat


README_PACKAGE_ENTRIES = (
    "types.py", "config.py", "results.py", "api.py", "physics.py", "noise.py",
    "inference.py", "viz.py", "_style.py", "_support.py", "_replay.py",
    "_figures.py", "_clips.py", "_video.py", "_site_media.py", "_scenarios.py",
    "_echo_study.py", "_demos/",
)  # fmt: skip


def test_the_readme_structure_names_the_package_as_it_is() -> None:
    """Only this catches the README's module list naming a file the package does
    not have, or losing one it lists."""
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    listing = [line for line in _block(lines, "src/clocks/") if line.strip()]
    entries = tuple(line.split()[0] for line in listing)
    assert entries == README_PACKAGE_ENTRIES
    assert all((ROOT / "src" / "clocks" / entry).exists() for entry in entries)
    viz_line = (
        "    viz.py         Public facade over _figures, _clips, _echo_study, "
        "_replay and _style"
    )
    assert viz_line in listing

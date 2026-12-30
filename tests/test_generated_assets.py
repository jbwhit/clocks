"""Contracts for the corrected generated evidence shipped by Task 11."""

import importlib.util
import json
import math
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from statistics import median

import numpy as np
import pytest
from scipy.stats import chi2, norm, pearsonr, spearmanr

from clocks import _blob_figures
from clocks._demos import demo_model_comparison
from clocks._echo_study import error_spread_correlations, load_study
from clocks._impersonator import LIGHT_MASS, SIXTH_CLOCK
from clocks._model_study import (
    MAIN_PARTICLES,
    MAIN_SEEDS,
    ONE_MASS_M,
    ONE_MASS_X,
    TENFOLD_PARTICLES,
    TENFOLD_SEEDS,
)
from clocks._population_study import read_population_study
from clocks._reliability import load_manifest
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
POPULATION_RELEASE_HASH = (
    "3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b"
)
POPULATION_UNCERTAINTY_HASH = (
    "082fe2987bca412fa595973bec88c76b316a3332635da3ce7d8cd90325c0078d"
)
UNCERTAINTY_GENERATING_REVISION = "83d50cc7dd902ea3aa8b22f61786cf4cf1dc3c55"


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


def test_population_release_is_the_pinned_file() -> None:
    shipped_bytes = (ASSETS / "echolocation_population_study.json").read_bytes()
    assert sha256(shipped_bytes).hexdigest() == POPULATION_RELEASE_HASH


def test_uncertainty_diagnostic_is_the_pinned_file() -> None:
    shipped_bytes = (ASSETS / "echolocation_population_uncertainty.json").read_bytes()
    assert sha256(shipped_bytes).hexdigest() == POPULATION_UNCERTAINTY_HASH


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
        "The page's two strip charts and their spread summaries come from two "
        "fixed-data studies. The summaries are computed at each build, on a "
        "fixed simulated dataset per case. The two-mass study uses the "
        "animation's truth; the one-mass study places a single mass at "
        f"x = {ONE_MASS_X} with M = {ONE_MASS_M}. Each case uses one fixed "
        f"simulated dataset of {data.n_observations} observations, drawn with "
        f"data seed {data.seed}, and the comparison is run {len(MAIN_SEEDS)} times at "
        f"{MAIN_PARTICLES:,} particles per candidate (inference seeds "
        f"{MAIN_SEEDS[0]}–{MAIN_SEEDS[-1]}) and {len(TENFOLD_SEEDS)} times at "
        f"{TENFOLD_PARTICLES:,} (seeds {TENFOLD_SEEDS[0]}–{TENFOLD_SEEDS[-1]}). "
        "A run counts as led by the count with the highest estimated "
        "probability, a tie going to the smaller count. "
    ) in provenance
    assert (
        "The page's third plot, a three-mass world whose noise-free rates match "
        "the two-mass truth's at the five clocks, is a noise-free solve of the "
        "demo's equations, with no inference run: the lightest mass is fixed at "
        f"{LIGHT_MASS:g}, the solve is Newton's method from a fixed start "
        "(`src/clocks/_impersonator.py`), and the sixth clock it is compared at "
        f"stands at x = {SIXTH_CLOCK:g}."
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


# The tests below pin the wording of two passages of the page's source, and
# its front matter. Where the rendered page shows each passage, and that it
# shows it once, is the rendered-site check's to establish (``EXPECTED_CLAIMS``
# in scripts/check_site_figures.py, tested in tests/test_check_site_claims.py):
# nothing here decides what a reader is shown.
SITE_YML_ITEM = "- [`site.yml`]"
REPLAY_DATA = "**Replay data.**"
RANGE_STUDY_RECORDS = (
    "The figure is drawn when the site is built, from the certified block-400"
)
UNCERTAINTY_DIAGNOSTIC_HEADING = (
    "### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}"
)


def _source_block(page: str, start: str) -> str:
    """The one block of the page's source that starts with ``start``, its
    white space folded. A block is what blank lines, or the start of a list
    item, set apart, wherever it stands: so a second block with that start,
    in an example or anywhere else, fails here rather than being told apart."""
    blocks = re.split(r"\n[ \t]*\n|\n(?=- )", page)
    found = [
        folded
        for folded in (" ".join(block.split()) for block in blocks)
        if folded.startswith(start)
    ]
    assert len(found) == 1, f"{len(found)} blocks start {start!r}"
    return found[0]


def _edited(page: str, *swaps: tuple[str, str]) -> str:
    """``page`` with each ``old`` text, found once, replaced by its ``new``."""
    for old, new in swaps:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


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
        "animations and the density, range-study, paired-spread, "
        "population-study, direction-and-distance and population-coverage "
        "figures from committed data files; the figures "
        "on One Clock Is Not Enough and The Search, the ridge figure on Point or "
        "Blob? and the label-switching figure on Two Hidden Masses from the "
        "committed replay archives; the figure on Where to Put the Clocks and "
        "the twin-profile and point-comparison figures on Point or Blob? from a "
        "committed replay archive and the library; and the rest by running the "
        "model again from source."
    )


def _check_deploy_item(page: str) -> None:
    """The page's one ``site.yml`` item is the pinned text, whole."""
    item = _source_block(page, SITE_YML_ITEM)
    assert item == _deploy_item(), f"the site.yml item is {item!r}"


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


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("the six animations", "the seven animations", "the site.yml item is "),
        ("Search, the ridge figure on", "Search, the figure on", "item is "),
        (
            "- [`site-check.yml`]",
            "- [`site.yml`](site.yml) copies every figure.\n- [`site-check.yml`]",
            f"2 blocks start {SITE_YML_ITEM!r}",
        ),
        ("- [`site.yml`]", "- [The deploy workflow]", "0 blocks start "),
    ],
    ids=["a_wrong_count", "a_figure_unnamed", "a_second_item", "no_item"],
)
def test_the_deploy_item_is_pinned_whole(old: str, new: str, message: str) -> None:
    edited = _edited(_reproducibility_page(), (old, new))
    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_deploy_item(edited)


# How many of each page's plots the deploy bullet files under each source, in
# the bullet's order: from committed data files; from the committed replay
# archives; from a committed replay archive and the library; and "the rest",
# by running the model again.
DEPLOY_SOURCE_COUNTS = {
    "story/clocks-as-gravimeters.html": (0, 0, 0, 1),  # the curve
    "story/one-clock-is-not-enough.html": (0, 1, 0, 0),
    "story/the-search.html": (0, 2, 0, 0),
    "story/where-to-put-the-clocks.html": (0, 0, 1, 0),
    # density; ridge; twin profiles and point comparison; the spreading plot
    "story/point-or-blob.html": (1, 1, 2, 1),
    "story/two-hidden-masses.html": (0, 1, 0, 1),  # labels; superposition
    # the two study plots; the impersonator
    "story/how-many-masses.html": (0, 0, 0, 3),
    # direction and distance, range study, paired spread, coverage; the signal plot
    "story/gravitational-echolocation.html": (4, 0, 0, 1),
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
    are the figures the bullet names under each source: six from data files,
    five from the replay archives (One Clock Is Not Enough has one and The
    Search two), three from an archive and the library, and the rest.
    """
    counts = DEPLOY_SOURCE_COUNTS
    assert {page: sum(row) for page, row in counts.items()} == _listed_plots()
    totals = tuple(sum(column) for column in zip(*counts.values(), strict=True))
    assert totals == (6, 5, 3, 8)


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
    "`src/clocks/_blob_figures.py`); the point-comparison figure there fits "
    "one point mass to the same true rates by least squares with an analytic "
    "Jacobian (`fit_point_impostor` in the same file), with no inference run: "
    "it lands at x = 1.4989 with M = 0.05099, against the blob's total mass "
    "of 0.05013, and its largest one-clock gap is 0.488 noise standard "
    "deviations at x = 6, against 0.522 for the fixed Gaussian; the ridge "
    "figure there draws that archive's final cloud. The label-switching "
    "figure on [Two Hidden Masses](../story/two-hidden-masses.qmd) draws the "
    "`demo_multi_mass` archive's final cloud and its reflection."
)


UNCERTAINTY_DIAGNOSTIC_START = "The four-file population release above is unchanged,"
UNCERTAINTY_DIAGNOSTIC = (
    "The four-file population release above is unchanged, and it stored no "
    "spreads, intervals or clouds. The coverage figure and sentences on "
    "Gravitational Echolocation come from a separate post-release diagnostic, "
    "`assets/echolocation_population_uncertainty.json`, which reran the same "
    "384 cases of the same manifest and recorded, for each case, the final "
    "cloud's standard deviations, its central 95% intervals for distance and "
    "for each coordinate and the mass, whether each interval covered the "
    "truth, and its effective sample size and number of distinct particles. "
    "On the recording machine its posterior means matched the release's "
    "exactly; that is a consistency check, not proof that the original clouds "
    "were identical. CI checks the file's SHA-256, its match to the release's "
    "means, its interval bounds and its coverage flags, without rerunning "
    "inference on Linux, where cross-platform drift is unmeasured."
)


def _check_replay_data(page: str) -> None:
    """The page's one paragraph that starts "**Replay data.**" ends with the
    pinned passage, so nothing after it in the paragraph can take it back."""
    paragraph = _source_block(page, REPLAY_DATA)
    ending = paragraph[-len(REPLAY_DATA_ENDING) :]
    assert ending == REPLAY_DATA_ENDING, f"the Replay data paragraph ends {ending!r}"


def test_replay_data_paragraph_names_the_story_page_figures() -> None:
    """Only this catches the Replay data paragraph naming the wrong archive or
    constant for a story-page figure (``_check_replay_data``). The constant
    it names is in the library file it names."""
    raw = _reproducibility_page()
    page = " ".join(raw.split())

    _check_replay_data(raw)
    assert (ROOT / "src/clocks/_blob_figures.py").is_file()
    assert isinstance(_blob_figures.TWIN_PROFILE, tuple)
    assert callable(_blob_figures.fit_point_impostor)
    assert "smaller example in an executed cell" not in page
    assert "exact posterior" not in page


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            "`demo_multi_mass` archive's final cloud and its reflection.",
            "`demo_multi_mass_2d` archive's final cloud.",
            "the Replay data paragraph ends ",
        ),
        (
            "final cloud and its reflection.\n",
            "final cloud and its reflection. It is drawn by hand.\n",
            "the Replay data paragraph ends ",
        ),
        (REPLAY_DATA, "**Replay files.**", "0 blocks start "),
    ],
    ids=["a_wrong_archive", "a_sentence_after_it", "no_paragraph"],
)
def test_the_replay_data_passage_is_pinned_whole(
    old: str, new: str, message: str
) -> None:
    edited = _edited(_reproducibility_page(), (old, new))
    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_replay_data(edited)


def _signed_corr(value: float) -> str:
    if value < 0:
        return f"\u2212{abs(value):.3f}"
    return f"+{value:.3f}"


def test_replay_data_point_numbers_are_the_fits() -> None:
    replay = load_replay(ASSETS / "replays/demo_density.npz")
    impostor = _blob_figures.fit_point_impostor(replay)
    point_index = int(np.argmax(np.abs(impostor.point_gaps)))
    max_point_gap = float(abs(impostor.point_gaps[point_index]))
    point_clock = float(impostor.clock_x[point_index])
    max_twin_gap = float(np.max(np.abs(impostor.twin_gaps)))
    expected = (
        "the point-comparison figure there fits one point mass to the same true "
        "rates by least squares with an analytic Jacobian (`fit_point_impostor` "
        f"in the same file), with no inference run: it lands at "
        f"x = {impostor.position:.4f} with M = {impostor.mass:.5f}, against the "
        f"blob's total mass of {impostor.truth_mass:.5f}, and its largest "
        f"one-clock gap is {max_point_gap:.3f} noise standard deviations at "
        f"x = {point_clock:g}, against {max_twin_gap:.3f} for the fixed Gaussian;"
    )
    assert expected in _source_block(_reproducibility_page(), REPLAY_DATA)


def test_range_study_correlations_are_the_records() -> None:
    study = load_study(ASSETS / "echolocation_range_study.json")
    ranges = study["ranges"]
    far_near, farthest = ranges[-2], ranges[-1]
    all_pos, all_mass = error_spread_correlations(study)
    far_near_pos, far_near_mass = error_spread_correlations(study, far_near)
    farthest_pos, farthest_mass = error_spread_correlations(study, farthest)
    gaussian_1d = float(norm.ppf(0.75))
    gaussian_3d = math.sqrt(float(chi2.ppf(0.5, 3)) / 3.0)
    expected = (
        "The paired-spread figure on the echolocation page draws the same "
        "records, each run's error against its own posterior standard "
        "deviation. The Spearman rank correlation between error and spread is "
        f"{_signed_corr(all_pos)} for position and {_signed_corr(all_mass)} for "
        f"mass across all {len(study['results'])} runs, "
        f"{_signed_corr(far_near_pos)} and {_signed_corr(far_near_mass)} at "
        f"{far_near:.1f} circumradii, and {_signed_corr(farthest_pos)} and "
        f"{_signed_corr(farthest_mass)} at {farthest:.1f}. For reference, a "
        "centred Gaussian error that matched its claimed spread would have a "
        f"median error-to-standard-deviation ratio of {gaussian_1d:.4f} in one "
        f"dimension, and of {gaussian_3d:.4f} for three independent coordinates "
        "of equal variance measured against their combined standard deviation."
    )
    assert expected in _source_block(_reproducibility_page(), RANGE_STUDY_RECORDS)


def _uncertainty_diagnostic_section(page: str) -> str:
    assert page.splitlines().count(UNCERTAINTY_DIAGNOSTIC_HEADING) == 1
    return page.split(UNCERTAINTY_DIAGNOSTIC_HEADING, 1)[1].split(
        "\n## Locked Python dependencies", 1
    )[0]


def _check_uncertainty_diagnostic(page: str) -> None:
    paragraph = _source_block(page, UNCERTAINTY_DIAGNOSTIC_START)
    assert paragraph == UNCERTAINTY_DIAGNOSTIC, (
        f"the uncertainty diagnostic paragraph is {paragraph!r}"
    )


def test_uncertainty_diagnostic_section_is_pinned() -> None:
    raw = _reproducibility_page()
    _check_uncertainty_diagnostic(raw)
    section = _uncertainty_diagnostic_section(raw)
    flat = " ".join(section.split())
    assert (
        "From a clean checkout with the diagnostic committed, run the command "
        "below, replacing `<path>` with a new output path outside the "
        "repository; add `--cases` with comma-separated case ids to rerun "
        "others."
    ) in flat
    assert (
        "```sh\n"
        "OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 "
        "VECLIB_MAXIMUM_THREADS=1 \\\n"
        "  uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py "
        'reproduce --output "<path>"\n'
        "```"
    ) in section
    assert (
        "[Pull request #40](https://github.com/jbwhit/clocks/pull/40) records "
        "the recording run, the independent comparison and the reproductions."
    ) in flat


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            "drift is unmeasured.",
            "drift is zero.",
            "the uncertainty diagnostic paragraph is ",
        ),
        (
            "drift is unmeasured.\n",
            "drift is unmeasured. The clouds match.\n",
            "the uncertainty diagnostic paragraph is ",
        ),
        (
            UNCERTAINTY_DIAGNOSTIC_START,
            "The release above is unchanged,",
            "0 blocks start ",
        ),
    ],
    ids=["a_changed_clause", "a_sentence_after_it", "no_paragraph"],
)
def test_the_uncertainty_diagnostic_passage_is_pinned_whole(
    old: str, new: str, message: str
) -> None:
    edited = _edited(_reproducibility_page(), (old, new))
    with pytest.raises(AssertionError, match=re.escape(message)):
        _check_uncertainty_diagnostic(edited)


def test_far_band_correlations_are_the_releases() -> None:
    manifest = load_manifest(ASSETS / "echolocation_population_manifest.json")
    study = read_population_study(
        ASSETS / "echolocation_population_study.json", manifest
    )
    farthest_index = max(case.stratum_index for case in study.cases)
    band = [case for case in study.cases if case.stratum_index == farthest_index]
    true_r = np.array(
        [np.linalg.norm(case.truth_position) for case in band], dtype=np.float64
    )
    est_r = np.array([np.linalg.norm(case.mean[:3]) for case in band], dtype=np.float64)
    pearson = float(pearsonr(est_r, true_r).statistic)
    spearman = float(spearmanr(est_r, true_r).statistic)
    expected = (
        "From the release's posterior means, in the farthest band the "
        "correlations between estimated and true distance across its "
        f"{len(band)} cases are weak: "
        f"{_signed_corr(pearson)} (Pearson) and "
        f"{_signed_corr(spearman)} (Spearman)."
    )
    section = _uncertainty_diagnostic_section(_reproducibility_page())
    paragraphs = [
        " ".join(block.split()) for block in re.split(r"\n[ \t]*\n", section.strip())
    ]
    assert expected in paragraphs


def test_uncertainty_reproduce_parser_has_output_and_cases() -> None:
    script = ROOT / "scripts" / "run_echolocation_uncertainty_diagnostic.py"
    spec = importlib.util.spec_from_file_location(
        "run_echolocation_uncertainty_diagnostic_parser_check", script
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    parsed_default = module._parse_args(["reproduce", "--output", "<path>"])
    assert parsed_default.name == "reproduce"
    assert parsed_default.output == "<path>"
    assert parsed_default.cases is None

    parsed_cases = module._parse_args(
        ["reproduce", "--output", "<path>", "--cases", "case-a,case-b"]
    )
    assert parsed_cases.output == "<path>"
    assert parsed_cases.cases == "case-a,case-b"

    with pytest.raises(SystemExit) as missing_output:
        module._parse_args(["reproduce"])
    assert missing_output.value.code != 0


# The keys Reproducibility's front matter may set. Any other can change what
# the page shows without a word of its body changing: ``css``, ``theme``,
# ``header-includes`` and ``include-in-header`` bring in style rules,
# ``format`` holds any of them, and so on. The rendered-site check refuses a
# style or stylesheet the site does not have; this fails first, in the suite.
FRONT_MATTER_KEYS = {"title"}


def _front_matter_keys(page: str) -> list[str]:
    """The keys of the page's front matter: the lines from its first, which
    is ``---``, to the next ``---`` or ``...``.

    A blank line or a ``#`` comment sets nothing. Every other line must be a
    key at column 0 with its value on the same line, so nothing nested or
    continued is read past: each such line fails.
    """
    lines = page.split("\n")
    assert lines[0] == "---", "the page does not open with front matter"
    ends = [n for n, line in enumerate(lines[1:], 1) if line in ("---", "...")]
    assert ends, "the front matter is not closed"
    keys = []
    for line in lines[1 : ends[0]]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        found = re.fullmatch(r"([A-Za-z_][\w-]*):(?: .*)?", line)
        assert found is not None, f"front matter line {line!r} is not `key: value`"
        keys.append(found.group(1))
    return keys


def test_reproducibility_front_matter_sets_only_allowed_keys() -> None:
    keys = _front_matter_keys(_reproducibility_page())
    assert keys and set(keys) <= FRONT_MATTER_KEYS, keys


def test_front_matter_keys_tolerate_a_comment_and_a_blank_line() -> None:
    page = '---\n# The name.\ntitle: "Reproducibility"  # as listed\n\n  # more\n---\n'
    assert _front_matter_keys(page) == ["title"]


def test_front_matter_keys_are_of_the_leading_block_only() -> None:
    """The limit: Pandoc also reads a metadata block further down the page,
    and this does not. What such a block brings into the page's head, the
    rendered-site check refuses."""
    page = "---\ntitle: x\n...\n\n## CI\n\n---\ncss: hide.css\n---\n"
    assert _front_matter_keys(page) == ["title"]


@pytest.mark.parametrize(
    ("front_matter", "found"),
    [
        ('title: "Reproducibility"\ncss: hide.css\n', ["title", "css"]),
        ("header-includes: <style>#ci{display:none}</style>\n", ["header-includes"]),
        ("title: x\ninclude-in-header:\n", ["title", "include-in-header"]),
        ("title: x\ntheme: [cosmo, hide.scss]\n", ["title", "theme"]),
    ],
    ids=["css", "header_includes", "include_in_header", "theme"],
)
def test_front_matter_keys_name_every_key_set(
    front_matter: str, found: list[str]
) -> None:
    keys = _front_matter_keys(f"---\n{front_matter}---\n\n## CI\n")
    assert keys == found
    assert not set(keys) <= FRONT_MATTER_KEYS


@pytest.mark.parametrize(
    ("page", "message"),
    [
        ("## CI\n\n---\ntitle: x\n---\n", "does not open with front matter"),
        ("---\ntitle: x\n\n## CI\n", "is not closed"),
        ("---\ntitle: x\nformat:\n  html:\n    css: y\n---\n", "'  html:'"),
        ("---\ntitle: x\n  - y\n---\n", "'  - y'"),
        ('---\n"css": y\n---\n', "'\"css\": y'"),
        ("---\n{css: y}\n---\n", "'{css: y}'"),
    ],
    ids=["not_first", "unclosed", "nested", "a_list", "a_quoted_key", "a_flow_map"],
)
def test_front_matter_that_is_not_plain_keys_is_refused(
    page: str, message: str
) -> None:
    with pytest.raises(AssertionError, match=re.escape(message)):
        _front_matter_keys(page)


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
        assert caption.endswith(
            "The counts along the top are the runs within both limits. "
            "At each range the square is drawn slightly left and the circle "
            "slightly right, for readability; both are medians at that same range."
        )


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
    globs and the Match the clocks script under ``project.resources``, and
    ``replay.css`` after ``styles.css`` in the HTML ``css`` list.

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
    assert resources == [
        '    - "media/*.mp4"',
        '    - "media/*.png"',
        '    - "match-clocks.js"',
    ]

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

"""The pages' sentences and the numbers in them.

A sentence the library builds must match its ``EXPECTED_PROSE`` pattern in
``scripts/check_site_figures.py``, and many patterns are also shown a malformed
sentence they must refuse. Numbers, names and figure descriptions that a page
states in its own text are checked against the constants, archives, studies and
figures they come from. The pages covered are 1 to 8, the particle-filter
method page and Reproducibility; a marker heads each section. Page 4's one test
is in page 2's section, and the glossary's is in page 6's.

Page 7 is not among the pages ``test_site_page_pins`` pins whole, because its
sentences would run the build-time study; its own pins are here.
"""

import ast
import re
from pathlib import Path

import _uncertainty_fixtures
import matplotlib.pyplot as plt
import numpy as np
import pytest
from _page_7_sentences import (
    clip_replay,
    majority_one,
    majority_two,
    majority_two_others_one,
    sentences,
    shipped_impersonator,
    slower_impersonator,
    split_two,
    three_way_split_one,
    unanimous_one,
    unanimous_two,
)
from _population_fixtures import MANIFEST, encode, release_document, stratum_passes
from _site_source import (
    _INLINE,
    _PAGE_5_SPREADING,
    _PAGE_8,
    _PAGE_8_BODY_PROSE_NUMBERS,
    _PAGE_8_OPTION_PROSE_NUMBERS,
    ARCHIVES,
    COUNT,
    POPULATION_DEPARTURES,
    PROSE_NUMBERS,
    REAL_PROSE,
    REPLAY_EMBEDS,
    REPO,
    SITE,
    STRAY,
    _body_paragraphs,
    _demo_1d,
    _demo_density,
    _demo_multi_mass,
    _dotted,
    _embed_block,
    _fences,
    _is_plot_cell,
    _listing,
    _load_population_release,
    _manifest_page,
    _masked_cells,
    _masked_fences,
    _option_entries,
    _page_8_section,
    _page_8_sentences,
    _plot_cells,
    _population_manifest,
    _python_blocks,
    _python_cells,
    _read_count,
    _visible_paragraphs,
    _without,
    check_site_figures,
)

import clocks
import clocks.viz
from clocks._blob_figures import (
    TWIN_PROFILE,
    fit_point_impostor,
    point_impostor_sentence,
    point_repeated_readings_sentence,
    ridge_correlation,
    ridge_figure,
    ridge_sentence,
    twin_gap_sentence,
    twin_profiles_figure,
)
from clocks._circles import LEFT_PAIRS, RIGHT_PAIRS, ROW_X, equal_ratio_figure
from clocks._echo_study import (
    load_study,
    paired_spread_sentence,
    range_spread_sentence,
)
from clocks._grid_posterior import clock_array_of, twin_of_truth
from clocks._impersonator import demo_setup, impersonate
from clocks._labels_figure import label_average_sentence
from clocks._model_study import (
    MAIN_PARTICLES,
    MAIN_SEEDS,
    MODEL_KS,
    TENFOLD_PARTICLES,
    TENFOLD_SEEDS,
    one_mass_case,
    two_mass_case,
)
from clocks._population_study import (
    bands_sentence,
    load_population_study,
    overall_sentence,
    stratum_summary,
)
from clocks._reach_figure import (
    direction_sentence,
    distance_sentence,
    population_mass_sentence,
    reach_verdict_sentence,
    saturation_sentence,
)
from clocks._replay import Replay, load_replay
from clocks._scale import scale_sentence
from clocks._scenarios import build_head_lattice
from clocks._style import style
from clocks._uncertainty_diagnostic import (
    coverage_mass_split_sentence,
    coverage_summary_sentence,
    load_uncertainty_diagnostic,
    uncertainty_verdict_sentence,
)
from clocks._worlds_figures import (
    CONTOUR_MASSES,
    F1_PANELS,
    moves_sentence,
    relative_spread_sentence,
    surviving_sentence,
    twin_sentence,
)
from clocks.physics import clock_rates_density_gaussian

# --- page 7: the seed spreads, computed in the build ------------------------


PAGE_7 = "story/how-many-masses.qmd"
PAGE_7_HTML = _manifest_page(PAGE_7)
# The page's inline expressions, in source order: each case's prose and figure
# read one study object, computed once in a setup cell before either uses it.
PAGE_7_EXPRESSIONS = [
    "spread_sentence(one_mass)",
    "ranking_sentence(one_mass)",
    "verdict_sentence(one_mass)",
    "clip_sentence(two_masses, clip_replay)",
    "spread_sentence(two_masses)",
    "ranking_sentence(two_masses)",
    "verdict_sentence(two_masses)",
    "counting_sentence(impersonator)",
    "world_sentence(impersonator)",
    "match_sentence(impersonator)",
    "separation_sentence(impersonator)",
]
PAGE_7_ASSIGNMENTS = {
    "one_mass": "study(one_mass_case())",
    "two_masses": "study(two_mass_case())",
    "clip_replay": (
        'load_replay(Path("../../assets/replays/demo_model_comparison.npz"))'
    ),
    "impersonator": "impersonate(demo_setup())",
}
PAGE_7_PLOT_BODY = (
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = model_spread_figure({}, colors)\n"
    "        show(fig)\n"
)
IMPERSONATOR_PLOT_BODY = (
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = impersonator_figure(impersonator, colors)\n"
    "        show(fig)\n"
)
RETIRED_CLOSING_SENTENCE = (
    "These runs leave the exact posterior ranking of two masses against three open."
)
FORBIDDEN_PHRASES = (
    "is the answer",
    "the right answer",
    "the true posterior",
    "confidence interval",
    "recovery rate",
)


def _bound_names(tree: ast.AST) -> list[str]:
    """Every name a cell binds, wherever it binds it (``ast.walk``, not ``body``)."""
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.append(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.alias):
            names.append(node.asname or node.name.split(".")[0])
    return names


def _after_options(cell: str) -> str:
    """The cell's executable body: everything after its leading ``#|`` lines."""
    lines = cell.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if not line.startswith("#|")), len(lines)
    )
    return "".join(f"{line}\n" for line in lines[start:])


def _top_level_assignment(cell: str, name: str) -> ast.Assign | None:
    found = [
        statement
        for statement in ast.parse(cell).body
        if isinstance(statement, ast.Assign)
        and len(statement.targets) == 1
        and isinstance(statement.targets[0], ast.Name)
        and statement.targets[0].id == name
    ]
    return found[0] if len(found) == 1 else None


def _aliased_imports(source: str) -> list[str]:
    """Every ``import``/``from`` name the source binds under a different name."""
    return [
        f"{alias.name} as {alias.asname}"
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
        if alias.asname is not None
    ]


def test_page_7_imports_bind_each_name_to_itself() -> None:
    text = (SITE / PAGE_7).read_text(encoding="utf-8")
    cells = [block.body for block in _python_blocks(text)]
    assert any("clocks._model_study" in cell for cell in cells)
    assert [name for cell in cells for name in _aliased_imports(cell)] == []


def test_the_alias_guard_catches_a_swapped_case() -> None:
    swapped = "from clocks._model_study import two_mass_case as one_mass_case, study"
    assert _aliased_imports(swapped) == ["two_mass_case as one_mass_case"]
    assert _aliased_imports("import numpy as np") == ["numpy as np"]
    assert _aliased_imports("from clocks._model_study import one_mass_case") == []


def test_page_7_computes_each_study_before_using_it() -> None:
    text = (SITE / PAGE_7).read_text(encoding="utf-8")
    cells = [(block.start, block.body) for block in _python_blocks(text)]
    inline = [
        (match.start(), match.group(1))
        for match in _INLINE.finditer(_masked_fences(text))
    ]
    assert [expression for _, expression in inline] == PAGE_7_EXPRESSIONS

    homes: dict[str, list[int]] = {name: [] for name in PAGE_7_ASSIGNMENTS}
    for index, (_, cell) in enumerate(cells):
        for name in _bound_names(ast.parse(cell)):
            if name in homes:
                homes[name].append(index)
    assert {name: len(found) for name, found in homes.items()} == dict.fromkeys(
        PAGE_7_ASSIGNMENTS, 1
    ), homes
    for name, expression in PAGE_7_ASSIGNMENTS.items():
        cell = cells[homes[name][0]][1]
        assert not _is_plot_cell(cell), f"{name} is assigned in a plot cell"
        assert "#| code-fold: true" in cell.splitlines(), name
        assignment = _top_level_assignment(cell, name)
        assert assignment is not None, f"{name} is not assigned at the top level"
        assert ast.dump(assignment.value) == ast.dump(
            ast.parse(expression, mode="eval").body
        ), name
    one_home, two_home = homes["one_mass"][0], homes["two_masses"][0]
    assert homes["clip_replay"] == [two_home] and one_home != two_home
    impersonator_home = homes["impersonator"][0]
    assert impersonator_home not in (one_home, two_home)

    plots = [(start, cell) for start, cell in cells if _is_plot_cell(cell)]
    assert len(plots) == 3
    for (_, cell), name in zip(plots[:2], ("one_mass", "two_masses"), strict=True):
        assert _after_options(cell) == PAGE_7_PLOT_BODY.format(name)
    assert _after_options(plots[2][1]) == IMPERSONATOR_PLOT_BODY

    (embed,) = REPLAY_EMBEDS[PAGE_7]
    starts = [start for start, _ in inline]
    order = [
        cells[one_home][0],
        plots[0][0],
        *starts[:3],
        cells[two_home][0],
        text.index(_embed_block(embed, PAGE_7)),
        starts[3],
        plots[1][0],
        *starts[4:7],
        cells[impersonator_home][0],
        starts[7],
        plots[2][0],
        *starts[8:],
    ]
    assert order == sorted(set(order))


def test_page_7_new_prose_makes_no_exact_claim() -> None:
    """The retired closing sentence is gone, no page text says "exact
    posterior", and no forbidden phrase is read anywhere; the verdict's caution
    is pinned on the render by ``_VERDICT``."""
    body = _body_paragraphs(SITE / PAGE_7)
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, RETIRED_CLOSING_SENTENCE) == 0
    assert _read_count(everything, "exact posterior") == 0
    assert _read_count(body, "can be punished by arithmetic") == 1
    for phrase in FORBIDDEN_PHRASES:
        assert _read_count(everything, phrase) == 0, phrase


# Page 7's counts as its alt text and prose spell them.
_PAGE_7_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 10: "ten"}


def _page_7_section(heading: str) -> list[str]:
    """The body paragraphs under one of page 7's ``##`` headings, up to the
    next heading (``_body_paragraphs``: no caption or alt entry is among them)."""
    body = _body_paragraphs(SITE / PAGE_7)
    title = f"## {heading}"
    assert body.count(title) == 1, title
    start = body.index(title) + 1
    end = next(
        (i for i in range(start, len(body)) if body[i].startswith("#")), len(body)
    )
    return body[start:end]


def test_page_7_copy_counts_follow_the_study_constants() -> None:
    """Only this ties the plot cells' captions and alt text to the study:
    the main runs and their budget, the tenfold runs and their ratio, the
    candidate counts, and each cell's true count from its case, in cell order
    (``one_mass_case()``, then ``two_mass_case()``, as
    ``test_page_7_computes_each_study_before_using_it`` pins). It also ties the
    body's "four runs with ten times the particles" to the same constants."""
    assert TENFOLD_PARTICLES % MAIN_PARTICLES == 0
    ratio = _PAGE_7_WORDS[TENFOLD_PARTICLES // MAIN_PARTICLES]
    tenfold = _PAGE_7_WORDS[len(TENFOLD_SEEDS)]
    main = f"{len(MAIN_SEEDS)} at {MAIN_PARTICLES:,} particles"
    diamonds = f"Diamonds are the {tenfold} runs at {ratio} times the particles."
    candidates = _listing([_PAGE_7_WORDS[k] for k in MODEL_KS])
    cases = (one_mass_case(), two_mass_case())
    cells = _plot_cells(SITE / PAGE_7)[:2]
    assert len(cells) == len(cases)
    for cell, case in zip(cells, cases, strict=True):
        captions = _option_entries(cell, "fig-cap")
        alts = _option_entries(cell, "fig-alt")
        assert len(captions) == len(alts) == 2, (captions, alts)
        for caption in captions:
            assert f"Circles are the main runs, {main}," in caption, caption
            assert diamonds in caption, caption
            assert caption.endswith(f" Truth is K={case.true_k}."), caption
        for alt in alts:
            assert f"For each candidate count, {candidates} masses," in alt, alt
            assert f"Circles are the main runs, {main}," in alt, alt
            assert diamonds in alt, alt
            true_count = _PAGE_7_WORDS[case.true_k]
            assert alt.endswith(f" The true count is {true_count}."), alt
    # The body states the budgets once, at the end of the section's opening
    # paragraph: a restatement elsewhere cannot stand in for a wrong original.
    budgets = (
        "Both budgets are finite-particle estimates: the main runs, and "
        f"{tenfold} runs with {ratio} times the particles."
    )
    assert _page_7_section("One mass")[0].endswith(budgets)
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, f"runs with {ratio} times the particles") == 1


def test_page_7_one_mass_truth_opens_its_section() -> None:
    """Only this keeps the one-mass truth in body prose a reader sees. Its
    ``PROSE_NUMBERS`` rows read ``$x = …$`` and ``$M = …$`` from
    ``one_mass_case()``, but the guard reads captions too, even on a cell that
    draws nothing, where Quarto renders none. So the One mass section's first
    body paragraph must open with both, and its anchor is read once on the
    page, captions and alt text included."""
    truth = one_mass_case().truth
    opening = (
        "Start with a case whose answer key is simple: a single mass at "
        f"$x = {float(truth.positions[0, 0])}$, with $M = {float(truth.masses[0])}$,"
    )
    assert _page_7_section("One mass")[0].startswith(opening)
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, "a case whose answer key is simple") == 1


def test_page_7_one_mass_is_ruled_out_in_the_clip() -> None:
    """Only this ties the "Two masses" section's claim about one mass to the
    animated run: in the archive the page embeds, the estimated posterior
    probability of one mass is below one in a million after every observation
    (measured: at most about 5.14e-7, after the first, and 0 at the end)."""
    (embed,) = REPLAY_EMBEDS[PAGE_7]
    replay = load_replay(ARCHIVES / f"{embed.clip}.npz")
    ks = [int(k) for k in replay.arrays["model_ks"]]
    posterior = replay.arrays["model_posterior"]
    # "the truth holds two masses"; row 0 is the prior, then one row per
    # observation, so rows 1 on are "after every observation"
    assert replay.meta["true_k"] == 2
    assert len(posterior) == replay.meta["n_observations"] + 1
    assert posterior[1:, ks.index(1)].max() < 1e-6  # "below one in a million"
    paragraph = (
        "Now the truth holds two masses, and the scenario is the one animated "
        "below. In that run, the estimated posterior probability of one mass is "
        "below one in a million after every observation. Between two and three, "
        "the runs below show what they estimate."
    )
    # The section's opening body paragraph, at that position: a copy later in
    # the section cannot stand in for a changed original, and the bound and
    # its subject are read once on the page, captions and alt text included.
    assert _page_7_section("Two masses")[0] == paragraph
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, "one in a million") == 1
    assert _read_count(everything, "estimated posterior probability of one mass") == 1


def test_page_7_geometry_note_is_the_scenarios() -> None:
    """Only this ties the geometry note to the two-mass scenario: its second
    mass shares the x of one of the archive's clocks, on a line of clocks, and
    the clocks sit the archive's ``track_offset`` off the track, so not on it."""
    replay = load_replay(ARCHIVES / "demo_model_comparison.npz")
    positions = two_mass_case().truth.positions
    clock_positions = replay.arrays["clock_positions"]
    assert positions.shape[1] == clock_positions.shape[1] == 1  # x is the place
    np.testing.assert_array_equal(positions[:, 0], replay.arrays["true_params"][:2])
    second = float(positions[1, 0])
    assert second in clock_positions[:, 0].tolist()  # "the same $x$ as a clock"
    offset = float(replay.meta["track_offset"])
    assert offset == 1.0  # "though not on it": the clocks sit off the track
    note = (
        f"(One geometric note: this scenario keeps the second mass at $x = {second}$, "
        "the same $x$ as one of the clocks, though not on it: the clocks sit off the "
        f"track, at a perpendicular distance of ${offset}$.)"
    )
    # The one body paragraph holding the note is the note, and the note is
    # read once on the page, so no caption or later copy can stand in for it.
    section = _page_7_section("Two masses")
    assert [block for block in section if "geometric note" in block] == [note]
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, "geometric note") == 1
    assert _read_count(everything, "perpendicular distance") == 1


IMPERSONATOR_HEADING = "A third world that fits as well"
IMPERSONATOR_CAPTION = (
    "Two worlds that the five clocks cannot tell apart. Left: the track, with "
    "the five clocks as filled squares and a candidate sixth clock as an open "
    "square; each mass is a stem as tall as the mass, solid with a dot for the "
    "two-mass truth and dashed with an open diamond for the three-mass world. "
    "Right: at each of the six clocks, the noise-free rate of the three-mass "
    "world minus that of the truth, in standard errors of the average of the "
    "readings at one clock; the shaded band spans one standard error either "
    "side of zero."
)
IMPERSONATOR_ALT = (
    "Two panels side by side. The left panel has position along the track "
    "across and mass up. Five clocks are filled squares on the axis and a "
    "candidate sixth clock is an open square. Two solid stems topped with dots "
    "mark the two masses of the truth; three dashed stems topped with open "
    "diamonds mark the three masses of the other world: two lighter masses "
    "either side of the left mass of the truth, and one almost on top of its "
    "right mass. The right panel has position along the track across and, up, "
    "the rate of the three-mass world minus that of the truth in standard "
    "errors, with a shaded band from minus one to plus one. The points at the "
    "five clocks sit at zero; the point at the sixth clock lies far above the "
    "band."
)
IMPERSONATOR_SECTION = [
    "`{python} counting_sentence(impersonator)`",
    "`{python} world_sentence(impersonator)` "
    "`{python} match_sentence(impersonator)` "
    "`{python} separation_sentence(impersonator)`",
    "In place of the truth's left mass, the three-mass world has two lighter ones "
    "that straddle it and together weigh nearly as much, and its right mass "
    "barely moves. Unlike the split into nearby pieces described above, these "
    "two masses stand well apart. Even so, the three-mass world matches the "
    "truth's noise-free rates at all five original clocks.",
    "No set of readings from these five clocks can make either world fit better "
    "than the other: any dataset is as likely under one world as under the "
    "other. That does not establish a tie in the evidence. Evidence averages "
    "the fit over each model's whole prior, not only at its best world, so the "
    "readings can still move the odds between two masses and three. This "
    "comparison does not tell us why the runs above lean the way they do; it "
    "shows only that, at these clocks, the readings cannot choose between "
    "these two worlds.",
    "Where the clocks stand decides which worlds they can tell apart. Here, one "
    "more clock, close to the left mass, breaks the tie between these two "
    "worlds. We have not run the filter with it. And no number of clocks can "
    "rule out every near-split by fit alone: however many clocks we use, the "
    "pieces can be put close enough together to match the readings as closely "
    "as we like. To compare mass counts, we use the evidence, as in "
    "[Occam's razor, automatic](#occams-razor-automatic). "
    "[Where to Put the Clocks]"
    "(where-to-put-the-clocks.qmd#two-worlds-a-row-cannot-tell-apart) "
    "showed a row of clocks that cannot tell a mass from its mirror image; this "
    "is the same idea on a one-dimensional track.",
    "The [last page](gravitational-echolocation.qmd) turns from counting masses "
    "to a stranger question: could a head full of clocks *feel* one?",
]


def test_page_7_impersonator_section_is_pinned() -> None:
    """The section's body is its computed sentences and three pinned
    paragraphs, then the page's closing hand-off; its one "rule out" is the
    bounded claim, with its qualifier, and it never calls the world an exact
    split. The plot cell's captions and alt text are pinned too."""
    assert _page_7_section(IMPERSONATOR_HEADING) == IMPERSONATOR_SECTION
    everything = _visible_paragraphs(SITE / PAGE_7)
    assert _read_count(everything, "exact split") == 0
    assert _read_count(everything, "near-split") == 1
    assert _read_count(everything, "rule out") == 1
    assert _read_count(everything, "no number of clocks") == 1
    assert _read_count(everything, "by fit alone") == 1
    cell = _plot_cells(SITE / PAGE_7)[2]
    assert _option_entries(cell, "fig-cap") == [IMPERSONATOR_CAPTION] * 2
    assert _option_entries(cell, "fig-alt") == [IMPERSONATOR_ALT] * 2


def test_page_7_impersonator_copy_follows_the_solution() -> None:
    """Only this binds the section's word claims, in its fixed copy, caption
    and alt text, to the world the page solves."""
    imp = impersonate(demo_setup())
    setup, world = imp.setup, imp.world
    truth = setup.truth
    # "Occam's razor, automatic" links to its own heading on this page
    page = (SITE / PAGE_7).read_text(encoding="utf-8")
    assert "](#occams-razor-automatic)" in page
    assert "\n## Occam's razor, automatic\n" in page
    clocks_x = setup.clock_array.positions[:, 0]
    x = world.positions[:, 0]
    true_x = truth.positions[:, 0]
    # "two-mass truth", "three-mass world", "five clocks", "six clocks"
    assert len(truth.masses) == 2 and len(world.masses) == 3
    assert len(clocks_x) == 5 and len(imp.gaps) == 6
    # "two lighter ones that straddle it"
    assert max(world.masses[0], world.masses[1]) < truth.masses[0]
    assert x[0] < true_x[0] < x[1]
    # "together weigh nearly as much" (measured: 0.00048 short)
    assert abs(world.masses[0] + world.masses[1] - truth.masses[0]) < 0.002
    # "these two masses stand well apart" (measured: 0.855)
    assert x[1] - x[0] > 0.5
    # "its right mass barely moves" (measured: 0.0114 and 0.000078)
    assert abs(x[2] - true_x[1]) < 0.05
    assert abs(world.masses[2] - truth.masses[1]) < 0.001
    # "close to the left mass": nearer it than any of the five clocks
    assert abs(setup.sixth - true_x[0]) < np.min(np.abs(clocks_x - true_x[0]))
    # "sit at zero", "matches ... at all five original clocks"
    assert np.all(np.abs(imp.gaps[:5]) < 1e-6)
    # "lies far above the band", "breaks the tie between these two worlds"
    assert imp.gaps[5] > 3


def test_page_7_prose_manifest_has_eleven_patterns() -> None:
    assert PAGE_7_HTML in REAL_PROSE
    assert len(REAL_PROSE[PAGE_7_HTML]) == 11


SENTENCE_LISTS = {
    "unanimous_first": sentences(
        unanimous_one(), split_two(), clip_replay(), shipped_impersonator()
    ),
    "unanimous_second": sentences(
        majority_one(), unanimous_two(), clip_replay(), shipped_impersonator()
    ),
    "three_counts": sentences(
        three_way_split_one(), majority_two(), clip_replay(), slower_impersonator()
    ),
    "two_others": sentences(
        majority_two_others_one(), split_two(), clip_replay(), shipped_impersonator()
    ),
}


@pytest.mark.parametrize(
    "found", list(SENTENCE_LISTS.values()), ids=list(SENTENCE_LISTS)
)
def test_each_prose_pattern_fully_matches_its_sentence(found: list[str]) -> None:
    patterns = REAL_PROSE[PAGE_7_HTML]
    matched = [
        pattern.fullmatch(sentence) is not None
        for pattern, sentence in zip(patterns, found, strict=True)
    ]
    assert matched == [True] * 11


def test_the_sentence_lists_cover_every_verdict_form_and_a_rounded_one() -> None:
    first, second, three, two_others = SENTENCE_LISTS.values()
    majority = "Most runs at each budget ranked "
    assert first[2].startswith("Every run") and second[6].startswith("Every run")
    assert "ranks first: two masses and three masses each led" in first[6]
    assert second[2].startswith(f"{majority}one mass first, but two masses also led")
    assert "one mass, two masses and three masses each led" in three[2]
    assert three[6].startswith(f"{majority}two masses first, but three masses also led")
    assert "but two masses and three masses each also led" in two_others[2]
    assert "1.00 for two" in second[4]
    assert "2,000" in first[0] and "20,000" in first[1]
    assert "would tick faster than" in first[10]
    assert "would tick slower than" in three[10]


_A_PROBABILITY = re.compile(r"\b[01]\.\d{2}\b")


@pytest.mark.parametrize("value", ["1.87", "0.5", "0.123"])
@pytest.mark.parametrize("index", [0, 3, 4])
def test_prose_patterns_refuse_a_malformed_probability(index: int, value: str) -> None:
    sentence = SENTENCE_LISTS["unanimous_first"][index]
    malformed = _A_PROBABILITY.sub(value, sentence, count=1)
    assert malformed != sentence
    assert REAL_PROSE[PAGE_7_HTML][index].fullmatch(sentence)
    assert not REAL_PROSE[PAGE_7_HTML][index].fullmatch(malformed)


@pytest.mark.parametrize("index", [0, 1, 4, 5])
def test_prose_patterns_refuse_a_particle_count_without_its_comma(index: int) -> None:
    sentence = SENTENCE_LISTS["unanimous_first"][index]
    malformed = re.sub(r"\b(\d{1,3}),(\d{3})\b", r"\1\2", sentence, count=1)
    assert re.search(r"\b20?000 particles", malformed), malformed
    assert REAL_PROSE[PAGE_7_HTML][index].fullmatch(sentence)
    assert not REAL_PROSE[PAGE_7_HTML][index].fullmatch(malformed)


@pytest.mark.parametrize("index", [2, 6])
@pytest.mark.parametrize(
    "malformed",
    [
        "",
        "Every run, at both budgets, ranked 2 first.",
        # the caution is missing
        "Most runs at each budget ranked two masses first, but three masses "
        "also led in at least one run.",
        "Most runs at each budget ranked one mass first, but two masses and "
        "three masses each also led in at least one run.",
        # two others without "each"
        "Most runs at each budget ranked one mass first, but two masses and "
        "three masses also led in at least one run; these finite-particle "
        "estimates do not establish the exact ranking or the size of the gap.",
    ],
)
def test_verdict_patterns_refuse_a_malformed_verdict(
    index: int, malformed: str
) -> None:
    assert not REAL_PROSE[PAGE_7_HTML][index].fullmatch(malformed)


@pytest.mark.parametrize(
    ("index", "old", "new"),
    [
        (8, "0.0345", "0.035"),
        (9, "10⁻¹²", "1e-12"),
        (9, "0.04", "0.0339"),
        (10, "5.2", "5.17"),
        (10, "faster", "quicker"),
    ],
)
def test_impersonator_patterns_refuse_malformed_numbers(
    index: int, old: str, new: str
) -> None:
    sentence = SENTENCE_LISTS["unanimous_first"][index]
    assert old in sentence
    malformed = sentence.replace(old, new, 1)
    assert REAL_PROSE[PAGE_7_HTML][index].fullmatch(sentence)
    assert not REAL_PROSE[PAGE_7_HTML][index].fullmatch(malformed)


# --- Reproducibility: the committed echolocation population study -----------


POPULATION_PAGE = "reproduce/reproducibility.qmd"
POPULATION_HTML = _manifest_page(POPULATION_PAGE)
POPULATION_HEADING = "### Echolocation population study {#sec-population-study}"
POPULATION_ASSIGNMENTS = {
    "manifest": (
        'load_manifest(Path("../../assets/echolocation_population_manifest.json"))'
    ),
    "study": (
        "read_population_study("
        'Path("../../assets/echolocation_population_study.json"), manifest)'
    ),
}
POPULATION_EXPRESSIONS = ["bands_sentence(study)", "overall_sentence(study)"]
POPULATION_PLOT_BODY = (
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = population_study_figure(study, colors)\n"
    "        show(fig)\n"
)

POPULATION_CONFIGURATION = """\
The study used a 27-clock cubic head and a uniform inference prior over
positions in the box $[-16, 16]^3$ and masses in $[0.005, 0.15]$,
conditioned on weak-field validity. The committed manifest defines 384 cases
in six equal-width log-range bands from 2 to 8 head circumradii, with 64
cases per band. Within each band, log-range was uniform, directions were
uniform on the sphere, and masses were log-uniform from 0.02 to 0.08.

The study used the same filter controls and inclusive pass rule as the
range study. The filter used 80 observations, noise standard deviation
0.001, 6,000 particles, an ESS target of 0.9, one rejuvenation step, and
proposal scale 1.5. A case passed when the position error was at most 1.0
and the mass error was at most 0.04."""

POPULATION_TIMING = """\
Before the manifest was frozen or reviewed, a timing probe on macOS arm64
ran `echolocation-population-v1-release-s00-c000` on 2026-11-29 and took
3.5 seconds. Only the elapsed time and result type were printed. The
posterior mean, errors, and pass flag were left uninspected."""

POPULATION_REPRODUCTION = """\
From a clean checkout with the committed manifest and release, run the
command below. Replace `<path>` with a new output path in an existing
directory outside `assets/`. The four variables are set to 1 for one
BLAS/OpenMP thread per worker, as in the release run.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \\
  uv run --locked scripts/run_echolocation_population.py reproduce --output "<path>"
```

The full release took about 268 seconds with 5 workers. On the release
machine, the six-case reproduction took about six seconds and matched the
release bit for bit for the first case in each band."""

POPULATION_PROVENANCE = """\
The study file's `environment` field records the Python, NumPy, and SciPy
versions, the operating system and its release, and the machine architecture.
[Pull request #32](https://github.com/jbwhit/clocks/pull/32) records the BLAS
backend, review gate, run, and release commit. The
[November design](https://github.com/jbwhit/clocks/blob/main/docs/plans/2026-11-29-population-reliability-design.md)
defines the study as run."""


def _population_subsection(text: str) -> str:
    assert text.splitlines().count(POPULATION_HEADING) == 1
    before, after = text.split(POPULATION_HEADING, 1)
    assert before.rstrip().endswith(
        "consistent Monte Carlo estimator with finite-particle sampling error, not a\n"
        "deterministic exact integral."
    )
    return after.split("\n### Echolocation population uncertainty diagnostic", 1)[0]


def test_population_imports_bind_each_name_to_itself() -> None:
    cells = _python_cells(SITE / POPULATION_PAGE)
    assert any("clocks._population_study" in cell for cell in cells)
    assert [name for cell in cells for name in _aliased_imports(cell)] == []


def test_population_loads_the_study_before_using_it() -> None:
    _assert_population_order((SITE / POPULATION_PAGE).read_text(encoding="utf-8"))


def test_population_order_ignores_an_expression_shown_in_a_fence() -> None:
    text = (SITE / POPULATION_PAGE).read_text(encoding="utf-8")
    example = "\n```markdown\nIt is `{python} bands_sentence(study)` here.\n```\n"
    end = text.index("\n### Echolocation population uncertainty diagnostic")
    _assert_population_order(text[:end] + example + text[end:])


def _assert_population_order(text: str) -> None:
    cells = [(block.start, block.body) for block in _python_blocks(text)]
    inline = [
        (match.start(), match.group(1))
        for match in _INLINE.finditer(_masked_fences(text))
    ]
    assert [expression for _, expression in inline] == POPULATION_EXPRESSIONS
    masked = _masked_fences(text)
    for expression in POPULATION_EXPRESSIONS:
        assert masked.count(f"`{{python}} {expression}`") == 1

    homes: dict[str, list[int]] = {name: [] for name in POPULATION_ASSIGNMENTS}
    for index, (_, cell) in enumerate(cells):
        for name in _bound_names(ast.parse(cell)):
            if name in homes:
                homes[name].append(index)
    assert len(homes["manifest"]) == 1 and homes["study"] == homes["manifest"], homes
    setup_at, setup = cells[homes["manifest"][0]]
    assert not _is_plot_cell(setup)
    assert setup.startswith("#| code-fold: true\n")
    for name, expression in POPULATION_ASSIGNMENTS.items():
        assignment = _top_level_assignment(setup, name)
        assert assignment is not None, name
        assert ast.dump(assignment.value) == ast.dump(
            ast.parse(expression, mode="eval").body
        ), name
    assert setup.index("manifest =") < setup.index("study =")

    plots = [(start, cell) for start, cell in cells if _is_plot_cell(cell)]
    assert len(plots) == 1
    (plot_at, _) = plots[0]
    start = text.index(POPULATION_HEADING)
    end = text.index("\n### Echolocation population uncertainty diagnostic", start)
    assert start < setup_at < plot_at < inline[0][0] < inline[1][0] < end


def test_population_plot_cell_has_the_pinned_options_and_body() -> None:
    cells = _plot_cells(SITE / POPULATION_PAGE)
    assert len(cells) == 1
    (cell,) = cells
    captions = _option_entries(cell, "fig-cap")
    alts = _option_entries(cell, "fig-alt")
    for entries in (captions, alts):
        assert len(entries) == 2 and entries[0] and entries[0] == entries[1]
    options = [
        "#| code-fold: true",
        "#| renderings: [light, dark]",
        "#| fig-cap:",
        f'#|   - "{captions[0]}"',
        f'#|   - "{captions[1]}"',
        "#| fig-alt:",
        f'#|   - "{alts[0]}"',
        f'#|   - "{alts[1]}"',
    ]
    assert cell == "\n".join(options) + "\n" + POPULATION_PLOT_BODY


POPULATION_PASSAGES = (
    POPULATION_CONFIGURATION,
    POPULATION_DEPARTURES,
    POPULATION_TIMING,
    POPULATION_REPRODUCTION,
    POPULATION_PROVENANCE,
)
POPULATION_DEPARTS = "The implementation departs"


def _population_passage_problems(page: str) -> list[str]:
    """Report each pinned passage that is not the subsection's own text, once.

    ``_population_prose_digits`` takes a passage out wherever it stands, so
    alone it lets one sit in a fenced example while the body says something
    else that holds no digit. Here each passage must be found exactly once,
    outside every fenced block: a passage may hold a whole fence (the
    reproduction command), never lie inside one. And the departures passage
    must be, whole, the one paragraph outside the fences that starts "The
    implementation departs", so a claim added to that paragraph is reported
    though it holds no digit.

    This pins the source's wording and no more. That the rendered page shows
    the departures paragraph, whole, once and in this subsection, is the
    rendered-site check's to establish (``EXPECTED_CLAIMS`` in
    ``scripts/check_site_figures.py``).
    """
    subsection = _population_subsection(page)
    text = _masked_cells(subsection)
    fences = [block for _, block in _fences(subsection)]
    problems = []
    for passage in POPULATION_PASSAGES:
        name = " ".join(passage.split()[:3])
        starts = [found.start() for found in re.finditer(re.escape(passage), text)]
        if len(starts) != 1:
            problems.append(f"{name!r}: {len(starts)} copies")
            continue
        start, end = starts[0], starts[0] + len(passage)
        if any(
            fence.start < end
            and start < fence.end
            and not (start <= fence.start and fence.end <= end)
            for fence in fences
        ):
            problems.append(f"{name!r}: inside a fenced block")
    paragraphs = re.split(r"\n[ \t]*\n", _masked_fences(subsection))
    departures = [
        folded
        for folded in (" ".join(paragraph.split()) for paragraph in paragraphs)
        if folded.startswith(POPULATION_DEPARTS)
    ]
    if departures != [" ".join(POPULATION_DEPARTURES.split())]:
        problems.append(f"the departures paragraph is {departures!r}")
    return problems


def _population_prose_digits(subsection: str) -> list[str]:
    prose = _INLINE.sub("", _masked_cells(subsection))
    remainder = _without(prose, POPULATION_PASSAGES)
    for cell in (block.body for block in _python_blocks(subsection)):
        if _is_plot_cell(cell):
            remainder += " ".join(
                _option_entries(cell, "fig-cap") + _option_entries(cell, "fig-alt")
            )
    return [character for character in remainder if character.isdigit()]


def test_population_fixed_prose_keeps_numbers_in_the_pinned_passages() -> None:
    text = (SITE / POPULATION_PAGE).read_text(encoding="utf-8")
    subsection = _population_subsection(text)
    assert _population_prose_digits(subsection) == []
    assert _population_passage_problems(text) == []
    assert "head circumradii" in subsection
    assert "head radii" not in subsection.casefold()
    assert "It does not estimate population reliability" in text


@pytest.mark.parametrize(
    ("prose", "digits"),
    [
        ("It recovered 42 cases.", ["4", "2"]),
        ("0.64", ["0", "6", "4"]),
        ("The dots show the rates in each band.", []),
    ],
)
def test_population_prose_digit_guard(prose: str, digits: list[str]) -> None:
    text = (SITE / POPULATION_PAGE).read_text(encoding="utf-8")
    end = text.index("\n### Echolocation population uncertainty diagnostic")
    text = text[:end] + prose + "\n\n" + text[end:]
    assert _population_prose_digits(_population_subsection(text)) == digits


def _in_an_example(passage: str) -> str:
    return f"~~~markdown\n\n{passage}\n\n~~~"


# Edits of the population subsection that leave no unpinned digit, each with
# what ``_population_passage_problems`` reports: a pinned passage moved into
# an example under a body paragraph that says something else, a claim added to
# the departures paragraph, and an example that repeats a passage.
POPULATION_MEDIAN = (
    f"{POPULATION_DEPARTS} from the August design. Each case stores its "
    "posterior median."
)
POPULATION_PROBE = "A timing probe ran one case before the manifest was frozen."
POPULATION_EDITS = {
    "departures_moved_into_an_example": (
        POPULATION_DEPARTURES,
        f"{POPULATION_MEDIAN}\n\n{_in_an_example(POPULATION_DEPARTURES)}",
        [
            "'The implementation departs': inside a fenced block",
            f"the departures paragraph is [{POPULATION_MEDIAN!r}]",
        ],
    ),
    "departures_moved_and_the_body_renamed": (
        POPULATION_DEPARTURES,
        f"The study stores posterior medians.\n\n"
        f"{_in_an_example(POPULATION_DEPARTURES)}",
        [
            "'The implementation departs': inside a fenced block",
            "the departures paragraph is []",
        ],
    ),
    "a_claim_added_to_the_departures": (
        POPULATION_DEPARTURES,
        f"{POPULATION_DEPARTURES}\nEach stored estimate is a posterior median.",
        [
            "the departures paragraph is "
            + repr(
                [
                    " ".join(POPULATION_DEPARTURES.split())
                    + " Each stored estimate is a posterior median."
                ]
            )
        ],
    ),
    "timing_moved_into_an_example": (
        POPULATION_TIMING,
        f"{POPULATION_PROBE}\n\n{_in_an_example(POPULATION_TIMING)}",
        ["'Before the manifest': inside a fenced block"],
    ),
}


@pytest.mark.parametrize(
    ("old", "new", "problems"),
    list(POPULATION_EDITS.values()),
    ids=list(POPULATION_EDITS),
)
def test_population_passages_are_the_pages_own_text(
    old: str, new: str, problems: list[str]
) -> None:
    """Only this catches a pinned passage that the page shows as an example
    while its body says something else, or a digit-free claim added to the
    departures paragraph: the digit guard passes each of these edits."""
    text = (SITE / POPULATION_PAGE).read_text(encoding="utf-8")
    assert text.count(old) == 1
    text = text.replace(old, new)
    assert _population_prose_digits(_population_subsection(text)) == []
    assert _population_passage_problems(text) == problems


def test_a_repeated_population_passage_is_reported() -> None:
    text = (SITE / POPULATION_PAGE).read_text(encoding="utf-8")
    end = text.index("\n### Echolocation population uncertainty diagnostic")
    text = text[:end] + "\n" + _in_an_example(POPULATION_TIMING) + "\n" + text[end:]
    assert _population_passage_problems(text) == ["'Before the manifest': 2 copies"]


@pytest.fixture(
    scope="module",
    params=[(64, 60, 40, 20, 5, 0), (64,) * 6],
    ids=["mixed", "all-pass"],
)
def population_sentences(request: pytest.FixtureRequest) -> tuple[str, str]:
    document = release_document(stratum_passes(request.param))
    study = load_population_study(encode(document), MANIFEST)
    return bands_sentence(study), overall_sentence(study)


def test_population_prose_manifest_matches_the_sentences(
    population_sentences: tuple[str, str],
) -> None:
    assert POPULATION_HTML in REAL_PROSE
    patterns = REAL_PROSE[POPULATION_HTML]
    assert len(patterns) == 2
    for pattern, sentence in zip(patterns, population_sentences, strict=True):
        assert pattern.fullmatch(sentence), sentence


@pytest.mark.parametrize("value", ["1.87", "0.5", "0.123"])
@pytest.mark.parametrize("index", [0, 1], ids=["bands", "overall"])
def test_population_prose_patterns_refuse_a_malformed_probability(
    population_sentences: tuple[str, str], index: int, value: str
) -> None:
    sentence = population_sentences[index]
    malformed = _A_PROBABILITY.sub(value, sentence, count=1)
    assert malformed != sentence
    assert not REAL_PROSE[POPULATION_HTML][index].fullmatch(malformed)


def test_population_bands_pattern_requires_exactly_six_bands(
    population_sentences: tuple[str, str],
) -> None:
    bands = population_sentences[0]
    first_five, _, last = bands.rpartition("; ")
    last_band, _, ending = last.partition(", ")
    pattern = REAL_PROSE[POPULATION_HTML][0]
    assert not pattern.fullmatch(f"{first_five}, {ending}")
    assert not pattern.fullmatch(f"{first_five}; {last_band}; {last}")


# --- page 1: the scale sentence -----------------------------------------------


def test_scale_pattern_fits_the_sentence() -> None:
    assert check_site_figures._SCALE.fullmatch(scale_sentence())


@pytest.mark.parametrize(
    ("old", "new"),
    [("about 1.4 ×", "about 1.40 ×"), ("about 7 ×", "about 70 ×")],
    ids=["surface_term_to_two_decimals", "ceiling_to_two_figures"],
)
def test_scale_pattern_refuses_a_wider_number(old: str, new: str) -> None:
    sentence = scale_sentence()
    widened = sentence.replace(old, new)
    assert widened != sentence
    assert not check_site_figures._SCALE.fullmatch(widened)


# --- page 2: the twin and surviving sentences ----------------------------------


def test_twin_pattern_fits_the_sentence() -> None:
    assert check_site_figures._TWIN.fullmatch(twin_sentence(_demo_1d()))


@pytest.mark.parametrize("index", range(5))
def test_twin_pattern_refuses_a_rate_with_five_decimals(index: int) -> None:
    sentence = twin_sentence(_demo_1d())
    rates = list(re.finditer(r"\d\.\d{6}", sentence))
    assert len(rates) == 5
    rate = rates[index]
    shortened = sentence[: rate.end() - 1] + sentence[rate.end() :]
    assert not check_site_figures._TWIN.fullmatch(shortened)


def test_surviving_pattern_fits_the_sentence() -> None:
    assert check_site_figures._SURVIVING.fullmatch(surviving_sentence(_demo_1d()))


@pytest.mark.parametrize("index", range(6))
def test_surviving_pattern_refuses_another_word(index: int) -> None:
    sentence = surviving_sentence(_demo_1d())
    words = list(re.finditer(r"\b(?:inside|outside)\b", sentence))
    assert len(words) == 6
    word = words[index]
    changed = sentence[: word.start()] + "beside" + sentence[word.end() :]
    assert not check_site_figures._SURVIVING.fullmatch(changed)


def test_page_2_fixed_geometry_is_the_archives() -> None:
    """Page 2's fixed geometry text, checked against the archive it describes.

    The prose names the clock positions (three times: in the Match the clocks
    introduction, before "Two worlds, one reading"; for the geometry; and for
    the order of the printed rates), a track offset of one unit, the
    truth, the twin as nearer the centre clock and lighter, and the truth as
    halfway between the centre and right clocks.
    """
    replay = _demo_1d()
    clocks = clock_array_of(replay)
    left, centre, right = clocks.positions[:, 0]
    x_truth, m_truth = replay.arrays["true_params"]
    x_twin, m_twin = twin_of_truth(replay)
    positions = f"x = {left:g}, {centre:g} and {right:g}"
    text = " ".join((SITE / "story/one-clock-is-not-enough.qmd").read_text().split())
    match = (
        f"Here the clocks sit at {positions}, each one unit to the side of the "
        "line the mass lies on."
    )
    assert match in text
    assert text.index(match) < text.index("## Two worlds, one reading")
    for sentence in (
        f"Three clocks sit at {positions}, each one unit to the side of the line "
        "the mass lies on.",
        f"sits on that line at x = {x_truth:g} with mass M = {m_truth:.2f}.",
        "Its twin is a second world, nearer the centre clock and lighter,",
        f"noise-free rates at the clocks at {positions}, in that order:",
        "The truth sits halfway between the centre and right clocks,",
    ):
        assert sentence in text
    assert clocks.track_offset == 1.0
    assert m_truth == pytest.approx(float(f"{m_truth:.2f}"), rel=1e-12)
    assert abs(x_twin - centre) < abs(x_truth - centre)
    assert m_twin < m_truth
    assert x_truth == pytest.approx((centre + right) / 2, rel=1e-12)


_Locus = tuple[tuple[int, int], tuple[float, float], float]


def _page_4_circles() -> tuple[list[_Locus], list[_Locus]]:
    """F3's circles as drawn, left panel then right: (pair, centre, radius)."""
    with style("light") as colors:
        fig = equal_ratio_figure(load_replay(ARCHIVES / "demo_2d.npz"), colors)
    try:
        left, right = (
            [
                (pair, (float(p.center[0]), float(p.center[1])), float(p.radius))
                for pair, p in zip(
                    pairs,
                    [p for p in ax.patches if p.get_gid() == "locus"],
                    strict=True,
                )
            ]
            for ax, pairs in zip(fig.axes, (LEFT_PAIRS, RIGHT_PAIRS), strict=True)
        )
        return left, right
    finally:
        plt.close(fig)


def test_page_4_counts_and_named_clocks_are_the_figures() -> None:
    """Page 4's counts, and the clocks it names for the row's small circle,
    checked against the archive and the figure they describe. The circles'
    geometry is checked in tests/test_circles.py: the left three meet only at
    the truth within the box (``test_left_circles_cross_again_only_outside_the_box``),
    and every right circle is centred on the row and passes through the truth
    and its mirror (``test_row_cannot_tell_the_truth_from_its_mirror``)."""
    replay = load_replay(ARCHIVES / "demo_2d.npz")
    scattered = COUNT[replay.arrays["clock_positions"].shape[0]]
    row = COUNT[len(ROW_X)]
    pairs = COUNT[len(LEFT_PAIRS)]
    assert len(RIGHT_PAIRS) == len(LEFT_PAIRS)
    assert replay.meta["param_names"] == ["x", "y", "M"]  # "one more unknown"
    assert load_replay(ARCHIVES / "demo_1d.npz").meta["param_names"] == ["x", "M"]
    left, right = _page_4_circles()
    (pair, (centre, _), radius), *_ = sorted(right, key=lambda c: c[2])
    named = tuple(ROW_X[i] for i in pair)
    # "not to the clock inside it": exactly one row clock is inside the
    # smallest circle, and it is not one of the circle's pair
    (inside,) = [i for i, x in enumerate(ROW_X) if abs(x - centre) < radius]
    assert inside not in pair
    # "run off the edge of the box and show only as arcs": every left circle
    # reaches past the prior box on at least one side
    box = replay.meta["prior_ranges"][:2]
    for _, point, r in left:
        assert any(
            c - r < lo or c + r > hi for c, (lo, hi) in zip(point, box, strict=True)
        )
    page = SITE / "story/where-to-put-the-clocks.qmd"
    text = " ".join(page.read_text("utf-8").split())
    for phrase in (
        f"the demo's {scattered} clocks are spread across it.",
        f"{pairs} such circles for each of two layouts",
        f"near a row of {row} clocks",
        f"the smallest circle belongs to the clocks at x = {named[0]:g} and "
        f"x = {named[1]:g}, not to the clock inside it.",
        "with one more unknown: position x and y, and mass M.",
        f"the rates that guess predicts at all {scattered} clocks",
    ):
        assert phrase in text, phrase
    (cell,) = _plot_cells(page)
    caption = _option_entries(cell, "fig-cap")[0]
    alt = _option_entries(cell, "fig-alt")[0]
    assert f"Circles of equal ratio for {pairs} pairs of clocks" in caption
    assert f"the demo's {scattered} scattered clocks" in caption
    assert f"a row of {row} clocks" in caption
    assert scattered == row  # the alt counts both panels at once
    assert f"each showing {scattered} clocks as squares" in alt
    assert f"and {pairs} circles." in alt
    assert (
        f"the {pairs} circles run off the edge of the box and show only as arcs, "
        "and they meet only at the true position"
    ) in alt


# What each F1 panel conditions on, by its channels, as the caption names it.
_F1_PANEL_PHRASES: dict[tuple[int, ...], str] = {
    (1,): "the centre clock",
    (1, 2): "the centre and right clocks",
    (0, 1, 2): "all three clocks",
}


def test_f1_caption_says_how_it_was_computed() -> None:
    (cell,) = _plot_cells(SITE / "story/one-clock-is-not-enough.qmd")
    caption = _option_entries(cell, "fig-cap")[0]
    assert "computed on a grid" in caption
    phrases = [_F1_PANEL_PHRASES[channels] for channels in F1_PANELS]
    positions = [caption.find(phrase) for phrase in phrases]
    assert all(position >= 0 for position in positions), (phrases, caption)
    assert positions == sorted(set(positions)), (phrases, caption)


# --- page 3: the moves and relative-spread sentences --------------------------


def test_moves_pattern_fits_the_sentence() -> None:
    assert check_site_figures._MOVES.fullmatch(moves_sentence(_demo_1d()))


def test_moves_pattern_refuses_a_fractional_count() -> None:
    sentence = moves_sentence(_demo_1d())
    changed = re.sub(r"during \d+", "during 13.0", sentence)
    assert changed != sentence
    assert not check_site_figures._MOVES.fullmatch(changed)


def test_spread_1d_pattern_fits_the_sentence() -> None:
    assert check_site_figures._SPREAD_1D.fullmatch(relative_spread_sentence(_demo_1d()))


def _replace_match(sentence: str, pattern: str, index: int, new: str) -> str:
    """``sentence`` with the ``index``-th match of ``pattern`` replaced by ``new``."""
    found = list(re.finditer(pattern, sentence))
    match = found[index]
    return sentence[: match.start()] + new + sentence[match.end() :]


@pytest.mark.parametrize("index", range(2))
def test_spread_1d_pattern_refuses_a_decimal_whole_percent(index: int) -> None:
    sentence = relative_spread_sentence(_demo_1d())
    assert len(re.findall(r"(?<![\d.])\d+%", sentence)) == 2
    changed = _replace_match(sentence, r"(?<![\d.])\d+%", index, "10.0%")
    assert not check_site_figures._SPREAD_1D.fullmatch(changed)


@pytest.mark.parametrize("index", range(5))
def test_spread_1d_pattern_refuses_a_whole_one_decimal_slot(index: int) -> None:
    sentence = relative_spread_sentence(_demo_1d())
    assert len(re.findall(r"\d+\.\d", sentence)) == 5
    changed = _replace_match(sentence, r"\d+\.\d", index, "7")
    assert not check_site_figures._SPREAD_1D.fullmatch(changed)


@pytest.mark.parametrize("index", range(3))
def test_spread_1d_pattern_refuses_unequal_reading_counts(index: int) -> None:
    sentence = relative_spread_sentence(_demo_1d())
    counts = r"(?<=after )\d+|(?<=√)\d+|(?<=averaging )\d+"
    assert len(re.findall(counts, sentence)) == 3
    changed = _replace_match(sentence, counts, index, "49")
    assert not check_site_figures._SPREAD_1D.fullmatch(changed)


# A reading count spelled as one listed word, "three readings" or "the tenth
# noisy reading": what F2's caption and alt leave to the panel titles, which
# F2_ROWS generates. The list is not exhaustive: "a dozen readings", "half the
# readings" or a number word it omits passes, so this guards the common
# spellings only.
_READING_COUNT = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|twenty|thirty|forty|fifty|first|second|third|fourth|fifth|tenth|single"
    r"|last|final)\s+(?:\w+\s+)?readings?\b",
    re.IGNORECASE,
)


def test_f2_caption_and_alt_leave_the_reading_counts_to_the_titles() -> None:
    """Only this catches F2's caption or alt naming a reading count that a
    later change to ``F2_ROWS`` would leave stale. Digits are refused outright,
    apart from the two contour levels; counts in words are caught only in the
    spellings ``_READING_COUNT`` lists."""
    f2, _ = _plot_cells(SITE / "story/the-search.qmd")
    caption = _option_entries(f2, "fig-cap")[0]
    alt = _option_entries(f2, "fig-alt")[0]
    assert "computed on a grid" in caption
    inner, outer = (f"{round(100 * mass)}%" for mass in sorted(CONTOUR_MASSES))
    for text in (caption, alt):
        levels = text.replace(inner, "").replace(outer, "")
        assert STRAY.search(levels) is None, text
        assert _READING_COUNT.search(text) is None, text


@pytest.mark.parametrize(
    "page", ["story/one-clock-is-not-enough.qmd", "story/the-search.qmd"]
)
def test_f1_and_f2_name_the_contour_levels_the_builders_draw(page: str) -> None:
    """Only this catches ``CONTOUR_MASSES`` changing while F1's or F2's caption
    and alt text still name the old percentages: the builders' own tests check
    the drawn contours against that constant, not against these words."""
    inner, outer = (f"{round(100 * mass)}%" for mass in sorted(CONTOUR_MASSES))
    cell = _plot_cells(SITE / page)[0]
    texts = _option_entries(cell, "fig-cap") + _option_entries(cell, "fig-alt")
    assert len(texts) == 4
    for text in texts:
        assert f"about {inner} and {outer} of the" in text, text
        assert re.findall(r"\d+%", text) == [inner, outer], text


_LEVEL_TERMS = re.compile(r"\b(outer|inner)\b|(\d+)%", re.IGNORECASE)


def _contour_level_pairs(text: str) -> list[tuple[str | None, int]]:
    """Pair each percentage in a page's prose with the nearest preceding
    "outer" or "inner" (None before either), in source order. Fenced blocks and
    inline expressions are left out: the captions have their own test, and a
    generated sentence its own pattern."""
    prose = _INLINE.sub("", _masked_fences(text))
    pairs: list[tuple[str | None, int]] = []
    word = None
    for match in _LEVEL_TERMS.finditer(prose):
        if match.group(1) is not None:
            word = match.group(1).lower()
        else:
            pairs.append((word, int(match.group(2))))
    return pairs


@pytest.mark.parametrize(
    ("page", "words"),
    [
        ("story/one-clock-is-not-enough.qmd", ("outer", "outer", "inner")),
        ("story/the-search.qmd", ("outer", "inner")),
    ],
)
def test_pages_2_and_3_name_the_contour_levels_in_order(
    page: str, words: tuple[str, ...]
) -> None:
    """Only this catches pages 2 and 3's prose naming a contour level that
    ``CONTOUR_MASSES`` no longer draws, or naming the inner contour's level for
    the outer one: the caption test reads the figure options, not the prose."""
    inner, outer = (round(100 * mass) for mass in sorted(CONTOUR_MASSES))
    level = {"inner": inner, "outer": outer}
    text = (SITE / page).read_text(encoding="utf-8")
    assert _contour_level_pairs(text) == [(word, level[word]) for word in words]


@pytest.mark.parametrize(
    ("prose", "expected"),
    [
        pytest.param(
            "The outer contour holds 90%, the inner one 50%.",
            [("outer", 90), ("inner", 50)],
            id="in_order",
        ),
        pytest.param(
            "About 90% lies inside the Outer one.\n\n"
            "```{python}\nx = '50%'\n```\n\nIt reads `{python} f'{50}%'`.",
            [(None, 90)],
            id="fences_and_expressions_left_out",
        ),
    ],
)
def test_contour_level_pairs(
    prose: str, expected: list[tuple[str | None, int]]
) -> None:
    assert _contour_level_pairs(prose) == expected


@pytest.mark.parametrize(
    "text", ["after three readings", "the first reading", "after ten noisy readings"]
)
def test_reading_counts_in_words_are_found(text: str) -> None:
    assert _READING_COUNT.search(text)
    assert not _READING_COUNT.search("titled with how many readings it follows")


# --- the particle-filter method page: the ESS target line --------------------


def test_the_ess_target_line_is_drawn_beneath_the_trace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cell runs, so a later z-order change is seen as well as the call."""
    page = SITE / "method" / "the-particle-filter.qmd"
    (cell,) = [cell for cell in _plot_cells(page) if "ax_ess.axhline" in cell]
    shown: list[plt.Figure] = []
    monkeypatch.setattr(clocks.viz, "show", shown.append)
    try:
        exec(compile(cell, "ess-cell", "exec"), {})
        assert len(shown) == 2
        for fig in shown:
            lines = fig.axes[0].lines
            (trace,) = [line for line in lines if line.get_marker() == "o"]
            (target,) = [line for line in lines if line.get_linestyle() == "--"]
            assert target.get_zorder() < trace.get_zorder()
    finally:
        for fig in shown:
            plt.close(fig)


# --- page 5: the twin, the ridge and the spreading figure --------------------


_PAGE_5 = SITE / "story/point-or-blob.qmd"


def _page_5_cell(name: str) -> str:
    """The one plot cell of page 5 whose program names ``name``."""
    (cell,) = [cell for cell in _plot_cells(_PAGE_5) if name in cell]
    return cell


def test_twin_gap_pattern_fits_the_sentence() -> None:
    assert check_site_figures._TWIN_GAP.fullmatch(twin_gap_sentence(_demo_density()))


@pytest.mark.parametrize("index", range(2))
def test_twin_gap_pattern_refuses_a_gap_with_one_decimal(index: int) -> None:
    sentence = twin_gap_sentence(_demo_density())
    edited = _replace_match(sentence, r"\d+\.\d{2}", index, "0.5")
    assert edited != sentence
    assert not check_site_figures._TWIN_GAP.fullmatch(edited)


def test_ridge_pattern_fits_the_sentence() -> None:
    assert check_site_figures._RIDGE.fullmatch(ridge_sentence(_demo_density()))


@pytest.mark.parametrize(
    ("value", "fits"),
    [
        ("-1.00", True),
        ("-0.05", True),
        ("-1.0", False),
        ("0.95", False),
        ("+0.95", False),
        ("-0.00", False),
    ],
)
def test_ridge_pattern_takes_a_negative_correlation_to_two_decimals(
    value: str, fits: bool
) -> None:
    sentence = ridge_sentence(_demo_density())
    edited = _replace_match(sentence, r"-?\d\.\d{2}(?=:)", 0, value)
    assert bool(check_site_figures._RIDGE.fullmatch(edited)) is fits


def test_point_patterns_fit_the_sentences() -> None:
    replay = _demo_density()
    impostor = fit_point_impostor(replay)
    impostor_text = point_impostor_sentence(impostor)
    readings_text = point_repeated_readings_sentence(impostor)
    assert check_site_figures._POINT_IMPOSTOR.fullmatch(impostor_text)
    assert check_site_figures._POINT_READINGS.fullmatch(readings_text)

    shifted = Replay(
        meta=replay.meta,
        arrays={
            **replay.arrays,
            "clock_positions": replay.arrays["clock_positions"] + 0.5,
        },
    )
    shifted_text = point_impostor_sentence(fit_point_impostor(shifted))
    assert "closer at every clock" not in shifted_text
    assert check_site_figures._POINT_IMPOSTOR.fullmatch(shifted_text)

    assert not check_site_figures._POINT_IMPOSTOR.fullmatch(
        impostor_text.replace("0.0510", "0.051")
    )
    assert not check_site_figures._POINT_IMPOSTOR.fullmatch(
        impostor_text.replace("0.75", "0.750")
    )
    assert not check_site_figures._POINT_READINGS.fullmatch(
        readings_text.replace("√60", "√240")
    )
    assert not check_site_figures._POINT_READINGS.fullmatch(
        readings_text.replace("5.8", "5.81")
    )


def test_spreading_caption_is_the_cells_curves(monkeypatch: pytest.MonkeyPatch) -> None:
    """The spreading figure's caption and alt describe the curves its cell draws.

    The cell runs up to its theme loop with the density forward model wrapped,
    so the parameter vectors that reached the quadrature are recorded: the cell
    reassigns ``amplitude`` inside its loop, so the namespace cannot say.
    """
    cell = _page_5_cell("clock_rates_density_gaussian")
    recorded: list[np.ndarray] = []
    original = clocks.clock_rates_density_gaussian

    def wrapper(params: np.ndarray, clock_array: object) -> np.ndarray:
        recorded.append(np.array(params, dtype=float))
        return original(params, clock_array)

    monkeypatch.setattr(clocks, "clock_rates_density_gaussian", wrapper)
    tree = ast.parse(cell)
    loop = next(
        index
        for index, node in enumerate(tree.body)
        if isinstance(node, ast.For) and _dotted(node.iter) == "THEMES"
    )
    namespace: dict[str, object] = {}
    exec(compile(ast.Module(tree.body[:loop], []), "page-5", "exec"), namespace)

    sigmas = namespace["sigmas"]
    point = namespace["point"]
    xs = namespace["xs"][:, 0]
    assert len(sigmas) == 2
    assert len(recorded) == len(sigmas)
    total = point.masses[0]
    for mu, sigma, amplitude in recorded:
        assert amplitude * sigma * np.sqrt(2 * np.pi) == pytest.approx(
            total, rel=1e-12, abs=0
        )
        assert mu == point.positions[0, 0]
    widths = [sigma for _, sigma, _ in recorded]
    assert widths == sorted(widths)
    curves = [namespace["point_rates"], *namespace["gaussian_rates"]]
    # "Each curve dips near the mass": every curve is symmetric about the
    # shared centre, so its sampled minimum is the grid point nearest it,
    # within half a grid step.
    step = xs[1] - xs[0]
    for rates in curves:
        assert abs(xs[np.argmin(rates)] - point.positions[0, 0]) <= step / 2
    depths = [1 - float(np.min(rates)) for rates in curves]
    spans = [_half_depth_width(xs, np.asarray(rates)) for rates in curves]
    assert depths == sorted(depths, reverse=True) and len(set(depths)) == 3
    assert spans == sorted(spans) and len(set(spans)) == 3

    for option in ("fig-cap", "fig-alt"):
        entries = _option_entries(cell, option)
        assert len(entries) == 2
        for entry in entries:
            assert "equal total mass" in entry
            assert "at two widths" in entry
            assert "flattens and broadens the dip" in entry
    for entry in _option_entries(cell, "fig-alt"):
        assert "Each curve dips near the mass" in entry


def test_spreading_caption_mass_is_the_cells() -> None:
    """The spreading figure's caption states the pinned cell's total_mass literal."""
    masses = [
        node.value.value
        for node in ast.parse(_PAGE_5_SPREADING).body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "total_mass"
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, (int, float))
        and not isinstance(node.value.value, bool)
    ]
    assert len(masses) == 1
    value = masses[0]
    captions = _option_entries(_page_5_cell("clock_rates_density_gaussian"), "fig-cap")
    assert len(captions) == 2
    for caption in captions:
        assert f"({value:g})" in caption


def _half_depth_width(xs: np.ndarray, rates: np.ndarray) -> float:
    """The dip's full width at half depth, between the two crossings of the
    half-depth level, each found by linear interpolation between the grid
    points either side of it."""
    level = 1 - (1 - rates.min()) / 2
    below = rates < level
    left, right = np.flatnonzero(below)[[0, -1]]
    assert below[left : right + 1].all() and 0 < left and right < len(rates) - 1

    def crossing(outside: int, inside: int) -> float:
        fraction = (rates[outside] - level) / (rates[outside] - rates[inside])
        return float(xs[outside] + fraction * (xs[inside] - xs[outside]))

    return crossing(right + 1, right) - crossing(left - 1, left)


def test_page_5_names_what_its_new_figures_draw() -> None:
    """The fixed words that compare the twin with the truth, and that read the
    ridge figure, hold for the archive and the builders."""
    replay = _demo_density()
    _, true_width, true_amplitude = replay.arrays["true_params"]
    _, twin_width, twin_amplitude = TWIN_PROFILE
    assert twin_width < true_width and twin_amplitude > true_amplitude
    assert ridge_correlation(replay) < 0

    prose = " ".join(_PAGE_5.read_text(encoding="utf-8").split())
    assert "beside a twin: a narrower, taller Gaussian, chosen in advance" in prose
    for alt in _option_entries(_page_5_cell("twin_profiles_figure"), "fig-alt"):
        assert "and a narrower, taller twin" in alt
    ridge_cell = _page_5_cell("ridge_figure")
    for caption in _option_entries(ridge_cell, "fig-cap"):
        assert caption.endswith("The larger dot is the true width and amplitude.")
    for alt in _option_entries(ridge_cell, "fig-alt"):
        assert "slope down from left to right: wider hypotheses tend to" in alt
        assert alt.endswith("One larger dot marks the true width and amplitude.")

    for theme in clocks.viz.THEMES:
        with style(theme) as colors:
            fig = ridge_figure(replay, colors)
        try:
            (ax,) = fig.axes
            by_gid = {artist.get_gid(): artist for artist in ax.collections}
            cloud, truth = by_gid["cloud"], by_gid["truth"]
            assert truth.get_sizes().min() > cloud.get_sizes().max()
            assert len(truth.get_offsets()) == 1
        finally:
            plt.close(fig)


def test_page_5_recalls_page_2_in_page_2s_words() -> None:
    """Page 5 recalls page 2's twins as page 2 states them: they share a
    noise-free rate at one clock, not a reading, which carries noise."""
    recalled = (
        "where a light mass near the clock and a heavy one far away gave the same "
        "noise-free rate: here a wider, lower profile trades against a narrower, "
        "higher one."
    )
    assert sum(recalled in block for block in _body_paragraphs(_PAGE_5)) == 1
    everything = _visible_paragraphs(_PAGE_5)
    assert _read_count(everything, "gave the same") == 1
    assert _read_count(everything, "the same reading") == 0
    page_2 = " ".join(
        (SITE / "story/one-clock-is-not-enough.qmd").read_text(encoding="utf-8").split()
    )
    assert "the two worlds give the same noise-free rate at the centre clock" in page_2


def test_page_5_f4_bars_are_one_noise_standard_deviation() -> None:
    """F4's caption and alt name bars one observation-noise standard deviation
    either side of the true rate: the bars the builder draws."""
    replay = _demo_density()
    sd = replay.meta["noise_std"]
    cell = _page_5_cell("twin_profiles_figure")
    for caption in _option_entries(cell, "fig-cap"):
        assert (
            "a bar reaching one observation-noise standard deviation either side "
            "of the true rate." in caption
        )
    for alt in _option_entries(cell, "fig-alt"):
        assert (
            "a vertical bar reaching one observation-noise standard deviation "
            "either side of the true rate." in alt
        )
    with style("light") as colors:
        fig = twin_profiles_figure(replay, colors)
    try:
        rates = fig.axes[1]
        by_gid = {artist.get_gid(): artist for artist in rates.get_children()}
        segments = np.array(by_gid["noise"].get_segments())
        truth = by_gid["rates-truth"].get_ydata()
        low, high = segments[:, 0, 1], segments[:, 1, 1]
        np.testing.assert_allclose((high - low) / 2, sd, rtol=1e-12, atol=0)
        np.testing.assert_allclose((high + low) / 2, truth, rtol=1e-12, atol=0)
    finally:
        plt.close(fig)


def test_page_5_says_the_demo_draws_fresh_noise_for_every_reading() -> None:
    """The page says so, and the archive's readings do not repeat: no two
    readings' departures from the noise-free rates are the same.

    That is all this measures. It is what fresh noise implies, but it would
    also hold for an offset shared by every reading plus a jitter of each
    one's own; that the draws are independent rests on the simulator, which
    makes one Gaussian draw per observation (``clocks.api.simulate``)."""
    replay = _demo_density()
    prose = " ".join(_PAGE_5.read_text(encoding="utf-8").split())
    assert "The demo draws fresh noise for every reading, so averaging" in prose
    noise_free = clock_rates_density_gaussian(
        replay.arrays["true_params"], clock_array_of(replay)
    )
    departures = replay.arrays["observations"] - noise_free
    assert len(departures) == replay.meta["n_observations"]
    assert len(np.unique(departures, axis=0)) == len(departures)


def test_page_5_nearest_clocks_bracket_the_blobs_centre() -> None:
    """Page 5's closing note says the nearest clocks lie to either side of the
    blob's centre; verify that on the demo_density archive."""
    note = "here the nearest clocks lie to either side of the blob's centre."
    assert sum(note in paragraph for paragraph in _body_paragraphs(_PAGE_5)) == 1

    replay = _demo_density()
    centre = float(replay.arrays["true_params"][0])
    clock_x = replay.arrays["clock_positions"][:, 0]
    distances = np.abs(clock_x - centre)
    order = np.argsort(distances)
    assert distances[order[1]] < distances[order[2]]
    near_left, near_right = sorted(float(clock_x[i]) for i in order[:2])
    assert near_left < centre < near_right


# --- page 6: the two labelings and the superposition figure ------------------


_PAGE_6 = SITE / "story/two-hidden-masses.qmd"


def test_label_average_pattern_fits_the_sentence() -> None:
    assert check_site_figures._LABEL_AVERAGE.fullmatch(
        label_average_sentence(_demo_multi_mass())
    )


@pytest.mark.parametrize("index", range(3))
def test_label_average_pattern_refuses_a_position_with_one_decimal(index: int) -> None:
    sentence = label_average_sentence(_demo_multi_mass())
    edited = _replace_match(sentence, r"-?\d+\.\d{2}", index, "1.3")
    assert edited != sentence
    assert not check_site_figures._LABEL_AVERAGE.fullmatch(edited)


def _superposition_cell() -> str:
    """The one plot cell of page 6 that sets a single mass beside the pair."""
    (cell,) = [cell for cell in _plot_cells(_PAGE_6) if "one_mass" in cell]
    return cell


def _run_to_theme_loop(cell: str) -> dict[str, object]:
    """The namespace a cell leaves when it is run up to its theme loop."""
    tree = ast.parse(cell)
    loop = next(
        index
        for index, node in enumerate(tree.body)
        if isinstance(node, ast.For) and _dotted(node.iter) == "THEMES"
    )
    namespace: dict[str, object] = {}
    exec(compile(ast.Module(tree.body[:loop], []), "page-6", "exec"), namespace)
    return namespace


def _interior_minima(profile: np.ndarray) -> int:
    """How many points of a sampled curve lie below both their neighbours."""
    inner = profile[1:-1]
    return int(np.count_nonzero((inner < profile[:-2]) & (inner < profile[2:])))


def test_superposition_text_is_the_cells_numbers() -> None:
    """Only this ties the superposition figure's words to the curves its cell
    draws: the largest one-clock gap and the clock it is at, the one dip
    against two, and the premise that the cell's pair is the demo's and its
    single mass their sum.

    The cell runs up to its theme loop, and its ``readings`` and ``profiles``
    are read from what it leaves; gaps are in the demo archive's noise
    standard deviations.
    """
    cell = _superposition_cell()
    namespace = _run_to_theme_loop(cell)
    replay = _demo_multi_mass()
    truth = replay.arrays["true_params"]
    clock_positions = namespace["clock_positions"]
    clock_array = namespace["clock_array"]
    pair, single = namespace["two_masses"], namespace["one_mass"]
    series = namespace["series"]

    # The premise: the demo's pair at the demo's clocks, against one mass of
    # their combined weight "placed between them".
    assert [config for _, _, config in series] == [pair, single]
    np.testing.assert_allclose(pair.positions[:, 0], truth[:2], rtol=1e-12, atol=0)
    np.testing.assert_allclose(pair.masses, truth[2:], rtol=1e-12, atol=0)
    assert single.masses.shape == (1,)
    assert single.masses[0] == pytest.approx(pair.masses.sum(), rel=1e-12, abs=0)
    assert pair.positions.min() < single.positions[0, 0] < pair.positions.max()
    np.testing.assert_array_equal(clock_positions, replay.arrays["clock_positions"])
    # "set back to track_offset=2.0 so the combined mass stays inside the
    # model's domain": at the demo's own offset the single mass is outside it.
    assert namespace["dense"].track_offset == clock_array.track_offset
    assert replay.meta["track_offset"] < clock_array.track_offset
    demo_clocks = clocks.ClockArray(
        positions=clock_positions, track_offset=replay.meta["track_offset"]
    )
    with pytest.raises(ValueError, match="weak-field"):
        clocks.clock_rates(single, demo_clocks)

    pair_reading, single_reading = namespace["readings"]
    gaps = np.abs(pair_reading - single_reading) / replay.meta["noise_std"]
    widest = int(np.argmax(gaps))
    clock, gap = float(clock_positions[widest, 0]), float(gaps[widest])
    pair_profile, single_profile = namespace["profiles"]
    assert _interior_minima(np.asarray(pair_profile)) == 2
    assert _interior_minima(np.asarray(single_profile)) == 1
    assert [marker for _, marker, _ in series] == ["o", "s"]  # circles, squares

    # Each text below is matched whole, so no clause can move a number to
    # another statistic or rename the comparison. The words that carry data,
    # and the assertion behind each:
    # - "combined weight", "placed between them", "two demo masses": the
    #   premise assertions above (the single mass is the pair's sum);
    # - "track_offset=...": the cell's own offset, set back from the demo's;
    # - "one dip where the pair makes two", "one dip against two": the
    #   interior minima above; "circles", "squares": the series markers;
    # - "five": the cell's clock count;
    # - "up to about three times the observation noise": the widest gap, in
    #   [2.5, 3.5); "nearly three noise standard deviations": the same gap,
    #   in [2.5, 3.0), stated at the one clock where it occurs, for a single
    #   reading, and "the largest gap at any of the clocks" because that
    #   clock is the argmax.
    count = COUNT[len(clock_positions)]
    assert 2.5 <= gap < 3.0
    caption = (
        "Tick-rate profiles for the two demo masses against a single mass of the "
        "combined weight placed between them, with the clocks set back to "
        f"`track_offset={clock_array.track_offset}` so the combined mass stays "
        "inside the model's domain. The single mass makes one dip where the pair "
        f"makes two, and at the {count} marked clock positions the curves differ "
        "by up to about three times the observation noise."
    )
    alt = (
        "Line chart of tick rate against position along the track, with a legend. "
        f"One curve, with circles at the {count} clocks, is for the two demo "
        "masses; the other, with squares at the clocks, is for a single mass of "
        "their combined weight placed between them. The single mass makes one dip "
        f"where the pair makes two, and at the {count} clocks the circles and "
        "squares differ by up to about three times the observation noise."
    )
    assert _option_entries(cell, "fig-cap") == [caption, caption]
    assert _option_entries(cell, "fig-alt") == [alt, alt]

    lead_in = (
        "The figure below sets the two demo masses beside a single mass of their "
        "combined weight, placed between them."
    )
    gap_paragraph = (
        "The two curves differ in shape, one dip against two, and at the clock at "
        f"$x = {clock:g}$ this pair and this combined mass differ by nearly three "
        "noise standard deviations in a single reading. That is the largest gap at "
        "any of the clocks. It compares the pair with one single mass, fixed by "
        "hand; the figure does not say how close a better-placed single mass could "
        "get."
    )
    # The paragraph and the lead-in are body prose: a caption on a cell that
    # draws nothing, or an alt entry, would hold them where no reader sees.
    body = _body_paragraphs(_PAGE_6)
    assert gap_paragraph in body
    assert sum(block.count(lead_in) for block in body) == 1
    # The gap's statistic is named in that one paragraph and nowhere else, so
    # no other sentence can restate it for another statistic, in a caption or
    # an alt entry either; the lead-in is read once in all of it. The counts
    # are of words as read (``_read_count``), so a capital, emphasis or a
    # no-break space does not let a restatement past.
    everything = _visible_paragraphs(_PAGE_6)
    assert _read_count(everything, lead_in) == 1
    assert _read_count(everything, "nearly three") == 1
    assert (
        _read_count(everything, "noise standard deviation", "noise standard deviations")
        == 1
    )


@pytest.mark.parametrize(
    ("block", "count"),
    [
        pytest.param("They differ by nearly three of them.", 1, id="as_written"),
        pytest.param("Nearly three times the noise is the gap.", 1, id="a_capital"),
        pytest.param("They differ by nearly *three* of them.", 1, id="emphasis"),
        pytest.param("They differ by __nearly__ three.", 1, id="strong_emphasis"),
        pytest.param("They differ by nearly&nbsp;three.", 1, id="an_entity"),
        pytest.param(
            "They differ by nearly\N{NO-BREAK SPACE}three.", 1, id="a_no_break_space"
        ),
        pytest.param("They differ by nearly \t three.", 1, id="a_tab"),
        pytest.param("They differ by nearly `three` of them.", 1, id="a_code_span"),
        pytest.param(
            "They differ by nearly [three](three.html) of them.", 1, id="a_link"
        ),
        pytest.param("Nearly three here, and nearly three there.", 2, id="twice"),
        pytest.param("They differ by [nearly][gap] three.", 1, id="a_reference_link"),
        pytest.param(
            "They differ by [nearly][three] of them.", 1, id="a_reference_no_link"
        ),
        pytest.param(
            "They [differ][gap] by [nearly][three] of them.", 1, id="references_mixed"
        ),
        pytest.param("They differ by [nearly][] three.", 1, id="a_collapsed_link"),
        pytest.param("They differ by [nearly] three.", 1, id="a_shortcut_link"),
        pytest.param(
            'They differ by [nearly](gap.html "The gap") three.', 1, id="a_titled_link"
        ),
        pytest.param(
            "They differ by [nearly](<the gap.html>) three.", 1, id="an_angled_link"
        ),
        pytest.param(
            "They differ by [nearly](gap_(a_(b)_c).html (gap)) three.",
            1,
            id="parentheses_in_a_link",
        ),
        pytest.param(
            'They differ by [nearly](gap.html "Step 1) The gap") three.',
            1,
            id="a_bracket_in_a_quoted_title",
        ),
        pytest.param(
            "They differ by [nearly](gap.html 'Step 1) The gap') three.",
            1,
            id="a_bracket_in_a_single_quoted_title",
        ),
        pytest.param(
            "They differ by [nearly](gap.html (Step 1\\) The gap)) three.",
            1,
            id="a_bracket_in_a_bracketed_title",
        ),
        pytest.param(
            'They differ by [nearly](<gap)s.html> "The gap") three.',
            1,
            id="a_bracket_in_an_angled_link",
        ),
        pytest.param(
            'They differ by [nearly](gap.html "a "gap" b) c") three.',
            1,
            id="quotes_in_a_title",
        ),
        pytest.param(
            'They differ by [nearly](gap.html\n"Step 1) The gap") three.',
            1,
            id="a_title_on_the_next_line",
        ),
        pytest.param(
            "They differ by [nearly][the\\]gap] three.",
            1,
            id="a_bracket_in_a_reference",
        ),
        pytest.param(
            'They differ by [nearly]{.gap key="a}b"} three.',
            1,
            id="a_bracket_in_attributes",
        ),
        pytest.param(
            "They differ by nearly^[See [the gap](gap.html) there.] three.",
            1,
            id="a_link_in_an_inline_note",
        ),
        pytest.param(
            'They differ by <span title="a > b">nearly</span> three.',
            1,
            id="a_bracket_in_a_tag",
        ),
        pytest.param(
            "They differ by nearly three, see <https://example.org/nearly/three>.",
            2,
            id="an_autolink",
        ),
        pytest.param(
            "Write to <nearly@three.example.org> today.", 1, id="an_email_autolink"
        ),
        pytest.param(
            "They differ by nearly <https://example.org/gap> three.",
            0,
            id="an_autolink_between",
        ),
        pytest.param(
            "They differ by [nearly](gap.html){.gap} three.", 1, id="link_attributes"
        ),
        pytest.param("They differ by [nearly]{.gap} three.", 1, id="a_span"),
        pytest.param("They differ by `nearly`{.gap} three.", 1, id="code_attributes"),
        pytest.param("They differ by nearly[^gap] three.", 1, id="a_footnote_mark"),
        pytest.param("They differ by nearly^[A gap.] three.", 1, id="an_inline_note"),
        pytest.param(
            'They differ by <span class="gap">nearly</span> three.', 1, id="an_html_tag"
        ),
        pytest.param(
            "They differ by nearly <!-- a gap --> three.", 1, id="an_html_comment"
        ),
        pytest.param("They differ by [nearly gap][three].", 0, id="a_label_between"),
        pytest.param("They differ by nearly &lt;b&gt; three.", 0, id="a_shown_tag"),
        pytest.param("The gap grew nearly threefold.", 0, id="a_longer_word_after"),
        pytest.param("It grew linearly three times.", 0, id="a_longer_word_before"),
        pytest.param("They differ by three, nearly.", 0, id="another_order"),
    ],
)
def test_read_count_reads_words_not_markup(block: str, count: int) -> None:
    assert _read_count([block], "nearly three") == count


def test_read_count_reads_a_maybe_unshown_part_whole() -> None:
    """A part is shown whole or not at all: no reading takes one word of a
    reference and leaves the other, and a phrase may start or end inside a
    part that is shown."""
    block = "They differ by [nearly][the three] of them."
    assert _read_count([block], "nearly three") == 0
    assert _read_count([block], "nearly the three of") == 1
    assert _read_count([block], "nearly of them") == 1
    assert _read_count([block], "the three") == 1
    assert _read_count([block], "by nearly the") == 1
    # Shown, the note makes a second reading that the first must not use up.
    assert _read_count(["They are nearly^[three nearly] three."], "nearly three") == 2
    # A stretch ends at a bracket of its own kind, never in the middle of one.
    block = "They differ by [nearly](gap.html a three) of them."
    assert _read_count([block], "nearly three") == 0
    assert _read_count([block], "nearly of them") == 1


def test_read_count_reads_each_block_alone_and_any_of_its_phrases() -> None:
    assert _read_count(["They differ by nearly", "three of them."], "nearly three") == 0
    blocks = ["One noise standard deviation.", "Two Noise *standard* deviations."]
    assert _read_count(blocks, "noise standard deviation") == 1
    assert (
        _read_count(blocks, "noise standard deviation", "noise standard deviations")
        == 2
    )


def test_body_paragraphs_leave_out_captions_and_alt_text(tmp_path: Path) -> None:
    """A caption or an alt entry is a block of ``_visible_paragraphs`` and
    none of ``_body_paragraphs``, whose other blocks are the same."""
    page = tmp_path / "page.qmd"
    page.write_text(
        "The body says this.\n\n"
        "```{python}\n#| code-fold: true\n"
        '#| fig-cap:\n#|   - "The caption says this."\n'
        '#| fig-alt:\n#|   - "The alt text says this."\nx = None\n```\n\n'
        "- A bullet says this.\n",
        encoding="utf-8",
    )
    body = ["The body says this.", "- A bullet says this."]
    assert _body_paragraphs(page) == body
    assert _visible_paragraphs(page) == [
        body[0],
        "The caption says this.",
        "The alt text says this.",
        body[1],
    ]


def test_body_paragraphs_need_the_guards_subset(tmp_path: Path) -> None:
    page = tmp_path / "page.qmd"
    page.write_text("Shown.\n\n<!-- The body says this. -->\n", encoding="utf-8")
    with pytest.raises(AssertionError):
        _body_paragraphs(page)


def test_page_6_names_what_its_label_figure_draws() -> None:
    """The fixed words of F6's alt text that read the archive hold for it, and
    the claims the figure cannot support are gone from the page."""
    replay = _demo_multi_mass()
    sample = replay.arrays["cloud"][-1]
    true_one, true_two = replay.arrays["true_params"][:2]
    # "a sample of the final cloud"
    assert len(sample) == replay.meta["cloud_size"] < replay.meta["n_particles"]
    # "all lie above a dashed diagonal line", and so the swapped ones below it
    assert np.all(sample[:, 0] < sample[:, 1])
    # "two open rings ... one on each side of the line"
    assert true_one < true_two
    (cell,) = [cell for cell in _plot_cells(_PAGE_6) if "label_switch_figure" in cell]
    for alt in _option_entries(cell, "fig-alt"):
        assert "Small dots, a sample of the final cloud, all lie above a dashed" in alt
        assert "the same sample with its labels swapped, all lie below it" in alt
        assert "one on each side of the line" in alt

    page = " ".join(_PAGE_6.read_text(encoding="utf-8").split())
    for claim in (
        "comes closer",
        "harder to catch",
        "bimodal",
        "normalized ordered version",
        "on top of a clock",
    ):
        assert claim not in page, claim


def test_the_glossary_agrees_with_page_6_on_label_switching() -> None:
    """The glossary's label-switching entry, whole, says what page 6 says:
    the likelihood is symmetric under a swap of labels, a prior that treated
    the labels alike would pass that symmetry to the posterior, and the
    library's prior does not, accepting only ordered hypotheses. The support
    the library conditions on is checked to be that order, strict, in the
    first coordinate; and the entry's retired account, an exchangeable
    posterior held in a normalized ordered form, is gone."""
    from clocks._support import point_mass_support_mask

    glossary = " ".join(
        (SITE / "method/notation-and-glossary.qmd").read_text(encoding="utf-8").split()
    )
    entry = (
        "- [**Label switching**]{#term-label-switching} — with several masses the "
        "likelihood is unchanged when their labels are swapped, so a prior that "
        "treated the labels alike would give a posterior with the same symmetry; "
        "the library's prior does not treat them alike: it accepts only hypotheses "
        "whose masses are in strict order of their first spatial coordinate "
        "([Two Hidden Masses](../story/two-hidden-masses.qmd))."
    )
    assert glossary.count(entry) == 1
    assert glossary.count("Label switching") == 1
    for gone in ("exchangeable", "normalized form", "normalized ordered version"):
        assert gone not in glossary, gone
    page = " ".join(_PAGE_6.read_text(encoding="utf-8").split())
    assert "the likelihood is exactly symmetric under that swap" in page
    assert "A prior that treated the two labels alike would give the" in page
    assert "The library's prior does not: it names the masses in order" in page

    # "in strict order of their first spatial coordinate": two masses in the
    # plane, far from the clocks, as (x1, y1, x2, y2, M1, M2). The second
    # coordinate is out of order in the first row and is not what is tested.
    in_support = point_mass_support_mask(
        np.array(
            [
                [-1.0, 2.0, 1.0, -2.0, 0.01, 0.01],  # x1 < x2
                [1.0, -2.0, -1.0, 2.0, 0.01, 0.01],  # the same pair, swapped
                [1.0, -2.0, 1.0, 2.0, 0.01, 0.01],  # equal first coordinates
            ]
        ),
        n_masses=2,
        n_dims=2,
        clock_array=clocks.ClockArray(
            positions=np.array([[0.0, 8.0]]), track_offset=0.0
        ),
        position_range=(-4.0, 4.0),
        mass_range=(0.0, 0.1),
    )
    assert in_support.tolist() == [True, False, False]


# --- page 8: the population study, the range study and the coda -------------


def test_population_mass_pattern_fits_the_sentence() -> None:
    sentence = population_mass_sentence(
        _load_population_release(), _population_manifest()
    )
    assert check_site_figures._POPULATION_MASS.fullmatch(sentence)


@pytest.mark.parametrize("bad", ["0.077", "0.08", "0.07750"])
def test_population_mass_pattern_refuses_a_malformed_prior_midpoint(bad: str) -> None:
    sentence = population_mass_sentence(
        _load_population_release(), _population_manifest()
    )
    edited = sentence.replace("range study, 0.0775,", f"range study, {bad},")
    assert edited != sentence
    assert not check_site_figures._POPULATION_MASS.fullmatch(edited)


@pytest.mark.parametrize(
    "clause",
    [
        ", against 278 for the filter",
        ", though the filter is never given those bounds",
        ", and every case the filter passed on position also passed on mass",
    ],
)
def test_population_mass_pattern_refuses_a_dropped_clause(clause: str) -> None:
    sentence = population_mass_sentence(
        _load_population_release(), _population_manifest()
    )
    edited = sentence.replace(clause, "")
    assert edited != sentence
    assert not check_site_figures._POPULATION_MASS.fullmatch(edited)


@pytest.mark.parametrize(
    ("name", "index"),
    [
        ("_BAND_PASSES", 0),
        ("_DIRECTION", 1),
        ("_DISTANCE", 2),
        ("_SATURATION", 3),
        ("_RANGE_SPREAD", 4),
        ("_PAIRED_SPREAD", 5),
        ("_COVERAGE_SUMMARY", 6),
        ("_COVERAGE_SPLIT", 7),
        ("_RANGE_MASS", 8),
        ("_POPULATION_MASS", 9),
        ("_REACH_VERDICT", 10),
        ("_UNCERTAINTY_VERDICT", 11),
        ("_ASSUMPTIONS", 12),
        ("_EARTH", 13),
        ("_SUN", 14),
        ("_JUPITER", 15),
        ("_HORIZON", 16),
    ],
)
def test_page_8_patterns_fit_the_sentences(name: str, index: int) -> None:
    pattern = getattr(check_site_figures, name)
    assert REAL_PROSE["story/gravitational-echolocation.html"][index] is pattern
    assert pattern.fullmatch(_page_8_sentences()[index])


@pytest.mark.parametrize("index", range(6))
def test_direction_pattern_refuses_a_median_with_two_decimals(index: int) -> None:
    sentence = direction_sentence(_load_population_release())
    edited = _replace_match(sentence, r"\d+\.\d(?=° \()", index, "0.54")
    assert edited != sentence
    assert not check_site_figures._DIRECTION.fullmatch(edited)


def test_direction_pattern_accepts_ten_degrees() -> None:
    sentence = direction_sentence(_load_population_release())
    edited = _replace_match(sentence, r"\d+\.\d(?=° \()", 5, "10.0")
    assert check_site_figures._DIRECTION.fullmatch(edited)


@pytest.mark.parametrize("index", range(6))
def test_distance_pattern_refuses_a_percent_with_a_decimal(index: int) -> None:
    sentence = distance_sentence(_load_population_release())
    edited = _replace_match(sentence, r"\d+(?=% \()", index, "2.5")
    assert edited != sentence
    assert not check_site_figures._DISTANCE.fullmatch(edited)


def test_distance_pattern_accepts_a_hundred_percent() -> None:
    sentence = distance_sentence(_load_population_release())
    edited = _replace_match(sentence, r"\d+(?=% \()", 0, "100")
    assert check_site_figures._DISTANCE.fullmatch(edited)


def test_distance_pattern_refuses_a_hyphen_minus() -> None:
    sentence = distance_sentence(_load_population_release())
    edited = sentence.replace("−", "-", 1)
    assert edited != sentence
    assert not check_site_figures._DISTANCE.fullmatch(edited)


def test_saturation_pattern_fits_the_sentence() -> None:
    sentence = saturation_sentence(_load_population_release())
    assert check_site_figures._SATURATION.fullmatch(sentence)


@pytest.mark.parametrize("index", range(2))
def test_reach_verdict_pattern_refuses_an_edge_with_one_decimal(index: int) -> None:
    sentence = reach_verdict_sentence(_load_population_release())
    edited = _replace_match(sentence, r"\d+\.\d{2}", index, "3.2")
    assert edited != sentence
    assert not check_site_figures._REACH_VERDICT.fullmatch(edited)


def test_reach_verdict_pattern_fits_when_the_interval_clears_half() -> None:
    study = load_population_study(
        encode(release_document(stratum_passes((64, 45, 0, 0, 0, 0)))), MANIFEST
    )
    sentence = reach_verdict_sentence(study)
    assert "; 95% Wilson interval " in sentence
    assert "leaving it open" not in sentence
    assert check_site_figures._REACH_VERDICT.fullmatch(sentence)


def test_range_spread_pattern_refuses_a_fractional_fold() -> None:
    sentence = range_spread_sentence(
        load_study(REPO / "assets" / "echolocation_range_study.json")
    )
    edited = _replace_match(sentence, r"\d+(?=-fold)", 0, "66.5")
    assert edited != sentence
    assert not check_site_figures._RANGE_SPREAD.fullmatch(edited)


def test_range_and_paired_patterns_fit_the_sentences() -> None:
    study = load_study(REPO / "assets" / "echolocation_range_study.json")
    assert check_site_figures._RANGE_SPREAD.fullmatch(range_spread_sentence(study))
    assert check_site_figures._PAIRED_SPREAD.fullmatch(paired_spread_sentence(study))


def test_new_page_8_patterns_fit_the_sentences() -> None:
    design_counts = _uncertainty_fixtures.synthetic_diagnostic(
        [
            (64, 61, 61),
            (64, 61, 60),
            (64, 52, 49),
            (64, 53, 53),
            (64, 50, 50),
            (64, 64, 64),
        ]
    )
    summary_text = coverage_summary_sentence(design_counts)
    assert check_site_figures._COVERAGE_SUMMARY.fullmatch(summary_text)
    assert not check_site_figures._COVERAGE_SUMMARY.fullmatch(
        summary_text.replace("89%", "88.8%")
    )
    assert not check_site_figures._COVERAGE_SUMMARY.fullmatch(
        summary_text.replace("94% to 95%", "94–95%")
    )

    equal_endpoints = _uncertainty_fixtures.synthetic_diagnostic(
        [
            (64, 61, 61),
            (64, 61, 61),
            (64, 51, 51),
            (64, 51, 51),
            (64, 51, 51),
            (64, 64, 64),
        ]
    )
    equal_summary_text = coverage_summary_sentence(equal_endpoints)
    assert "(95%)" in equal_summary_text
    assert "dipped to 80%" in equal_summary_text
    assert check_site_figures._COVERAGE_SUMMARY.fullmatch(equal_summary_text)

    manifest = _uncertainty_fixtures.MANIFEST
    light_indices = [
        int(c["case_index"]) for c in manifest["cases"] if c["mass"] < 0.04
    ]
    heavy_indices = [
        int(c["case_index"]) for c in manifest["cases"] if c["mass"] >= 0.04
    ]
    misses = set(light_indices[:33]) | set(heavy_indices[:10])
    split_cases = [
        _uncertainty_fixtures.case_record(i, radial_covered=(i not in misses))
        for i in range(len(manifest["cases"]))
    ]
    loaded = load_uncertainty_diagnostic(
        _uncertainty_fixtures.encode(
            _uncertainty_fixtures.diagnostic_document(cases=split_cases)
        ),
        manifest,
        _uncertainty_fixtures.RELEASE_BYTES,
    )
    split_text = coverage_mass_split_sentence(loaded, manifest)
    assert check_site_figures._COVERAGE_SPLIT.fullmatch(split_text)
    assert not check_site_figures._COVERAGE_SPLIT.fullmatch(
        split_text.replace("82%", "81.9%")
    )
    assert not check_site_figures._COVERAGE_SPLIT.fullmatch(
        split_text.replace("study’s", "study's")
    )

    study = load_study(REPO / "assets" / "echolocation_range_study.json")
    verdict_text = uncertainty_verdict_sentence(study, design_counts)
    assert check_site_figures._UNCERTAINTY_VERDICT.fullmatch(verdict_text)
    assert not check_site_figures._UNCERTAINTY_VERDICT.fullmatch(
        verdict_text.replace("89%", "88.8%")
    )


def test_page_8_head_is_the_lattice() -> None:
    """Only this ties page 8's "twenty-seven" and "3×3×3" to the head the
    model builds (``build_head_lattice()``): its clock count as a number word,
    and its distinct coordinate values on each axis. Each is pinned in its body
    paragraph, and the word is read three times on the page, captions and alt
    text included."""
    positions = build_head_lattice().positions
    per_axis = {len(np.unique(positions[:, j])) for j in range(positions.shape[1])}
    assert positions.shape[1] == 3 and len(per_axis) == 1
    grid = "×".join([str(per_axis.pop())] * 3)
    word = {27: "twenty-seven"}[len(positions)]
    opening, reference, _ = _page_8_section("A sense you weren't born with")
    assert f"in her head: {word} of them, in a neat {grid} grid." in opening
    assert f"contrasts the rates of its {word} clocks with one another" in reference
    exterior = _page_8_section("What an exterior mass shows the head")[0]
    assert exterior.startswith(
        "An exterior mass is a harder target without a distant reference than "
        f"with one: it shifts all {word} clocks by"
    )
    everything = _visible_paragraphs(_PAGE_8)
    assert _read_count(everything, word) == 3
    assert _read_count(everything, grid) == 1


def test_page_8_bound_numbers_are_body_prose() -> None:
    """Each body ``PROSE_NUMBERS`` row on page 8 lives in the body paragraph
    its anchor names, not only in a caption on a cell that draws nothing,
    which Quarto never renders."""
    assert (
        *_PAGE_8_BODY_PROSE_NUMBERS,
        *_PAGE_8_OPTION_PROSE_NUMBERS,
    ) == PROSE_NUMBERS["story/gravitational-echolocation.qmd"]
    body = _body_paragraphs(_PAGE_8)
    for row in _PAGE_8_BODY_PROSE_NUMBERS:
        found = [block for block in body if row.anchor in block]
        assert len(found) == 1, row.anchor
        assert row.literal in found[0], row


def test_page_8_bound_numbers_in_captions_and_alts_are_on_plot_cells() -> None:
    """Each figure-option ``PROSE_NUMBERS`` row on page 8 lives in a
    ``fig-cap`` or ``fig-alt`` entry of a real plot cell, not in a body
    paragraph or a cell that draws nothing."""
    assert (
        *_PAGE_8_BODY_PROSE_NUMBERS,
        *_PAGE_8_OPTION_PROSE_NUMBERS,
    ) == PROSE_NUMBERS["story/gravitational-echolocation.qmd"]
    option_entries = [
        entry
        for cell in _plot_cells(_PAGE_8)
        for option in ("fig-cap", "fig-alt")
        for entry in dict.fromkeys(_option_entries(cell, option))
    ]
    body = _body_paragraphs(_PAGE_8)
    for row in _PAGE_8_OPTION_PROSE_NUMBERS:
        found = [entry for entry in option_entries if row.anchor in entry]
        assert len(found) == 1, row.anchor
        assert row.literal in found[0], row
        assert not any(row.anchor in block for block in body), row.anchor


def test_page_8_opens_on_the_heads_own_reference() -> None:
    """The premise says what the head compares: no distant reference, only
    rates within the head (Global Constraints, page 8's reference)."""
    _, reference, _ = _page_8_section("A sense you weren't born with")
    assert reference.startswith(
        "One constraint makes this premise honest: the head makes no distant "
        "reference measurement."
    )
    # The method page's evidence section states the same rule in the same
    # words, and no page says the head has "no outside reference", the wording
    # page 8 dropped: the head does compare its clocks with one another.
    method = " ".join(
        (SITE / "method/the-particle-filter.qmd").read_text(encoding="utf-8").split()
    )
    assert (
        "its head makes no distant reference measurement, and its likelihood "
        "contrasts rates within the head."
    ) in method
    pages = [
        path
        for pattern in ("*.qmd", "story/*.qmd", "method/*.qmd", "reproduce/*.qmd")
        for path in sorted(SITE.glob(pattern))
    ]
    assert len(pages) > 8
    for path in pages:
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert "outside reference" not in text, path


def test_page_8_figure_words_are_the_data() -> None:
    """F7's and coverage's alt texts name six bands, the population study's
    range strata; the signal plot's alt text says its curve falls as range
    grows, which the cell's own computation shows; its caption, alt text and
    axis label name the statistic the cell computes (the largest absolute
    component of the rates in the 26 orthonormal contrasts, which is smaller
    than the largest any normalized contrast could show: measured at two
    circumradii, 0.01719 against 0.03108); and the paired figure's caption and
    alt disclose that the lower panels repeat only the squares and diamonds."""
    from clocks import clock_rates
    from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
    from clocks._scenarios import contrast_matrix, echo_mass_config

    bands = len(RELIABILITY_RANGE_STRATUM_EDGES) - 1
    assert len(stratum_summary(_load_population_release())) == bands
    reach, signal_cell, range_cell, paired_cell, coverage_cell = _plot_cells(_PAGE_8)
    for alt in _option_entries(reach, "fig-alt"):
        assert f"divided into {COUNT[bands]} bands by vertical lines" in alt
        assert "direction error in degrees on a logarithmic axis" in alt
        assert (
            "by its signed distance error as a fraction of the true distance, "
            "with a dashed line at zero"
        ) in alt
    for alt in _option_entries(coverage_cell, "fig-alt"):
        assert f"across {COUNT[bands]} range bands on a logarithmic axis" in alt
    for caption in _option_entries(paired_cell, "fig-cap"):
        assert "only the squares and diamonds" in caption
        assert "nearer-range circles that fall inside the box are left out" in caption
    for alt in _option_entries(paired_cell, "fig-alt"):
        assert "repeat only the squares and diamonds" in alt
    for caption in _option_entries(range_cell, "fig-cap"):
        assert "on a logarithmic range axis in circumradii" in caption
        assert "bottom: mass error, both in model units." in caption
        assert "Errors are set against" not in caption
    head = build_head_lattice()
    q = contrast_matrix(len(head.positions))
    ranges = np.linspace(2.0, 10.0, 60)
    assert "ranges = np.linspace(2.0, 10.0, 60)" in signal_cell
    signal = [
        np.max(np.abs(q @ clock_rates(echo_mass_config(float(r)), head)))
        for r in ranges
    ]
    assert np.all(np.diff(signal) < 0)
    for alt in _option_entries(signal_cell, "fig-alt"):
        assert (
            "The curve, labeled differential signal with its mass, falls as the "
            "range grows."
        ) in alt
    # The statistic: "largest absolute component ... in the 26 orthonormal
    # contrasts" is what the cell plots, and it is not the largest contrast
    # of the rates over every normalized contrast, which is the length of the
    # contrast vector whatever the basis.
    assert "signal.append(np.max(np.abs(q @ rates)))" in signal_cell
    assert 'ax.set_ylabel("largest absolute contrast component")' in signal_cell
    assert "ranges[0]" in signal_cell and ranges[0] == 2.0
    contrasts = q @ clock_rates(echo_mass_config(float(ranges[0])), head)
    assert signal[0] == np.max(np.abs(contrasts))
    assert signal[0] == pytest.approx(0.0171876, abs=1e-6)
    assert float(np.linalg.norm(contrasts)) == pytest.approx(0.0310765, abs=1e-6)
    for caption in _option_entries(signal_cell, "fig-cap"):
        assert (
            "against range: the largest absolute component of the noise-free rates "
            "in the 26 orthonormal contrasts."
        ) in caption
    for alt in _option_entries(signal_cell, "fig-alt"):
        assert alt.startswith(
            "Line chart on a logarithmic vertical axis of the largest absolute "
            "component, in the 26 orthonormal contrasts, of the noise-free rates "
            "an exterior mass of 0.080 gives the head along the range study's "
            "off-axis direction, against range in circumradii."
        )
    everything = _visible_paragraphs(_PAGE_8)
    assert _read_count(everything, "largest orthonormal contrast") == 0


def test_page_8_mass_check_is_qualified() -> None:
    """The paragraph that holds both mass sentences is exactly the opening
    line, the two sentences and the fixed qualification, so the qualification
    cannot drift to another paragraph and leave the results unqualified; and
    the deleted claims are gone: no hand-typed pass counts, no fold, no claim
    that every run recovered the mass, and nothing says the check "means
    more"."""
    calls = (
        "`{python} range_mass_sentence(study)`",
        "`{python} population_mass_sentence(population, manifest)`",
    )
    section = _page_8_section("Does it know when it's lost?")
    holding = [block for block in section if any(call in block for call in calls)]
    assert holding == [
        f"The pass rule's mass check is a weak test. {calls[0]} {calls[1]} So "
        "passing the mass check does not, by itself, establish that the filter "
        "learned the mass."
    ]
    everything = _visible_paragraphs(_PAGE_8)
    assert _read_count(everything, "learned the mass") == 1
    lead_in = "the pass rule's mass check is a weak test"
    assert _read_count(everything, lead_in) == 1
    for gone in (
        "two facts bear on the mass check",
        "66-fold",
        "means more",
        "All twelve still recover",
        "Pass counts out of twelve",
        "tell the two apart",
        "population reliability",
        "most favorable",
    ):
        assert _read_count(everything, gone) == 0, gone


def test_page_8_range_study_paragraph_is_the_studys() -> None:
    """Only this ties the range-study paragraph to the study it describes:
    every run is at one of the study's ranges, and at each range the
    experiment is repeated with different seeds (each range holds every seed
    once). The paragraph opens its section, clarifies that the figure compares
    medians rather than individual runs, and states no count of design
    settings, which the study file does not record."""
    study = load_study(REPO / "assets" / "echolocation_range_study.json")
    runs = [(run["range_r"], run["seed"]) for run in study["results"]]
    assert {range_r for range_r, _ in runs} == set(study["ranges"])
    for range_r in study["ranges"]:
        seeds = [seed for at, seed in runs if at == range_r]
        assert sorted(seeds) == sorted(study["seeds"])
        assert len(set(seeds)) == len(seeds) > 1
    opening = _page_8_section("Does it know when it's lost?")[0]
    assert opening.startswith(
        "These are the range study's runs: the mass placed at each of the "
        "study's ranges, and the whole experiment repeated at each with "
        "different random seeds. They describe this setup, not a general "
        "success rate;"
    )
    assert opening.endswith(
        "The figure compares each range's median error with its median claimed "
        "spread, not each individual run's error with its own spread."
    )
    everything = _visible_paragraphs(_PAGE_8)
    for gone in (
        "one fixed direction",
        "one noise level",
        "one particle budget",
        "sets each run's errors against the spread",
        "noise of one observation",
    ):
        assert _read_count(everything, gone) == 0, gone


def test_page_8_uncertainty_sections_keep_their_notes_and_order() -> None:
    """Section 1 closes on saturation_sentence and its prior-pull note, and
    Section 3 runs range spread, paired spread and its boundary note, then
    coverage lead-in (linking to #sec-population-uncertainty), two coverage
    sentences, coverage explanation and the mass-check paragraph."""
    reach_section = _page_8_section("How far does the sense reach?")
    assert reach_section[-2:] == [
        "`{python} saturation_sentence(population)`",
        "When the range signal fades, a distant heavy mass looks much like a "
        "nearby light one. Among solutions with similar signals, a uniform "
        "prior over the wide search box and mass range favors distant, heavier "
        "worlds, which can pull weak-signal estimates outward toward those "
        "bounds.",
    ]

    lost_section = _page_8_section("Does it know when it's lost?")
    assert lost_section[1:-1] == [
        "`{python} range_spread_sentence(study)`",
        "`{python} paired_spread_sentence(study)`",
        "When a weak-signal estimate presses against the search box or mass "
        "limit, those bounds can cut off the outer tail of the filter's cloud "
        "and narrow its claimed spread.",
        "Because the range study tests a single mass and direction, we also "
        "check the filter's uncertainty intervals across the randomized "
        "population study ("
        "[Reproducibility](../reproduce/reproducibility.qmd#sec-population-uncertainty)"
        "). "
        "For each case, the final cloud gives a central 95% interval for "
        "distance and one for mass. The figure plots the share of cases in "
        "each band covering the truth; each vertical bar shows the sampling "
        "uncertainty (a 95% Wilson interval) in that band's share, not the "
        "filter's own error bar.",
        "`{python} coverage_summary_sentence(diagnostic)`",
        "`{python} coverage_mass_split_sentence(diagnostic, manifest)`",
        "The study draws masses from a narrower, lighter population than the "
        "filter's wide search prior, so weak-signal intervals can lean outward "
        "away from lighter truths while covering truths near the outer prior "
        "region. Under the assumed model, exact Bayesian 95% intervals cover "
        "the truth 95% of the time on average when the truths come from the "
        "filter's own prior. That average need not hold in each distance band "
        "or in this study's different population. A finite particle cloud adds "
        "another source of error.",
    ]


def _assert_page_8_uncertainty_figure_placement(text: str) -> None:
    plots = [block for block in _python_blocks(text) if _is_plot_cell(block.body)]
    (paired_cell,) = [b for b in plots if "paired_spread_figure" in b.body]
    (coverage_cell,) = [b for b in plots if "coverage_figure" in b.body]

    masked = _masked_fences(text)

    def unique_span(needle: str) -> tuple[int, int]:
        assert masked.count(needle) == 1, needle
        start = masked.index(needle)
        return start, start + len(needle)

    _, range_sent_end = unique_span("`{python} range_spread_sentence(study)`")
    paired_sent_start, _ = unique_span("`{python} paired_spread_sentence(study)`")
    assert range_sent_end < paired_cell.start < paired_cell.end < paired_sent_start

    lead_in_start, _ = unique_span(
        "Because the range study tests a single mass and direction,"
    )
    _, lead_in_end = unique_span("not the filter's own error bar.")
    coverage_sent_start, _ = unique_span(
        "`{python} coverage_summary_sentence(diagnostic)`"
    )
    assert (
        lead_in_start
        < lead_in_end
        < coverage_cell.start
        < coverage_cell.end
        < coverage_sent_start
    )


def test_page_8_uncertainty_figures_sit_in_place() -> None:
    """In the raw qmd, paired_spread_figure sits between range_spread_sentence
    and paired_spread_sentence, and coverage_figure sits between the coverage
    lead-in and coverage_summary_sentence."""
    _assert_page_8_uncertainty_figure_placement(_PAGE_8.read_text(encoding="utf-8"))


def test_page_8_verdict_is_a_sample_result() -> None:
    """The verdict sentence is introduced as one sample result for this
    setup, closes on its conditions rather than a threshold of its own, and
    is followed by the uncertainty verdict sentence."""
    reach, uncertainty = _page_8_section("Verdict")
    assert (
        "The population study gives one sample result for this setup. "
        "`{python} reach_verdict_sentence(population)` It comes with its "
        "conditions attached: this noise level, this prior, this particle budget, "
        "this pass rule."
    ) in reach
    assert uncertainty == "`{python} uncertainty_verdict_sentence(study, diagnostic)`"

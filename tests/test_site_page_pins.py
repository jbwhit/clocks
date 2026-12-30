"""The rewritten pages' cells and inline expressions, pinned whole.

The pages the story rewrite rewrote (``REWRITTEN_PAGES``) are pinned whole:
every executable cell, in order, by its options and its program
(``PAGE_CELLS``), every inline expression, in order and after the cells that
bind its names (``PAGE_EXPRESSIONS``), and each expression's real sentence
against its ``EXPECTED_PROSE`` pattern (``PAGE_SENTENCES``). Cells and
expressions are found by a fence-aware scan, so a cell or expression shown
inside an example fence does not count as one the page runs.
"""

import ast
import builtins
import re
from collections.abc import Callable, Sequence
from typing import NamedTuple

import pytest
from _site_source import (
    _ALT_BLOCK,
    _CANONICAL_OPTIONS,
    _INLINE,
    _PAGE_5_SPREADING,
    BUILDER_CELL_PROGRAMS,
    REAL_PROSE,
    SITE,
    _comment_line_violations,
    _demo_1d,
    _demo_density,
    _demo_multi_mass,
    _is_plot_cell,
    _manifest_page,
    _masked_fences,
    _page_8_sentences,
    _page_cell_violations,
    _python_blocks,
)

from clocks._blob_figures import (
    fit_point_impostor,
    point_impostor_sentence,
    point_repeated_readings_sentence,
    ridge_sentence,
    twin_gap_sentence,
)
from clocks._labels_figure import label_average_sentence
from clocks._scale import scale_sentence
from clocks._worlds_figures import (
    moves_sentence,
    relative_spread_sentence,
    surviving_sentence,
    twin_sentence,
)


class PinnedCell(NamedTuple):
    """One executable cell of a rewritten page, in source order.

    ``options`` is the cell's leading ``#|`` lines as text, joined by newlines,
    for a cell that draws nothing; a plot cell has ``None`` and its header is
    checked by ``_page_cell_violations``.
    """

    options: str | None
    program: str


# The pages the story rewrite rewrote, independent of the pins below, so a
# missing pin fails instead of going uncollected. Page 7 is not listed: its
# ``PAGE_SENTENCES`` would run the build-time study inside the unit suite, so it
# keeps its own ``PAGE_7_*`` pins.
REWRITTEN_PAGES = (
    "index.qmd",
    "story/clocks-as-gravimeters.qmd",
    "story/one-clock-is-not-enough.qmd",
    "story/the-search.qmd",
    "story/where-to-put-the-clocks.qmd",
    "story/point-or-blob.qmd",
    "story/two-hidden-masses.qmd",
    "story/gravitational-echolocation.qmd",
)
_LANDING_ROUND_TRIP = """\
import numpy as np
from clocks import (
    ClockArray, InferenceConfig, MassConfig, NoiseConfig,
    PriorConfig, SimulationConfig, infer, simulate,
)

clock_array = ClockArray(positions=np.array([[-5.0], [0.0], [5.0]]), track_offset=1.0)
truth = MassConfig(positions=np.array([[2.5]]), masses=np.array([0.10]))
sim = simulate(SimulationConfig(
    clock_array=clock_array, ground_truth=truth,
    noise=NoiseConfig(observation_std=0.005), n_observations=25, seed=42,
))
result = infer(sim.observations, InferenceConfig(
    clock_array=clock_array, noise=NoiseConfig(observation_std=0.005),
    prior=PriorConfig(position_range=(-8.0, 8.0), mass_range=(0.005, 0.15)),
    n_particles=400, n_masses=1,
    ess_target=0.8, rejuvenation_steps=2, proposal_scale=2.38, seed=42,
))
x, m = result.posterior_mean
sx, sm = result.posterior_std
print(f"Hidden mass: x = {x:.2f} ± {sx:.2f} (true 2.5)")
print(f"             M = {m:.3f} ± {sm:.3f} (true 0.100)")
"""
_PAGE_1_CURVES = """\
import matplotlib.pyplot as plt
import numpy as np
from clocks import ClockArray, MassConfig, clock_rates
from clocks.viz import THEMES, show, style

# start far enough away that every curve satisfies |2 Phi| <= 0.1
distances = np.linspace(2.2, 10, 200)
masses = (0.02, 0.05, 0.10)
curves = [
    np.array([
        clock_rates(
            MassConfig(positions=np.array([[0.0]]), masses=np.array([mass])),
            ClockArray(positions=np.array([[d]])),
        )[0]
        for d in distances
    ])
    for mass in masses
]
rate_span = max(c.max() for c in curves) - min(c.min() for c in curves)

for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        for mass, rates, color in zip(masses, curves, colors.ordered):
            ax.plot(distances, rates, color=color)
            ax.annotate(
                f"M = {mass}", xy=(distances[-1], rates[-1]),
                xytext=(6, 0), textcoords="offset points",
                ha="left", va="center", color=color,
                bbox={"facecolor": colors.background, "linewidth": 0, "pad": 1.5},
            )
        lower, _ = ax.get_ylim()
        ax.set_ylim(lower, 1 + 0.05 * rate_span)
        ax.axhline(1.0, color=colors.rule)
        ax.set_xlim(distances[0], 10.85)
        ax.set_xlabel("distance from mass")
        ax.set_ylabel(r"tick rate $d\\tau/dt$")
        show(fig)
"""

_PAGE_2_MATCH = """\
from pathlib import Path

from clocks._match_clocks import match_clocks_block
from clocks.viz import load_replay

# A cell runs in its page's directory: the archive is two levels up.
print(match_clocks_block(load_replay(Path("../../assets/replays/demo_1d.npz"))))
"""
_PAGE_2_SETUP = """\
from pathlib import Path

from clocks._worlds_figures import (
    surviving_sentence,
    surviving_worlds_figure,
    twin_rate_lines,
    twin_sentence,
)
from clocks.viz import THEMES, load_replay, show, style

# A cell runs in its page's directory: the archive is two levels up.
replay = load_replay(Path("../../assets/replays/demo_1d.npz"))
"""
_PAGE_2_WORLDS = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = surviving_worlds_figure(replay, colors)
        show(fig)
"""

_PAGE_3_SETUP = """\
from pathlib import Path

from clocks._worlds_figures import (
    convergence_figure,
    moves_sentence,
    relative_spread_sentence,
    search_frames_figure,
)
from clocks.viz import THEMES, load_replay, show, style

# A cell runs in its page's directory: the archive is two levels up.
replay = load_replay(Path("../../assets/replays/demo_1d.npz"))
"""
_PAGE_3_FRAMES = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = search_frames_figure(replay, colors)
        show(fig)
"""
_PAGE_3_CONVERGENCE = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = convergence_figure(replay, colors)
        show(fig)
"""

_PAGE_4_SETUP = """\
from pathlib import Path

from clocks._circles import equal_ratio_figure
from clocks.viz import THEMES, load_replay, show, style

# A cell runs in its page's directory: the archive is two levels up.
replay = load_replay(Path("../../assets/replays/demo_2d.npz"))
"""
_PAGE_4_CIRCLES = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = equal_ratio_figure(replay, colors)
        show(fig)
"""

_PAGE_5_SETUP = """\
from clocks._blob_figures import (
    ridge_figure,
    ridge_sentence,
    twin_gap_sentence,
    twin_profiles_figure,
)
"""
_PAGE_5_TWIN = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = twin_profiles_figure(replay, colors)
        show(fig)
"""
_PAGE_5_POINT_SETUP = """\
from clocks._blob_figures import (
    fit_point_impostor,
    point_comparison_figure,
    point_impostor_sentence,
    point_repeated_readings_sentence,
)

point_impostor = fit_point_impostor(replay)
"""
_PAGE_5_POINT = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = point_comparison_figure(point_impostor, colors)
        show(fig)
"""
_PAGE_5_RIDGE = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = ridge_figure(replay, colors)
        show(fig)
"""

_PAGE_6_SETUP = """\
from pathlib import Path

from clocks._labels_figure import label_average_sentence, label_switch_figure
from clocks.viz import THEMES, load_replay, show, style

# A cell runs in its page's directory: the archive is two levels up.
replay = load_replay(Path("../../assets/replays/demo_multi_mass.npz"))
"""
_PAGE_6_LABELS = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = label_switch_figure(replay, colors)
        show(fig)
"""
_PAGE_8_SETUP = """\
from pathlib import Path

from clocks._coda import (
    assumptions_sentence,
    earth_sentence,
    horizon_sentence,
    jupiter_sentence,
    sun_sentence,
)
from clocks._echo_study import (
    paired_spread_figure,
    paired_spread_sentence,
    range_mass_sentence,
    range_spread_sentence,
)
from clocks._population_study import read_population_study
from clocks._reach_figure import (
    band_passes_sentence,
    direction_sentence,
    distance_sentence,
    population_mass_sentence,
    reach_figure,
    reach_verdict_sentence,
    saturation_sentence,
)
from clocks._reliability import load_manifest
from clocks._uncertainty_diagnostic import (
    coverage_figure,
    coverage_mass_split_sentence,
    coverage_summary_sentence,
    read_uncertainty_diagnostic,
    uncertainty_verdict_sentence,
)
from clocks.viz import THEMES, show, style

# A cell runs in its page's directory: the study is two levels up.
manifest = load_manifest(Path("../../assets/echolocation_population_manifest.json"))
population = read_population_study(
    Path("../../assets/echolocation_population_study.json"), manifest
)
diagnostic = read_uncertainty_diagnostic(
    Path("../../assets/echolocation_population_uncertainty.json"),
    manifest,
    Path("../../assets/echolocation_population_study.json"),
)
"""
_PAGE_8_REACH = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = reach_figure(population, colors)
        show(fig)
"""
_PAGE_8_SIGNAL = """\
import matplotlib.pyplot as plt
import numpy as np
from clocks import clock_rates
from clocks._scenarios import (
    ECHO_M_TRUE,
    ECHO_NOISE_STD,
    build_head_lattice,
    contrast_matrix,
    echo_mass_config,
)
from clocks.viz import THEMES, show, style

head = build_head_lattice()
ranges = np.linspace(2.0, 10.0, 60)  # from the validated exterior minimum
signal = []
q = contrast_matrix(len(head.positions))
for r in ranges:
    rates = clock_rates(echo_mass_config(float(r)), head)
    signal.append(np.max(np.abs(q @ rates)))

for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        ax.semilogy(ranges, signal, color=colors.ink)
        ax.axhline(ECHO_NOISE_STD, color=colors.threshold, linestyle="--")
        lower, upper = ax.get_ylim()
        ax.axhspan(
            lower, ECHO_NOISE_STD, color=colors.threshold, alpha=0.12,
            linewidth=0,
        )
        ax.set_ylim(lower, upper)
        # Labelled at its near end, in the open space above the noise.
        ax.annotate(
            f"differential signal (M = {ECHO_M_TRUE:.3f})", xy=(ranges[0], signal[0]),
            xytext=(8, 0), textcoords="offset points",
            ha="left", va="center", color=colors.ink,
        )
        ax.annotate(
            "one contrast’s noise s.d.", xy=(ax.get_xlim()[1], ECHO_NOISE_STD),
            xytext=(-2, 3), textcoords="offset points",
            ha="right", va="bottom", color=colors.threshold,
        )
        ax.set_xlabel("range (circumradii)")
        ax.set_ylabel("largest absolute contrast component")
        show(fig)
"""
_PAGE_8_PAIRED = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = paired_spread_figure(study, colors)
        show(fig)
"""
_PAGE_8_COVERAGE = """\
for theme in THEMES:
    with style(theme) as colors:
        fig = coverage_figure(diagnostic, colors)
        show(fig)
"""
_PAGE_8_CODA = """\
from IPython.display import Markdown
from clocks._coda import coda_table

Markdown(coda_table())
"""
_PAGE_6_SUPERPOSITION = """\
import matplotlib.pyplot as plt
import numpy as np
from clocks import ClockArray, MassConfig, clock_rates
from clocks.viz import THEMES, show, style

clock_positions = np.array([[-6.0], [-3.0], [0.0], [3.0], [6.0]])
clock_array = ClockArray(positions=clock_positions, track_offset=2.0)
two_masses = MassConfig(
    positions=np.array([[-2.0], [4.5]]), masses=np.array([0.045, 0.030])
)
one_mass = MassConfig(positions=np.array([[0.6]]), masses=np.array([0.075]))

xs = np.linspace(-8, 8, 300).reshape(-1, 1)
dense = ClockArray(positions=xs, track_offset=2.0)
series = [
    ("two masses (truth)", "o", two_masses),
    ("one combined mass", "s", one_mass),
]
profiles = [clock_rates(config, dense) for _, _, config in series]
readings = [clock_rates(config, clock_array) for _, _, config in series]

for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        handles = []
        for (label, marker, _), profile, reading, color in zip(
            series, profiles, readings, (colors.truth, colors.belief)
        ):
            (curve,) = ax.plot(xs[:, 0], profile, color=color)
            (points,) = ax.plot(
                clock_positions[:, 0], reading, marker, color=color,
            )
            handles.append((curve, points))
        ax.set_xlabel("position")
        ax.set_ylabel("tick rate")
        ax.legend(handles, [label for label, _, _ in series])
        show(fig)
"""

# Page -> its whole inventory of executable cells, in source order.
PAGE_CELLS: dict[str, tuple[PinnedCell, ...]] = {
    "index.qmd": (PinnedCell("#| code-fold: true", _LANDING_ROUND_TRIP),),
    "story/clocks-as-gravimeters.qmd": (
        PinnedCell("#| code-fold: true", "from clocks._scale import scale_sentence\n"),
        PinnedCell(None, _PAGE_1_CURVES),
    ),
    "story/one-clock-is-not-enough.qmd": (
        PinnedCell("#| echo: false\n#| output: asis", _PAGE_2_MATCH),
        PinnedCell("#| code-fold: true", _PAGE_2_SETUP),
        PinnedCell(
            "#| code-fold: true", 'print("\\n".join(twin_rate_lines(replay)))\n'
        ),
        PinnedCell(None, _PAGE_2_WORLDS),
    ),
    "story/the-search.qmd": (
        PinnedCell("#| code-fold: true", _PAGE_3_SETUP),
        PinnedCell(None, _PAGE_3_FRAMES),
        PinnedCell(None, _PAGE_3_CONVERGENCE),
    ),
    "story/where-to-put-the-clocks.qmd": (
        PinnedCell("#| code-fold: true", _PAGE_4_SETUP),
        PinnedCell(None, _PAGE_4_CIRCLES),
    ),
    # The density cell binds ``replay``, which the later cells and the inline
    # expressions reuse.
    "story/point-or-blob.qmd": (
        PinnedCell(None, BUILDER_CELL_PROGRAMS["density_figure"]),
        PinnedCell(None, _PAGE_5_SPREADING),
        PinnedCell("#| code-fold: true", _PAGE_5_SETUP),
        PinnedCell(None, _PAGE_5_TWIN),
        PinnedCell("#| code-fold: true", _PAGE_5_POINT_SETUP),
        PinnedCell(None, _PAGE_5_POINT),
        PinnedCell(None, _PAGE_5_RIDGE),
    ),
    # The setup cell binds ``replay``, which F6 and the inline expression reuse;
    # the superposition cell is the page's earlier one, its program unchanged.
    "story/two-hidden-masses.qmd": (
        PinnedCell("#| code-fold: true", _PAGE_6_SETUP),
        PinnedCell(None, _PAGE_6_LABELS),
        PinnedCell(None, _PAGE_6_SUPERPOSITION),
    ),
    # The setup cell binds ``population``, ``manifest`` and ``diagnostic``, and
    # imports the sentence and figure functions, the coda's among them; the
    # range-study cell binds ``study``, which the paired-spread figure and the
    # range-study and uncertainty-verdict expressions reuse.
    "story/gravitational-echolocation.qmd": (
        PinnedCell("#| code-fold: true", _PAGE_8_SETUP),
        PinnedCell(None, _PAGE_8_REACH),
        PinnedCell(None, _PAGE_8_SIGNAL),
        PinnedCell(None, BUILDER_CELL_PROGRAMS["range_study_figure"]),
        PinnedCell(None, _PAGE_8_PAIRED),
        PinnedCell(None, _PAGE_8_COVERAGE),
        PinnedCell("#| code-fold: true", _PAGE_8_CODA),
    ),
}
# Page -> its inline ``{python}`` expressions, in source order.
PAGE_EXPRESSIONS: dict[str, list[str]] = {
    "index.qmd": [],
    "story/clocks-as-gravimeters.qmd": ["scale_sentence()"],
    "story/one-clock-is-not-enough.qmd": [
        "twin_sentence(replay)",
        "surviving_sentence(replay)",
    ],
    "story/the-search.qmd": [
        "moves_sentence(replay)",
        "relative_spread_sentence(replay)",
    ],
    "story/where-to-put-the-clocks.qmd": [],
    "story/point-or-blob.qmd": [
        "twin_gap_sentence(replay)",
        "point_impostor_sentence(point_impostor)",
        "point_repeated_readings_sentence(point_impostor)",
        "ridge_sentence(replay)",
    ],
    "story/two-hidden-masses.qmd": ["label_average_sentence(replay)"],
    "story/gravitational-echolocation.qmd": [
        "band_passes_sentence(population)",
        "direction_sentence(population)",
        "distance_sentence(population)",
        "saturation_sentence(population)",
        "range_spread_sentence(study)",
        "paired_spread_sentence(study)",
        "coverage_summary_sentence(diagnostic)",
        "coverage_mass_split_sentence(diagnostic, manifest)",
        "range_mass_sentence(study)",
        "population_mass_sentence(population, manifest)",
        "reach_verdict_sentence(population)",
        "uncertainty_verdict_sentence(study, diagnostic)",
        "assumptions_sentence()",
        "earth_sentence()",
        "sun_sentence()",
        "jupiter_sentence()",
        "horizon_sentence()",
    ],
}
# Page -> the sentences its inline expressions produce, as the library makes
# them, in rendered order.
PAGE_SENTENCES: dict[str, Callable[[], list[str]]] = {
    "index.qmd": lambda: [],
    "story/clocks-as-gravimeters.qmd": lambda: [scale_sentence()],
    "story/one-clock-is-not-enough.qmd": lambda: [
        twin_sentence(_demo_1d()),
        surviving_sentence(_demo_1d()),
    ],
    "story/the-search.qmd": lambda: [
        moves_sentence(_demo_1d()),
        relative_spread_sentence(_demo_1d()),
    ],
    "story/where-to-put-the-clocks.qmd": lambda: [],
    "story/point-or-blob.qmd": lambda: _page_5_sentences(),
    "story/two-hidden-masses.qmd": lambda: [label_average_sentence(_demo_multi_mass())],
    "story/gravitational-echolocation.qmd": lambda: _page_8_sentences(),
}


def _page_5_sentences() -> list[str]:
    """Page 5's four sentences on the density archive, in page order."""
    replay = _demo_density()
    impostor = fit_point_impostor(replay)
    return [
        twin_gap_sentence(replay),
        point_impostor_sentence(impostor),
        point_repeated_readings_sentence(impostor),
        ridge_sentence(replay),
    ]


def _pinned_cells_violations(text: str, pinned: Sequence[PinnedCell]) -> list[str]:
    """Return how a page's executable cells depart from their pinned inventory.

    The page must have exactly the pinned cells. A plot cell's header is
    checked by ``_page_cell_violations``; any other cell's leading ``#|`` lines
    must be its pinned options, as text. The rest of every cell must have the
    program's comment lines and, by syntax tree, its statements.
    """
    cells = [block.body for block in _python_blocks(text)]
    if len(cells) != len(pinned):
        return [f"the page has {len(cells)} cells; the pin has {len(pinned)}"]
    return [
        f"cell {number}: {message}"
        for number, (cell, pin) in enumerate(zip(cells, pinned, strict=True), 1)
        for message in _pinned_cell_violations(cell, pin)
    ]


def _pinned_cell_violations(cell: str, pin: PinnedCell) -> list[str]:
    if _is_plot_cell(cell):
        if pin.options is not None:
            return ["a plot cell is pinned with options"]
        messages = _page_cell_violations(cell, pin.program)
    else:
        if pin.options is None:
            return ["a cell that draws nothing is pinned without options"]
        lines = cell.splitlines()
        count = next(
            (i for i, line in enumerate(lines) if not line.startswith("#|")),
            len(lines),
        )
        options = "\n".join(lines[:count])
        messages = []
        if options != pin.options:
            messages.append(f"its options are {options!r}, not {pin.options!r}")
        messages += _comment_line_violations("\n".join(lines[count:]), pin.program)
    if ast.dump(ast.parse(cell)) != ast.dump(ast.parse(pin.program)):
        messages.append("its program is not the pinned one")
    return messages


def _expression_violations(text: str, expected: Sequence[str]) -> list[str]:
    """Return how a page's inline expressions depart from the pin.

    The expressions are read with every fenced block blanked, in position
    order, and each name one uses must be bound in the page's scope by a cell
    that starts before it (``_page_scope_names``). A builtin name needs no
    cell: the page's scope resolves it.
    """
    found = [
        (match.start(), match.group(1))
        for match in _INLINE.finditer(_masked_fences(text))
    ]
    if [expression for _, expression in found] != list(expected):
        names = [expression for _, expression in found]
        return [f"the expressions are {names}, not {list(expected)}"]
    blocks = _python_blocks(text)
    messages = []
    for start, expression in found:
        bound = {
            name
            for block in blocks
            if block.start < start
            for name in _page_scope_names(ast.parse(block.body))
        }
        used = sorted(
            (node.col_offset, node.id)
            for node in ast.walk(ast.parse(expression, mode="eval"))
            if isinstance(node, ast.Name)
        )
        messages += [
            f"{expression!r} uses {name!r} before any cell binds it"
            for name in dict.fromkeys(name for _, name in used)
            if name not in bound and not hasattr(builtins, name)
        ]
    return messages


# Scopes of their own: a definition's body, and a comprehension's loop.
_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _page_scope_names(tree: ast.AST) -> set[str]:
    """The names a cell binds in the page's own scope.

    Unlike ``_bound_names``, a name bound only inside the body of a function,
    class or lambda, or by a comprehension's own loop, does not count. What
    runs at definition time does: a ``def`` or ``class`` binds its own name,
    and a walrus in its decorators, defaults, bases or keywords binds in the
    page's scope, as does a walrus inside a comprehension. A ``global``
    statement inside a function is not followed: a page relying on one is
    reported.
    """
    names: set[str] = set()
    _visit_page_scope(tree, names, in_comprehension=False)
    return names


def _visit_page_scope(node: ast.AST, names: set[str], in_comprehension: bool) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        names.add(node.name)
    if isinstance(node, _DEFINITIONS):
        for part in _definition_time_parts(node):
            _visit_page_scope(part, names, in_comprehension)
        return
    if isinstance(node, ast.NamedExpr):
        names.add(node.target.id)
    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        if not in_comprehension:
            names.add(node.id)
    elif isinstance(node, ast.alias):
        names.add(node.asname or node.name.split(".")[0])
    inner = in_comprehension or isinstance(node, _COMPREHENSIONS)
    for child in ast.iter_child_nodes(node):
        _visit_page_scope(child, names, inner)


def _definition_time_parts(node: ast.AST) -> list[ast.expr]:
    """The parts of a def, class or lambda evaluated where it is defined."""
    parts: list[ast.expr] = list(getattr(node, "decorator_list", []))
    if isinstance(node, ast.ClassDef):
        return parts + node.bases + [keyword.value for keyword in node.keywords]
    arguments = node.args
    return parts + arguments.defaults + [d for d in arguments.kw_defaults if d]


def _prose_manifest_violations(
    patterns: Sequence[re.Pattern[str]],
    expressions: Sequence[str],
    sentences: Sequence[str],
) -> list[str]:
    """Return how a page's prose patterns depart from its real sentences.

    Every inline expression on a rewritten page is a sentence function, so
    there is one pattern per expression and per sentence, and each pattern
    must fullmatch its sentence, in order.
    """
    counts = (len(patterns), len(expressions), len(sentences))
    if len(set(counts)) != 1:
        patterns_count, expressions_count, sentences_count = counts
        return [
            f"patterns: {patterns_count}, expressions: {expressions_count}, "
            f"sentences: {sentences_count}"
        ]
    return [
        f"pattern {number} does not fullmatch {sentence!r}"
        for number, (pattern, sentence) in enumerate(
            zip(patterns, sentences, strict=True), 1
        )
        if not pattern.fullmatch(sentence)
    ]


@pytest.mark.parametrize("page", REWRITTEN_PAGES)
def test_page_cells_are_exactly_pinned(page: str) -> None:
    text = (SITE / page).read_text(encoding="utf-8")
    assert _pinned_cells_violations(text, PAGE_CELLS[page]) == []


@pytest.mark.parametrize("page", REWRITTEN_PAGES)
def test_page_expressions_are_exactly_pinned(page: str) -> None:
    text = (SITE / page).read_text(encoding="utf-8")
    assert _expression_violations(text, PAGE_EXPRESSIONS[page]) == []


@pytest.mark.parametrize("page", REWRITTEN_PAGES)
def test_prose_manifest_matches_the_page_sentences(page: str) -> None:
    patterns = REAL_PROSE.get(_manifest_page(page), ())
    sentences = PAGE_SENTENCES[page]()
    assert _prose_manifest_violations(patterns, PAGE_EXPRESSIONS[page], sentences) == []


_SETUP_PROGRAM = (
    "from clocks.viz import THEMES, show, style\nfrom mod import f\nx = 1\n"
)
_SETUP = "#| code-fold: true\n" + _SETUP_PROGRAM
_PLOT_PROGRAM = (
    "# Draw it.\n"
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = f_figure(x, colors)\n"
    "        show(fig)\n"
)
_PLOT = _CANONICAL_OPTIONS + _ALT_BLOCK + _PLOT_PROGRAM
_TWO_CELLS = (
    "Intro.\n\n```{python}\n" + _SETUP + "```\n\nWords.\n\n```{python}\n" + _PLOT
) + "```\n"
_TWO_PINS = (
    PinnedCell("#| code-fold: true", _SETUP_PROGRAM),
    PinnedCell(None, _PLOT_PROGRAM),
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(_TWO_CELLS, [], id="pinned"),
        pytest.param(
            _TWO_CELLS + "\n```{python}\n#| code-fold: true\ny = 2\n```\n",
            ["the page has 3 cells; the pin has 2"],
            id="a_third_cell",
        ),
        pytest.param(
            _TWO_CELLS.replace("#| code-fold: true\nfrom", "#| code-fold: false\nfrom"),
            ["cell 1: its options are '#| code-fold: false', not '#| code-fold: true'"],
            id="a_changed_option_line",
        ),
        pytest.param(
            _TWO_CELLS.replace("x = 1", "x = 2"),
            ["cell 1: its program is not the pinned one"],
            id="a_changed_literal",
        ),
        pytest.param(
            _TWO_CELLS.replace("x = 1\n", "x = 1\n# An extra note.\n"),
            ["cell 1: unexpected comment line: '# An extra note.'"],
            id="an_extra_comment_line",
        ),
        pytest.param(
            _TWO_CELLS.replace("# Draw it.\n", "# Draw it.\n# | eval: false\n"),
            ["cell 2: unexpected comment line: '# | eval: false'"],
            id="an_extra_comment_line_in_the_plot_cell",
        ),
        pytest.param(
            _TWO_CELLS.replace('"An alt."', '"An alt"', 1),
            ["cell 2: the two alt entries differ"],
            id="a_changed_plot_header",
        ),
    ],
)
def test_pinned_cells_violations(text: str, expected: list[str]) -> None:
    assert _pinned_cells_violations(text, _TWO_PINS) == expected


def test_a_plot_cell_must_be_pinned_without_options() -> None:
    pins = (_TWO_PINS[0], PinnedCell("#| code-fold: true", _TWO_PINS[1].program))
    assert _pinned_cells_violations(_TWO_CELLS, pins) == [
        "cell 2: a plot cell is pinned with options"
    ]
    pins = (PinnedCell(None, _TWO_PINS[0].program), _TWO_PINS[1])
    assert _pinned_cells_violations(_TWO_CELLS, pins) == [
        "cell 1: a cell that draws nothing is pinned without options"
    ]


_EXPRESSION_PAGE = _TWO_CELLS + "\nIt is `{python} f(x)` here.\n"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(_EXPRESSION_PAGE, [], id="pinned"),
        pytest.param(
            _TWO_CELLS
            + "\nIt is here.\n\n````markdown\nIt is `{python} f(x)` here.\n````\n",
            ["the expressions are [], not ['f(x)']"],
            id="a_decoy_inside_a_markdown_fence",
        ),
        pytest.param(
            _TWO_CELLS
            + "\nIt is here.\n\n> ```markdown\n> It is `{python} f(x)` here.\n> ```\n",
            ["the expressions are [], not ['f(x)']"],
            id="a_decoy_inside_a_quoted_fence",
        ),
        pytest.param(
            _TWO_CELLS
            + "\nIt is here.\n\n>\t```markdown\n"
            + ">\tIt is `{python} f(x)` here.\n>\t```\n",
            ["the expressions are [], not ['f(x)']"],
            id="a_decoy_inside_a_quoted_fence_after_a_tab",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("x = 1\n", "def setup():\n    x = 1\n"),
            ["'f(x)' uses 'x' before any cell binds it"],
            id="bound_only_inside_a_function",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("x = 1\n", "y = [x for x in range(3)]\n"),
            ["'f(x)' uses 'x' before any cell binds it"],
            id="bound_only_inside_a_comprehension",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("x = 1\n", "class Setup:\n    x = 1\n"),
            ["'f(x)' uses 'x' before any cell binds it"],
            id="bound_only_inside_a_class",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("x = 1\n", "for x in range(3):\n    pass\n"),
            [],
            id="bound_by_a_loop_at_page_scope",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace(
                "from mod import f\n", "def f(value):\n    return value\n"
            ),
            [],
            id="bound_by_a_def_at_page_scope",
        ),
        *[
            pytest.param(
                _EXPRESSION_PAGE.replace("x = 1\n", binding), [], id=f"bound_by_{name}"
            )
            for name, binding in [
                ("a_default", "def setup(value=(x := 1)):\n    return value\n"),
                ("a_keyword_default", "def setup(*, v=(x := 1)):\n    return v\n"),
                ("a_decorator", "@decorate(x := 1)\ndef setup():\n    pass\n"),
                ("a_class_base", "class Setup(make(x := 1)):\n    pass\n"),
                ("a_class_keyword", "class Setup(meta=(x := 1)):\n    pass\n"),
                ("a_lambda_default", "setup = lambda v=(x := 1): v\n"),
                ("a_walrus_in_a_comprehension", "y = [(x := v) for v in range(3)]\n"),
            ]
        ],
        pytest.param(
            "It is `{python} f(x)` here.\n\n" + _TWO_CELLS,
            [
                "'f(x)' uses 'f' before any cell binds it",
                "'f(x)' uses 'x' before any cell binds it",
            ],
            id="used_before_its_cell",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("f(x)", "len(x)"),
            ["the expressions are ['len(x)'], not ['f(x)']"],
            id="another_expression",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("{python} f(x)", "{python}  f(x)"),
            ["the expressions are [], not ['f(x)']"],
            id="a_padded_expression_is_no_expression",
        ),
        pytest.param(
            _EXPRESSION_PAGE.replace("f(x)`", "f(x) `"),
            ["the expressions are [], not ['f(x)']"],
            id="a_trailing_space_is_no_expression",
        ),
    ],
)
def test_expression_violations(text: str, expected: list[str]) -> None:
    assert _expression_violations(text, ["f(x)"]) == expected


def test_a_builtin_needs_no_cell() -> None:
    page = _TWO_CELLS + "\nIt is `{python} len(str(x))` here.\n"
    assert _expression_violations(page, ["len(str(x))"]) == []


_SENTENCE = re.compile(r"It ran \d+ times\.")


@pytest.mark.parametrize(
    ("patterns", "sentences", "expected"),
    [
        pytest.param((_SENTENCE,), ["It ran 3 times."], [], id="fits"),
        pytest.param(
            (),
            ["It ran 3 times."],
            ["patterns: 0, expressions: 1, sentences: 1"],
            id="an_unregistered_sentence",
        ),
        pytest.param(
            (_SENTENCE,),
            [],
            ["patterns: 1, expressions: 1, sentences: 0"],
            id="a_missing_sentence",
        ),
        pytest.param(
            (_SENTENCE,),
            ["It ran 3 times. Twice."],
            ["pattern 1 does not fullmatch 'It ran 3 times. Twice.'"],
            id="a_pattern_that_only_matches_a_prefix",
        ),
    ],
)
def test_prose_manifest_violations(
    patterns: tuple[re.Pattern[str], ...], sentences: list[str], expected: list[str]
) -> None:
    assert _prose_manifest_violations(patterns, ["f(x)"], sentences) == expected

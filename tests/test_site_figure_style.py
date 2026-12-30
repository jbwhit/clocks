"""Source contract for the site's build-time plots.

Every plot cell on a page (a page may hold several) draws its figure once per
theme through the shared style and gives one identical caption per rendering.
A cell that calls a figure builder from ``clocks.viz`` must have one canonical
form. The page source is also checked against the figure manifest of
``scripts/check_site_figures.py``, and no page or the README may mention a
retired image file. Library modules that draw figures get the same colour check
as the cells. These are checks on source: the header and loop checks match
text, and the colour and display check reads the cell's syntax tree. They stop
a plot from bypassing the conventions, but they do not prove that a plot looks
right, nor, for a cell that calls no ``clocks.viz`` builder, that its style
block encloses the drawing (a builder cell does get that check).

For the two cells that draw committed data through a ``clocks.viz`` builder,
this module pins the cell's program and its option block exactly, and requires
any cell in which a builder call is found to be one of them. A builder call
is found when it is resolved from a ``clocks.viz`` import in the cell (any of
the four import forms, with aliases) or when the called name itself is a
builder's name; a builder imported from a private module under another name is
not found. It checks page source, so it does not try to prove that a figure is
visible on the rendered page: a surrounding block that hides its contents, a
stylesheet, or a script could still hide one. The rendered-site check
(``scripts/check_site_figures.py``) covers the rendered structure, and the
contact sheets and the phone-width measurements cover what a visitor sees.

The pages the story rewrite rewrote (``REWRITTEN_PAGES``) are pinned whole:
every executable cell, in order, by its options and its program
(``PAGE_CELLS``), every inline expression, in order and after the cells that
bind its names (``PAGE_EXPRESSIONS``), and each expression's real sentence
against its ``EXPECTED_PROSE`` pattern (``PAGE_SENTENCES``). Cells and
expressions are found by a fence-aware scan, so a cell or expression shown
inside an example fence does not count as one the page runs.

Clip embeds are pinned whole: each is the text ``_embed_block`` builds from
``REPLAY_EMBEDS``, present exactly once and in the table's order, followed by
its description, and video markup anywhere else on a page is a violation. This
catches an embed's markup changed by mistake. It does not check what surrounds
a block, so it does not catch a canonical block inside a code fence or an HTML
comment, which Markdown does not render, or inside a wrapper that hides it. The
rendered-site check (``scripts/check_site_figures.py``) catches the first, and
part of the second: a block that was not rendered leaves no video, and the
count of themed elements against the manifest fails; a wrapper carrying one of
the markers that script names (``HIDING_CLASSES``, ``hidden``, ``aria-hidden``,
two inline styles, ``template``, ``noscript``, a closed ``details``) fails its
hidden-ancestor rule. A wrapper that hides by any other means, an opacity of
zero or a ``clip-path`` for two, passes both. Actual visibility, keyboard reach
and playback are browser checks, made by hand for each pull request that
changes a clip or its page.
"""

import ast
import builtins
import enum
import functools
import html
import importlib.util
import inspect
import re
import string
import sys
import unicodedata
import urllib.parse
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import NamedTuple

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
from clocks._clip_parts import standard_deviations
from clocks._clips import CLIP_HEIGHTS
from clocks._coda import (
    assumptions_sentence,
    earth_sentence,
    horizon_sentence,
    jupiter_sentence,
    sun_sentence,
)
from clocks._echo_study import (
    load_study,
    paired_spread_sentence,
    range_mass_sentence,
    range_spread_sentence,
)
from clocks._figures import PROFILE_BAND, trace_decimals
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
    PopulationStudy,
    bands_sentence,
    load_population_study,
    overall_sentence,
    read_population_study,
    stratum_summary,
)
from clocks._reach_figure import (
    band_passes_sentence,
    direction_sentence,
    distance_sentence,
    population_mass_sentence,
    reach_verdict_sentence,
    saturation_sentence,
)
from clocks._reliability import load_manifest
from clocks._replay import Replay, load_replay
from clocks._scale import scale_sentence
from clocks._scenarios import ECHO_M_TRUE, ECHO_NOISE_STD, build_head_lattice
from clocks._style import style
from clocks._uncertainty_diagnostic import (
    COVERAGE_LEVEL,
    UncertaintyDiagnostic,
    coverage_mass_split_sentence,
    coverage_summary_sentence,
    load_uncertainty_diagnostic,
    read_uncertainty_diagnostic,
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
from clocks.physics import WEAK_FIELD_LIMIT, clock_rates_density_gaussian

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_figures.py"
_SPEC = importlib.util.spec_from_file_location("check_site_figures", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_figures)

REPO = Path(__file__).resolve().parents[1]

# The figure builders of the facade, by name, whatever way a cell reaches them.
BUILDER_NAMES = frozenset(
    name for name in clocks.viz.__all__ if name.endswith("_figure")
)

SITE = REPO / "site"
PLOT_PAGES = (
    "method/the-particle-filter.qmd",
    "reproduce/reproducibility.qmd",
    "story/clocks-as-gravimeters.qmd",
    "story/gravitational-echolocation.qmd",
    "story/how-many-masses.qmd",
    "story/one-clock-is-not-enough.qmd",
    "story/point-or-blob.qmd",
    "story/the-search.qmd",
    "story/two-hidden-masses.qmd",
    "story/where-to-put-the-clocks.qmd",
)


class Embed(NamedTuple):
    """One clip embedded on a page."""

    clip: str
    label: str  # the aria-label of both videos
    caption: str


# Page (relative to site/) -> its clip embeds, in document order.
REPLAY_EMBEDS: dict[str, tuple[Embed, ...]] = {
    "index.qmd": (
        Embed(
            "demo_2d",
            "Animation: the 2D search",
            "One simulated run: a particle filter estimating the position and mass "
            "of a hidden mass on a plane from clock rates alone. Left: the cloud of "
            "hypotheses, the eight clocks and the true position. Right: the "
            "estimates of x, y and M after each observation.",
        ),
    ),
    "story/the-search.qmd": (
        Embed(
            "demo_1d",
            "Animation: the search in one dimension",
            "The 1D search, one simulated run. Left: the cloud of hypotheses in "
            "position and mass, above the three clocks and, clock by clock, the "
            "true, predicted and measured slowing. Right: the estimates of x and M "
            "after each observation.",
        ),
    ),
    "story/where-to-put-the-clocks.qmd": (
        Embed(
            "demo_2d",
            "Animation: the 2D search",
            "The 2D search, one simulated run: 8 clocks, one hidden mass, three "
            "unknowns (x, y, M). Left: the cloud and the clocks, each clock filled "
            "by how slowly it has run on average so far. Right: the three "
            "estimates after each observation.",
        ),
    ),
    "story/two-hidden-masses.qmd": (
        Embed(
            "demo_multi_mass",
            "Animation: two masses on a line",
            "Two masses on a line: five clocks, four unknowns. One simulated run.",
        ),
        Embed(
            "demo_multi_mass_2d",
            "Animation: two masses on a plane",
            "Two masses on a plane: ten randomly placed clocks, six unknowns. "
            "One simulated run.",
        ),
    ),
    "story/how-many-masses.qmd": (
        Embed(
            "demo_model_comparison",
            "Animation: the probability of one, two and three masses",
            "One simulated run: the estimated posterior probability of K=1, 2 "
            "and 3 as 80 observations accumulate. Truth is K=2.",
        ),
    ),
    "story/gravitational-echolocation.qmd": (
        Embed(
            "demo_echolocation_3d",
            "Animation: the head locating an exterior mass",
            "The echolocation demo, one simulated run. Center: the head, its "
            "clocks, the cloud and the true mass (ring). Upper left: the whole "
            "search box. Lower left: the fitted readings against the averages of "
            "the observed ones, a display built from the same observations as the "
            "fit. Right: the four estimates after each observation.",
        ),
    ),
}
FIGURE_PAGES: tuple[str, ...] = tuple(sorted(set(PLOT_PAGES) | set(REPLAY_EMBEDS)))
# A digit, ASCII, subscript or superscript: what the prose-number guard scans
# reader-facing prose for (``_prose_number_violations``).
STRAY = re.compile(r"[0-9₀-₉¹²³⁰⁴-⁹]")
_EXCLUDED_DIRS = {"_output", ".quarto"}
# A CommonMark fence line: up to three spaces, then three or more backticks or
# tildes, then the rest of the line (an opener's info string).
_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
# One block-quote marker, with the space after it that belongs to the marker.
_QUOTE_MARKER = re.compile(r" {0,3}> ?")
# A line of text, with its newline when it has one.
_LINE = re.compile(r"[^\n]*\n|[^\n]+")
_LIST_ENTRY = re.compile(r'^#\|\s{2,}-\s*"(.*)"\s*$')
_COLOUR_KEYWORDS = frozenset(
    {
        "color",
        "c",
        "facecolor",
        "facecolors",
        "edgecolor",
        "edgecolors",
        "markerfacecolor",
        "markeredgecolor",
        "mfc",  # alias of markerfacecolor
        "mec",  # alias of markeredgecolor
        "ecolor",
        "colors",  # vlines, hlines, contour, tick_params
    }
)
# Plotting calls whose positional string arguments are format strings (or, for
# fill, colours), which can carry a colour; markers and line styles are given
# by keyword instead.
_FORMAT_STRING_CALLS = frozenset(
    {"plot", "semilogy", "semilogx", "loglog", "step", "errorbar", "fill"}
)


class Fence(NamedTuple):
    """One fenced block of a page: its info string, its content and its span.

    ``body`` is the text between the opening and closing fence lines, with its
    trailing newline; ``start`` is the offset of the opening line and ``end``
    the offset just past the closing fence (before its newline), or the end of
    the text for a fence that is never closed.
    """

    info: str
    body: str
    start: int
    end: int


def _fenced_blocks(text: str) -> list[Fence]:
    """Return the top-level fenced blocks of a page, in source order.

    The CommonMark rules: a fence opens on three or more backticks or tildes,
    indented at most three spaces (a backtick opener's info string may not hold
    a backtick), and closes only on a line of the same character, at least as
    long, with nothing after it but whitespace. Everything in between is
    content, a shorter or other fence included, with up to the opener's own
    indent removed from each line; a fence never closed runs to the end of the
    text. Fences inside block quotes are ``_quoted_fences``.
    """
    return [block for depth, block in _fences(text) if depth == 0]


def _quoted_fences(text: str) -> list[Fence]:
    """Return the fenced blocks inside block quotes, at any depth, in order.

    A quoted fence's lines carry its quote's markers, which its body leaves
    out, and it ends where that quote ends if no closing fence comes first.
    """
    return [block for depth, block in _fences(text) if depth > 0]


def _fences(text: str) -> list[tuple[int, Fence]]:
    """Return every fenced block with its block-quote depth, in source order.

    List items are not parsed: a fence in one is found only when it is indented
    at most three spaces, and an indented code block is not a fence.
    """
    lines = [
        (match.start(), match.group(0).removesuffix("\n"), match.group(0)[-1] == "\n")
        for match in _LINE.finditer(text)
    ]
    found = []
    index = 0
    while index < len(lines):
        start, line, _ = lines[index]
        index += 1
        depth = _quote_depth(line)
        opener = _FENCE.match(_unquoted(line, depth) or "")
        if opener is None:
            continue
        indent, fence, info = opener.groups()
        if fence[0] == "`" and "`" in info:
            continue
        body, end = [], len(text)
        while index < len(lines):
            inner = _unquoted(lines[index][1], depth)
            if inner is None:
                end = lines[index - 1][0] + len(lines[index - 1][1])
                break
            index += 1
            closer = _FENCE.match(inner)
            if (
                closer is not None
                and closer.group(2)[0] == fence[0]
                and len(closer.group(2)) >= len(fence)
                and not closer.group(3).strip()
            ):
                end = lines[index - 1][0] + len(lines[index - 1][1])
                break
            spaces = len(inner) - len(inner.lstrip(" "))
            newline = "\n" if lines[index - 1][2] else ""
            body.append(inner[min(spaces, len(indent)) :] + newline)
        found.append((depth, Fence(info.strip(), "".join(body), start, end)))
    return found


def _quote_depth(line: str) -> int:
    depth = 0
    line = _expanded_prefix(line)
    while (marker := _QUOTE_MARKER.match(line)) is not None:
        line = line[marker.end() :]
        depth += 1
    return depth


def _unquoted(line: str, depth: int) -> str | None:
    """The line without its first *depth* quote markers; None if it has fewer.

    Inside a quote, tabs in the markers and the indent after them count as
    columns, to the next multiple of four, as CommonMark counts them: ``>``
    and a tab leave two columns of indent before the content.
    """
    if depth == 0:
        return line
    line = _expanded_prefix(line)
    for _ in range(depth):
        marker = _QUOTE_MARKER.match(line)
        if marker is None:
            return None
        line = line[marker.end() :]
    return line


def _expanded_prefix(line: str) -> str:
    """The line with the tabs among its leading spaces and ``>`` expanded."""
    prefix = re.match(r"[ \t>]*", line).group(0)
    return prefix.expandtabs(4) + line[len(prefix) :]


def _python_blocks(text: str) -> list[Fence]:
    """Return the top-level blocks whose info string starts with ``{python}``."""
    return [
        block for block in _fenced_blocks(text) if block.info.startswith("{python}")
    ]


def _masked_cells(text: str) -> str:
    """The text with every ``{python}`` block blanked, keeping offsets and lines.

    Other fenced blocks stay: a shell example shown on a page is prose there.
    """
    return _masked(text, _python_blocks(text))


def _masked_fences(text: str) -> str:
    """The text with every fenced block blanked, of any language.

    Every scan that collects a page's inline expressions reads this, so an
    expression shown inside an example fence, a quoted one included, cannot
    count as one the page runs. The prose checks read ``_masked_cells`` instead.
    """
    return _masked(text, [block for _, block in _fences(text)])


def _masked(text: str, blocks: Sequence[Fence]) -> str:
    for block in blocks:
        blank = re.sub(r"[^\n]", " ", text[block.start : block.end])
        text = text[: block.start] + blank + text[block.end :]
    return text


def _python_cells(path: Path) -> list[str]:
    """Return the text of each executable ```{python} cell in a page."""
    return [block.body for block in _python_blocks(path.read_text(encoding="utf-8"))]


def _plot_cells(path: Path) -> list[str]:
    """Return every Python cell of a page that draws a figure, in order."""
    return [cell for cell in _python_cells(path) if _is_plot_cell(cell)]


# Heights of the figures the builders draw (CSS pixels), by name in clocks.viz.
FIGURE_FUNCTION_HEIGHTS: dict[str, int] = {
    "density_figure": 540,
    "range_study_figure": 540,
}
# Heights of the figures drawn by builders a page imports from a private module
# (CSS pixels), by name, and a loader for the input each is drawn on (the
# builder's first argument: a replay, or a study). Only ``_cell_height`` reads
# the heights: the facade-only builder pins do not.
PRIVATE_FIGURE_MODULES: tuple[str, ...] = (
    "clocks._worlds_figures",
    "clocks._circles",
    "clocks._blob_figures",
    "clocks._labels_figure",
    "clocks._reach_figure",
    "clocks._impersonator",
    "clocks._echo_study",
    "clocks._uncertainty_diagnostic",
)
PRIVATE_FIGURE_HEIGHTS: dict[str, int] = {
    "surviving_worlds_figure": 300,
    "search_frames_figure": 540,
    "convergence_figure": 540,
    "equal_ratio_figure": 400,
    "twin_profiles_figure": 540,
    "point_comparison_figure": 420,
    "ridge_figure": 420,
    "label_switch_figure": 500,
    "reach_figure": 540,
    "impersonator_figure": 420,
    "paired_spread_figure": 540,
    "coverage_figure": 420,
}


def _load_population_release() -> PopulationStudy:
    assets = REPO / "assets"
    manifest = load_manifest(assets / "echolocation_population_manifest.json")
    return read_population_study(
        assets / "echolocation_population_study.json", manifest
    )


def _load_uncertainty_diagnostic() -> UncertaintyDiagnostic:
    assets = REPO / "assets"
    manifest = load_manifest(assets / "echolocation_population_manifest.json")
    return read_uncertainty_diagnostic(
        assets / "echolocation_population_uncertainty.json",
        manifest,
        assets / "echolocation_population_study.json",
    )


PRIVATE_FIGURE_INPUTS: dict[str, Callable[[], object]] = {
    "surviving_worlds_figure": lambda: load_replay(ARCHIVES / "demo_1d.npz"),
    "search_frames_figure": lambda: load_replay(ARCHIVES / "demo_1d.npz"),
    "convergence_figure": lambda: load_replay(ARCHIVES / "demo_1d.npz"),
    "equal_ratio_figure": lambda: load_replay(ARCHIVES / "demo_2d.npz"),
    "twin_profiles_figure": lambda: load_replay(ARCHIVES / "demo_density.npz"),
    "point_comparison_figure": lambda: fit_point_impostor(
        load_replay(ARCHIVES / "demo_density.npz")
    ),
    "ridge_figure": lambda: load_replay(ARCHIVES / "demo_density.npz"),
    "label_switch_figure": lambda: load_replay(ARCHIVES / "demo_multi_mass.npz"),
    "reach_figure": _load_population_release,
    "impersonator_figure": lambda: impersonate(demo_setup()),
    "paired_spread_figure": lambda: load_study(
        REPO / "assets/echolocation_range_study.json"
    ),
    "coverage_figure": _load_uncertainty_diagnostic,
}

# Retired image files and library modules that draw figures; later tasks add to
# these.
RETIRED_ASSETS: tuple[str, ...] = (
    "demo_density.png",
    "echolocation_range_study.png",
    "demo_1d.gif",
    "demo_2d.gif",
    "demo_multi_mass.gif",
    "demo_multi_mass_2d.gif",
    "demo_model_comparison.gif",
    "demo_echolocation_3d.gif",
)
LIBRARY_DRAWING_MODULES: tuple[str, ...] = (
    "src/clocks/_figures.py",
    "src/clocks/_worlds_figures.py",
    "src/clocks/_circles.py",
    "src/clocks/_blob_figures.py",
    "src/clocks/_labels_figure.py",
    "src/clocks/_reach_figure.py",
    "src/clocks/_impersonator.py",
    "src/clocks/_demos/demo_density.py",
    "src/clocks/_echo_study.py",
    "src/clocks/_model_study.py",
    "src/clocks/_population_study.py",
    "src/clocks/_uncertainty_diagnostic.py",
    "src/clocks/_clip_parts.py",
    "src/clocks/_clip_maps.py",
    "src/clocks/_clip_models.py",
    "src/clocks/_clip_tracks.py",
    "src/clocks/_clip_echo.py",
    "src/clocks/_clips.py",
)


def _is_plot_cell(cell: str) -> bool:
    if any(line.startswith("#| renderings:") for line in cell.splitlines()):
        return True
    for node in ast.walk(ast.parse(cell)):
        if not isinstance(node, ast.Call):
            continue
        if _is_show_call(node) or _dotted(node.func) in {"plt.subplots", "plt.figure"}:
            return True
    return bool(_facade_builders(cell))


def _dotted(node: ast.expr) -> str | None:
    """Return ``a.b.c`` for a chain of names and attributes, else None."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return None if base is None else f"{base}.{node.attr}"
    return None


def _is_show_call(node: ast.Call) -> bool:
    return isinstance(node.func, ast.Name) and node.func.id == "show"


def _builder_calls(tree: ast.AST) -> list[tuple[ast.Call, str]]:
    """Return each call of a figure builder, in call order.

    Two routes find them. By import: a ``clocks.viz`` ``*_figure`` name, alias
    or module imported in the same tree. By name: any call whose function is a
    name, or an attribute whose last part, equal to a real builder's name, so
    a builder reached through another module still counts. An unrelated
    ``helper_figure()`` is neither.
    """
    names: dict[str, str] = {}
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "clocks.viz":
            for alias in node.names:
                if alias.name.endswith("_figure"):
                    names[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module == "clocks":
            for alias in node.names:
                if alias.name == "viz":
                    modules.add(alias.asname or "viz")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "clocks.viz":
                    modules.add(alias.asname or "clocks.viz")
    found: list[tuple[ast.Call, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in names:
            found.append((node, names[func.id]))
        elif isinstance(func, ast.Name) and func.id in BUILDER_NAMES:
            found.append((node, func.id))
        elif (
            isinstance(func, ast.Attribute)
            and func.attr.endswith("_figure")
            and _dotted(func.value) in modules
        ):
            found.append((node, func.attr))
        elif isinstance(func, ast.Attribute) and func.attr in BUILDER_NAMES:
            found.append((node, func.attr))
    found.sort(key=lambda item: (item[0].lineno, item[0].col_offset))
    return found


def _facade_builders(cell: str) -> list[str]:
    """Return the ``clocks.viz`` ``*_figure`` names the cell calls, in order."""
    return [name for _, name in _builder_calls(ast.parse(cell))]


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {
        child: parent
        for parent in ast.walk(tree)
        for child in ast.iter_child_nodes(parent)
    }


def _style_block(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> ast.With | None:
    """Return the innermost ``with`` around a node if it is a style block.

    A style block is ``with style(v)`` as a statement of the body (not the
    ``orelse``) of ``for v in THEMES``.
    """
    current = parents.get(node)
    while current is not None and not isinstance(current, ast.With):
        current = parents.get(current)
    if current is None:
        return None
    loop = parents.get(current)
    if not (
        isinstance(loop, ast.For)
        and isinstance(loop.target, ast.Name)
        and isinstance(loop.iter, ast.Name)
        and loop.iter.id == "THEMES"
        and any(current is statement for statement in loop.body)
    ):
        return None
    for item in current.items:
        call = item.context_expr
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "style"
            and len(call.args) == 1
            and not call.keywords
            and isinstance(call.args[0], ast.Name)
            and call.args[0].id == loop.target.id
        ):
            return current
    return None


def _is_show_of(statement: ast.stmt, name: str) -> bool:
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Call)
        and _is_show_call(statement.value)
        and len(statement.value.args) == 1
        and not statement.value.keywords
        and isinstance(statement.value.args[0], ast.Name)
        and statement.value.args[0].id == name
    )


def _is_canonical(call: ast.Call, block: ast.With) -> bool:
    """Does the block hold exactly the builder assignment and its ``show``?

    The ``with`` has one item, ``style(...) as <palette>``; its body is exactly
    ``<fig> = <builder>(<data>, <palette>)`` then ``show(<fig>)``. The palette
    is passed positionally and alone, and nothing else can rebind it, so a
    figure cannot be drawn with another theme's colours.
    """
    if len(block.items) != 1 or len(block.body) != 2:
        return False
    palette = block.items[0].optional_vars
    statement, following = block.body
    return (
        isinstance(palette, ast.Name)
        and isinstance(statement, ast.Assign)
        and len(statement.targets) == 1
        and isinstance(statement.targets[0], ast.Name)
        and statement.value is call
        and not call.keywords
        and len(call.args) == 2
        and isinstance(call.args[1], ast.Name)
        and call.args[1].id == palette.id
        and _is_show_of(following, statement.targets[0].id)
    )


def _style_block_violations(cell: str) -> list[str]:
    """Return how a cell with figure builders departs from the canonical form."""
    tree = ast.parse(cell)
    parents = _parents(tree)
    builders = _builder_calls(tree)
    shows = sorted(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and _is_show_call(node)
        ),
        key=lambda node: (node.lineno, node.col_offset),
    )
    blocks = {call: _style_block(call, parents) for call, _ in builders}
    messages = [
        f"{name}() is not inside a style(theme) block of a THEMES loop"
        for call, name in builders
        if blocks[call] is None
    ]
    messages += [
        "show() is not inside a style(theme) block of a THEMES loop"
        for call in shows
        if _style_block(call, parents) is None
    ]
    messages += [
        f"{name}() is not `<name> = {name}(<data>, <palette>)` followed by "
        "`show(<name>)`, the only two statements of a one-item "
        "`with style(theme) as <palette>`"
        for call, name in builders
        if blocks[call] is not None and not _is_canonical(call, blocks[call])
    ]
    return messages


def _cell_height(cell: str) -> int:
    builders = _facade_builders(cell)
    if builders:
        return FIGURE_FUNCTION_HEIGHTS[builders[0]]
    private = _private_builders(cell)
    if private:
        return PRIVATE_FIGURE_HEIGHTS[private[0]]
    return 540 if "figsize=(7.5, 5.4)" in cell else 420


def _private_builders(cell: str) -> list[str]:
    """Return the ``PRIVATE_FIGURE_HEIGHTS`` names the cell calls, in source order."""
    calls = sorted(
        (node.lineno, node.col_offset, name)
        for node in ast.walk(ast.parse(cell))
        if isinstance(node, ast.Call)
        and (name := _call_name(node)) in PRIVATE_FIGURE_HEIGHTS
    )
    return [name for _, _, name in calls]


def _call_name(call: ast.Call) -> str | None:
    """The called name: ``f`` for ``f()`` and for ``module.f()``."""
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _retired_asset_mentions(text: str, retired: Sequence[str]) -> list[str]:
    """Return each mention of a retired file that is not the demo's output path.

    The text is normalised the way a reader of the link would resolve it, each
    step working on what the one before decoded: HTML entities, percent
    escapes, Markdown backslash escapes, then tabs and carriage returns (a URL
    parser strips them; newlines stay so line numbers do not move). No link
    grammar is parsed: a name must follow a standalone ``output/``.
    """
    text = html.unescape(text)
    text = urllib.parse.unquote(text)
    text = re.sub(rf"\\([{re.escape(string.punctuation)}])", r"\1", text)
    text = text.replace("\t", "").replace("\r", "")
    mentions = []
    for number, line in enumerate(text.split("\n"), start=1):
        for name in retired:
            for match in re.finditer(re.escape(name), line):
                if not re.search(r"(?<![\w./-])output/$", line[: match.start()]):
                    mentions.append(f"line {number}: {name}")
    return mentions


def _option_entries(cell: str, option: str) -> list[str]:
    """Return the quoted entries of a list-form option, ``fig-cap`` or ``fig-alt``."""
    lines = cell.splitlines()
    try:
        start = lines.index(f"#| {option}:")
    except ValueError:
        return []
    entries = []
    for line in lines[start + 1 :]:
        match = _LIST_ENTRY.match(line)
        if match is None:
            break
        entries.append(match.group(1))
    return entries


PLOT_CELLS = [
    pytest.param(page, index, id=f"{page}#{index + 1}")
    for page in PLOT_PAGES
    for index in range(len(_plot_cells(SITE / page)))
]


def test_plot_pages_are_exactly_the_known_ten() -> None:
    found = sorted(
        path.relative_to(SITE).as_posix()
        for path in SITE.rglob("*.qmd")
        if not _EXCLUDED_DIRS & set(path.relative_to(SITE).parts) and _plot_cells(path)
    )
    assert found == sorted(PLOT_PAGES)


@pytest.mark.parametrize(("page", "index"), PLOT_CELLS)
def test_cell_declares_both_renderings(page: str, index: int) -> None:
    cell = _plot_cells(SITE / page)[index]
    assert "#| renderings: [light, dark]" in cell.splitlines()


@pytest.mark.parametrize(("page", "index"), PLOT_CELLS)
def test_cell_gives_one_identical_caption_per_rendering(page: str, index: int) -> None:
    entries = _option_entries(_plot_cells(SITE / page)[index], "fig-cap")
    where = f"{page}#{index + 1}"
    assert len(entries) == 2, f"{where}: caption entries {entries!r}"
    assert entries[0], f"{where}: empty caption"
    assert entries[0] == entries[1], f"{where}: captions differ"


@pytest.mark.parametrize(("page", "index"), PLOT_CELLS)
def test_cell_draws_through_the_style_and_show(page: str, index: int) -> None:
    cell = _plot_cells(SITE / page)[index]
    assert "for theme in THEMES:" in cell
    assert "with style(theme) as" in cell
    assert "show(fig)" in cell


def _style_violations(cell: str) -> list[str]:
    """Return what a cell does that bypasses the shared style.

    The cell's ``#|`` option lines are comments, so the whole cell parses.
    """
    violations: list[str] = []
    for node in ast.walk(ast.parse(cell)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr == "show"
            and isinstance(func.value, ast.Name)
            and func.value.id == "plt"
        ):
            violations.append("calls plt.show()")
        for keyword in node.keywords:
            if keyword.arg == "cmap":
                violations.append("passes cmap")
            elif keyword.arg == "fmt" and _is_string(keyword.value):
                violations.append("format string")
            elif keyword.arg in _COLOUR_KEYWORDS:
                if any(text != "none" for text in _string_constants(keyword.value)):
                    violations.append(f"literal colour in {keyword.arg}")
        if isinstance(func, ast.Attribute) and func.attr in _FORMAT_STRING_CALLS:
            # With data=, the first two positional arguments may be column
            # names; a string at any later position is a format string.
            has_data = any(keyword.arg == "data" for keyword in node.keywords)
            positional = node.args[2:] if has_data else node.args
            if any(_is_string(arg) for arg in positional):
                violations.append("positional format string")
    return violations


def _is_string(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def _string_constants(node: ast.expr) -> list[str]:
    """Return the string constants a value is or, as a list or tuple, holds."""
    elements = node.elts if isinstance(node, (ast.List, ast.Tuple)) else [node]
    return [element.value for element in elements if _is_string(element)]


@pytest.mark.parametrize(("page", "index"), PLOT_CELLS)
def test_cell_has_no_unstyled_colour_or_display(page: str, index: int) -> None:
    violations = _style_violations(_plot_cells(SITE / page)[index])
    assert violations == [], f"{page}#{index + 1}: {violations}"


@pytest.mark.parametrize(
    ("source", "violation"),
    [
        ('ax.plot(x, y, "r-")', "positional format string"),
        ('ax.plot(x, y, "o-")', "positional format string"),
        ('ax.plot(x, y, color="blue")', "literal colour in color"),
        ("ax.scatter(x, y, c='C0')", "literal colour in c"),
        ('ax.scatter(x, y, cmap="viridis")', "passes cmap"),
        ("plt.show ()", "calls plt.show()"),
        ('ax.scatter(x, y, c=["red", "black"])', "literal colour in c"),
        ('ax.errorbar(x, y, fmt="r-")', "format string"),
        ('ax.plot("step", "rate", "r-", data=frame)', "positional format string"),
        ('ax.vlines(x, 0, 1, colors="red")', "literal colour in colors"),
        ('ax.fill(x, y, "r")', "positional format string"),
        pytest.param(
            'ax.plot(x, "rate", "r-", data=frame)',
            "positional format string",
            id="data_third_argument",
        ),
    ],
)
def test_style_violations_reports_unstyled_calls(source: str, violation: str) -> None:
    assert _style_violations(source) == [violation]


def test_style_violations_reports_marker_colour_aliases() -> None:
    assert _style_violations('ax.plot(x, y, mfc="red", mec="blue")') == [
        "literal colour in mfc",
        "literal colour in mec",
    ]


@pytest.mark.parametrize(
    "source",
    [
        'ax.set_ylabel("red")',
        'ax.scatter(x, y, facecolors="none", edgecolors=colors.truth)',
        "ax.plot(x, y, color=colors.ink)",
        "ax.vlines(x, 0, 1, colors=colors.rule)",
        "# do not call plt.show()",
        'ax.plot("step", "rate", data=frame, color=colors.ink)',
    ],
)
def test_style_violations_allows_styled_calls(source: str) -> None:
    assert _style_violations(source) == []


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        pytest.param("#| renderings: [light, dark]\nx = 1", True, id="renderings"),
        pytest.param("fig, ax = plt.subplots()", True, id="subplots"),
        pytest.param("fig = plt.figure()", True, id="figure"),
        pytest.param("show(fig)", True, id="show"),
        pytest.param(
            "from clocks.viz import density_figure\n"
            "fig = density_figure(replay, colors)",
            True,
            id="figure_function",
        ),
        pytest.param(
            "from clocks.viz import density_figure as draw\nfig = draw(replay, colors)",
            True,
            id="aliased",
        ),
        pytest.param(
            "import clocks.viz as viz\nfig = viz.range_study_figure(study, colors)",
            True,
            id="viz_module",
        ),
        pytest.param(
            "import clocks.viz\nfig = clocks.viz.density_figure(replay, colors)",
            True,
            id="qualified",
        ),
        pytest.param(
            "def helper_figure():\n    return 1\n\nhelper_figure()",
            False,
            id="helper_figure",
        ),
        pytest.param(
            "import other\nfig = other.helper_figure()", False, id="attribute_helper"
        ),
        pytest.param(
            "fig = density_figure(replay, colors)", True, id="unimported_figure"
        ),
        # The stated limit: a builder imported from a private module under
        # another name is found by neither route.
        pytest.param(
            "from clocks._figures import density_figure as draw\nfig = draw(r, c)",
            False,
            id="private_alias",
        ),
        pytest.param(
            "from clocks import viz\nfig = viz.density_figure(replay, colors)",
            True,
            id="from_clocks_import_viz",
        ),
        pytest.param(
            "from clocks import viz as v\nfig = v.density_figure(replay, colors)",
            True,
            id="from_clocks_import_viz_aliased",
        ),
        pytest.param(
            "from clocks import _figures\nfig = _figures.density_figure(r, c)",
            True,
            id="through_another_module",
        ),
        pytest.param(
            "from clocks._figures import density_figure\nfig = density_figure(r, c)",
            True,
            id="bare_name_from_private_module",
        ),
        pytest.param("table = Markdown(text)\nprint(table)", False, id="not_a_plot"),
        pytest.param("ax.figure.canvas.draw()", False, id="a_method_named_figure"),
    ],
)
def test_a_cell_is_a_plot_cell(cell: str, expected: bool) -> None:
    assert _is_plot_cell(cell) is expected


def test_builder_names_are_the_two_real_builders() -> None:
    assert BUILDER_NAMES == {"density_figure", "range_study_figure"}
    assert BUILDER_NAMES == set(BUILDER_CELL_PROGRAMS)


def test_facade_builders_are_resolved() -> None:
    cell = (
        "from clocks.viz import density_figure as draw\n"
        "import clocks.viz as viz\n"
        "import clocks.viz\n"
        "draw(r, c)\n"
        "viz.range_study_figure(s, c)\n"
        "clocks.viz.density_figure(r, c)\n"
        "helper_figure()\n"
        "other.helper_figure()"
    )
    assert _facade_builders(cell) == [
        "density_figure",
        "range_study_figure",
        "density_figure",
    ]


def test_facade_builders_come_back_in_source_order() -> None:
    cell = (
        "from clocks.viz import density_figure, range_study_figure\n"
        "for theme in THEMES:\n"
        "    with style(theme) as colors:\n"
        "        range_study_figure(s, colors)\n"
        "density_figure(r, colors)\n"
    )
    assert _facade_builders(cell) == ["range_study_figure", "density_figure"]


_HEAD = "from clocks.viz import THEMES, density_figure, show, style\n"
_NOT_IN_BLOCK = "density_figure() is not inside a style(theme) block of a THEMES loop"
_SHOW_NOT_IN_BLOCK = "show() is not inside a style(theme) block of a THEMES loop"
_NOT_CANONICAL = (
    "density_figure() is not `<name> = density_figure(<data>, <palette>)` "
    "followed by `show(<name>)`, the only two statements of a one-item "
    "`with style(theme) as <palette>`"
)
_CANONICAL = (
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = density_figure(replay, colors)\n"
    "        show(fig)\n"
)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(_CANONICAL, [], id="canonical"),
        pytest.param(
            _CANONICAL.replace("style(theme)", 'style("light")'),
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="fixed_theme",
        ),
        pytest.param(
            "other_theme = THEMES[0]\n"
            + _CANONICAL.replace("style(theme)", "style(other_theme)"),
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="other_variable",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    pass\n"
            "else:\n"
            "    with style(theme) as colors:\n"
            "        fig = density_figure(replay, colors)\n"
            "        show(fig)\n",
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="loop_else",
        ),
        pytest.param(
            "# for theme in THEMES: with style(theme) as colors: show(fig)\n"
            "fig = density_figure(replay, colors)\n"
            "show(fig)\n",
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="comment_only",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    with style(theme) as colors:\n"
            "        fig = density_figure(replay, colors)\n"
            "    show(fig)\n",
            [_SHOW_NOT_IN_BLOCK, _NOT_CANONICAL],
            id="show_outside",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    fig = density_figure(replay, colors)\n"
            "    with style(theme) as colors:\n"
            "        show(fig)\n",
            [_NOT_IN_BLOCK],
            id="builder_outside",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    with style(theme) as colors:\n"
            "        fig = density_figure(replay, colors)\n"
            "    with style(theme) as colors:\n"
            "        show(fig)\n",
            [_NOT_CANONICAL],
            id="two_blocks",
        ),
        pytest.param(
            _CANONICAL.replace("show(fig)", "# show(fig)"),
            [_NOT_CANONICAL],
            id="commented_out_show",
        ),
        pytest.param(
            _CANONICAL.replace(
                "        fig = density_figure",
                "        other = plt.figure()\n        fig = density_figure",
            ).replace("show(fig)", "show(other)"),
            [_NOT_CANONICAL],
            id="show_of_another_figure",
        ),
        pytest.param(
            _CANONICAL.replace(
                "        show(fig)",
                "        fig = plt.figure(figsize=(7.5, 5.4))\n        show(fig)",
            ),
            [_NOT_CANONICAL],
            id="reassigned_before_show",
        ),
        pytest.param(
            _CANONICAL.replace(
                "        show(fig)", "        print(theme)\n        show(fig)"
            ),
            [_NOT_CANONICAL],
            id="statement_between",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    with style(theme) as colors:\n"
            "        show(density_figure(replay, colors))\n",
            [_NOT_CANONICAL],
            id="show_of_the_call",
        ),
        pytest.param(
            _CANONICAL.replace("THEMES:", '("light", "dark"):'),
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="other_loop",
        ),
        pytest.param(
            _CANONICAL.replace(
                "density_figure(replay", "wrap(density_figure(replay"
            ).replace("colors)\n", "colors))\n", 1),
            [_NOT_CANONICAL],
            id="wrapped_call",
        ),
        pytest.param(
            _CANONICAL.replace("fig = ", "a = fig = "),
            [_NOT_CANONICAL],
            id="two_targets",
        ),
        pytest.param(
            _CANONICAL.replace("fig = ", "fig = a = "),
            [_NOT_CANONICAL],
            id="two_targets_shown_first",
        ),
        pytest.param(
            _CANONICAL.replace("THEMES:", "OTHER_THEMES:"),
            [_NOT_IN_BLOCK, _SHOW_NOT_IN_BLOCK],
            id="other_loop_name",
        ),
        pytest.param(
            _CANONICAL.replace(
                "density_figure(replay, colors)",
                'density_figure(replay, palette("light"))',
            ),
            [_NOT_CANONICAL],
            id="fixed_palette",
        ),
        pytest.param(
            'other = palette("light")\n'
            + _CANONICAL.replace("(replay, colors)", "(replay, other)"),
            [_NOT_CANONICAL],
            id="other_palette_name",
        ),
        pytest.param(
            'colors = palette("light")\n' + _CANONICAL.replace(" as colors", ""),
            [_NOT_CANONICAL],
            id="no_as_name",
        ),
        pytest.param(
            _CANONICAL.replace("replay, colors)", "replay, colors, **{})"),
            [_NOT_CANONICAL],
            id="palette_by_keyword",
        ),
        pytest.param(
            _CANONICAL.replace(
                "        fig = density_figure",
                '        colors = palette("light")\n        fig = density_figure',
            ),
            [_NOT_CANONICAL],
            id="palette_rebound_in_block",
        ),
        pytest.param(
            _CANONICAL + "        print(theme)\n",
            [_NOT_CANONICAL],
            id="statement_after_show",
        ),
        pytest.param(
            _CANONICAL.replace("as colors:", 'as colors, open("x") as f:'),
            [_NOT_CANONICAL],
            id="two_with_items",
        ),
        pytest.param(
            "for theme in THEMES:\n"
            "    with style(theme) as colors, density_figure(replay, colors) as fig:\n"
            "        show(fig)\n",
            [_NOT_CANONICAL],
            id="builder_in_with_item",
        ),
    ],
)
def test_style_block_violations(body: str, expected: list[str]) -> None:
    assert _style_block_violations(_HEAD + body) == expected


BUILDER_CELLS = [
    case
    for case in PLOT_CELLS
    if _facade_builders(_plot_cells(SITE / case.values[0])[case.values[1]])
]


@pytest.mark.parametrize(("page", "index"), BUILDER_CELLS)
def test_builder_calls_and_show_are_inside_the_style_block(
    page: str, index: int
) -> None:
    cell = _plot_cells(SITE / page)[index]
    assert _style_block_violations(cell) == [], f"{page}#{index + 1}"


def _manifest_page(page: str) -> str:
    return page.replace(".qmd", ".html")


def _description_id(clip: str) -> str:
    """Return the id of a clip's description: ``demo_2d`` -> ``demo-2d-text``."""
    return f"{clip.replace('_', '-')}-text"


def _embed_block(embed: Embed, page: str) -> str:
    """Return the canonical raw block that embeds a clip on a page.

    Its paths are relative to the page, and its last line ends with a newline,
    so the closing fence is a whole line.
    """
    up = "../" * (len(PurePosixPath(page).parts) - 1)
    videos = [
        f'<video class="{theme}-content" aria-label="{embed.label}" '
        f'aria-describedby="{_description_id(embed.clip)}" '
        f'src="{up}media/{embed.clip}.{theme}.mp4" '
        f'poster="{up}media/{embed.clip}.{theme}.png" '
        f'width="750" height="{CLIP_HEIGHTS[embed.clip]}" '
        'controls playsinline preload="none"></video>'
        for theme in ("light", "dark")
    ]
    lines = [
        "```{=html}",
        '<figure class="replay">',
        *videos,
        f"<figcaption>{embed.caption}</figcaption>",
        "</figure>",
        "```",
    ]
    return "\n".join(lines) + "\n"


_VIDEO_MARKUP = (
    "<video",
    "<source",
    "<figure",
    "<iframe",
    ".mp4",
    "{=html}",
    "{{< video",
)
# The one line outside a pinned embed that may name an MP4: Getting Started's
# command for the 2D clip, exactly as `_command_block()` in
# tests/test_generated_assets.py writes it. The exemption is that literal line,
# matched whole, on any scanned page and any number of times: this scan does
# not tie it to Getting Started (the command-block test pins it there). Any
# other line with video markup, an altered copy of this one included, is refused.
_COMMAND_CLIP_LINE = "uv run demo-2d --video          # also → output/demo_2d.mp4"
_DIV_CLOSE = re.compile(r"^:{3,}[ \t]*$")


def _replay_embed_violations(
    text: str, page: str, embeds: Sequence[Embed]
) -> list[str]:
    """Return how a page's source departs from its pinned clip embeds.

    Each embed's block must occur exactly once, the blocks in the table's
    order, each followed by its non-empty description div whose id occurs once;
    with every pinned block removed, no line may hold video markup except
    ``_COMMAND_CLIP_LINE``, matched whole, wherever it appears. Nothing is said
    about what surrounds a block (see the module docstring).
    """
    blocks = [_embed_block(embed, page) for embed in embeds]
    messages: list[str] = []
    starts: list[int] = []
    for number, (embed, block) in enumerate(zip(embeds, blocks, strict=True), 1):
        count = text.count(block)
        if count == 0:
            messages.append(
                f"embed {number} ({embed.clip}): the pinned block is missing or altered"
            )
        elif count > 1:
            messages.append(
                f"embed {number} ({embed.clip}): the pinned block occurs {count} times"
            )
        else:
            starts.append(text.index(block))
    if len(starts) == len(blocks) and starts != sorted(starts):
        messages.append("the embeds are out of order")
    for number, (embed, block) in enumerate(zip(embeds, blocks, strict=True), 1):
        if text.count(block) == 1:
            messages += _description_violations(text, number, embed, block)
    remainder = text
    for block in blocks:
        remainder = remainder.replace(block, "\n" * block.count("\n"))
    messages += [
        f"unpinned video markup: line {number}"
        for number, line in enumerate(remainder.split("\n"), start=1)
        if line != _COMMAND_CLIP_LINE
        and any(marker in line.lower() for marker in _VIDEO_MARKUP)
    ]
    return messages


def _description_violations(
    text: str, number: int, embed: Embed, block: str
) -> list[str]:
    """Return how the description after an embed's one block departs from the pin."""
    where = f"embed {number} ({embed.clip})"
    div_id = _description_id(embed.clip)
    messages: list[str] = []
    following = text[text.index(block) + len(block) :].split("\n")
    nonblank = [index for index, line in enumerate(following) if line.strip()]
    opening = f"::: {{#{div_id}}}"
    if not nonblank or following[nonblank[0]] != opening:
        messages.append(f"{where}: not followed by its description `{opening}`")
    else:
        body = []
        for line in following[nonblank[0] + 1 :]:
            if _DIV_CLOSE.match(line):
                break
            body.append(line)
        if not any(line.strip() for line in body):
            messages.append(f"{where}: the description is empty")
    count = text.count(f"{{#{div_id}}}")
    if count > 1:
        messages.append(f"{where}: the description id occurs {count} times")
    return messages


_DIV_OPEN = re.compile(r"^:{3,}[ \t]*\{#([^\s{}]+)\}[ \t]*$")


def _descriptions(text: str) -> dict[str, str]:
    """Map the id of each ``::: {#<id>}`` div to its whitespace-normalised body.

    A body runs to the next closing ``:::`` line. Divs with classes or other
    attributes (a callout, say) are not descriptions and are left out.
    """
    found: dict[str, str] = {}
    lines = text.split("\n")
    for index, line in enumerate(lines):
        match = _DIV_OPEN.match(line)
        if match is None:
            continue
        body = []
        for following in lines[index + 1 :]:
            if _DIV_CLOSE.match(following):
                break
            body.append(following)
        found.setdefault(match.group(1), " ".join(" ".join(body).split()))
    return found


def _page_figures(text: str, page: str) -> list[tuple[str, int, str | None]]:
    """Return a page's plot cells and pinned clip blocks, in source order.

    A plot cell is ``("plot", height, None)``; each occurrence of a block that
    ``REPLAY_EMBEDS`` lists for the page is ``("clip", height, clip)``.
    """
    found: list[tuple[int, tuple[str, int, str | None]]] = [
        (block.start, ("plot", _cell_height(block.body), None))
        for block in _python_blocks(text)
        if _is_plot_cell(block.body)
    ]
    for embed in REPLAY_EMBEDS.get(page, ()):
        block = _embed_block(embed, page)
        found += [
            (match.start(), ("clip", CLIP_HEIGHTS[embed.clip], embed.clip))
            for match in re.finditer(re.escape(block), text)
        ]
    return [figure for _, figure in sorted(found, key=lambda item: item[0])]


def _without(description: str, sentences: Sequence[str]) -> str:
    """Return the description with each sentence removed once, in turn.

    Raises AssertionError naming the first sentence not in what is left.
    """
    for sentence in sentences:
        assert sentence in description, f"not in the description: {sentence!r}"
        description = description.replace(sentence, "", 1)
    return description


@pytest.mark.parametrize("page", FIGURE_PAGES)
def test_manifest_matches_the_source(page: str) -> None:
    figures = check_site_figures.EXPECTED_FIGURES[_manifest_page(page)]
    from_manifest = tuple((fig.kind, fig.height, fig.clip) for fig in figures)
    text = (SITE / page).read_text(encoding="utf-8")
    assert from_manifest == tuple(_page_figures(text, page))


def test_the_manifest_lists_exactly_the_figure_pages() -> None:
    assert set(check_site_figures.EXPECTED_FIGURES) == {
        _manifest_page(page) for page in FIGURE_PAGES
    }
    assert len(PLOT_PAGES) == 10
    assert len(FIGURE_PAGES) == 11


_PAGE = "story/where-to-put-the-clocks.qmd"
_EMBED_2D = Embed("demo_2d", "Animation: the 2D search", "A caption.")


def test_embed_block_is_the_pinned_markup() -> None:
    """Only this catches a generated block that drifts from the design's markup."""
    pinned = (
        "```{=html}\n"
        '<figure class="replay">\n'
        '<video class="light-content" aria-label="Animation: the 2D search" '
        'aria-describedby="demo-2d-text" src="../media/demo_2d.light.mp4" '
        'poster="../media/demo_2d.light.png" width="750" height="450" '
        'controls playsinline preload="none"></video>\n'
        '<video class="dark-content" aria-label="Animation: the 2D search" '
        'aria-describedby="demo-2d-text" src="../media/demo_2d.dark.mp4" '
        'poster="../media/demo_2d.dark.png" width="750" height="450" '
        'controls playsinline preload="none"></video>\n'
        "<figcaption>A caption.</figcaption>\n"
        "</figure>\n"
        "```\n"
    )
    assert _embed_block(_EMBED_2D, _PAGE) == pinned
    at_root = _embed_block(_EMBED_2D, "index.qmd")
    paths = re.findall(r'(?:src|poster)="([^"]*)"', at_root)
    assert len(paths) == 4
    assert all(path.startswith("media/") for path in paths)
    assert at_root == pinned.replace('"../media/', '"media/')


# Built with _embed_block, which the test above pins, so each test below fails
# for its own rule.
_BLOCK_2D = _embed_block(_EMBED_2D, _PAGE)
PAGE_TEXT = "A paragraph.\n\n" + _BLOCK_2D + "\n::: {#demo-2d-text}\nWords.\n:::\n"
_ALTERED = ["embed 1 (demo_2d): the pinned block is missing or altered"]
_NOT_FOLLOWED = [
    "embed 1 (demo_2d): not followed by its description `::: {#demo-2d-text}`"
]
_MASS = Embed("demo_multi_mass", "Animation: one mass", "One.")
_MASS_2D = Embed("demo_multi_mass_2d", "Animation: two masses", "Two.")
_SWAPPED = (
    _embed_block(_MASS_2D, _PAGE)
    + "\n::: {#demo-multi-mass-2d-text}\nB.\n:::\n\n"
    + _embed_block(_MASS, _PAGE)
    + "\n::: {#demo-multi-mass-text}\nA.\n:::\n"
)


def _altered(pattern: str, new: str, count: int = 0) -> str:
    """Return PAGE_TEXT with a change made where only the pinned block matches."""
    return re.sub(pattern, new, PAGE_TEXT, count=count)


@pytest.mark.parametrize(
    ("text", "embeds", "expected"),
    [
        pytest.param(PAGE_TEXT, (_EMBED_2D,), [], id="canonical"),
        pytest.param(
            _altered("></video>", " autoplay></video>", 1),
            (_EMBED_2D,),
            _ALTERED,
            id="autoplay_added",
        ),
        pytest.param(
            _altered("A caption.", "Another caption."),
            (_EMBED_2D,),
            _ALTERED,
            id="caption_changed",
        ),
        pytest.param(
            _altered('height="450"', 'height="500"'),
            (_EMBED_2D,),
            _ALTERED,
            id="height_changed",
        ),
        pytest.param(
            _altered('<video class="dark-content".*\n', ""),
            (_EMBED_2D,),
            _ALTERED,
            id="dark_video_removed",
        ),
        pytest.param(
            _altered("```\\{=html\\}\n|(?<=</figure>\n)```\n", ""),
            (_EMBED_2D,),
            _ALTERED,
            id="fence_removed",
        ),
        pytest.param(
            PAGE_TEXT + "\n" + _BLOCK_2D,
            (_EMBED_2D,),
            ["embed 1 (demo_2d): the pinned block occurs 2 times"],
            id="block_twice",
        ),
        pytest.param(
            PAGE_TEXT + '<video src="x.mp4"></video>\n',
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="a_second_video",
        ),
        pytest.param(
            PAGE_TEXT.replace(
                "A paragraph.", "A paragraph, [the clip](../media/demo_2d.light.mp4)."
            ),
            (_EMBED_2D,),
            ["unpinned video markup: line 1"],
            id="a_link_to_a_clip",
        ),
        pytest.param(
            PAGE_TEXT + _COMMAND_CLIP_LINE + "\n",
            (_EMBED_2D,),
            [],
            id="the_command_output_clip",
        ),
        pytest.param(
            PAGE_TEXT + "uv run demo-2d --video   # also → output/demo_2d.mp4\n",
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="the_command_line_altered",
        ),
        pytest.param(
            PAGE_TEXT + "[clip](output/demo_2d.mp4)\n",
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="a_link_to_an_output_clip",
        ),
        pytest.param(
            PAGE_TEXT + "![clip](output/demo_2d.mp4)\n",
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="an_image_of_an_output_clip",
        ),
        pytest.param(
            PAGE_TEXT + '<iframe src="x.html"></iframe>\n',
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="an_iframe",
        ),
        pytest.param(
            PAGE_TEXT + '<source src="x.webm">\n',
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="a_source_element",
        ),
        pytest.param(
            PAGE_TEXT + '<VIDEO SRC="x.webm"></VIDEO>\n',
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="upper_case_video",
        ),
        pytest.param(
            PAGE_TEXT + "\n```{=html}\n<p>Words.</p>\n```\n",
            (_EMBED_2D,),
            ["unpinned video markup: line 15"],
            id="another_raw_block",
        ),
        pytest.param(
            PAGE_TEXT + "{{< video https://www.example.com/clip >}}\n",
            (_EMBED_2D,),
            ["unpinned video markup: line 14"],
            id="a_video_shortcode",
        ),
        pytest.param(
            PAGE_TEXT.replace("\n::: {#demo-2d-text}\nWords.\n:::\n", ""),
            (_EMBED_2D,),
            _NOT_FOLLOWED,
            id="description_missing",
        ),
        pytest.param(
            PAGE_TEXT.replace(
                "\n::: {#demo-2d-text}", "\nA paragraph between.\n\n::: {#demo-2d-text}"
            ),
            (_EMBED_2D,),
            _NOT_FOLLOWED,
            id="description_not_adjacent",
        ),
        pytest.param(
            PAGE_TEXT.replace("Words.\n", "\n"),
            (_EMBED_2D,),
            ["embed 1 (demo_2d): the description is empty"],
            id="description_empty",
        ),
        pytest.param(
            PAGE_TEXT + "\n::: {#demo-2d-text}\nMore words.\n:::\n",
            (_EMBED_2D,),
            ["embed 1 (demo_2d): the description id occurs 2 times"],
            id="description_id_twice",
        ),
        pytest.param(
            _SWAPPED,
            (_MASS, _MASS_2D),
            ["the embeds are out of order"],
            id="two_embeds_swapped",
        ),
    ],
)
def test_replay_embed_violations(
    text: str, embeds: tuple[Embed, ...], expected: list[str]
) -> None:
    """Catches an embed edited by hand, a second video outside the table, and
    a description that the videos name but that is not there.

    An altered block is reported as missing, and its markup, no longer pinned,
    as unpinned video markup.
    """
    messages = _replay_embed_violations(text, _PAGE, embeds)
    if expected is _ALTERED:
        assert messages[:1] == _ALTERED
        assert len(messages) > 1
        assert all(
            message.startswith("unpinned video markup: line ")
            for message in messages[1:]
        )
    else:
        assert messages == expected


def test_descriptions_are_found_by_id() -> None:
    text = (
        PAGE_TEXT
        + "\n::: {#other}\nOther   words\nhere.\n:::\n"
        + "\n::: {.callout-note}\nA note.\n:::\n"
    )
    assert _descriptions(text) == {
        "demo-2d-text": "Words.",
        "other": "Other words here.",
    }


def test_page_figures_merges_cells_and_embeds_in_source_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only this catches clips listed after all plots whatever their place."""
    monkeypatch.setattr(sys.modules[__name__], "REPLAY_EMBEDS", {_PAGE: (_EMBED_2D,)})
    text = (
        "```{python}\n#| renderings: [light, dark]\n"
        "fig, ax = plt.subplots(figsize=(7.5, 5.4))\n```\n\n"
        + _BLOCK_2D
        + "\n::: {#demo-2d-text}\nWords.\n:::\n\n"
        "```{python}\n#| renderings: [light, dark]\nfig, ax = plt.subplots()\n```\n"
    )
    assert _page_figures(text, _PAGE) == [
        ("plot", 540, None),
        ("clip", 450, "demo_2d"),
        ("plot", 420, None),
    ]


def test_without_removes_pinned_sentences_and_reports_a_missing_one() -> None:
    assert _without("A 1. B 2.", ["A 1."]) == " B 2."
    assert _without("A 1. B 2.", ["A 1.", " B 2."]) == ""
    with pytest.raises(AssertionError, match="C 3"):
        _without("A 1. B 2.", ["A 1.", "C 3."])


def test_stray_numbers_are_found() -> None:
    """Only this catches a subscript or superscript digit, which ``[0-9]`` does
    not match, passing as no number."""
    assert STRAY.pattern == r"[0-9₀-₉¹²³⁰⁴-⁹]"
    assert STRAY.search("after 12 readings")
    assert STRAY.search("x₃")
    for superscript in "⁰¹²³⁴⁵⁶⁷⁸⁹":
        assert STRAY.search(f"one over R{superscript}"), superscript
    assert STRAY.search("0.4%")
    assert not STRAY.search("after twelve readings, x and M")


def test_embed_labels_and_captions_are_plain_text() -> None:
    for page, embeds in REPLAY_EMBEDS.items():
        for embed in embeds:
            for text in (embed.label, embed.caption):
                assert not set(text) & set('<>&"'), f"{page}: {embed.clip}: {text!r}"


def test_each_clip_is_embedded_at_its_declared_height() -> None:
    """Only this catches a clip dropped consistently from the embeds, the page
    and the manifest (the set equality with ``CLIP_HEIGHTS`` and the count of
    seven)."""
    embedded: list[str] = []
    for page, embeds in REPLAY_EMBEDS.items():
        figures = check_site_figures.EXPECTED_FIGURES[_manifest_page(page)]
        clips = [fig for fig in figures if fig.kind == "clip"]
        for embed, fig in zip(embeds, clips, strict=True):
            assert fig.clip == embed.clip, page
            assert fig.height == CLIP_HEIGHTS[embed.clip], page
            embedded.append(embed.clip)
    assert len(embedded) == 7
    assert set(embedded) == set(CLIP_HEIGHTS)


ARCHIVES = REPO / "assets" / "replays"
ORDINAL = {10: "tenth", 20: "twentieth"}


def _listing(items: Sequence[str]) -> str:
    """``a``, ``a and b``, ``a, b and c``."""
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]


def _number(replay: Replay, j: int, value: float) -> str:
    """``value`` at the trace headers' decimals for parameter ``j``."""
    return f"{value:.{trace_decimals(replay.meta['prior_ranges'][j])}f}"


def _run_ends(replay: Replay) -> str:
    """``After T readings the run ends at x = m ± s, ...``, from the last row."""
    mean = replay.arrays["mean"][-1]
    sd = standard_deviations(replay)[-1]
    ends = [
        f"{name} = {_number(replay, j, mean[j])} ± {_number(replay, j, sd[j])}"
        for j, name in enumerate(replay.meta["param_names"])
    ]
    return (
        f"After {replay.meta['n_observations']} readings the run ends at "
        f"{_listing(ends)}"
    )


def _against_a_true(replay: Replay) -> str:
    truth = replay.arrays["true_params"]
    named = [
        f"{name} = {_number(replay, j, truth[j])}"
        for j, name in enumerate(replay.meta["param_names"])
    ]
    return f", against a true {_listing(named)}."


def _against_true_values(replay: Replay) -> str:
    truth = replay.arrays["true_params"]
    values = [_number(replay, j, value) for j, value in enumerate(truth)]
    return f", against true values of {_listing(values)}."


def _assert_reaches_both_ends(values: np.ndarray, lo: float, hi: float) -> None:
    """Every value lies in ``[lo, hi]``, and the values come within 5% of the
    span of each end.

    Containment is part of "reaching near an end": the distance to an end is
    signed, so without it a value far outside the box would pass.
    """
    low, high = float(values.min()), float(values.max())
    assert lo <= low and high <= hi, (low, high, lo, hi)
    assert low - lo < 0.05 * (hi - lo), (low, lo, hi)
    assert hi - high < 0.05 * (hi - lo), (high, lo, hi)


@pytest.mark.parametrize(
    ("values", "reaches"),
    [
        pytest.param([-7.9, 0.0, 7.9], True, id="near_both_ends"),
        pytest.param([-8.0, 8.0], True, id="on_both_ends"),
        pytest.param([-7.9, 0.0, 5.0], False, id="short_of_the_upper_end"),
        pytest.param([-5.0, 0.0, 7.9], False, id="short_of_the_lower_end"),
        pytest.param([-20.0, 0.0, 7.9], False, id="below_the_box"),
        pytest.param([-7.9, 0.0, 20.0], False, id="above_the_box"),
    ],
)
def test_reaching_both_ends_needs_every_value_inside(
    values: list[float], reaches: bool
) -> None:
    """A point outside the box is no dot "reaching near" its side, though its
    signed distance to that side is below any margin."""
    if reaches:
        _assert_reaches_both_ends(np.array(values), -8.0, 8.0)
    else:
        with pytest.raises(AssertionError):
            _assert_reaches_both_ends(np.array(values), -8.0, 8.0)


def _sentences_1d(replay: Replay) -> list[str]:
    """Every sentence of the 1D description, in order (a whole description)."""
    cloud = replay.arrays["cloud"][0]
    for j, (lo, hi) in enumerate(replay.meta["prior_ranges"]):
        # "reaching near both ends": the dots lie in the prior range and
        # reach within 5% of each end
        _assert_reaches_both_ends(cloud[:, j], lo, hi)
    assert replay.meta["param_names"] == ["x", "M"]  # "positions" and "masses"
    return [
        # checked: the prior-range assertions above ("near both ends")
        "Before any reading the dots spread over the prior range, reaching near "
        "both ends of it in position and in mass.",
        # structural: what the clip draws as readings arrive
        "As readings arrive, the title counts them, the cloud is redrawn after "
        "each one, and the traces on the right grow by one point per reading.",
        # structural: the slowing panel's marks, clock by clock; the measured
        # one is hidden at row 0, which has no reading
        "Under the cloud, clock by clock, marks show the true slowing, the "
        "slowing the filter predicts and, once there is a reading, the measured "
        "slowing, averaged over the readings so far.",
        # checked: built from the archive's last row and its truth
        _run_ends(replay) + _against_a_true(replay),
        # checked: _run_ends prints the final row's standard deviations
        "Each ± is one standard deviation of the final cloud: how far the "
        "surviving hypotheses still disagree in this one run, not an error bar "
        "over many runs.",
    ]


def _sentences_2d(replay: Replay) -> list[str]:
    """Every sentence of the 2D description, in order (a whole description)."""
    cloud = replay.arrays["cloud"][0]
    ranges = replay.meta["prior_ranges"]
    assert ranges[0] == ranges[1]  # the box is a "square"
    for j, (lo, hi) in enumerate(ranges[:2]):
        # "cover the whole square": the dots lie in the square and reach
        # within 5% of each end
        _assert_reaches_both_ends(cloud[:, j], lo, hi)
    sd = standard_deviations(replay)
    mean, truth = replay.arrays["mean"][-1], replay.arrays["true_params"]
    assert replay.meta["param_names"][1] == "y"
    assert 1.5 < abs(mean[1] - truth[1]) / sd[-1, 1] < 2.5  # "about two of those"
    traces = COUNT[len(replay.meta["param_names"])]
    return [
        # checked: the x and y span assertions above
        "Before any reading the dots cover the whole square.",
        # structural: what the clip redraws as readings arrive; the trace count
        # is one per parameter
        "As readings arrive, the line at the top counts them, the dots and their "
        "covariance ellipse are redrawn after each one, and each of the "
        f"{traces} traces on the right grows by one point per reading.",
        # structural: the clock fill and the fixed inset
        "Each clock is filled by how slowly it has run on average so far, and "
        "the inset at the top left is a fixed zoom on the area around the truth.",
        # checked: built from the archive's last row and its truth
        _run_ends(replay) + _against_a_true(replay),
        # checked: _run_ends prints the final row's standard deviations
        "Each ± is one standard deviation of the final cloud.",
        # checked: the "about two of those" assertion above
        "In this run the y estimate sits about two of those from the truth.",
    ]


def _sentences_multi_mass(replay: Replay) -> list[str]:
    """Every sentence of the two-mass track description, in order (a whole
    description)."""
    sd = standard_deviations(replay)
    mean = replay.arrays["mean"]
    ranges = replay.meta["prior_ranges"]
    assert replay.meta["param_names"][:2] == ["x₁", "x₂"]
    assert ranges[0] == ranges[1]  # both positions lie on the one "track"
    lo, hi = ranges[0]
    together = replay.arrays["cloud"][0][:, :2]
    # "taken together, spread along the whole track": the two position
    # columns, as one set, lie on the track and reach within 5% of each end
    # (x₁ alone does not)
    _assert_reaches_both_ends(together, lo, hi)
    # "narrowed at once": after one reading x₁'s spread is below a fifth of
    # its start; "takes longer": x₂'s first falls below a fifth of its start
    # only some readings later, and after one reading it is still more than
    # half again as wide as x₁'s
    assert sd[1, 0] < 0.2 * sd[0, 0]
    assert np.flatnonzero(sd[:, 1] < 0.2 * sd[0, 1])[0] > 1
    assert sd[1, 1] > 1.5 * sd[1, 0]
    traces = COUNT[len(replay.meta["param_names"])]
    early = (
        "The position of mass one is narrowed at once; that of mass two takes "
        f"longer: after one reading it is x₂ = {_number(replay, 1, mean[1, 1])} "
        f"± {_number(replay, 1, sd[1, 1])}, and after eight it is "
        f"{_number(replay, 1, mean[8, 1])} ± {_number(replay, 1, sd[8, 1])}."
    )
    return [
        # checked: the union assertions above
        "Before any reading the dots of the two clouds, taken together, spread "
        "along the whole track.",
        # structural: how the clip draws the two masses
        "Mass one is drawn as circles and mass two as triangles, each with a "
        "covariance ellipse and its own fixed zoom inset.",
        # structural: what the clip redraws as readings arrive; the trace count
        # is one per parameter
        "As readings arrive, the title counts them, both clouds are redrawn after "
        f"each one, and each of the {traces} traces on the right grows by one "
        "point per reading.",
        # structural: the slowing panel's marks, as in the one-mass clip
        "Under the clouds, clock by clock, marks show the true slowing, the "
        "slowing the filter predicts and, once there is a reading, the measured "
        "slowing, averaged over the readings so far.",
        # checked: the narrowing assertions above; built from rows 1 and 8
        early,
        # checked: built from the archive's last row and its truth
        _run_ends(replay) + _against_true_values(replay),
        # checked: two of the ± values are from readings 1 and 8, the rest
        # from the final cloud
        "Each ± is one standard deviation of the cloud for that parameter at "
        "that reading.",
    ]


def _sentences_multi_mass_2d(replay: Replay) -> list[str]:
    """Every sentence of the two-mass map description, in order (a whole
    description)."""
    sd = standard_deviations(replay)
    ranges = replay.meta["prior_ranges"]
    assert replay.meta["param_names"][:4] == ["x₁", "y₁", "x₂", "y₂"]
    # the box is a "square", and both masses share it
    assert ranges[0] == ranges[1] == ranges[2] == ranges[3]
    cloud = replay.arrays["cloud"][0]
    for j, (lo, hi) in enumerate(ranges[:4]):
        # "each cloud reaches near both ends of each axis of the square": each
        # position column, one per axis per cloud, lies in the square and
        # reaches within 5% of each end. This is a check on each axis alone,
        # not on joint coverage: in this archive mass one has no dot in either
        # right-hand corner.
        _assert_reaches_both_ends(cloud[:, j], lo, hi)
    # "After three readings the clouds have narrowed only partly": every
    # position's spread is below its start, yet above 40% of it.
    assert (sd[3, :4] < sd[0, :4]).all()
    assert (sd[3, :4] > 0.4 * sd[0, :4]).all()
    traces = COUNT[len(replay.meta["param_names"])]
    return [
        # checked: the per-axis span assertions above, and only what they say
        "Before any reading each cloud reaches near both ends of each axis of the "
        "square.",
        # structural: how the clip draws the two masses and the clocks
        "Mass one is drawn as circles and mass two as triangles, each with a "
        "covariance ellipse; the squares are the clocks.",
        # structural: what the clip redraws as readings arrive; the trace count
        # is one per parameter
        "As readings arrive, the line at the top counts them, both clouds are "
        f"redrawn after each one, and each of the {traces} traces on the right "
        "grows by one point per reading.",
        # checked: the reading-three assertions above
        "After three readings the clouds have narrowed only partly.",
        # checked: built from the archive's last row and its truth
        _run_ends(replay) + _against_true_values(replay),
        # checked: _run_ends prints the final row's standard deviations
        "Each ± is one standard deviation of the final cloud.",
    ]


def _sentences_model_comparison(replay: Replay) -> list[str]:
    """Every sentence of the model-comparison description, in order (a whole
    description)."""
    ks = [int(k) for k in replay.arrays["model_ks"]]
    posterior = replay.arrays["model_posterior"]
    prior = replay.arrays["model_prior"]
    share = round(1 / prior[0])
    # "start level", "one shared point": an equal prior, which is the clip's
    # row 0, so every line starts at the same value
    np.testing.assert_allclose(prior, 1 / share, rtol=1e-12)
    np.testing.assert_allclose(posterior[0], prior, rtol=1e-12)
    assert len(ks) == share == 3  # "All three candidates", "the three labels"
    # "all but ruled out by the first observation"
    assert posterior[1, ks.index(1)] < 1e-5
    # "Three masses lead at first, two take over around the tenth, and from
    # about the twentieth three stay ahead": the leader after each reading,
    # its only two changes, and who leads after each
    leader = [ks[int(row.argmax())] for row in posterior]
    changes = [k for k in range(2, len(leader)) if leader[k] != leader[k - 1]]
    assert leader[1] == 3
    assert changes == [10, 19]
    assert [leader[k] for k in changes] == [2, 3]
    p2, p3 = posterior[-1, ks.index(2)], posterior[-1, ks.index(3)]
    # "leaning toward the wrong answer": the truth is two, and three ends ahead
    assert replay.meta["true_k"] == 2
    assert p3 > p2
    return [
        # checked: the equal-prior assertions above; the three labels are one
        # per candidate, spaced apart by how the clip draws them
        f"All three candidates start level, at a prior probability of 1/{share} "
        "each, so before any observation their lines are one shared point; the "
        "three labels beside it are only spaced apart to stay readable.",
        # checked: the first-observation assertion above
        "One mass is all but ruled out by the first observation.",
        # checked: the leader and final-row assertions above; built from the
        # lead changes and the last row
        "Three masses lead at first, two take over around the "
        f"{ORDINAL[round(changes[0], -1)]} observation, and from about the "
        f"{ORDINAL[round(changes[1], -1)]} three stay ahead: the run ends at about "
        f"{round(100 * p2)}% for two masses and {round(100 * p3)}% for three, "
        "leaning toward the wrong answer.",
        # structural: what kind of number the clip draws
        "That is one run's estimate from finite data and a finite particle cloud.",
    ]


def _sentences_echolocation(replay: Replay) -> list[str]:
    """Every sentence of the echolocation description, in order (a whole
    description)."""
    from clocks._scenarios import contrast_matrix

    ranges = replay.meta["prior_ranges"]
    assert ranges[0] == ranges[1] == ranges[2]  # a cube, "on a side"
    lo, hi = ranges[0]
    cloud = replay.arrays["cloud"][0]
    for j in range(3):
        # "spread over the search box, reaching near every side of it": in each
        # of x, y and z every dot is inside the box, and the dots come within
        # 5% of both ends (the overview draws x and z; y is checked too)
        _assert_reaches_both_ends(cloud[:, j], lo, hi)
    weight = replay.arrays["weight_in_view"]
    shown = f"{100 * weight[1:].min():.1f}"
    # "After every reading the clip shows N%": the clip prints each row's share
    # to one decimal, and every row after the first reading prints the same
    assert {f"{100 * share:.1f}" for share in weight[1:]} == {shown}
    # "nearly all of it moves there with the first reading"
    assert weight[1] > 0.99
    # "each reading drawn there is a clock's rate minus the mean of all the
    # clocks' rates": every row of the displayed readings (the archive's
    # ``observations``) sums to zero. This checks the display array only, not
    # what the filter consumed.
    displayed = replay.arrays["observations"]
    np.testing.assert_allclose(displayed.sum(axis=1), 0, atol=1e-12)
    # "it reads each observation through its contrasts, and the panel is a
    # display built from the same observations": the archive's
    # ``filter_observations``, which the recorder fed the filter, are the
    # orthonormal contrasts of the displayed readings, observation by
    # observation (measured: they differ by at most 2.7e-16, against readings
    # near 1e-2)
    contrasts = contrast_matrix(displayed.shape[1])
    np.testing.assert_allclose(
        replay.arrays["filter_observations"],
        displayed @ contrasts.T,
        rtol=0,
        atol=1e-12,
    )
    traces = COUNT[len(replay.meta["param_names"])]
    return [
        # checked: the cube and span assertions above; the share is row 0's,
        # the weight of the particles the run started from (a sample of the
        # prior, not the prior's own probability of the view)
        f"Before any reading the dots spread over the search box, {hi - lo:g} units "
        "on a side, reaching near every side of it, and only "
        f"{100 * weight[0]:.1f}% of the starting cloud's weight lies inside the "
        "close view around the head.",
        # checked: the share assertions above
        f"After every reading the clip shows {shown}% of the cloud's weight inside "
        "the close view: nearly all of it moves there with the first reading.",
        # structural: the overview panel, the cloud's x and z with the view's
        # square on it
        "The small panel at the upper left shows the whole search box from the "
        "side, in x and z, with the close view marked as a square.",
        # structural: what the clip redraws as readings arrive; the trace count
        # is one per parameter, and the camera turns less than a full circle
        "As readings arrive, the title counts them, the cloud is redrawn after "
        "each one, the camera turns part of the way around the head, and each of "
        f"the {traces} traces on the right grows by one point per reading.",
        # structural, and checked for what a drawn reading is: the zero-sum
        # assertion above, on the display array
        "The panel at the lower left draws, for each clock, the fitted reading "
        "against the mean of the readings observed so far, beside a diagonal line "
        "where the two would be equal; each reading drawn there is a clock's rate "
        "minus the mean of all the clocks' rates.",
        # checked: the contrast assertion above
        "The fit does not take those means as its input: it reads each "
        "observation through its contrasts, and the panel is a display built from "
        "the same observations.",
        # checked: built from the archive's last row and its truth
        _run_ends(replay) + _against_true_values(replay),
        # checked: _run_ends prints the final row's standard deviations
        "Each ± is one standard deviation of the final cloud.",
    ]


# Clip -> the sentences of its description, built from the archive (with the
# qualitative words checked against it on the way): every sentence, in order,
# each one either checked against the archive or a structural literal saying
# what the clip draws.
DESCRIPTION_SENTENCES = {
    "demo_1d": _sentences_1d,
    "demo_2d": _sentences_2d,
    "demo_multi_mass": _sentences_multi_mass,
    "demo_multi_mass_2d": _sentences_multi_mass_2d,
    "demo_model_comparison": _sentences_model_comparison,
    "demo_echolocation_3d": _sentences_echolocation,
}
EMBED_CASES = [
    pytest.param(page, embed, id=f"{page}:{embed.clip}")
    for page, embeds in REPLAY_EMBEDS.items()
    for embed in embeds
]


def _description_text_violations(
    clip: str, description: str, sentences: Sequence[str]
) -> list[str]:
    """Return how a whitespace-folded description departs from its sentences.

    Every clip's description must equal its sentences joined by single
    spaces, in order, so a reordered, added, dropped or edited sentence is a
    violation.
    """
    whole = " ".join(sentences)
    if description == whole:
        return []
    return [f"{clip}: description {description!r} is not {whole!r}"]


@pytest.mark.parametrize(("page", "embed"), EMBED_CASES)
def test_description_numbers_are_the_archives(page: str, embed: Embed) -> None:
    """Only this catches a description whose numbers belong to another run, a
    number added to a description without a check, or any sentence added,
    dropped, reordered or edited."""
    text = (SITE / page).read_text(encoding="utf-8")
    description = _descriptions(text)[_description_id(embed.clip)]
    replay = load_replay(ARCHIVES / f"{embed.clip}.npz")
    sentences = DESCRIPTION_SENTENCES[embed.clip](replay)
    assert _description_text_violations(embed.clip, description, sentences) == []


def _edited_1d(edit: str) -> str:
    """The real 1D sentences, joined, with one kind of edit applied."""
    sentences = _sentences_1d(_demo_1d())
    if edit == "swapped":
        sentences[1], sentences[2] = sentences[2], sentences[1]
    elif edit == "added":
        sentences.insert(3, "The cloud then settles around the truth.")
    elif edit == "one_word":
        sentences[2] = sentences[2].replace("predicts", "expects")
    return " ".join(sentences)


@pytest.mark.parametrize("edit", ["swapped", "added", "one_word"])
def test_a_whole_description_refuses_an_edit(edit: str) -> None:
    sentences = _sentences_1d(_demo_1d())
    edited = _edited_1d(edit)
    assert edited != " ".join(sentences)
    assert _description_text_violations("demo_1d", " ".join(sentences), sentences) == []
    assert _description_text_violations("demo_1d", edited, sentences) != []


def test_every_whole_description_clip_has_sentences() -> None:
    """Every embedded clip is a whole description: the clips with sentences
    are exactly the clips the pages embed."""
    assert set(DESCRIPTION_SENTENCES) == {
        embed.clip for embeds in REPLAY_EMBEDS.values() for embed in embeds
    }


COUNT = {3: "three", 4: "four", 5: "five", 6: "six", 8: "eight", 10: "ten"}


def test_the_1d_caption_is_the_archives() -> None:
    """Only this catches the 1D caption naming the wrong clock count or
    parameters; the rest of it is structural, describing what the clip draws."""
    replay = _demo_1d()
    clock_positions = replay.arrays["clock_positions"]
    assert clock_positions.shape[1] == 1  # "The 1D search"
    expected = (
        "The 1D search, one simulated run. Left: the cloud of hypotheses in "
        f"position and mass, above the {COUNT[clock_positions.shape[0]]} clocks "
        "and, clock by clock, the true, predicted and measured slowing. Right: "
        f"the estimates of {_listing(replay.meta['param_names'])} after each "
        "observation."
    )
    (embed,) = REPLAY_EMBEDS["story/the-search.qmd"]
    assert embed.caption == expected


def test_the_two_2d_descriptions_are_the_same() -> None:
    """Decision D24, stated directly: the landing and page 4 show one 2D
    description. ``test_description_numbers_are_the_archives`` also catches
    either being edited alone, since both must equal the archive's sentences;
    this test keeps the two tied even if that whole-description rule is
    relaxed."""
    landing = _descriptions((SITE / "index.qmd").read_text(encoding="utf-8"))
    plane = _descriptions(
        (SITE / "story/where-to-put-the-clocks.qmd").read_text("utf-8")
    )
    assert landing["demo-2d-text"] == plane["demo-2d-text"]


def test_the_2d_captions_are_the_archives() -> None:
    """Only this catches either 2D caption naming the wrong clock, mass or
    unknown count, or the wrong parameters; the rest of each is structural,
    describing what the clip draws."""
    replay = load_replay(ARCHIVES / "demo_2d.npz")
    clocks = replay.arrays["clock_positions"].shape[0]
    names = replay.meta["param_names"]
    assert replay.arrays["clock_positions"].shape[1] == 2  # "2D", "on a plane"
    assert names == ["x", "y", "M"]  # the position and mass of "one" mass
    page_4 = (
        f"The 2D search, one simulated run: {clocks} clocks, one hidden mass, "
        f"{COUNT[len(names)]} unknowns ({', '.join(names)}). Left: the cloud and "
        "the clocks, each clock filled by how slowly it has run on average so "
        f"far. Right: the {COUNT[len(names)]} estimates after each observation."
    )
    landing = (
        "One simulated run: a particle filter estimating the position and mass of "
        "a hidden mass on a plane from clock rates alone. Left: the cloud of "
        f"hypotheses, the {COUNT[clocks]} clocks and the true position. Right: "
        f"the estimates of {_listing(names)} after each observation."
    )
    (page_embed,) = REPLAY_EMBEDS["story/where-to-put-the-clocks.qmd"]
    (landing_embed,) = REPLAY_EMBEDS["index.qmd"]
    assert page_embed.caption == page_4
    assert landing_embed.caption == landing


# A clip's dimension, from its clocks' coordinates, as its caption says it.
WHERE = {1: "on a line", 2: "on a plane"}


def _multi_mass_caption(replay: Replay, placed: str) -> str:
    """The whole caption of a two-mass clip, built from its archive."""
    clock_positions = replay.arrays["clock_positions"]
    dimension = clock_positions.shape[1]
    names = replay.meta["param_names"]
    # "Two masses": a position and a mass for each of two
    assert len(names) == 2 * (dimension + 1)
    return (
        f"Two masses {WHERE[dimension]}: {COUNT[clock_positions.shape[0]]} "
        f"{placed}clocks, {COUNT[len(names)]} unknowns. One simulated run."
    )


def test_the_multi_mass_captions_are_the_archives() -> None:
    """Only this catches either two-mass caption naming the wrong dimension,
    clock count or unknown count. "Randomly placed" is tied elsewhere: the
    archive's clocks to the scenario by ``test_archive_matches_its_scenario``,
    and the scenario to the seeded generator by
    ``test_two_mass_2d_clocks_come_from_the_seed``."""
    line, plane = REPLAY_EMBEDS["story/two-hidden-masses.qmd"]
    assert (line.clip, plane.clip) == ("demo_multi_mass", "demo_multi_mass_2d")
    assert line.caption == _multi_mass_caption(
        load_replay(ARCHIVES / "demo_multi_mass.npz"), ""
    )
    assert plane.caption == _multi_mass_caption(
        load_replay(ARCHIVES / "demo_multi_mass_2d.npz"), "randomly placed "
    )


def test_the_model_caption_is_the_archives() -> None:
    """Only this catches the model-comparison caption naming the wrong
    candidates, observation count or truth; the rest of it is structural,
    saying what the clip draws: one run's estimated posterior probabilities."""
    replay = load_replay(ARCHIVES / "demo_model_comparison.npz")
    ks = [str(int(k)) for k in replay.arrays["model_ks"]]
    meta = replay.meta
    expected = (
        f"One simulated run: the estimated posterior probability of K={_listing(ks)} "
        f"as {meta['n_observations']} observations accumulate. "
        f"Truth is K={meta['true_k']}."
    )
    (embed,) = REPLAY_EMBEDS["story/how-many-masses.qmd"]
    assert embed.caption == expected


def test_the_echolocation_caption_is_the_archives() -> None:
    """Only this catches the echolocation caption naming the wrong number of
    estimates; the rest of it is structural, saying what each panel draws.
    "Ring" is the truth's marker in ``clocks._clip_echo``; the fitted-against-
    observed panel claims no agreement, which nothing measures, and is called a
    display built from the same observations as the fit, not the fit's input
    (``_sentences_echolocation`` checks that against the archive)."""
    replay = load_replay(ARCHIVES / "demo_echolocation_3d.npz")
    expected = (
        "The echolocation demo, one simulated run. Center: the head, its clocks, "
        "the cloud and the true mass (ring). Upper left: the whole search box. "
        "Lower left: the fitted readings against the averages of the observed "
        "ones, a display built from the same observations as the fit. Right: the "
        f"{COUNT[len(replay.meta['param_names'])]} estimates after each observation."
    )
    (embed,) = REPLAY_EMBEDS["story/gravitational-echolocation.qmd"]
    assert embed.caption == expected


# Counts as page 8's lead-in spells them.
_PAGE_8_WORDS = {2: "two", 80: "eighty"}


def _page_8_section(heading: str) -> list[str]:
    """The body paragraphs under one of page 8's ``##`` headings, up to the
    next heading (``_body_paragraphs``: no caption or alt entry is among them)."""
    body = _body_paragraphs(SITE / "story/gravitational-echolocation.qmd")
    title = f"## {heading}"
    assert body.count(title) == 1, title
    start = body.index(title) + 1
    end = next(
        (i for i in range(start, len(body)) if body[i].startswith("#")), len(body)
    )
    return body[start:end]


def test_the_echolocation_lead_in_is_the_archives() -> None:
    """Only this ties the paragraph before the clip to the run it introduces:
    the range in circumradii, which is the range study's closest; a direction
    off every axis; the observation count; and a camera that turns less than
    a full circle (``clocks._clip_echo.TURN``). The paragraph is the one
    directly before the embed, and its two counts are read once on the page."""
    from clocks._clip_echo import TURN
    from clocks._echo_study import load_study
    from clocks._scenarios import ECHO_R_HEAD

    replay = load_replay(ARCHIVES / "demo_echolocation_3d.npz")
    position = replay.arrays["true_params"][:3]
    range_r = float(np.linalg.norm(position)) / ECHO_R_HEAD
    assert range_r == pytest.approx(round(range_r), rel=1e-12)
    # "the closest range of the range study"
    study = load_study(REPO / "assets" / "echolocation_range_study.json")
    assert round(range_r) == min(study["ranges"])
    # "off-axis": no component of the direction is 0 or ±1
    direction = position / np.linalg.norm(position)
    assert np.all(np.abs(direction) > 1e-6)
    assert np.all(np.abs(direction) < 1 - 1e-6)
    # "part of the way around the head"
    assert 0 < TURN < 360
    lead_in = (
        f"The demo places the mass at {_PAGE_8_WORDS[round(range_r)]} circumradii, "
        "off-axis, and shows "
        f"{_PAGE_8_WORDS[replay.meta['n_observations']]} differential observations "
        "while the camera turns part of the way around the head. It is a single run "
        "at the closest range of the range study below."
    )
    # The paragraph directly before the embed, in source: nothing may come
    # between the lead-in and the clip it introduces. It is also body prose.
    text = (SITE / "story/gravitational-echolocation.qmd").read_text(encoding="utf-8")
    (embed,) = REPLAY_EMBEDS["story/gravitational-echolocation.qmd"]
    block = _embed_block(embed, "story/gravitational-echolocation.qmd")
    assert text.count(block) == 1
    before = text[: text.index(block)].rstrip("\n").split("\n\n")[-1]
    assert " ".join(before.split()) == lead_in
    assert lead_in in _page_8_section("Watching the head lock on")
    everything = _visible_paragraphs(SITE / "story/gravitational-echolocation.qmd")
    assert _read_count(everything, "circumradii, off-axis") == 1
    assert _read_count(everything, "differential observations") == 1


def test_the_1d_page_says_how_many_dots_are_shown() -> None:
    """Only this catches the page claiming the clip shows the whole cloud."""
    meta = load_replay(ARCHIVES / "demo_1d.npz").meta
    page = " ".join((SITE / "story/the-search.qmd").read_text("utf-8").split())
    assert meta["n_particles"] == 1000
    assert meta["cloud_size"] == 500
    assert (
        "one thousand of them in the run animated above, which shows a sample of "
        "five hundred"
    ) in page


_RETIRED = ("demo_density.png",)
_ONE_MENTION = ["line 1: demo_density.png"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("![a](../assets/demo_density.png)", _ONE_MENTION, id="md_image"),
        pytest.param("[a](assets/demo_density.png)", _ONE_MENTION, id="md_link"),
        pytest.param(
            "[a]: ../site/assets/demo_density.png", _ONE_MENTION, id="reference"
        ),
        pytest.param(
            '<img src="../assets/demo_density.png" alt="">', _ONE_MENTION, id="html_img"
        ),
        pytest.param(
            "[a](https://github.com/example/clocks/blob/main/assets/demo_density.png)",
            _ONE_MENTION,
            id="github_url",
        ),
        pytest.param(
            "![a](../assets/demo_density.png?v=2)", _ONE_MENTION, id="with_query"
        ),
        pytest.param(
            "![a](../assets/%64emo_density.png)", _ONE_MENTION, id="encoded_basename"
        ),
        pytest.param(
            "![a](<../assets/demo_density.png>)", _ONE_MENTION, id="angle_brackets"
        ),
        pytest.param(
            '<img src="../assets/demo_density&#46;png" alt="">',
            _ONE_MENTION,
            id="html_entity",
        ),
        pytest.param(
            '<a href="../assets/demo_density&#46;png">a</a>',
            _ONE_MENTION,
            id="href_entity",
        ),
        pytest.param(
            "![retired][density]\n\n  [density]: ../assets/demo_density.png",
            ["line 3: demo_density.png"],
            id="indented_reference",
        ),
        pytest.param(
            '<picture><source srcset="../assets/demo_density.png">'
            '<img src="../assets/kept.gif" alt=""></picture>',
            _ONE_MENTION,
            id="srcset",
        ),
        pytest.param("`assets/demo_density.png`", _ONE_MENTION, id="inline_code"),
        pytest.param("see demo_density.png", _ONE_MENTION, id="bare_mention"),
        pytest.param(
            "![a](../assets/demo_density\\.png)", _ONE_MENTION, id="backslash_escape"
        ),
        pytest.param(
            '<img src="../assets/demo_density.&#9;png">', _ONE_MENTION, id="tab_entity"
        ),
        pytest.param(
            "![a](../assets/output/demo_density.png)",
            _ONE_MENTION,
            id="output_under_assets",
        ),
        pytest.param(
            "![a](../assets/demo&#37;5Fdensity.png)", _ONE_MENTION, id="entity_percent"
        ),
        pytest.param(
            "![a](../assets/demo_density%5C.png)", _ONE_MENTION, id="percent_backslash"
        ),
        pytest.param(
            "output/demo_density.png ![a](../assets/demo_density.png)",
            _ONE_MENTION,
            id="output_then_link",
        ),
        pytest.param(
            '<img src="../assets/demo_density.&#13;png">', _ONE_MENTION, id="cr_entity"
        ),
        pytest.param(
            "myoutput/demo_density.png", _ONE_MENTION, id="word_before_output"
        ),
        pytest.param(".output/demo_density.png", _ONE_MENTION, id="dot_before_output"),
        pytest.param(
            "x-output/demo_density.png", _ONE_MENTION, id="dash_before_output"
        ),
    ],
)
def test_retired_asset_mentions_are_found(text: str, expected: list[str]) -> None:
    assert _retired_asset_mentions(text, _RETIRED) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            "uv run demo-density             # → output/demo_density.png",
            id="command_output",
        ),
        pytest.param("[a](output/demo_density.png)", id="output_link"),
        pytest.param("![a](../assets/kept.gif)", id="other_asset"),
        pytest.param("The density figure is drawn at build time.", id="no_mention"),
    ],
)
def test_allowed_mentions(text: str) -> None:
    assert _retired_asset_mentions(text, _RETIRED) == []


_MENTION_FILES = [REPO / "README.md"] + sorted(
    path
    for path in SITE.rglob("*.qmd")
    if not _EXCLUDED_DIRS & set(path.relative_to(SITE).parts)
)


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(path, id=path.relative_to(REPO).as_posix())
        for path in _MENTION_FILES
    ],
)
def test_no_page_mentions_a_retired_asset(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert _retired_asset_mentions(text, RETIRED_ASSETS) == []


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(path, id=path.relative_to(REPO).as_posix())
        for path in _MENTION_FILES
        if path.suffix == ".qmd"
    ],
)
def test_no_page_has_unpinned_video_markup(path: Path) -> None:
    page = path.relative_to(SITE).as_posix()
    text = path.read_text(encoding="utf-8")
    assert _replay_embed_violations(text, page, REPLAY_EMBEDS.get(page, ())) == []


@pytest.mark.parametrize("module", LIBRARY_DRAWING_MODULES)
def test_library_drawing_code_has_no_unstyled_colour(module: str) -> None:
    text = (REPO / module).read_text(encoding="utf-8")
    assert _style_violations(text) == []


def test_every_figure_builder_module_is_scanned() -> None:
    defining = {
        path.relative_to(REPO).as_posix()
        for path in (REPO / "src" / "clocks").rglob("*.py")
        if any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.endswith("_figure")
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        )
    }
    assert defining <= set(LIBRARY_DRAWING_MODULES)


def _clip_modules() -> list[Path]:
    return sorted((REPO / "src" / "clocks").glob("_clip*.py"))


def test_every_clip_module_is_scanned() -> None:
    clip_modules = {path.relative_to(REPO).as_posix() for path in _clip_modules()}
    assert clip_modules
    assert clip_modules <= set(LIBRARY_DRAWING_MODULES)


# What a renderer may import from the package: never the forward model.
_RENDERER_IMPORTS = frozenset(
    {
        "clocks._replay",
        "clocks._style",
        "clocks._figures",
        "clocks._video",
        "clocks._sources",
        "clocks._notes",  # cleanup notes; it imports only the standard library
    }
)


def _package_imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path.name}: relative import"
            found.add(node.module or "")
    return {name for name in found if name == "clocks" or name.startswith("clocks.")}


@pytest.mark.parametrize(
    "path",
    [
        *_clip_modules(),
        REPO / "src" / "clocks" / "_video.py",
        REPO / "src" / "clocks" / "_site_media.py",
        REPO / "src" / "clocks" / "_sources.py",
    ],
    ids=lambda path: path.name,
)
def test_clip_modules_import_no_model_code(path: Path) -> None:
    imported = _package_imports(path)
    stray = {
        name
        for name in imported
        if name not in _RENDERER_IMPORTS and not name.startswith("clocks._clip")
    }
    assert stray == set()


def _draw_density_figure(colors):
    from clocks._figures import density_figure
    from clocks._replay import load_replay

    return density_figure(
        load_replay(REPO / "assets" / "replays" / "demo_density.npz"), colors
    )


def _draw_range_study_figure(colors):
    from clocks._echo_study import load_study, range_study_figure

    return range_study_figure(
        load_study(REPO / "assets" / "echolocation_range_study.json"), colors
    )


_FIGURE_DRAWERS = {
    "density_figure": _draw_density_figure,
    "range_study_figure": _draw_range_study_figure,
}


@pytest.mark.parametrize("name", sorted(FIGURE_FUNCTION_HEIGHTS))
def test_figure_function_heights_are_the_drawn_ones(name: str) -> None:
    import matplotlib.pyplot as plt

    from clocks._style import style

    with style("light") as colors:
        fig = _FIGURE_DRAWERS[name](colors)
    try:
        assert round(fig.get_figheight() * 100) == FIGURE_FUNCTION_HEIGHTS[name]
        assert round(fig.get_figwidth() * 100) == 750
    finally:
        plt.close(fig)


BUILDER_CELL_PROGRAMS: dict[str, str] = {
    "density_figure": """\
from pathlib import Path

from clocks.viz import THEMES, density_figure, load_replay, show, style

# A cell runs in its page's directory: the archive is two levels up.
replay = load_replay(Path("../../assets/replays/demo_density.npz"))
for theme in THEMES:
    with style(theme) as colors:
        fig = density_figure(replay, colors)
        show(fig)
""",
    "range_study_figure": """\
import json
from pathlib import Path

from clocks.viz import THEMES, range_study_figure, show, style

# A cell runs in its page's directory: the study is two levels up.
study = json.loads(Path("../../assets/echolocation_range_study.json").read_text())
for theme in THEMES:
    with style(theme) as colors:
        fig = range_study_figure(study, colors)
        show(fig)
""",
}


def _builder_cell(builder: str) -> tuple[Path, str]:
    """Return the page and the plot cell whose builders include *builder*."""
    found = [
        (SITE / page, cell)
        for page in PLOT_PAGES
        for cell in _plot_cells(SITE / page)
        if builder in _facade_builders(cell)
    ]
    assert len(found) == 1, f"{builder} is drawn by {len(found)} cells"
    return found[0]


_OPTION_LINES = (
    "#| code-fold: true",
    "#| renderings: [light, dark]",
    "#| fig-cap:",
)
_CAPTION_LINE = re.compile(r'^#\|   - ".*"$')


def _comment_lines(text: str) -> list[str]:
    """Return the stripped lines of ``text`` that start with ``#``."""
    return [line.strip() for line in text.splitlines() if line.strip().startswith("#")]


def _page_cell_violations(cell: str, program: str) -> list[str]:
    """Return how a plot cell's header and comments depart from the pin.

    The first five lines must be, by position, ``#| code-fold: true``,
    ``#| renderings: [light, dark]``, ``#| fig-cap:`` and two identical caption
    entries. Lines 6-8 are either not an alt block, or exactly ``#| fig-alt:``
    and two identical alt entries. Every other comment line of the cell (from
    line 9 after an alt block, line 6 without one), whatever follows its ``#``,
    must be one of ``program``'s comment lines, in order, so no spelling of an
    option marker can be missed. A trailing comment on a code line is not a
    comment line here, and cannot be an option: Quarto reads options only from
    the whole lines at the very top of a cell (its pattern is ``^#\\s*\\| ?``).
    """
    lines = cell.splitlines()
    head = [*lines[:8], *[""] * (8 - len(lines[:8]))]
    messages = [
        f"line {number} is not {text!r}"
        for number, text in enumerate(_OPTION_LINES, start=1)
        if head[number - 1] != text
    ]
    captions = head[3:5]
    messages += [
        f"line {number} is not a caption entry"
        for number, line in enumerate(captions, start=4)
        if not _CAPTION_LINE.match(line)
    ]
    if all(_CAPTION_LINE.match(line) for line in captions) and (
        captions[0] != captions[1]
    ):
        messages.append("the two captions differ")
    has_alt = head[5] == "#| fig-alt:"
    if has_alt:
        alts = head[6:8]
        messages += [
            f"line {number} is not an alt entry"
            for number, line in enumerate(alts, start=7)
            if not _CAPTION_LINE.match(line)
        ]
        if all(_CAPTION_LINE.match(line) for line in alts) and alts[0] != alts[1]:
            messages.append("the two alt entries differ")
    rest = "\n".join(lines[8 if has_alt else 5 :])
    return messages + _comment_line_violations(rest, program)


def _comment_line_violations(rest: str, program: str) -> list[str]:
    """Return how the comment lines of a cell's ``rest`` depart from ``program``'s.

    Each comment line, whatever follows its ``#``, must be one of the
    program's, and the program's must all be there, in order.
    """
    actual = _comment_lines(rest)
    expected = _comment_lines(program)
    messages = [
        f"unexpected comment line: {line!r}" for line in actual if line not in expected
    ]
    messages += [
        f"missing comment line: {line!r}" for line in expected if line not in actual
    ]
    if not messages and actual != expected:
        messages.append("the comment lines are out of order")
    return messages


_CANONICAL_OPTIONS = (
    "#| code-fold: true\n"
    "#| renderings: [light, dark]\n"
    "#| fig-cap:\n"
    '#|   - "A caption."\n'
    '#|   - "A caption."\n'
)
_SMALL_PROGRAM = "# A note.\nx = 1\n"
_CANONICAL_CELL = _CANONICAL_OPTIONS + _SMALL_PROGRAM
_ALT_BLOCK = '#| fig-alt:\n#|   - "An alt."\n#|   - "An alt."\n'
_ALT_CELL = _CANONICAL_OPTIONS + _ALT_BLOCK + _SMALL_PROGRAM


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        pytest.param(_CANONICAL_CELL, [], id="canonical"),
        pytest.param(
            _CANONICAL_CELL.replace("#| fig-cap:", "#| classes: [d-none]\n#| fig-cap:"),
            [
                "line 3 is not '#| fig-cap:'",
                "line 4 is not a caption entry",
                "unexpected comment line: '#|   - \"A caption.\"'",
            ],
            id="extra_option",
        ),
        pytest.param(
            _CANONICAL_CELL + "#| eval: false\n",
            ["unexpected comment line: '#| eval: false'"],
            id="eval_false",
        ),
        pytest.param(
            _CANONICAL_CELL.replace(
                "#| fig-cap:", "#| renderings: [light, dark]\n#| fig-cap:"
            ),
            [
                "line 3 is not '#| fig-cap:'",
                "line 4 is not a caption entry",
                "unexpected comment line: '#|   - \"A caption.\"'",
            ],
            id="duplicate_renderings",
        ),
        pytest.param(
            _CANONICAL_CELL.replace('#|   - "A caption."\n', '#|   - "Another."\n', 1),
            ["the two captions differ"],
            id="captions_differ",
        ),
        pytest.param(
            _CANONICAL_CELL.replace('#|   - "A caption."\n', "", 1),
            [
                "line 5 is not a caption entry",
                "missing comment line: '# A note.'",
            ],
            id="one_caption",
        ),
        pytest.param(
            _CANONICAL_OPTIONS + "import json\n#| eval: false\n" + _SMALL_PROGRAM,
            ["unexpected comment line: '#| eval: false'"],
            id="option_after_code",
        ),
        pytest.param(
            "#| renderings: [light, dark]\n#| code-fold: true\n"
            + _CANONICAL_CELL.split("\n", 2)[2],
            [
                "line 1 is not '#| code-fold: true'",
                "line 2 is not '#| renderings: [light, dark]'",
            ],
            id="reordered",
        ),
        pytest.param(
            _CANONICAL_OPTIONS + "# | classes: [d-none]\n" + _SMALL_PROGRAM,
            ["unexpected comment line: '# | classes: [d-none]'"],
            id="spaced_marker",
        ),
        pytest.param(
            _CANONICAL_CELL + "# | classes: [d-none]",
            ["unexpected comment line: '# | classes: [d-none]'"],
            id="spaced_marker_at_end",
        ),
        pytest.param(
            _CANONICAL_CELL.replace(
                "#| code-fold: true\n", '#|   - "x"\n#| code-fold: true\n'
            ),
            [
                "line 1 is not '#| code-fold: true'",
                "line 2 is not '#| renderings: [light, dark]'",
                "line 3 is not '#| fig-cap:'",
                "line 4 is not a caption entry",
                "unexpected comment line: '#|   - \"A caption.\"'",
            ],
            id="caption_before_header",
        ),
        pytest.param(
            _CANONICAL_CELL + "# note\n",
            ["unexpected comment line: '# note'"],
            id="extra_plain_comment",
        ),
        pytest.param(
            _CANONICAL_CELL.replace("# A note.\n", ""),
            ["missing comment line: '# A note.'"],
            id="program_comment_removed",
        ),
        pytest.param(
            _CANONICAL_CELL.replace("x = 1", "x = 1  # a trailing note"),
            [],
            id="trailing_comment_is_not_a_comment_line",
        ),
        pytest.param(_ALT_CELL, [], id="alt"),
        pytest.param(
            _ALT_CELL.replace('#|   - "An alt."\n', '#|   - "Another."\n', 1),
            ["the two alt entries differ"],
            id="alt_entries_differ",
        ),
        pytest.param(
            _ALT_CELL.replace('#|   - "An alt."\n', "", 1),
            ["line 8 is not an alt entry", "missing comment line: '# A note.'"],
            id="one_alt_entry",
        ),
        pytest.param(
            _ALT_CELL.replace('#|   - "An alt."\n', ""),
            [
                "line 7 is not an alt entry",
                "line 8 is not an alt entry",
                "missing comment line: '# A note.'",
            ],
            id="no_alt_entry",
        ),
        pytest.param(
            "#| code-fold: true\n#| renderings: [light, dark]\n"
            + _ALT_BLOCK
            + _CANONICAL_OPTIONS.split("\n", 2)[2]
            + _SMALL_PROGRAM,
            [
                "line 3 is not '#| fig-cap:'",
                "unexpected comment line: '#| fig-cap:'",
                "unexpected comment line: '#|   - \"A caption.\"'",
                "unexpected comment line: '#|   - \"A caption.\"'",
            ],
            id="alt_before_caption",
        ),
    ],
)
def test_page_cell_violations(cell: str, expected: list[str]) -> None:
    assert _page_cell_violations(cell, _SMALL_PROGRAM) == expected


@pytest.mark.parametrize(
    "builder",
    [
        pytest.param(name, id=name.removesuffix("_figure"))
        for name in BUILDER_CELL_PROGRAMS
    ],
)
def test_builder_cell_is_exactly_its_pinned_program(builder: str) -> None:
    """Each cell draws committed data that the Reproducibility page names.

    So the whole cell is pinned, options included: any change to a cell is a
    deliberate change to this test. The program is compared by syntax tree, so
    spacing inside a statement does not matter and every statement, name,
    literal and argument does; the option block and every comment line are
    compared as text, by ``_page_cell_violations``. That check takes the five
    header lines and an optional ``fig-alt`` block after them: the density
    cell has one, whose text ``EXPECTED_ALT`` pins on the rendered page.
    """
    page, cell = _builder_cell(builder)
    program = BUILDER_CELL_PROGRAMS[builder]
    assert _page_cell_violations(cell, program) == []
    assert ast.dump(ast.parse(cell)) == ast.dump(ast.parse(program))

    literals = [
        node.value
        for node in ast.walk(ast.parse(program))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    assert len(literals) == 1
    resolved = (page.parent / literals[0]).resolve()
    assert resolved.is_file()
    assert resolved.is_relative_to((REPO / "assets").resolve())


def test_every_builder_cell_has_a_pinned_program() -> None:
    used: list[str] = []
    for page in PLOT_PAGES:
        for cell in _plot_cells(SITE / page):
            builders = _facade_builders(cell)
            if not builders:
                continue
            assert len(builders) == 1, f"{page}: a cell calls {builders}"
            assert builders[0] in BUILDER_CELL_PROGRAMS, f"{page}: {builders[0]}"
            used.append(builders[0])
    assert sorted(used) == sorted(BUILDER_CELL_PROGRAMS)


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
_INLINE = re.compile(r"(?<!`)`\{python\}[ \t]([^`\s](?:[^`\n]*[^`\s])?)`")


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


REAL_ALT = check_site_figures.EXPECTED_ALT
REAL_PROSE = check_site_figures.EXPECTED_PROSE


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

POPULATION_DEPARTURES = """\
The implementation departs from the
[August design](https://github.com/jbwhit/clocks/blob/main/docs/plans/2026-08-17-echolocation-population-reliability-design.md).
One figure and computed prose replace the six-row table. The overall estimate
omits the stratified-bootstrap interval, and the report omits secondary
metrics, Fisher diagnostics, and further figures. The runner has no
checkpoint, resume, or figure-rendering subcommand. For each case, the
result stores the posterior mean, the two errors, and the pass flags
alongside the case identifiers, band index, range, and mass. The manifest
holds the truth position and seeds. The files are
`assets/echolocation_population_{manifest,study}.json` in place of
`docs/reliability/echolocation_population_v1_{manifest,results}.json`.
The pass rule and both errors follow the preregistration. The position
error uses floating-point subtraction for the residuals, then a fixed
40-digit decimal calculation for the norm before conversion back to float.
The story's account of the study is on
[Gravitational Echolocation](../story/gravitational-echolocation.qmd), whose
direction-and-distance figure is drawn from each case's stored posterior mean
and the manifest's true position."""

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


def _demo_1d() -> Replay:
    return load_replay(ARCHIVES / "demo_1d.npz")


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


def _demo_density() -> Replay:
    return load_replay(ARCHIVES / "demo_density.npz")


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


def _demo_multi_mass() -> Replay:
    return load_replay(ARCHIVES / "demo_multi_mass.npz")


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


def _visible_paragraphs(path: Path) -> list[str]:
    """The reader-facing blocks of a guarded page, whitespace-folded, as the
    prose-number guard reads them (``_reader_prose``, ``_paragraphs``): the
    body prose, and each ``{python}`` cell's caption and alt entries.

    A binder that matches whole text must match text the reader sees, so
    this fails when the page leaves the guard's Markdown subset: an HTML
    comment, at a line start or inline, is outside it, and so is any other
    construct that could hide a block a binder would otherwise accept. A
    caption or alt entry is among the blocks though a reader may not see it;
    ``_body_paragraphs`` leaves those out.
    """
    return _blocks(_subset_source(path))


def _body_paragraphs(path: Path) -> list[str]:
    """The blocks of ``_visible_paragraphs`` that are body prose: the same
    reading of the page with every ``{python}`` cell emptied first, so no
    caption or alt entry is among them.

    Quarto renders no caption for a cell that draws no figure and never
    renders alt text as text (both measured with Quarto 1.11.9), and the
    guard allows either option on any cell. So a binder that needs the reader
    to see a paragraph looks for it here.
    """
    return _blocks(_CELL.sub(_emptied_cell, _subset_source(path)))


def _subset_source(path: Path) -> str:
    """A guarded page's text, which must keep to the guard's Markdown subset."""
    text = _guarded_source(path)
    found = _prose_number_violations(text, ())
    assert [message for message in found if message.startswith(_U)] == []
    return text


def _blocks(text: str) -> list[str]:
    paragraphs, _ = _paragraphs(_reader_prose(text))
    return [block.replace(_EXPRESSION_MARK, " ") for block in paragraphs]


def _emptied_cell(cell: re.Match[str]) -> str:
    """A ``{python}`` cell with nothing left to read; any other masked block
    as it stands."""
    return "\n\n" if cell.group(1) == "{python}" else cell.group(0)


_READ_WORD = re.compile(r"[^\W_]+")
# A URI or e-mail autolink, which Pandoc shows as its own text. Pandoc takes
# only schemes it knows for one (measured: ``<svg:rect>`` stays a tag), so
# only the web and mail schemes are read as one here.
_AUTOLINK = re.compile(
    r"<(?:https?://|mailto:)[^<>\s]*>|<[\w.+-]+@[\w-]+(?:\.[\w-]+)+>"
)
# Where Markdown may stop showing text, and where it may start again. After a
# label's ``]``: a destination ``(`` or a reference ``[``. After ``]``, ``)``
# or a backtick: attributes ``{``. Anywhere: an inline note ``^[``, a
# footnote mark ``[^``, and ``<`` before what may be an HTML tag or comment.
# Each closes with its own bracket. Group 1 is an autolink, never such a mark.
_READ_MARK = re.compile(
    rf"({_AUTOLINK.pattern})"
    r"|(?<=\])[(\[]|(?<=[\])`])\{|\^\[|\[\^|<(?=[A-Za-z/!?])"
    r"|[)\]}>]"
)
_READ_CLOSER = {"(": ")", "[": "]", "{": "}", "<": ">"}


def _read_items(text: str) -> list[tuple[str, str]]:
    """The block as a reader may meet it: its words in order, casefolded,
    each as ``("word", word)``, with ``("open", closer)`` where Markdown may
    stop showing text and ``("close", closer)`` at each bracket that may end
    such a stretch (``_READ_MARK``).

    The destination of a link of ``_LINK``'s form is never shown and goes
    first. An autolink is shown, and is words. Entities are decoded. Whatever
    else is not a letter or digit only separates words, so a capital,
    emphasis markers, a code span's backticks, punctuation, and any
    whitespace or a no-break space, all read the same.
    """
    text = _without_destinations(text)
    items: list[tuple[str, str]] = []
    at = 0
    for mark in _READ_MARK.finditer(text):
        items += [("word", word) for word in _read_words(text[at : mark.start()])]
        if mark.group(1):
            items += [("word", word) for word in _read_words(mark.group(1))]
        elif mark.group() in _READ_CLOSER.values():
            items.append(("close", mark.group()))
        else:
            items.append(("open", _READ_CLOSER[mark.group().strip("^")]))
        at = mark.end()
    return items + [("word", word) for word in _read_words(text[at:])]


def _read_words(text: str) -> list[str]:
    return _READ_WORD.findall(html.unescape(text).casefold())


def _read_starts(items: Sequence[tuple[str, str]], words: Sequence[str]) -> set[int]:
    """The items from which some reading of the block has ``words``, whole
    and in order.

    A reading shows everything, or leaves out any stretches that each run
    from an ``open`` to a later ``close`` of its bracket: where Pandoc ends a
    destination, a title, a reference, attributes, a note or a tag depends on
    quoting and escaping this does not parse, and whether it hides one at all
    depends on the rest of the page. So every bracket that could end the
    stretch is tried, and so is showing it.
    """
    # ``rest[d]``: words[d:] can be read from the item after the current one.
    rest = [False] * len(words) + [True]
    # ``past[closer][d]``: the same, from after some later ``close`` of it.
    past = {closer: [False] * (len(words) + 1) for closer in _READ_CLOSER.values()}
    starts: set[int] = set()
    for index in reversed(range(len(items))):
        kind, value = items[index]
        if kind == "word":
            rest = [value == word and rest[done + 1] for done, word in enumerate(words)]
            rest.append(True)
            if rest[0]:
                starts.add(index)
        elif kind == "close":
            past[value] = [a or b for a, b in zip(past[value], rest, strict=True)]
        else:
            rest = [a or b for a, b in zip(rest, past[value], strict=True)]
    return starts


def _read_count(blocks: Sequence[str], *phrases: str) -> int:
    """How many times any of ``phrases`` is read in ``blocks``: as whole
    words, in order, within one block (``_read_items``). So "nearly
    threefold" is no reading of "nearly three", and a plural is another
    phrase.

    A phrase is counted at every word from which some reading of the block
    has it (``_read_starts``): with a link's destination and title, a
    reference, attributes, a note or an HTML tag left out, as Markdown may
    leave it out, or shown. Which it is depends on quoting this does not
    parse and on the rest of the page, so the count is at least that of the
    page as rendered and can be higher: a second claim does not pass because
    one of its words is a link.

    A paraphrase is not counted, and neither is a word broken by markup or
    by a character no reader sees (emphasis inside a word, a soft hyphen):
    the first is the prose reviewer's to catch, emphasis inside a word is no
    honest mistake, and a soft hyphen or any other format character, which
    pasted text can carry, is reported on every line of a guarded page
    (``_control_problems``), so no binder reads a page that holds one.
    """
    wanted = [_read_words(_without_destinations(phrase)) for phrase in phrases]
    assert all(wanted), phrases
    count = 0
    for items in map(_read_items, blocks):
        starts: set[int] = set()
        for words in wanted:
            starts |= _read_starts(items, words)
        count += len(starts)
    return count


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

_PAGE_8 = SITE / "story/gravitational-echolocation.qmd"


def _population_manifest() -> dict:
    return load_manifest(REPO / "assets" / "echolocation_population_manifest.json")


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


# --- every plot of every page carries its alt text ---------------------------


@pytest.mark.parametrize("page", PLOT_PAGES)
def test_alt_manifest_is_each_pages_fig_alt(page: str) -> None:
    """Every plot cell of every page with a plot carries a fig-alt pair, and
    ``EXPECTED_ALT`` pins it."""
    alts = []
    for cell in _plot_cells(SITE / page):
        entries = _option_entries(cell, "fig-alt")
        assert len(entries) == 2 and entries[0], entries
        assert entries[0] == entries[1]
        alts.append(entries[0])
    assert alts, f"{page} has no plot cell"
    assert REAL_ALT[_manifest_page(page)] == tuple(alts)


def _assigned_literal(cell: str, name: str) -> object:
    """The literal value a cell's one top-level assignment to ``name`` binds."""
    (value,) = [
        node.value
        for node in ast.parse(cell).body
        if isinstance(node, ast.Assign)
        and [ast.unparse(target) for target in node.targets] == [name]
    ]
    return ast.literal_eval(value)


def test_page_1_alt_labels_are_the_cells_masses() -> None:
    """Only this catches page 1's ``masses`` tuple and the curve labels its alt
    text names drifting apart: each is pinned on its own, the tuple in
    ``_PAGE_1_CURVES`` and the alt in ``EXPECTED_ALT``. The labels are built
    the way the cell annotates each curve, ``f"M = {mass}"``."""
    (cell,) = _plot_cells(SITE / "story/clocks-as-gravimeters.qmd")
    masses = _assigned_literal(cell, "masses")
    assert isinstance(masses, tuple) and masses
    labels = _listing([f"M = {mass}" for mass in masses])
    expected = (
        f"{COUNT[len(masses)].capitalize()} curves, one per mass, labeled {labels},"
    )
    for alt in _option_entries(cell, "fig-alt"):
        assert expected in alt, alt


# --- private builders: the height a cell's figure is drawn at ---------------

_PRIVATE_CELL = (
    "#| renderings: [light, dark]\n"
    "for theme in THEMES:\n"
    "    with style(theme) as colors:\n"
    "        fig = f_figure(replay, colors)\n"
    "        show(fig)\n"
)


def test_cell_height_resolves_private_builders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "PRIVATE_FIGURE_HEIGHTS", {"f_figure": 300})
    assert _cell_height(_PRIVATE_CELL) == 300
    monkeypatch.setattr(module, "PRIVATE_FIGURE_HEIGHTS", {})
    assert _cell_height(_PRIVATE_CELL) == 420


def _private_builder(name: str):
    """Return the builder *name* from the first private module that defines it."""
    for module_name in PRIVATE_FIGURE_MODULES:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name != module_name:
                raise
            continue
        if hasattr(module, name):
            return getattr(module, name)
    raise AssertionError(f"no module of {PRIVATE_FIGURE_MODULES} defines {name}")


def test_a_private_builder_that_no_module_defines_is_reported() -> None:
    with pytest.raises(AssertionError, match="defines no_such_figure"):
        _private_builder("no_such_figure")


@pytest.mark.parametrize("name", sorted(PRIVATE_FIGURE_HEIGHTS))
def test_private_figure_heights_are_the_drawn_ones(name: str) -> None:
    drawn_on = PRIVATE_FIGURE_INPUTS[name]()
    with style("light") as colors:
        fig = _private_builder(name)(drawn_on, colors)
    try:
        assert round(fig.get_figheight() * 100) == PRIVATE_FIGURE_HEIGHTS[name]
        assert round(fig.get_figwidth() * 100) == 750
    finally:
        plt.close(fig)


# --- the fence-aware cell scan -----------------------------------------------

_NESTED = "Shown, not run:\n\n````markdown\n```{python}\nx = 1\n```\n````\n"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "a\n```{python}\nx = 1\n```\nb\n",
            [Fence("{python}", "x = 1\n", 2, 23)],
            id="one_cell",
        ),
        pytest.param(
            _NESTED,
            [Fence("markdown", "```{python}\nx = 1\n```\n", 17, 56)],
            id="nested_in_a_longer_fence",
        ),
        pytest.param(
            "~~~\n```{python}\nx = 1\n```\n",
            [Fence("", "```{python}\nx = 1\n```\n", 0, 26)],
            id="tilde_fence_is_not_closed_by_backticks",
        ),
        pytest.param(
            "```\nx\n``\n``` y\n````\n",
            [Fence("", "x\n``\n``` y\n", 0, 19)],
            id="closes_only_on_an_equal_or_longer_bare_fence",
        ),
        pytest.param(
            "```{python}\nx = 1\n```  \n",
            [Fence("{python}", "x = 1\n", 0, 23)],
            id="trailing_whitespace_after_the_closing_fence",
        ),
        pytest.param(
            "``` a`b\nx\n```\n",
            [Fence("", "", 10, 14)],
            id="backtick_info_with_a_backtick_does_not_open",
        ),
        pytest.param(
            "    ```\nx\n```\ny\n```\n",
            [Fence("", "y\n", 10, 19)],
            id="four_spaces_of_indent_do_not_open",
        ),
        pytest.param(
            "   ```\nx\n  ```\n",
            [Fence("", "x\n", 0, 14)],
            id="up_to_three_spaces_of_indent",
        ),
        pytest.param(
            "  ```{python}\n  x = 1\n  ```\n",
            [Fence("{python}", "x = 1\n", 0, 27)],
            id="an_indented_opener_strips_its_indent_from_the_body",
        ),
        pytest.param(
            "  ```\n y\n    z\n```\n",
            [Fence("", "y\n  z\n", 0, 18)],
            id="at_most_the_openers_indent_is_stripped",
        ),
        pytest.param("> ```\n> x\n> ```\n", [], id="a_quoted_fence_is_not_top_level"),
    ],
)
def test_fenced_blocks_follow_commonmark(text: str, expected: list[Fence]) -> None:
    assert _fenced_blocks(text) == expected


def test_an_indented_cell_parses() -> None:
    (block,) = _python_blocks("  ```{python}\n  if True:\n      x = 1\n  ```\n")
    assert ast.dump(ast.parse(block.body)) == ast.dump(ast.parse("if True:\n x = 1"))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "> ```markdown\n> a\n> ```\n",
            [Fence("markdown", "a\n", 0, 23)],
            id="quoted",
        ),
        pytest.param(
            "> ```\n> a\nb `{python} f(x)`\n",
            [Fence("", "a\n", 0, 9)],
            id="ends_with_its_quote",
        ),
        pytest.param(
            "> ```\n> > ```\n> b\n> ```\n",
            [Fence("", "> ```\nb\n", 0, 23)],
            id="a_deeper_quote_line_is_content",
        ),
        pytest.param(
            "> > ~~~\n> > a\n> b\n",
            [Fence("", "a\n", 0, 13)],
            id="nested_quotes",
        ),
        pytest.param(
            ">\t```markdown\n>\ta\n>\t```\n",
            [Fence("markdown", "a\n", 0, 23)],
            id="a_tab_after_the_marker",
        ),
        pytest.param(
            "> \t```\n> \ta\n> \t```\n",
            [Fence("", "a\n", 0, 18)],
            id="a_space_and_a_tab_after_the_marker",
        ),
        pytest.param(
            ">\t>\t```\n>\t>\ta\n>\t>\t```\n",
            [Fence("", "a\n", 0, 21)],
            id="a_tab_between_two_markers",
        ),
        pytest.param(">\t\t```\n>\t\ta\n", [], id="a_tab_too_many_is_indented_code"),
        pytest.param("```\n> ```\n```\n", [], id="a_top_level_fence_is_not_quoted"),
    ],
)
def test_quoted_fences(text: str, expected: list[Fence]) -> None:
    assert _quoted_fences(text) == expected


def test_a_cell_shown_inside_a_longer_fence_is_not_a_cell(tmp_path: Path) -> None:
    page = tmp_path / "page.qmd"
    page.write_text("```{python}\ny = 2\n```\n\n" + _NESTED, encoding="utf-8")
    assert _python_cells(page) == ["y = 2\n"]
    assert _python_blocks(_NESTED) == []


def test_the_two_masks_blank_different_fences() -> None:
    text = "```{python}\nx = 1\n```\n```sh\nuv run x\n```\n"
    assert _masked_cells(text) == " " * 11 + "\n     \n   \n```sh\nuv run x\n```\n"
    assert _masked_fences(text) == re.sub(r"[^\n]", " ", text)


# --- rewritten pages: every cell and inline expression is pinned -------------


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

_PAGE_5_SPREADING = """\
import matplotlib.pyplot as plt
import numpy as np
from clocks import ClockArray, MassConfig, clock_rates, clock_rates_density_gaussian
from clocks.viz import THEMES, show, style

xs = np.linspace(-8, 8, 200).reshape(-1, 1)
dense = ClockArray(positions=xs, track_offset=1.0)
total_mass = 0.02

point = MassConfig(positions=np.array([[1.5]]), masses=np.array([total_mass]))
point_rates = clock_rates(point, dense)
sigmas = (0.5, 2.0)
gaussian_rates = []
for sigma in sigmas:
    amplitude = total_mass / (sigma * np.sqrt(2 * np.pi))
    gaussian_rates.append(clock_rates_density_gaussian(
        np.array([1.5, sigma, amplitude]), dense
    ))

for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        ax.plot(xs[:, 0], point_rates, color=colors.ink)
        lowest = np.argmin(point_rates)
        ax.annotate(
            "point mass",
            xy=(xs[lowest, 0], point_rates[lowest]),
            xytext=(12, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            color=colors.ink,
        )
        for sigma, rates, color, line in zip(
            sigmas, gaussian_rates, (colors.ordered[0], colors.ordered[2]), ("-", "-.")
        ):
            ax.plot(
                xs[:, 0],
                rates,
                label=f"Gaussian, σ = {sigma}",
                color=color,
                linestyle=line,
            )
        ax.set_xlabel("clock position")
        ax.set_ylabel("tick rate")
        ax.legend()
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


def _page_8_sentences() -> list[str]:
    """Page 8's seventeen sentences on the committed studies, in page order."""
    population = _load_population_release()
    manifest = _population_manifest()
    study = load_study(REPO / "assets" / "echolocation_range_study.json")
    diagnostic = _load_uncertainty_diagnostic()
    return [
        band_passes_sentence(population),
        direction_sentence(population),
        distance_sentence(population),
        saturation_sentence(population),
        range_spread_sentence(study),
        paired_spread_sentence(study),
        coverage_summary_sentence(diagnostic),
        coverage_mass_split_sentence(diagnostic, manifest),
        range_mass_sentence(study),
        population_mass_sentence(population, manifest),
        reach_verdict_sentence(population),
        uncertainty_verdict_sentence(study, diagnostic),
        assumptions_sentence(),
        earth_sentence(),
        sun_sentence(),
        jupiter_sentence(),
        horizon_sentence(),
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


# --- numbers in prose, pages 5-8: one binder per number ----------------------


class BoundBy(NamedTuple):
    """A dedicated test, named by its function, that pins the literal's passage."""

    test: str


class External(NamedTuple):
    """A cited real-world fact; the URL must be a link in the anchor's paragraph."""

    url: str


class Model(enum.Enum):
    """The model restated in math, such as ``$1/R^2$``: allowed only in ``$…$``."""

    MODEL = "model"


MODEL = Model.MODEL


class ProseNumber(NamedTuple):
    """One number in a page's reader-facing prose and what binds it.

    ``anchor`` is text found in exactly one paragraph of the prose the guard
    reads; ``literal`` is the exact span the row claims there.
    """

    anchor: str
    literal: str
    source: Callable[[], str] | BoundBy | External | Model


# Pages 5-8, the guarded pages: each has its table below, and none is skipped.
PROSE_NUMBER_PAGES = (
    pytest.param("story/point-or-blob.qmd"),
    pytest.param("story/two-hidden-masses.qmd"),
    pytest.param("story/how-many-masses.qmd"),
    pytest.param("story/gravitational-echolocation.qmd"),
)
# The cited millimeter measurement on page 8.
BOTHWELL_DOI = "https://doi.org/10.1038/s41586-021-04349-7"
# Page 8's bound numbers split by where they live: body paragraphs vs distinct
# figure captions and alt entries.
_PAGE_8_BODY_PROSE_NUMBERS: tuple[ProseNumber, ...] = (
    ProseNumber("in a neat", "3×3×3", BoundBy("test_page_8_head_is_the_lattice")),
    ProseNumber("An exterior mass is a harder target", "$1/R^2$", MODEL),
    ProseNumber("An exterior mass is a harder target", "$M/R^2$", MODEL),
    ProseNumber("An exterior mass is a harder target", "$1/R^3$", MODEL),
    ProseNumber(
        "Because the range study tests a single mass",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "Because the range study tests a single mass",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "The study draws masses from a narrower, lighter population",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "The study draws masses from a narrower, lighter population",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "The surrogate poses a coherent inverse problem",
        "$|2\\Phi|\\le0.1$",
        lambda: f"$|2\\Phi|\\le{WEAK_FIELD_LIMIT}$",
    ),
    ProseNumber("nothing stops us from asking", "$G = c = 1$", MODEL),
    ProseNumber(
        "A laboratory has resolved",
        "−9.8(2.3) × 10⁻²⁰",
        External(BOTHWELL_DOI),
    ),
    ProseNumber("A laboratory has resolved", "2022", External(BOTHWELL_DOI)),
    ProseNumber("is further out of reach", "$1/R^2$", MODEL),
)
_PAGE_8_OPTION_PROSE_NUMBERS: tuple[ProseNumber, ...] = (
    ProseNumber(
        "The differential signal an exterior mass of",
        "0.080",
        lambda: f"{ECHO_M_TRUE:.3f}",
    ),
    ProseNumber(
        "The differential signal an exterior mass of",
        "26",
        lambda: str(len(build_head_lattice().positions) - 1),
    ),
    ProseNumber(
        "The differential signal an exterior mass of",
        "0.001",
        lambda: f"{ECHO_NOISE_STD:g}",
    ),
    ProseNumber(
        "Line chart on a logarithmic vertical axis of the largest absolute component",
        "26",
        lambda: str(len(build_head_lattice().positions) - 1),
    ),
    ProseNumber(
        "Line chart on a logarithmic vertical axis of the largest absolute component",
        "0.080",
        lambda: f"{ECHO_M_TRUE:.3f}",
    ),
    ProseNumber(
        "Line chart on a logarithmic vertical axis of the largest absolute component",
        "0.001",
        lambda: f"{ECHO_NOISE_STD:g}",
    ),
    ProseNumber(
        "Share of the population study's cases in each range band",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "Share of the population study's cases in each range band",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "Share of the population study's cases in each range band",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "Dot plot across six range bands on a logarithmic axis in head circumradii",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
    ProseNumber(
        "Dot plot across six range bands on a logarithmic axis in head circumradii",
        "95%",
        lambda: f"{COVERAGE_LEVEL:.0%}",
    ),
)
# Page -> the rows binding the numbers its prose states, in any order; rows on
# one paragraph claim their literals' occurrences in row order.
PROSE_NUMBERS: dict[str, tuple[ProseNumber, ...]] = {
    # The density caption, kept from before: its cloud size is pinned by a
    # dedicated test, its band width read from the builder's percentiles; the
    # spreading caption's total mass is pinned to its cell's literal.
    "story/point-or-blob.qmd": (
        ProseNumber(
            "The density demo, one simulated run.",
            "500",
            BoundBy("test_the_cloud_size_in_the_prose_is_the_archives"),
        ),
        ProseNumber(
            "The density demo, one simulated run.",
            "68%",
            lambda: f"{PROFILE_BAND[1] - PROFILE_BAND[0]}%",
        ),
        ProseNumber(
            "A point mass vs Gaussian profiles",
            "0.02",
            BoundBy("test_spreading_caption_mass_is_the_cells"),
        ),
    ),
    # The superposition figure's offset and its widest clock, each pinned with
    # the words around it by the test that reruns the cell.
    "story/two-hidden-masses.qmd": (
        ProseNumber(
            "so the combined mass stays inside",
            "2.0",
            BoundBy("test_superposition_text_is_the_cells_numbers"),
        ),
        ProseNumber(
            "nearly three noise standard deviations",
            "x = 0",
            BoundBy("test_superposition_text_is_the_cells_numbers"),
        ),
    ),
    # The one-mass case's truth, read from its scenario as the page writes it;
    # the geometry note's two numbers and the plot cells' copy counts, each
    # pinned with the words around it by a dedicated test.
    "story/how-many-masses.qmd": (
        ProseNumber(
            "Start with a case whose answer key is simple",
            "$x = 1.5$",
            lambda: f"$x = {float(one_mass_case().truth.positions[0, 0])}$",
        ),
        ProseNumber(
            "Start with a case whose answer key is simple",
            "$M = 0.05$",
            lambda: f"$M = {float(one_mass_case().truth.masses[0])}$",
        ),
        ProseNumber(
            "One geometric note",
            "$x = 3.0$",
            BoundBy("test_page_7_geometry_note_is_the_scenarios"),
        ),
        ProseNumber(
            "One geometric note",
            "$1.0$",
            BoundBy("test_page_7_geometry_note_is_the_scenarios"),
        ),
        *(
            ProseNumber(
                anchor,
                literal,
                BoundBy("test_page_7_copy_counts_follow_the_study_constants"),
            )
            for anchor, literals in (
                ("One mass: the estimated probability", ("30", "2,000", "K=1")),
                ("Strip chart for the one-mass case", ("30", "2,000")),
                ("Two masses: the estimated probability", ("30", "2,000", "K=2")),
                ("Strip chart for the two-mass case", ("30", "2,000")),
            )
            for literal in literals
        ),
    ),
    # The head's grid, pinned to the lattice by a dedicated test; the model's
    # scalings and units restated in math; the weak-field limit read from the
    # physics; the nominal coverage level, signal mass, contrast count and noise
    # s.d. read from the library; and the cited measurement and its year, linked
    # in their paragraph. The coda's numbers are generated, and the lead-in's
    # are words pinned by its test.
    "story/gravitational-echolocation.qmd": (
        *_PAGE_8_BODY_PROSE_NUMBERS,
        *_PAGE_8_OPTION_PROSE_NUMBERS,
    ),
}

# Front matter: a leading ``---`` block whose every line is a YAML key, or is
# indented under one (a list item, a continuation). A block holding anything
# else is no front matter to the guard and is read as prose.
_FRONT_MATTER = re.compile(r"\A---\n(?:(?:[A-Za-z_][\w-]*:(?: .*)?| +\S.*)\n)+---\n")
# The one fenced block the guard masks: exactly three backticks and
# ``{python}`` or ``{=html}`` at column 0, closed by exactly three backticks at
# column 0, with LF line endings and no run of three backticks in between.
# Group 1 is the info string and group 2 the body.
_CELL = re.compile(
    r"^```(\{python\}|\{=html\})\n((?:(?!.*```).*\n)*)```$", re.MULTILINE
)
# A cell option line, as Quarto reads one: ``#``, any whitespace, then ``|``.
# Quarto's pattern is JavaScript's ``\s``, which also matches U+FEFF; Python's
# ``\s`` matches every other character JavaScript's does.
_OPTION_LINE = re.compile(r"#[\s\ufeff]*\|")
# A cell option naming a caption or alt text; its one supported form is the
# key alone on its line, then entries of ``_STRICT_ENTRY``.
_CAPTION_KEY = re.compile(r"(?<![\w-])(?:fig-cap|fig-alt|tbl-cap|fig-subcap)(?![\w-])")
# The two other option lines the story pages use, each exactly: no other
# value has a reason to be on a guarded page.
_PLAIN_OPTION = re.compile(r"#\| (?:code-fold: true|renderings: \[light, dark\])")
_OPTION_KEY = re.compile(r"#\| [A-Za-z][\w-]*:")
_STRICT_ENTRY = re.compile(r'#\|   - "([^"]*)"')
# Quarto's one-line inline expression: a single backtick, ``{python}``, one
# space or tab, a nonempty expression on that line with no whitespace at
# either end, a backtick; Quarto leaves a padded or empty one on the page.
# Each such code span is marked before a block's whitespace is folded
# (``_EXPRESSION_MARK`` takes the place of the space or tab), so that a span
# folding joins across a line break never reads as one; ``_expressions``
# reads only marked spans.
_ONE_LINE_EXPRESSION = re.compile(r"`\{python\}[ \t][^`\s](?:[^`\n]*[^`\s])?`")
_EXPRESSION_MARK = "\x00"
_MARKED_EXPRESSION = re.compile(rf"`\{{python\}}{_EXPRESSION_MARK}[^`]*`")
# The characters that open Markdown the guard does not read: outside code,
# math and a link's own brackets and destination, none may appear. They are
# the backtick and ``$`` of a span left open, a bracket (a footnote, a
# reference link, a span, a citation), a backslash (an escape, raw TeX),
# ``<`` (raw HTML, a comment, an autolink), a brace (attributes, a shortcode),
# ``@`` (a cross-reference, which renders a number the page does not hold),
# and ``~`` and ``^`` (a subscript or superscript, which takes a bracket,
# backtick or ``$`` inside it away from the span it would have opened).
_MARKUP_CHARACTERS = r"`$\[\]\\<{}@~^"
_MARKUP = re.compile(f"[{_MARKUP_CHARACTERS}]")
# The line starts of the supported subset, each at column 0. Running text
# starts with a letter, a digit, an opening quote, bracket or parenthesis, a
# dash, emphasis, code or math, and not with what Pandoc reads as a list
# marker: a number, a letter, a roman numeral or ``#``, before ``.`` or ``)``
# (an example list's ``(@)`` holds a markup character).
_LIST_MARKER = r"\(?(?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+|#)[.)](?:[ \t]|$)"
_TEXT_START = rf"(?!{_LIST_MARKER})(?:[^\W_]|[*_]{{1,3}}[^\s*_]|[\"'“‘(\[$`—])"
_TEXT_LINE = re.compile(_TEXT_START)
_HEADING_LINE = re.compile(r"#{1,6} \S")
# A title, in front matter or on a callout: plain text. These are the two
# strings a page hands to a parse that can make markup of them. Pandoc reads a
# front matter title as Markdown and passes its raw HTML through, so a
# ``<style>`` element there is a stylesheet. Quarto parses a callout's
# ``title`` attribute as Markdown after Pandoc has decoded its entities, so
# ``&lt;style&gt;`` there is one too; it also drops a list marker from that
# title, and reads no div at all when the title starts with a space. (Each was
# measured with Quarto 1.11.9.) So a title is words of ASCII letters, digits
# and ``,?!'-``, one space apart, the first starting with a letter or digit:
# no ``<``, ``>``, ``&``, ``*``, ``_``, bracket, brace, backtick, backslash,
# double quote, ``$``, ``~``, ``^``, colon or period, and so no tag, entity,
# emphasis, span, shortcode, list marker or YAML escape. The story pages'
# titles held only letters, spaces and ``?`` when this was written.
_PLAIN_WORD = "[A-Za-z0-9,?!'-]"
_PLAIN_TEXT = rf"[A-Za-z0-9]{_PLAIN_WORD}*(?: {_PLAIN_WORD}+)*"
# A fenced div's fence: only the forms the story pages use, each exactly.
# A closer is a bare ``:::``; an opener is a note callout with a plain-text
# title (``_PLAIN_TEXT``), which the digit scan reads as prose, or a clip
# description's id alone. Any other class, attribute, word class or colon
# count is reported, since a div can hide what it holds (``style``,
# ``.hidden``, ``.content-hidden``, ``.content-visible``, ``when-format``, a
# collapsed callout).
_DIV_FENCE_LINE = re.compile(
    rf':::(?: \{{(?:\.callout-note title="{_PLAIN_TEXT}"'
    r"|#demo-[a-z0-9]+(?:-[a-z0-9]+)*-text)\})?$"
)
_BULLET_ITEM = re.compile(f"- (?={_TEXT_START})")
_ITEM_CONTINUATION = re.compile(f"  (?={_TEXT_START})")
_BACKTICKS = re.compile(r"`+")
# A link: a label that holds no bracket and does not start with a space,
# then ``](destination)`` (group 1), the destination (group 2) made of URL
# characters with at most one level of parentheses. A title or ``<…>`` can
# make Pandoc read no link, or one that swallows the text after it, an empty
# label renders nothing to click, and Pandoc decodes ``&…;`` in a
# destination, so none of those is a link here; nor is an image's ``![``.
_URL = r"[\w#%+,./:;=?-]"
_LINK = re.compile(rf"(?<!!)\[[^\[\]\s][^\[\]]*(\]\(((?:{_URL}|\({_URL}*\))*)\))")
# Pandoc's inline math: the opening ``$`` has a non-space after it, the
# closing one a non-space before it and no digit after it, so ``$5 and $6`` is
# text; display math is ``$$…$$``.
_MATH = re.compile(r"\$\$.+?\$\$|\$(?=[^\s$])[^$]*?(?<=[^\s\\])\$(?!\d)")
_CLIP_DESCRIPTION_IDS = frozenset(_description_id(clip) for clip in CLIP_HEIGHTS)
# The body of every canonical clip embed (``_embed_block``) on any page: the
# only ``{=html}`` blocks the guard masks without a report, since any other raw
# block could open an element (``<div hidden>``) that hides the Markdown after
# it from the reader but not from the guard.
_EMBED_BODIES = frozenset(
    _embed_block(embed, page).split("\n", 1)[1].removesuffix("```\n")
    for page, embeds in REPLAY_EMBEDS.items()
    for embed in embeds
)


def _prose_number_violations(text: str, rows: Sequence[ProseNumber]) -> list[str]:
    """Return how a page's prose departs from one binder per number.

    Order matters, and is: mask what is not checked here (``_reader_prose``);
    split into blocks, reporting each line outside the supported forms
    (``_paragraphs``), each block's inline markup outside them
    (``_inline_problems``), each cell's options outside theirs
    (``_cell_problems``), each control or format character
    (``_control_problems``) and
    each shortcode (``_shortcode_problems``);
    blank each inline expression's generated output;
    check each ``External`` URL against the link destinations of its anchor's
    block; only then strip link destinations, so a DOI's digits are not prose
    but its label's are; let each row claim its span; report every digit no
    row claimed. Inline code is neither a link nor math, but its digits are
    scanned. Every row's source is checked by ``_source_violations``.
    """
    prose = _reader_prose(text)
    paragraphs, messages = _paragraphs(prose)
    messages = (
        _control_problems(text)
        + _shortcode_problems(text)
        + _front_matter_problems(text)
        + _cell_problems(text)
        + _numeral_problems(prose)
        + messages
    )
    messages += [found for block in paragraphs for found in _inline_problems(block)]
    paragraphs = [
        _blanked(block, _expressions(block)).replace(_EXPRESSION_MARK, " ")
        for block in paragraphs
    ]
    visible = [_without_destinations(paragraph) for paragraph in paragraphs]
    claimed: list[list[tuple[int, int]]] = [[] for _ in visible]
    for row in rows:
        messages += _source_violations(row)
        where = [index for index, prose in enumerate(visible) if row.anchor in prose]
        if len(where) != 1:
            count = len(where) or "no"
            messages.append(f"anchor {row.anchor!r}: in {count} paragraphs")
            continue
        (index,) = where
        if isinstance(row.source, External):
            destinations = [link.group(2) for link in _LINK.finditer(paragraphs[index])]
            if row.source.url not in destinations:
                messages.append(
                    f"{row.literal!r}: no link to {row.source.url} in its paragraph"
                )
        messages += _claim(visible[index], row, claimed[index])
    for number, (prose, spans) in enumerate(zip(visible, claimed, strict=True), 1):
        messages += [
            f"paragraph {number}: unclaimed {match.group()!r} in "
            f"{_word_at(prose, match.start())!r}"
            for match in STRAY.finditer(prose)
            if not any(start <= match.start() < end for start, end in spans)
        ]
    return messages


def _reader_prose(text: str) -> str:
    """The page with everything this guard does not read removed.

    Front matter goes (``_FRONT_MATTER``), and every fenced block of the
    ``_CELL`` form: an ``{=html}`` block whole (clip embeds are such blocks),
    a ``{python}`` cell down to its distinct ``fig-cap`` and ``fig-alt``
    entries, each a paragraph of its own. Clip descriptions go (they have the
    whole-description rule): the description div of each clip that a masked
    ``{=html}`` block names. Inline expressions stay: ``_inline_problems``
    reads them in their blocks, and they are blanked after it.
    """
    text = _FRONT_MATTER.sub("", text)
    embedded = {
        div_id
        for div_id in _CLIP_DESCRIPTION_IDS
        for cell in _CELL.finditer(text)
        if cell.group(1) == "{=html}"
        and f'aria-describedby="{div_id}"' in cell.group(2)
    }
    return _without_clip_descriptions(_CELL.sub(_cell_prose, text), embedded)


def _cell_prose(cell: re.Match[str]) -> str:
    """What a masked block leaves to read: a ``{python}`` cell's distinct
    caption and alt entries, each between blank lines; else a blank line."""
    if cell.group(1) != "{python}":
        return "\n"
    entries = [
        entry
        for option in ("fig-cap", "fig-alt")
        for entry in dict.fromkeys(_option_entries(cell.group(2), option))
    ]
    return "\n\n" + "\n\n".join(entries) + "\n\n"


def _cell_problems(text: str) -> list[str]:
    """Report each ``{python}`` cell's options outside the forms pages 5-8 use.

    An option line is any line Quarto reads as one (``_OPTION_LINE``), so
    ``# | fig-cap:`` counts. A line naming ``fig-cap``, ``fig-alt``,
    ``tbl-cap`` or ``fig-subcap`` must be ``#| fig-cap:`` or ``#| fig-alt:``
    alone, and each option line under it, up to the next option, an entry of
    ``_STRICT_ENTRY``: Quarto reads many other YAML forms, and
    ``_option_entries`` reads none of them. Every other option line must be
    exactly ``#| code-fold: true`` or ``#| renderings: [light, dark]``
    (``_PLAIN_OPTION``): any other value, any other key (``code-summary`` and
    ``lst-cap`` render text), a quoted key (YAML decodes ``"fig-\\x63ap"``)
    or another prefix is reported. An
    entry may hold no backslash, since YAML decodes ``\\t`` or ``\\xbd``
    before Pandoc reads the caption; no ``{python}``, which Quarto does not
    run in a caption, and no ``:::``, which the guard would read as a div
    fence; and an alt entry no ``_MARKUP`` character, since Quarto writes alt
    text out as it stands, so a link or a formula there is plain text.
    """
    problems: list[str] = []
    for cell in _CELL.finditer(_FRONT_MATTER.sub("", text)):
        if cell.group(1) == "{=html}" and cell.group(2) not in _EMBED_BODIES:
            first = cell.group(2).split("\n", 1)[0]
            problems.append(_unsupported(_RAW_BLOCK, first))
        key = ""
        for line in cell.group(2).splitlines() if cell.group(1) == "{python}" else ():
            if not _OPTION_LINE.match(line):
                key = ""
            elif _CAPTION_KEY.search(line):
                key = line if line in ("#| fig-cap:", "#| fig-alt:") else ""
                if not key:
                    what = "caption option outside the list form"
                    problems.append(_unsupported(what, line))
            elif _PLAIN_OPTION.fullmatch(line):
                key = ""
            elif key and not _OPTION_KEY.match(line):
                problems += _entry_problems(line, key)
            else:
                key = ""
                problems.append(_unsupported(_OTHER_OPTION, line))
    return problems


_OTHER_OPTION = (
    "cell option other than code-fold: true, renderings: [light, dark], "
    "fig-cap and fig-alt"
)
_RAW_BLOCK = "raw HTML block other than a canonical clip embed"


def _entry_problems(line: str, key: str) -> list[str]:
    """Report how one line under a caption option departs from its form."""
    entry = _STRICT_ENTRY.fullmatch(line)
    if entry is None:
        return [_unsupported("caption entry outside the quoted form", line)]
    if "\\" in entry.group(1):
        return [_unsupported("backslash in a caption entry", line)]
    if "{python}" in entry.group(1) or ":::" in entry.group(1):
        return [_unsupported("inline expression or div fence in a caption", line)]
    if key == "#| fig-alt:" and _MARKUP.search(entry.group(1)):
        return [_unsupported("markup in alt text", entry.group(1))]
    return []


def _without_clip_descriptions(text: str, embedded: set[str]) -> str:
    """The text without the description div of each clip a video on the page
    names (``embedded``); a description div with no embed is read as prose,
    since nothing else checks it."""
    kept: list[str] = []
    inside = False
    for line in text.split("\n"):
        opening = _DIV_OPEN.match(line)
        if not inside and opening and opening.group(1) in embedded:
            inside = True
        elif inside and _DIV_CLOSE.match(line):
            inside = False
        elif not inside:
            kept.append(line)
            continue
        kept.append("")
    return "\n".join(kept)


def _unsupported(construct: str, text: str) -> str:
    shown = text.replace(_EXPRESSION_MARK, " ").strip()
    return f"unsupported Markdown: {construct}; rewrite {shown!r}"


# The front matter lines the story pages use: a plain-text title
# (``_PLAIN_TEXT``), and redirect aliases, each a lowercase slug. Any other
# key could restyle or hide the page (``css``, ``include-in-header``,
# ``format``) behind the guard's back, and so could markup in the title.
_FRONT_MATTER_LINE = re.compile(
    rf'title: "{_PLAIN_TEXT}"|aliases:|  - [a-z0-9]+(?:-[a-z0-9]+)*\.html'
)


def _front_matter_problems(text: str) -> list[str]:
    """Report each front matter line other than a plain-text title or an
    alias."""
    found = _FRONT_MATTER.match(text)
    if found is None:
        return []
    lines = found.group(0).split("\n")[1:-2]
    return [
        _unsupported("front matter other than a plain-text title and aliases", line)
        for line in lines
        if not _FRONT_MATTER_LINE.fullmatch(line)
    ]


def _shortcode_problems(text: str) -> list[str]:
    """Report each line holding a shortcode's ``{{<``, wherever it is.

    Outside code and math the braces are reported already; inside them they
    were not, and Quarto expands a shortcode there too. Measured with Quarto
    1.11.9: `` `{{< version >}}` `` renders ``1.11.9`` in running text and in
    a caption, ``$v = {{< version >}}$`` renders it in a formula, and
    `` `{{< meta title >}}` `` renders the front matter title. The page would
    then show text, digits included, that its source does not hold.
    """
    return [
        _unsupported("shortcode", line) for line in text.split("\n") if "{{<" in line
    ]


# Unicode categories no line of a guarded page may hold, the tab aside: Cc,
# the control characters, and Cf, the format characters.
_CONTROL_CATEGORIES = frozenset({"Cc", "Cf"})


def _control_problems(text: str) -> list[str]:
    """Report each line holding a control character other than the tab, or a
    format character.

    A carriage return is a line break to Pandoc that no pattern here sees as
    one (a CRLF fence, a ``1.\\r`` list marker, a ``:::\\r`` closer), and NUL
    is ``_EXPRESSION_MARK``; no page needs either. A format character
    (category ``Cf``: the soft hyphen U+00AD, the zero-width space, non-joiner
    and joiner U+200B to U+200D, the word joiner U+2060, the byte order mark
    U+FEFF, the direction marks) shows a reader nothing and yet splits a
    word for ``_read_count``, so a phrase pasted with one inside a word would
    be read by the visitor and counted by no binder; no page needs one
    either.
    """
    return [
        _unsupported("carriage return or other control or format character", line)
        for line in text.split("\n")
        if any(
            unicodedata.category(char) in _CONTROL_CATEGORIES and char != "\t"
            for char in line
        )
    ]


def _numeral_problems(prose: str) -> list[str]:
    """Report each line that, entities decoded, holds a numeral ``STRAY``
    misses: it renders a digit the scan cannot see."""
    return [
        _unsupported("numeral outside 0-9 and the super- and subscripts", line)
        for line in prose.split("\n")
        if any(
            char.isnumeric() and STRAY.match(char) is None
            for char in html.unescape(line)
        )
    ]


def _paragraphs(text: str) -> tuple[list[str], list[str]]:
    """The text's blocks, each whitespace-folded, and the unsupported lines.

    Every line is one of six forms, read at column 0. A blank line ends a
    block. A line holding a run of three backticks is reported: the fences the
    guard reads are masked before this (``_CELL``), and any other fence, at
    any indent, with any info string or closer, is one Pandoc may read as a
    block. A heading (``_HEADING_LINE``) and a fenced div's fence
    (``_DIV_FENCE_LINE``) are blocks of their own. A bullet (``_BULLET_ITEM``)
    starts a block, which a line indented exactly two spaces continues. A line
    of running text (``_TEXT_LINE``) joins the block before it. Any other line
    is reported, and made a block of its own so that no row binds across it.

    Pandoc does not let a heading or a bullet interrupt a paragraph, so one
    inside running text splits it here though the page renders one paragraph:
    that errs toward reporting, never toward letting a row reach another
    block.
    """
    blocks: list[list[str]] = [[]]
    problems: list[str] = []
    in_item = False
    for line in text.split("\n"):
        if not line.strip():
            blocks.append([])
            in_item = False
        elif "```" in line:
            problems.append(_unsupported("backtick fence", line))
            blocks += [[line], []]
            in_item = False
        elif _BULLET_ITEM.match(line):
            blocks.append([line])
            in_item = True
        elif _TEXT_LINE.match(line) or (in_item and _ITEM_CONTINUATION.match(line)):
            blocks[-1].append(line)
        else:
            if not (_HEADING_LINE.match(line) or _DIV_FENCE_LINE.match(line)):
                what = "indentation" if line[0] in " \t" else "line start"
                problems.append(_unsupported(what, line))
            blocks += [[line], []]
            in_item = False
    folded = (" ".join(_marked("\n".join(lines)).split()) for lines in blocks)
    return [paragraph for paragraph in folded if paragraph], problems


def _marked(block: str) -> str:
    """``block`` with each code span of ``_ONE_LINE_EXPRESSION``'s form
    marked: ``_EXPRESSION_MARK`` replaces the space or tab after
    ``{python}``. Read before folding, so a span over a line break is never
    marked."""
    for start, end in _code_spans(block):
        if _ONE_LINE_EXPRESSION.fullmatch(block, start, end):
            mark = start + len("`{python}")
            block = block[:mark] + _EXPRESSION_MARK + block[mark + 1 :]
    return block


def _inline_problems(prose: str) -> list[str]:
    """Report the inline markup of one block that is outside the subset.

    Code spans are read first, then math outside them, then links. The three
    may not overlap: a math span holding code, or a link touching code or
    math, is reported, since Pandoc reads from the left and may see neither.
    Outside them a ``_MARKUP`` character is reported: only a link's own
    brackets and destination may hold one. An inline expression is a code
    span here (``_expressions``); one joined to the text before it is
    reported, and so is any other backtick span starting ``{python}`` (no
    space or tab after it, over a line break, inside other code or math),
    since Quarto may not run it; such a span is never blanked. A
    div's fence line is skipped: its form (``_DIV_FENCE_LINE``) already
    allows it no such character. So is a line ``_paragraphs`` reported for
    its backtick fence.
    """
    if prose.startswith(":::") or "```" in prose:
        return []
    code = _code_spans(prose)
    math = [formula.span() for formula in _MATH.finditer(_without_code(prose))]
    links = list(_LINK.finditer(prose))
    expressions = _expressions(prose)
    problems = [
        _unsupported("inline expression joined to the text before it", prose[a:b])
        for a, b in expressions
        if a and not prose[a - 1].isspace()
    ]
    problems += [
        _unsupported(
            "inline expression outside the one-line form",
            _word_at(prose, found.start()),
        )
        for found in re.finditer(r"`\{python\}", prose)
        if found.start() not in {start for start, _ in expressions}
    ]
    problems += [
        _unsupported("code inside math", prose[start:end])
        for start, end in math
        if _overlaps(start, end, code)
    ]
    problems += [
        _unsupported("link overlapping code or math", link.group())
        for link in links
        if _overlaps(link.start(), link.end(), code + math)
    ]
    own = [(link.start(), link.start() + 1) for link in links]
    own += [link.span(1) for link in links]
    plain = _blanked(prose, [*code, *math, *own])
    words = dict.fromkeys(
        _word_at(prose, mark.start()) for mark in _MARKUP.finditer(plain)
    )
    return problems + [
        _unsupported("markup outside code, math and links", word) for word in words
    ]


def _expressions(prose: str) -> list[tuple[int, int]]:
    """The spans of the inline expressions in ``prose``: each code span that
    ``_marked`` marked (Quarto's one-line form) and that no math holds. Any
    other span starting ``{python}`` is reported by ``_inline_problems``
    and its digits stay in the scan."""
    math = [formula.span() for formula in _MATH.finditer(_without_code(prose))]
    return [
        (start, end)
        for start, end in _code_spans(prose)
        if _MARKED_EXPRESSION.fullmatch(prose, start, end)
        and not _overlaps(start, end, math)
    ]


def _overlaps(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start < high and low < end for low, high in spans)


def _code_spans(prose: str) -> list[tuple[int, int]]:
    """The spans of the inline code in ``prose``, backticks included.

    A run of backticks opens a span that the next run of the same length
    closes; a run that nothing closes is literal text.
    """
    runs = list(_BACKTICKS.finditer(prose))
    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(runs):
        opener = runs[index]
        closer = next(
            (
                later
                for later in range(index + 1, len(runs))
                if len(runs[later].group()) == len(opener.group())
            ),
            None,
        )
        if closer is None:
            index += 1
            continue
        spans.append((opener.start(), runs[closer].end()))
        index = closer + 1
    return spans


def _blanked(prose: str, spans: Sequence[tuple[int, int]]) -> str:
    """``prose`` with each span blanked to spaces, keeping offsets."""
    for start, end in spans:
        prose = prose[:start] + " " * (end - start) + prose[end:]
    return prose


def _without_code(prose: str) -> str:
    """``prose`` with each code span blanked, so that a dollar sign inside
    code cannot open or close math outside it."""
    return _blanked(prose, _code_spans(prose))


def _without_destinations(prose: str) -> str:
    """``prose`` with each link's destination cut back to its label's ``]``."""
    for link in reversed(list(_LINK.finditer(prose))):
        prose = prose[: link.start(1)] + "]" + prose[link.end() :]
    return prose


def _claim(prose: str, row: ProseNumber, spans: list[tuple[int, int]]) -> list[str]:
    """Claim the row's next free whole occurrence in ``prose``; record its span.

    An occurrence is whole when no digit touches a digit at its ends, so
    ``1.5`` does not claim the start of ``1.55``; free when it overlaps no span
    claimed before.
    """
    start = prose.find(row.literal)
    while start != -1:
        end = start + len(row.literal)
        free = all(end <= low or high <= start for low, high in spans)
        if free and _is_whole(prose, start, end):
            spans.append((start, end))
            if row.source is MODEL and not any(
                formula.start() <= start and end <= formula.end()
                for formula in _MATH.finditer(_without_code(prose))
            ):
                return [f"{row.literal!r}: MODEL outside $…$"]
            return []
        start = prose.find(row.literal, start + 1)
    return [f"{row.literal!r}: no free occurrence in the paragraph of {row.anchor!r}"]


def _is_whole(prose: str, start: int, end: int) -> bool:
    def digit(index: int) -> bool:
        return 0 <= index < len(prose) and STRAY.match(prose[index]) is not None

    return not (digit(start) and digit(start - 1)) and not (
        digit(end - 1) and digit(end)
    )


def _word_at(prose: str, index: int) -> str:
    start = prose.rfind(" ", 0, index) + 1
    end = prose.find(" ", index)
    return prose[start : end if end != -1 else len(prose)]


def _source_violations(row: ProseNumber) -> list[str]:
    """Return how a row's source fails to bind its literal.

    A ``BoundBy`` must name a test function in ``tests/``; that the test pins
    this literal is the reviewer's to check. A callable must be a plain
    function (``inspect.isfunction``) that reads at least one module-level or
    closure name, by ``inspect.getclosurevars``, and returns the literal.
    That read check is a heuristic against a hardcoded constant, not a proof
    that the value comes from data: it refuses ``lambda: "30"``,
    ``lambda: f"{30}"`` and ``lambda: "30".strip()`` (an attribute or a
    builtin is not a module name), but passes ``lambda: str(np.int64(30))``,
    which reads the module ``np`` and still returns a constant. It is also a
    restriction on supported sources: one that reads its data only through a
    default argument is refused and must read a module name instead.
    ``External`` and ``MODEL`` need the page, so the caller checks them.
    """
    source = row.source
    if isinstance(source, BoundBy):
        if source.test not in _test_function_names():
            return [f"{row.literal!r}: no test function {source.test} in tests/"]
        return []
    if isinstance(source, (External, Model)):
        return []
    if not inspect.isfunction(source):
        kind = type(source).__name__
        return [f"{row.literal!r}: source is a {kind}, not a plain function"]
    names = inspect.getclosurevars(source)
    if not names.globals and not names.nonlocals:
        return [f"{row.literal!r}: source reads no module or closure name"]
    value = source()
    if value != row.literal:
        return [f"{row.literal!r}: source returns {value!r}"]
    return []


@functools.cache
def _test_function_names() -> frozenset[str]:
    return frozenset(
        node.name
        for path in sorted((REPO / "tests").rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    )


@pytest.mark.parametrize("page", PROSE_NUMBER_PAGES)
def test_prose_numbers_are_bound(page: str) -> None:
    """Every digit in pages 5-8's reader-facing prose has one binder.

    The prose read is the paragraphs, headings and bullet items, and each
    ``{python}`` cell's distinct caption and alt entries. Generated output,
    fenced blocks otherwise, front matter, clip embeds and their descriptions,
    and link destinations are not read; a number generated by a sentence
    function or pinned by a dedicated test is bound that way, and others need
    a ``PROSE_NUMBERS`` row (see ``_prose_number_violations``).

    The guard reads an allowlisted Markdown subset, not Pandoc's grammar (the
    unit suite has no Pandoc to parse with), and fails closed: whatever is
    outside the subset is reported as ``unsupported Markdown: …; rewrite …``.
    It may over-report; the aim is that it never binds or skips a digit
    silently. That aim rests on the cases of ``test_prose_number_violations``,
    each checked against Pandoc's parse when it was written; it is not proved.
    The subset is what pages 5-8 used when it was written:

    - Masked blocks (``_reader_prose``): front matter, a leading ``---``
      block whose every line is a YAML key or is indented under one, and
      whose lines are only ``title: "…"``, the title plain text
      (``_PLAIN_TEXT``), ``aliases:`` and ``  - <slug>.html``, the slug
      lowercase letters, digits and hyphens (``_front_matter_problems``; any
      other key, such as ``css`` or ``format``, could restyle or hide the
      page, and so could a ``<style>`` element in the title); a fenced block
      that opens
      with exactly three backticks and ``{python}`` or ``{=html}`` at column
      0 and closes with exactly three backticks at column 0, with LF line
      endings and no run of three backticks in between, where an ``{=html}``
      block's body must be a canonical clip embed's (``_EMBED_BODIES``),
      since any other raw block could open an element that hides the
      Markdown after it; the description div of a clip that a masked
      ``{=html}`` block names. Any other line holding three backticks is
      reported, whatever its indent, info string or closer; a bare-word
      fence is one of them.
    - Cell options (``_cell_problems``): an option line is any line Quarto
      reads as one, ``#``, any whitespace, ``|``. Only four are allowed:
      ``#| fig-cap:`` and ``#| fig-alt:`` alone on their line, then entries
      written ``#|   - "…"``, and exactly ``#| code-fold: true`` and
      ``#| renderings: [light, dark]``. Any other form of those four, any other
      key, a quoted key, another prefix and any other line under them is
      reported; so is a backslash in an entry, which YAML decodes before
      Pandoc reads it, a ``{python}`` or ``:::`` in an entry, and a markup
      character in any alt entry, which Quarto does not render.
    - Lines, each starting at column 0 (``_paragraphs``): a blank line; an
      ATX heading, ``#`` to ``######`` and a space; a fenced div's fence
      from an allowlist (``_DIV_FENCE_LINE``): a closer is ``:::`` alone, and
      an opener is exactly ``::: {.callout-note title="…"}``, the title
      plain text (``_PLAIN_TEXT``: words of ASCII letters, digits and
      ``,?!'-``, one space apart, the first starting with a letter or digit)
      and read by the digit scan, or exactly
      ``::: {#demo-<slug>-text}``, an id alone; a bullet, ``-`` and one
      space before running text, with continuation lines indented exactly
      two spaces; a line of running text
      (``_TEXT_START``). Any other line start is reported: indentation, any
      other list marker, ``>``, ``|``, ``<``, ``:``, a table's delimiter row,
      a setext underline, a rule, a tilde fence, a ``---`` block that is not
      front matter.
    - Inline (``_inline_problems``): code spans; ``$…$`` math as Pandoc
      delimits it, and ``$$…$$``; links ``[label](destination)`` with a
      label that is not empty and holds no bracket, no title, and a
      destination of URL characters (no ``&`` or ``~``) with at most one
      level of parentheses; inline ``{python}`` expressions in Quarto's
      exact one-line form, a backtick, ``{python}``, a space or tab, the
      expression and a backtick, each a code span of its own with a space or
      a line start before it and no math around it, matched before a block's
      lines are folded. Any other span starting ``{python}`` is reported and
      never blanked. The spans may not
      overlap or hold one another. Outside them a backtick, ``$``, bracket,
      backslash, ``<``, brace, ``@``, ``~`` or ``^`` is reported
      (``_MARKUP``): a span left open, an escape, raw TeX or HTML, a comment,
      an image, a footnote, a reference link, a bracketed span, a citation,
      a cross-reference, heading attributes, a shortcode, a subscript, a
      superscript.
    - A numeral the digit scan misses is reported on any line
      (``_numeral_problems``), and so is a carriage return, any other
      control character but the tab, and any format character, such as a
      soft hyphen or a zero-width space (``_control_problems``).
    - A shortcode's ``{{<`` is reported on any line (``_shortcode_problems``):
      Quarto expands one inside a code span, a formula and a caption too, so
      the page would show text its source does not hold.

    Limits. The guard is a lint over a documented subset for honest authors,
    tested against two reviewers' counterexamples; it is not proved
    equivalent to Pandoc. A ``%`` TeX comment and ``\\$$`` inside math are
    not checked: Pandoc 3.13, as reviewed, reads ``$5%$`` and ``$$ 5 \\$$``
    as text, but the Pandoc 3.10 bundled with Quarto 1.11.9 still parses
    both as math.
    Front matter must be a plain-text title and aliases; the guard does not
    parse YAML, so it checks those lines' forms, not what Quarto makes of
    them. A digit in that title is not scanned: front matter is masked.
    Text a reader cannot see is outside the subset only where the page
    itself would hide it: every div opener other than the two allowlisted
    forms (any ``style``, ``.hidden``, ``.content-hidden``,
    ``.content-visible``, ``when-format`` or ``unless-format``, another
    class or attribute, a word class, another colon count), raw HTML at a
    line start or inline, comments, attribute spans, raw blocks other than
    a canonical embed, front matter keys other than the two, and a title
    that is not plain text are all reported
    (``test_the_guard_refuses_each_way_to_hide_text``,
    ``test_a_title_outside_plain_text_is_reported``). The two titles are
    the places found where a page's text is parsed into markup a second
    time. Elsewhere, as measured with Quarto 1.11.9, an entity-encoded tag
    renders as text: in a heading, a paragraph, a bullet, a link's label, a
    callout's body and a caption; in alt text it stays inside the ``alt``
    attribute.

    Threat model. The guard catches drift and honest mistakes in a page's
    own source: a number left unbound, a construct outside the subset, text
    put where a reader cannot see it. It does not defend against an author
    who sets out to deceive, and three things are out of its reach.
    Site-wide stylesheets and scripts and ``_quarto.yml`` can restyle or
    hide any element of any page. What a cell's program or an inline
    expression emits when it runs is not read here:
    ``test_page_cells_are_exactly_pinned`` and
    ``test_page_expressions_are_exactly_pinned`` pin both on a rewritten
    page. And a new visible claim in fresh words, holding no digit and no
    pinned phrase, is the prose reviewer's to catch.

    A formula's TeX is scanned for digits and not otherwise read.
    A spelled-out number is invisible to the digit scan: the
    prose reviewer reads for spelled numbers that carry data. The guard checks
    values, not the units, signs or predicates around them. The source check
    on a callable is a heuristic (``_source_violations``); a ``BoundBy`` is
    checked to exist, not to pin this literal; an ``External`` is checked to
    be linked from its paragraph, not to say what the page says. Inline code
    counts as visible text, never as a link or math. A caption or an alt
    entry is read as prose on any cell, though Quarto renders no caption for
    a cell that draws nothing and never shows alt text: a binder that needs
    a paragraph seen reads ``_body_paragraphs``. A masked ``{=html}``
    block is not read; it must be a canonical clip embed, and
    ``test_no_page_has_unpinned_video_markup`` pins which embeds a page
    holds.

    Known over-reports, each loud. A heading or bullet line inside running
    text splits the paragraph, which Pandoc keeps whole. A line of running
    text that starts like a list marker (``1846.``, ``a)``, ``mix.``) is
    reported; rewrap it. A formula's inner line that starts with a backslash
    is no line of running text, so display math goes on one line. A caption
    cannot hold TeX that needs a backslash. A shell example in a fence, a
    superscript written ``10^-12^`` and an inline expression in parentheses
    are each reported, though Pandoc and Quarto read them as written.
    """
    text = _guarded_source(SITE / page)
    assert _prose_number_violations(text, PROSE_NUMBERS[page]) == []


def _guarded_source(path: Path) -> str:
    """A guarded page's text with its line endings as written: ``read_text``
    would turn CRLF and a bare CR into LF before ``_control_problems`` saw
    them."""
    return path.read_bytes().decode("utf-8")


def test_a_guarded_page_is_read_with_its_carriage_returns(tmp_path: Path) -> None:
    page = tmp_path / "page.qmd"
    page.write_bytes(b"It ran well.\r\nIt ran again.\rStill.\n")
    assert _prose_number_violations(_guarded_source(page), ()) == [
        _CARRIAGE_RETURN + "'It ran well.'",
        _CARRIAGE_RETURN + "'It ran again.\\rStill.'",
    ]


_FORMAT_CHARACTERS = (
    pytest.param("\N{SOFT HYPHEN}", id="soft_hyphen"),
    pytest.param("\N{ZERO WIDTH SPACE}", id="zero_width_space"),
    pytest.param("\N{ZERO WIDTH NON-JOINER}", id="zero_width_non_joiner"),
    pytest.param("\N{ZERO WIDTH JOINER}", id="zero_width_joiner"),
    pytest.param("\N{WORD JOINER}", id="word_joiner"),
    pytest.param("\N{ZERO WIDTH NO-BREAK SPACE}", id="byte_order_mark"),
)


@pytest.mark.parametrize("character", _FORMAT_CHARACTERS)
def test_a_format_character_inside_a_word_is_reported(character: str) -> None:
    """A format character pasted inside a word shows a reader nothing, and
    splits the word for ``_read_count``: the phrase is on the page and is
    counted nowhere. So the guard reports the line."""
    line = f"She could feel direction, but never dis{character}tance."
    assert _read_count([line.replace(character, "")], "never distance") == 1
    assert _read_count([line], "never distance") == 0
    assert _prose_number_violations(line + "\n", ()) == [_CARRIAGE_RETURN + repr(line)]


def test_a_soft_hyphen_pasted_into_a_pinned_word_is_refused(tmp_path: Path) -> None:
    """Page 8 with a soft hyphen pasted into its coda's "never distance", a
    phrase pinned to be read once: the guard reports that line and nothing
    else, and the reading every binder starts from refuses the page."""
    text = _guarded_source(_PAGE_8)
    assert text.count("never distance") == 1
    (line,) = [line for line in text.split("\n") if "never distance" in line]
    pasted = line.replace("never distance", "never dis\N{SOFT HYPHEN}tance")
    page = tmp_path / "page.qmd"
    page.write_bytes(text.replace(line, pasted).encode("utf-8"))
    rows = PROSE_NUMBERS["story/gravitational-echolocation.qmd"]
    assert _prose_number_violations(_guarded_source(page), rows) == [
        _CARRIAGE_RETURN + repr(pasted)
    ]
    with pytest.raises(AssertionError):
        _visible_paragraphs(page)


def test_prose_number_tables_are_the_guarded_pages() -> None:
    assert set(PROSE_NUMBERS) == {param.values[0] for param in PROSE_NUMBER_PAGES}


_X_VALUE = 1.5
_OTHER_VALUE = 2.5
_RUNS = 3
_FLOOR = "10⁻¹²"
_DOI = "https://doi.org/10.1038/x123"
_SMITH = ProseNumber("Smith", "2022", External(_DOI))
_NO_DOI_LINK = [f"'2022': no link to {_DOI} in its paragraph"]
_U = "unsupported Markdown: "
_LINE_START = _U + "line start; rewrite "
_INDENTATION = _U + "indentation; rewrite "
_BACKTICK_FENCE = _U + "backtick fence; rewrite "
_OVERLAP = _U + "link overlapping code or math; rewrite "
_MARKUP_OUTSIDE = _U + "markup outside code, math and links; rewrite "
_OUTSIDE_ONE_LINE = _U + "inline expression outside the one-line form; rewrite "
_CAPTION_OPTION = _U + "caption option outside the list form; rewrite "
_OTHER_OPTION_LINE = _U + _OTHER_OPTION + "; rewrite "
_CARRIAGE_RETURN = _U + "carriage return or other control or format character; rewrite "
_IN_A_CAPTION = _U + "inline expression or div fence in a caption; rewrite "
# One paragraph: a line of running text may start in each of these ways.
_SUPPORTED_STARTS = (
    "The cloud narrows\n"
    "— as it should — and\n"
    '"settles" on the mass\n'
    "'at last' (so to speak),\n"
    "“quoted” or\n"
    "‘quoted’ again,\n"
    "(the heavier one),\n"
    "*slowly*, then\n"
    "**surely**, at\n"
    "_x_ where\n"
    "`x_true` is, where\n"
    "$x$ is the position,\n"
    "[as shown](page.qmd) by\n"
    "2 of the clocks.\n"
)
# Lines that start a block Pandoc reads and the guard does not: a quote, a
# table row and its delimiter, rules and setext underlines, a definition,
# other bullets, a bullet holding a block, a heading the guard cannot place,
# a title block.
_UNSUPPORTED_STARTS = (
    "> a block quote",
    "| a | table |",
    "---|---",
    "------",
    "======",
    "***",
    ": a definition",
    "* a starred item",
    "+ a plus item",
    "-  a bullet with two spaces",
    "- > a quote in a bullet",
    "- - a nested bullet",
    "##a heading with no space",
    "####### a heading seven deep",
    "% a title block",
)
_LIST_MARKERS = (
    "a) lettered",
    "B. lettered",
    "iv. roman",
    "mix. The word is a roman numeral.",
    "(c) parenthesised",
    "(#) numbered automatically",
    "- a) lettered, in a bullet",
)
_AT_X = ProseNumber("sits at", "$x = 1.5$", lambda: f"$x = {_X_VALUE:g}$")
_UNCLAIMED_X = [
    "paragraph 1: unclaimed '1' in '1.5$.'",
    "paragraph 1: unclaimed '5' in '1.5$.'",
]
_PLOT_CELL = """\
```{python}
#| fig-cap:
#|   - "Panels after 4 readings."
#|   - "Panels after 4 readings."
#| fig-alt:
#|   - "Four panels, 2 by 2."
#|   - "Four panels, 2 by 2."
#| renderings: [light, dark]
x = 10
```
"""
# A canonical clip embed: the only raw block the guard masks without a report.
_FIXTURE_EMBED = _embed_block(
    REPLAY_EMBEDS["story/where-to-put-the-clocks.qmd"][0],
    "story/where-to-put-the-clocks.qmd",
)
_EXCLUDED = (
    '---\ntitle: "Page 5"\n---\n\n'
    "It reads `{python} sentence(7)` now.\n\n"
    + _FIXTURE_EMBED
    + "::: {#demo-2d-text}\nThe 2D search: 8 clocks.\n:::\n"
)
_CAPTION_ROWS = (
    ProseNumber("Panels after", "4", lambda: str(_RUNS + 1)),
    ProseNumber("by 2", "2", lambda: str(_RUNS - 1)),
    ProseNumber("by 2", "2", lambda: str(_RUNS - 1)),
)


@pytest.mark.parametrize(
    ("text", "rows", "expected"),
    [
        pytest.param(
            "The floor is 10⁻¹² of the rate.\n",
            (),
            [
                "paragraph 1: unclaimed '1' in '10⁻¹²'",
                "paragraph 1: unclaimed '0' in '10⁻¹²'",
                "paragraph 1: unclaimed '¹' in '10⁻¹²'",
                "paragraph 1: unclaimed '²' in '10⁻¹²'",
            ],
            id="unclaimed_digits_superscripts_included",
        ),
        pytest.param(
            "The floor is 10⁻¹² of the rate.\n",
            (ProseNumber("The floor", "10⁻¹²", lambda: _FLOOR),),
            [],
            id="a_claimed_superscript",
        ),
        pytest.param("It sits at $x = 1.5$.\n", (_AT_X,), [], id="bound"),
        pytest.param(
            "It sits at $x = -1.5$.\n",
            (_AT_X,),
            [
                "'$x = 1.5$': no free occurrence in the paragraph of 'sits at'",
                "paragraph 1: unclaimed '1' in '-1.5$.'",
                "paragraph 1: unclaimed '5' in '-1.5$.'",
            ],
            id="a_sign_edit_breaks_the_span",
        ),
        pytest.param(
            "It sits at the centre.\n\nIt is at $x = 1.5$.\n",
            (_AT_X,),
            [
                "'$x = 1.5$': no free occurrence in the paragraph of 'sits at'",
                "paragraph 2: unclaimed '1' in '1.5$.'",
                "paragraph 2: unclaimed '5' in '1.5$.'",
            ],
            id="a_literal_in_another_paragraph",
        ),
        pytest.param(
            "It sits at $x = 1.55$.\n",
            (_AT_X._replace(literal="$x = 1.5", source=lambda: _AT_X.literal[:-1]),),
            [
                "'$x = 1.5': no free occurrence in the paragraph of 'sits at'",
                "paragraph 1: unclaimed '1' in '1.55$.'",
                "paragraph 1: unclaimed '5' in '1.55$.'",
                "paragraph 1: unclaimed '5' in '1.55$.'",
            ],
            id="a_literal_cut_inside_a_number",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=lambda: f"$x = {_OTHER_VALUE:g}$"),),
            ["'$x = 1.5$': source returns '$x = 2.5$'"],
            id="a_source_with_another_value",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=lambda: "$x = 1.5$"),),
            ["'$x = 1.5$': source reads no module or closure name"],
            id="a_constant_lambda",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=lambda: f"$x = {1.5}$"),),
            ["'$x = 1.5$': source reads no module or closure name"],
            id="a_constant_f_string",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=lambda: "$x = 1.5$".strip()),),
            ["'$x = 1.5$': source reads no module or closure name"],
            id="a_constant_through_a_method",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=functools.partial(str, "$x = 1.5$")),),
            ["'$x = 1.5$': source is a partial, not a plain function"],
            id="a_partial",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(source=lambda value=_X_VALUE: f"$x = {value:g}$"),),
            ["'$x = 1.5$': source reads no module or closure name"],
            id="a_default_argument_source",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n\nIt sits still.\n",
            (_AT_X._replace(anchor="It sits"),),
            ["anchor 'It sits': in 2 paragraphs", *_UNCLAIMED_X],
            id="an_anchor_in_two_paragraphs",
        ),
        pytest.param(
            "It sits at $x = 1.5$.\n",
            (_AT_X._replace(anchor="stands at"),),
            ["anchor 'stands at': in no paragraphs", *_UNCLAIMED_X],
            id="an_anchor_in_no_paragraph",
        ),
        pytest.param(
            "The pull falls as $1/R^2$.\n",
            (ProseNumber("pull falls", "1/R^2", MODEL),),
            [],
            id="model_inside_math",
        ),
        pytest.param(
            "The pull falls as 1/R.\n",
            (ProseNumber("pull falls", "1/R", MODEL),),
            ["'1/R': MODEL outside $…$"],
            id="model_outside_math",
        ),
        pytest.param(
            "Galle found it in 1846.\n",
            (ProseNumber("Galle", "1846", External("https://example.org/neptune")),),
            ["'1846': no link to https://example.org/neptune in its paragraph"],
            id="an_external_url_with_no_link",
        ),
        pytest.param(
            f"Smith measured it in 2022.\n\nSee [the paper]({_DOI}).\n",
            (ProseNumber("Smith", "2022", External(_DOI)),),
            [f"'2022': no link to {_DOI} in its paragraph"],
            id="an_external_url_linked_only_from_another_paragraph",
        ),
        pytest.param(
            "Galle found it in 1846.\n",
            (ProseNumber("Galle", "1846", BoundBy("test_no_such_thing")),),
            ["'1846': no test function test_no_such_thing in tests/"],
            id="an_unknown_bound_by_test",
        ),
        pytest.param(
            "Galle found it in 1846.\n",
            (ProseNumber("Galle", "1846", BoundBy("test_prose_numbers_are_bound")),),
            [],
            id="a_known_bound_by_test",
        ),
        pytest.param(
            f"[Smith, 2022]({_DOI}) measured it.\n",
            (),
            [
                "paragraph 1: unclaimed '2' in '2022]'",
                "paragraph 1: unclaimed '0' in '2022]'",
                "paragraph 1: unclaimed '2' in '2022]'",
                "paragraph 1: unclaimed '2' in '2022]'",
            ],
            id="a_doi_label_needs_a_row_and_its_destination_does_not",
        ),
        pytest.param(
            f"[Smith, 2022]({_DOI}) measured it.\n",
            (ProseNumber("Smith", "2022", External(_DOI)),),
            [],
            id="a_doi_label_bound_by_its_link",
        ),
        pytest.param(
            "It ran 3 times, then 3 more.\n",
            (ProseNumber("It ran", "3", lambda: str(_RUNS)),),
            ["paragraph 1: unclaimed '3' in '3'"],
            id="a_repeated_literal_with_one_row",
        ),
        pytest.param(
            "It ran 3 times, then 3 more.\n",
            (
                ProseNumber("It ran", "3", lambda: str(_RUNS)),
                ProseNumber("It ran", "3", lambda: str(_RUNS)),
            ),
            [],
            id="a_repeated_literal_with_two_rows",
        ),
        pytest.param(
            f"[Smith, 2022]({_DOI}) and [Jones, 2023]({_DOI}) agree.\n",
            (_SMITH, ProseNumber("Jones", "2023", External(_DOI))),
            [],
            id="two_links_in_one_paragraph_are_both_stripped",
        ),
        pytest.param(
            "The pull falls as `$1/R^2$`.\n",
            (ProseNumber("pull falls", "1/R^2", MODEL),),
            ["'1/R^2': MODEL outside $…$"],
            id="model_in_inline_code_is_not_math",
        ),
        pytest.param(
            "Costs in `$` and the pull falls as $1/R^2$.\n",
            (ProseNumber("pull falls", "1/R^2", MODEL),),
            [],
            id="a_dollar_in_code_does_not_pair_with_math",
        ),
        pytest.param(
            f"## Smith measured it in 2022.\nSee [the paper]({_DOI}).\n",
            (_SMITH,),
            _NO_DOI_LINK,
            id="a_heading_cannot_borrow_the_next_blocks_link",
        ),
        pytest.param(
            f'::: {{.callout-note title="Smith, 2022"}}\n'
            f"See [the paper]({_DOI}).\n:::\n",
            (_SMITH,),
            _NO_DOI_LINK,
            id="a_div_fence_cannot_borrow_the_next_blocks_link",
        ),
        pytest.param(
            f"- Smith measured it in 2022.\n- See [the paper]({_DOI}).\n",
            (_SMITH,),
            _NO_DOI_LINK,
            id="a_bullet_item_cannot_borrow_the_next_items_link",
        ),
        pytest.param(
            f"- Smith measured it in 2022.\n  See [the paper]({_DOI}).\n",
            (_SMITH,),
            [],
            id="a_bullet_item_binds_through_its_continuation_line",
        ),
        pytest.param(
            _SUPPORTED_STARTS,
            (ProseNumber("The cloud", "2", lambda: str(_RUNS - 1)),),
            [],
            id="supported_line_starts",
        ),
        pytest.param(
            "\n".join(_UNSUPPORTED_STARTS) + "\n",
            (),
            [_LINE_START + repr(line) for line in _UNSUPPORTED_STARTS],
            id="unsupported_line_starts",
        ),
        pytest.param(
            f"1. Smith measured it in 2022.\n2. See [the paper]({_DOI}).\n",
            (_SMITH,),
            [
                _LINE_START + "'1. Smith measured it in 2022.'",
                _LINE_START + f"'2. See [the paper]({_DOI}).'",
                *_NO_DOI_LINK,  # and the item numbers, read as visible digits:
                "paragraph 1: unclaimed '1' in '1.'",
                "paragraph 2: unclaimed '2' in '2.'",
            ],
            id="unsupported_a_numbered_list",
        ),
        pytest.param(
            "\n".join(_LIST_MARKERS) + "\n",
            (),
            [_LINE_START + repr(line) for line in _LIST_MARKERS],
            id="unsupported_other_list_markers",
        ),
        pytest.param(
            f"- Smith measured it in 2022.\n    - See [the paper]({_DOI}).\n",
            (_SMITH,),
            [_INDENTATION + f"'- See [the paper]({_DOI}).'", *_NO_DOI_LINK],
            id="a_nested_list_item_cannot_borrow_its_parents_link",
        ),
        pytest.param(
            " One space.\n\n\tA tab.\n\n    Four spaces.\n\n"
            "A paragraph\n  with a hanging line.\n\n"
            "- An item\n   continued three spaces deep.\n\n"
            "- An item.\n\n  Its second paragraph.\n",
            (),
            [
                _INDENTATION + "'One space.'",
                _INDENTATION + "'A tab.'",
                _INDENTATION + "'Four spaces.'",
                _INDENTATION + "'with a hanging line.'",
                _INDENTATION + "'continued three spaces deep.'",
                _INDENTATION + "'Its second paragraph.'",
            ],
            id="unsupported_indentation",
        ),
        pytest.param(
            f"- a) > ## Smith measured it in 2022.\n     See [the paper]({_DOI}).\n",
            (_SMITH,),
            [
                _LINE_START + "'- a) > ## Smith measured it in 2022.'",
                _INDENTATION + f"'See [the paper]({_DOI}).'",
                *_NO_DOI_LINK,
            ],
            id="unsupported_a_quote_behind_two_list_markers",
        ),
        pytest.param(
            f"Smith 2022 | [the paper]({_DOI})\n---|---\n",
            (_SMITH,),
            [_LINE_START + "'---|---'"],
            id="unsupported_a_pipe_table_with_no_leading_pipe",
        ),
        pytest.param(
            f'::: {{.callout-note data-x="[the paper]({_DOI})" title="Smith, 2022"}}\n'
            "Body.\n:::\n",
            (_SMITH,),
            [
                _LINE_START + f"""'::: {{.callout-note data-x="[the paper]({_DOI})" """
                """title="Smith, 2022"}'"""
            ],
            id="unsupported_markup_in_a_div_fence",
        ),
        pytest.param(
            f"Smith measured it in 2022: $[the paper]({_DOI})$.\n",
            (_SMITH,),
            [_OVERLAP + f"'[the paper]({_DOI})'"],
            id="unsupported_a_link_inside_math",
        ),
        pytest.param(
            f"Smith measured it in 2022: `[the paper]({_DOI})`.\n",
            (_SMITH,),
            [_OVERLAP + f"'[the paper]({_DOI})'"],
            id="unsupported_a_link_inside_inline_code",
        ),
        pytest.param(
            "See [the `x` paper](page.qmd) first.\n\n"
            "Then [the $x$ paper](page.qmd).\n\n"
            "Or `a [b` c](page.qmd) at last.\n",
            (),
            [
                _OVERLAP + "'[the `x` paper](page.qmd)'",
                _OVERLAP + "'[the $x$ paper](page.qmd)'",
                _OVERLAP + "'[b` c](page.qmd)'",
            ],
            id="unsupported_code_or_math_inside_a_link",
        ),
        pytest.param(
            'See [the paper](page.qmd "its title") first.\n\n'
            "Or [the paper]( page.qmd ) padded.\n\n"
            "Or [the paper](page.qmd|more) with another character.\n",
            (),
            [
                _MARKUP_OUTSIDE + "'[the'",
                _MARKUP_OUTSIDE + "'paper](page.qmd'",
                _MARKUP_OUTSIDE + "'[the'",
                _MARKUP_OUTSIDE + "'paper]('",
                _MARKUP_OUTSIDE + "'[the'",
                _MARKUP_OUTSIDE + "'paper](page.qmd|more)'",
            ],
            id="unsupported_link_forms",
        ),
        pytest.param(
            "Read ``a ` [the paper](x1)`` first.\n",
            (),
            [_OVERLAP + "'[the paper](x1)'"],
            id="a_code_span_closes_only_on_its_own_backtick_count",
        ),
        pytest.param(
            "The pull is $a `b$ 5` d$ here.\n",
            (ProseNumber("The pull", "5", MODEL),),
            [_U + "code inside math; rewrite '$a `b$ 5` d$'"],
            id="unsupported_code_inside_math",
        ),
        pytest.param(
            f"Use \\` then `[the paper]({_DOI})` for Smith in 2022.\n\n"
            "See \\[Jones](page.qmd), who agrees.\n",
            (_SMITH,),
            [
                _MARKUP_OUTSIDE + "'\\\\`'",
                _MARKUP_OUTSIDE + f"'paper]({_DOI})`'",
                _MARKUP_OUTSIDE + "'\\\\[Jones](page.qmd),'",
            ],
            id="unsupported_a_backslash",
        ),
        pytest.param(
            f'Smith measured it in 2022 <b data-x="[the paper]({_DOI})">x</b>.\n\n'
            "Jones measured it <!-- unseen --> too.\n",
            (_SMITH,),
            [
                _MARKUP_OUTSIDE + "'<b'",
                _MARKUP_OUTSIDE + f"""'paper]({_DOI})">x</b>.'""",
                _MARKUP_OUTSIDE + "'<!--'",
            ],
            id="unsupported_raw_html",
        ),
        pytest.param(
            "Visible prose.\n\n<!--\n\nHidden prose.\n\n-->\n",
            (),
            [
                _LINE_START + "'<!--'",
                _LINE_START + "'-->'",
                _MARKUP_OUTSIDE + "'<!--'",
            ],
            id="unsupported_block_comment",
        ),
        pytest.param(
            "The run took {{< var runs >}} steps.\n\n"
            f'## Smith measured it in 2022 {{#when data-x="[the paper]({_DOI})"}}\n',
            (_SMITH,),
            [
                _U + "shortcode; rewrite 'The run took {{< var runs >}} steps.'",
                _MARKUP_OUTSIDE + "'{{<'",
                _MARKUP_OUTSIDE + "'>}}'",
                _MARKUP_OUTSIDE + "'{#when'",
                _MARKUP_OUTSIDE + f"""'paper]({_DOI})"}}'""",
            ],
            id="unsupported_a_shortcode_or_attributes",
        ),
        pytest.param(
            "Built with `{{< version >}}` of it.\n\n"
            "The rate is $v = {{< version >}}$.\n",
            (),
            [
                _U + "shortcode; rewrite 'Built with `{{< version >}}` of it.'",
                _U + "shortcode; rewrite 'The rate is $v = {{< version >}}$.'",
            ],
            id="unsupported_a_shortcode_inside_code_or_math",
        ),
        pytest.param(
            "See [the [paper]](page.qmd) by Smith.\n\n"
            "Jones measured it, the paper](page.qmd).\n\n"
            "Lee measured it [first][b](page.qmd).\n\n"
            "Kim measured it.^[See [the paper](page.qmd).]\n",
            (),
            [
                _MARKUP_OUTSIDE + "'[the'",
                _MARKUP_OUTSIDE + "'[paper]](page.qmd)'",
                _MARKUP_OUTSIDE + "'paper](page.qmd).'",
                _MARKUP_OUTSIDE + "'[first][b](page.qmd).'",
                _MARKUP_OUTSIDE + "'it.^[See'",
                _MARKUP_OUTSIDE + "'paper](page.qmd).]'",
            ],
            id="unsupported_a_bracket_outside_a_link",
        ),
        pytest.param(
            "See ![the diagram](sample.png) here.\n",
            (),
            [
                _MARKUP_OUTSIDE + "'![the'",
                _MARKUP_OUTSIDE + "'diagram](sample.png)'",
            ],
            id="unsupported_an_image",
        ),
        pytest.param(
            "See @fig-budget for the budget.\n",
            (),
            [_MARKUP_OUTSIDE + "'@fig-budget'"],
            id="unsupported_a_cross_reference",
        ),
        pytest.param(
            "It costs $5 and $6, the pull $ 1/R $ and $x$5.\n",
            (
                ProseNumber("costs", "5", MODEL),
                ProseNumber("costs", "1/R", MODEL),
                ProseNumber("costs", "5", MODEL),
            ),
            [
                _MARKUP_OUTSIDE + "'$5'",
                _MARKUP_OUTSIDE + "'$6,'",
                _MARKUP_OUTSIDE + "'$'",
                _MARKUP_OUTSIDE + "'$x$5.'",
                "'5': MODEL outside $…$",
                "'1/R': MODEL outside $…$",
                "'5': MODEL outside $…$",
                "paragraph 1: unclaimed '6' in '$6,'",
            ],
            id="dollars_that_pandoc_does_not_read_as_math",
        ),
        pytest.param(
            "The pull is $x = a\n- 2$ here.\n",
            (ProseNumber("The pull", "2", MODEL),),
            [
                _MARKUP_OUTSIDE + "'$x'",
                _MARKUP_OUTSIDE + "'2$'",
                "'2': no free occurrence in the paragraph of 'The pull'",
                "paragraph 2: unclaimed '2' in '2$'",
            ],
            id="unsupported_math_split_by_a_bullet_line",
        ),
        pytest.param(
            "See `code\n- The pull is $x = 2$` here.\n",
            (ProseNumber("The pull", "2", MODEL),),
            [_MARKUP_OUTSIDE + "'`code'", _MARKUP_OUTSIDE + "'2$`'"],
            id="unsupported_code_split_by_a_bullet_line",
        ),
        pytest.param(
            "The pull is ~a$b~ 5 ~c$d~ here.\n\n"
            "The push is ^a$b^ 6 ^c$d^ there.\n\n"
            "It ran ~a`b~ ` [x](12345) ` ~c`d~ times.\n\n"
            "It is known [^n](page.qmd) here.\n",
            (
                ProseNumber("The pull", "5", MODEL),
                ProseNumber("The push", "6", MODEL),
            ),
            [
                _MARKUP_OUTSIDE + "'~a$b~'",
                _MARKUP_OUTSIDE + "'~c$d~'",
                _MARKUP_OUTSIDE + "'^a$b^'",
                _MARKUP_OUTSIDE + "'^c$d^'",
                _MARKUP_OUTSIDE + "'~a`b~'",
                _MARKUP_OUTSIDE + "'~c`d~'",
                _MARKUP_OUTSIDE + "'[^n](page.qmd)'",
            ],
            id="unsupported_a_subscript_or_superscript",
        ),
        pytest.param(
            f"Smith measured it in 2022.\n``` bash\nx\n```\nSee [the paper]({_DOI}).\n",
            (_SMITH,),
            [_BACKTICK_FENCE + "'``` bash'", _BACKTICK_FENCE + "'```'", *_NO_DOI_LINK],
            id="unsupported_a_backtick_fence",
        ),
        pytest.param(
            "``` bash\na\n````\n``` bash\nThe pull is $5$.\n```\n``` bash\n",
            (ProseNumber("The pull", "5", MODEL),),
            [
                _BACKTICK_FENCE + "'``` bash'",
                _BACKTICK_FENCE + "'````'",
                _BACKTICK_FENCE + "'``` bash'",
                _BACKTICK_FENCE + "'```'",
                _BACKTICK_FENCE + "'``` bash'",
            ],
            id="unsupported_a_longer_fence_closer",
        ),
        pytest.param(
            "````{python}\nIt ran 8 times.\n````\n\n"
            "```bash\nIt ran 9 times.\n```\n\n"
            "```{=html}\n<p>a</p>\n````\nIt ran 5 times.\n```\n",
            (),
            [
                _BACKTICK_FENCE + "'````{python}'",
                _BACKTICK_FENCE + "'````'",
                _BACKTICK_FENCE + "'```bash'",
                _BACKTICK_FENCE + "'```'",
                _BACKTICK_FENCE + "'```{=html}'",
                _LINE_START + "'<p>a</p>'",
                _BACKTICK_FENCE + "'````'",
                _BACKTICK_FENCE + "'```'",
                _MARKUP_OUTSIDE + "'<p>a</p>'",
                "paragraph 2: unclaimed '8' in '8'",
                "paragraph 5: unclaimed '9' in '9'",
                "paragraph 10: unclaimed '5' in '5'",
            ],
            id="only_the_exact_cell_fence_is_masked",
        ),
        pytest.param(
            "It shows `` `{python} 7` `` here.\n\nIt reads x`{python} f(7)` now.\n",
            (),
            [
                _OUTSIDE_ONE_LINE + "'`{python}'",
                _U + "inline expression joined to the text before it; rewrite "
                "'`{python} f(7)`'",
                "paragraph 1: unclaimed '7' in '7`'",
            ],
            id="unsupported_inline_expressions",
        ),
        pytest.param(
            '```{python}\n#| fig-cap: "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#| tbl-cap: "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#| fig-alt: ["After 42 readings."]\nx = 1\n```\n',
            (),
            [
                _CAPTION_OPTION + repr(line)
                for line in (
                    '#| fig-cap: "After 42 readings."',
                    '#| tbl-cap: "After 42 readings."',
                    '#| fig-alt: ["After 42 readings."]',
                )
            ],
            id="unsupported_caption_options",
        ),
        pytest.param(
            "```{python}\r\nIt ran 6 times.\r\n```\r\n\n"
            "a.\r\nSmith measured it in 2022.\r\nb.\r\n"
            f"See [the paper]({_DOI}).\r\n\n"
            + _FIXTURE_EMBED
            + "::: {#demo-2d-text}\nDesc.\n:::\r\n\nIt ran 999 times.\n",
            (_SMITH,),
            [
                *(
                    _CARRIAGE_RETURN + repr(line)
                    for line in (
                        "```{python}",
                        "It ran 6 times.",
                        "```",
                        "a.",
                        "Smith measured it in 2022.",
                        "b.",
                        f"See [the paper]({_DOI}).",
                        ":::",
                    )
                ),
                _BACKTICK_FENCE + "'```{python}'",
                _BACKTICK_FENCE + "'```'",
                "paragraph 2: unclaimed '6' in '6'",
            ],
            id="unsupported_a_carriage_return",
        ),
        pytest.param(
            '```{python}\n# | fig-cap: "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#|fig-alt:\n#|   - "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#| "fig-\\x63ap": "After 42 readings."\nx = 1\n```\n\n'
            "```{python}\n#| code-fold: true\n"
            '#| code-summary: "Show 42 steps"\nx = 1\n```\n\n'
            '```{python}\n#| lst-cap: "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#| fig-cap:\n#|   - "No digits."\n#| label: fig-42\n'
            "x = 1\n```\n\n"
            '```{python}\n#| fig-subcap:\n#|   - "After 42 readings."\nx = 1\n```\n\n'
            "```{python}\n#| fig-cap: >\n#|   After 42 readings.\nx = 1\n```\n",
            (),
            [
                _CAPTION_OPTION + """'# | fig-cap: "After 42 readings."'""",
                _CAPTION_OPTION + "'#|fig-alt:'",
                _OTHER_OPTION_LINE + """'#|   - "After 42 readings."'""",
                _OTHER_OPTION_LINE + repr('#| "fig-\\x63ap": "After 42 readings."'),
                _OTHER_OPTION_LINE + """'#| code-summary: "Show 42 steps"'""",
                _OTHER_OPTION_LINE + """'#| lst-cap: "After 42 readings."'""",
                _OTHER_OPTION_LINE + "'#| label: fig-42'",
                _CAPTION_OPTION + "'#| fig-subcap:'",
                _OTHER_OPTION_LINE + """'#|   - "After 42 readings."'""",
                _CAPTION_OPTION + "'#| fig-cap: >'",
                _OTHER_OPTION_LINE + "'#|   After 42 readings.'",
            ],
            id="unsupported_cell_options_other_than_the_four",
        ),
        pytest.param(
            "```{python}\n#| fig-cap:\n"
            '#|   - "Panels after `{python} 42` readings."\nx = 1\n```\n\n'
            + _FIXTURE_EMBED
            + '```{python}\n#| fig-cap:\n#|   - "::: {#demo-2d-text}"\n'
            '#|   - "After 42 readings."\n#|   - ":::"\nx = 1\n```\n',
            (),
            [
                _IN_A_CAPTION + repr(line)
                for line in (
                    '#|   - "Panels after `{python} 42` readings."',
                    '#|   - "::: {#demo-2d-text}"',
                    '#|   - ":::"',
                )
            ],
            id="unsupported_an_expression_or_div_fence_in_a_caption",
        ),
        pytest.param(
            "It ran `{python}7` times.\n",
            (),
            [
                _OUTSIDE_ONE_LINE + "'`{python}7`'",
                "paragraph 1: unclaimed '7' in '`{python}7`'",
            ],
            id="unsupported_an_inline_expression_with_no_space",
        ),
        pytest.param(
            "It ran `{python}\n7` times.\n\nIt ran `{python} f(\n7)` times.\n",
            (),
            [
                _OUTSIDE_ONE_LINE + "'`{python}'",
                _OUTSIDE_ONE_LINE + "'`{python}'",
                "paragraph 1: unclaimed '7' in '7`'",
                "paragraph 2: unclaimed '7' in '7)`'",
            ],
            id="unsupported_an_inline_expression_over_a_line_break",
        ),
        pytest.param(
            "It ran `{python}  f(7)` times.\n\n"
            "It ran `{python} f(7) ` times.\n\n"
            "It ran `{python}\tf(7)\t` times.\n\n"
            "It ran `{python} ` times.\n",
            (),
            [
                *[_OUTSIDE_ONE_LINE + "'`{python}'"] * 4,
                "paragraph 1: unclaimed '7' in 'f(7)`'",
                "paragraph 2: unclaimed '7' in 'f(7)'",
                "paragraph 3: unclaimed '7' in 'f(7)'",
            ],
            id="unsupported_a_padded_or_empty_inline_expression",
        ),
        pytest.param(
            '```{python}\n#\ufeff| fig-cap: "After 42 readings."\nx = 1\n```\n',
            (),
            [
                _CARRIAGE_RETURN + repr('#\ufeff| fig-cap: "After 42 readings."'),
                _CAPTION_OPTION + repr('#\ufeff| fig-cap: "After 42 readings."'),
            ],
            id="unsupported_an_option_prefix_with_a_byte_order_mark",
        ),
        pytest.param(
            "The pull is $x + `{python} 7`y$ here.\n",
            (),
            [
                _OUTSIDE_ONE_LINE + "'`{python} 7`y$'",
                _U + "code inside math; rewrite '$x + `{python} 7`y$'",
                "paragraph 1: unclaimed '7' in '7`y$'",
            ],
            id="unsupported_an_inline_expression_inside_math",
        ),
        pytest.param(
            "```{python}\n#| fig-cap:\n#|   - 'After 42 readings.'\nx = 1\n```\n\n"
            "```{python}\n#| fig-cap:\n#|   - After 42 readings.\nx = 1\n```\n\n"
            '```{python}\n#| fig-cap:\n#| - "After 42 readings."\nx = 1\n```\n\n'
            '```{python}\n#| fig-cap:\n#|   - "After 42 readings." # note\n```\n',
            (),
            [
                _U + "caption entry outside the quoted form; rewrite " + repr(line)
                for line in (
                    "#|   - 'After 42 readings.'",
                    "#|   - After 42 readings.",
                    '#| - "After 42 readings."',
                    '#|   - "After 42 readings." # note',
                )
            ],
            id="unsupported_caption_entries",
        ),
        pytest.param(
            '```{python}\n#| fig-cap:\n#|   - "The pull is $\\t5$ here."\n'
            '#|   - "The pull is $\\t5$ here."\nx = 1\n```\n\n'
            '```{python}\n#| fig-cap:\n#|   - "Half, $\\xbd$, of it."\n```\n',
            (ProseNumber("The pull", "5", MODEL),),
            [
                _U + "backslash in a caption entry; rewrite " + repr(line)
                for line in (
                    '#|   - "The pull is $\\t5$ here."',
                    '#|   - "The pull is $\\t5$ here."',
                    '#|   - "Half, $\\xbd$, of it."',
                )
            ],
            id="unsupported_a_backslash_in_a_caption",
        ),
        pytest.param(
            '```{python}\n#| fig-cap:\n#|   - "Panels after 4 readings."\n'
            '#|   - "Panels after 5 readings."\n#| fig-alt:\n#|   - "No digits."\n'
            '#|   - "After 42 readings."\nx = 1\n```\n',
            (),
            [
                "paragraph 1: unclaimed '4' in '4'",
                "paragraph 2: unclaimed '5' in '5'",
                "paragraph 4: unclaimed '4' in '42'",
                "paragraph 4: unclaimed '2' in '42'",
            ],
            id="every_distinct_caption_and_alt_entry_is_read",
        ),
        pytest.param(
            '```{python}\n#| fig-alt:\n#|   - "No markup here."\n'
            '#|   - "A [link](page.qmd) here."\n```\n',
            (),
            [_U + "markup in alt text; rewrite 'A [link](page.qmd) here.'"],
            id="unsupported_markup_in_alt_text",
        ),
        pytest.param(
            "---\nIt ran 7 times.\n---\n",
            (),
            [
                _LINE_START + "'---'",
                _LINE_START + "'---'",
                "paragraph 2: unclaimed '7' in '7'",
            ],
            id="front_matter_that_is_not_yaml_is_read",
        ),
        pytest.param(
            "---\n\nIt ran 7 times.\n\n---\n",
            (),
            [
                _LINE_START + "'---'",
                _LINE_START + "'---'",
                "paragraph 2: unclaimed '7' in '7'",
            ],
            id="front_matter_with_a_blank_line_is_read",
        ),
        pytest.param(
            f"Smith measured it in 2022 []({_DOI}).\n",
            (_SMITH,),
            [
                _MARKUP_OUTSIDE + f"'[]({_DOI}).'",
                *_NO_DOI_LINK,
                *(
                    f"paragraph 1: unclaimed {digit!r} in '[]({_DOI}).'"
                    for digit in "101038123"
                ),
            ],
            id="unsupported_an_empty_link_label",
        ),
        pytest.param(
            "Smith measured it in 2022 [the paper](https://example.org/a&amp;b).\n",
            (_SMITH._replace(source=External("https://example.org/a&amp;b")),),
            [
                _MARKUP_OUTSIDE + "'[the'",
                _MARKUP_OUTSIDE + "'paper](https://example.org/a&amp;b).'",
                "'2022': no link to https://example.org/a&amp;b in its paragraph",
            ],
            id="unsupported_an_entity_in_a_link_destination",
        ),
        pytest.param(
            "Half of it, &half; of it.\nOr ２ of them.\n",
            (),
            [
                _U + "numeral outside 0-9 and the super- and subscripts; "
                "rewrite 'Half of it, &half; of it.'",
                _U + "numeral outside 0-9 and the super- and subscripts; "
                "rewrite 'Or ２ of them.'",
            ],
            id="unsupported_a_numeral_the_scan_misses",
        ),
        pytest.param(
            "::: {#demo-2d-text}\nThe 2D search: 8 clocks.\n:::\n",
            (),
            [
                "paragraph 1: unclaimed '2' in '{#demo-2d-text}'",
                "paragraph 2: unclaimed '2' in '2D'",
                "paragraph 2: unclaimed '8' in '8'",
            ],
            id="a_description_with_no_embed_is_read",
        ),
        pytest.param(
            '```bash\necho aria-describedby="demo-2d-text"\n```\n\n'
            "::: {#demo-2d-text}\nThe search: 8 clocks.\n:::\n",
            (),
            [
                _BACKTICK_FENCE + "'```bash'",
                _BACKTICK_FENCE + "'```'",
                """paragraph 2: unclaimed '2' in 'aria-describedby="demo-2d-text"'""",
                "paragraph 4: unclaimed '2' in '{#demo-2d-text}'",
                "paragraph 5: unclaimed '8' in '8'",
            ],
            id="a_fenced_example_is_no_embed",
        ),
        pytest.param(_EXCLUDED, (), [], id="excluded_text_is_not_read"),
        pytest.param(
            _EXCLUDED + "\n" + _PLOT_CELL,
            (),
            [
                "paragraph 2: unclaimed '4' in '4'",
                "paragraph 3: unclaimed '2' in '2'",
                "paragraph 3: unclaimed '2' in '2.'",
            ],
            id="a_caption_or_alt_entry_needs_rows",
        ),
        pytest.param(
            _EXCLUDED + "\n" + _PLOT_CELL, _CAPTION_ROWS, [], id="caption_rows"
        ),
    ],
)
def test_prose_number_violations(
    text: str, rows: tuple[ProseNumber, ...], expected: list[str]
) -> None:
    assert _prose_number_violations(text, rows) == expected


_RAW_BLOCK_REPORT = _U + "raw HTML block other than a canonical clip embed; rewrite "
_FRONT_MATTER_REPORT = (
    _U + "front matter other than a plain-text title and aliases; rewrite "
)
_HIDDEN = "Hidden 7.\n"
# A callout whose title is a ``<style>`` element with every markup character
# entity-encoded, so that only the plain-text rule refuses it.
_ENCODED_STYLE_FENCE = (
    '::: {.callout-note title="T&lt;style&gt;p&#123;display:none&#125;&lt;/style&gt;"}'
)


@pytest.mark.parametrize(
    ("text", "reported"),
    [
        # Divs: only a titled note callout and a description id open one.
        pytest.param(
            f'::: {{style="display: none"}}\n{_HIDDEN}:::\n',
            _LINE_START + """'::: {style="display: none"}'""",
            id="div_with_a_style",
        ),
        pytest.param(
            f"::: {{.hidden}}\n{_HIDDEN}:::\n",
            _LINE_START + "'::: {.hidden}'",
            id="div_hidden",
        ),
        pytest.param(
            f"::: {{.content-hidden}}\n{_HIDDEN}:::\n",
            _LINE_START + "'::: {.content-hidden}'",
            id="div_content_hidden",
        ),
        pytest.param(
            f'::: {{.content-visible when-format="pdf"}}\n{_HIDDEN}:::\n',
            _LINE_START + """'::: {.content-visible when-format="pdf"}'""",
            id="div_content_visible_when_format",
        ),
        pytest.param(
            f'::: {{.content-hidden unless-format="pdf"}}\n{_HIDDEN}:::\n',
            _LINE_START + """'::: {.content-hidden unless-format="pdf"}'""",
            id="div_content_hidden_unless_format",
        ),
        pytest.param(
            f'::: {{.callout-tip title="Tip"}}\n{_HIDDEN}:::\n',
            _LINE_START + """'::: {.callout-tip title="Tip"}'""",
            id="div_of_another_class",
        ),
        pytest.param(
            f'::: {{.callout-note title="T" collapse="true"}}\n{_HIDDEN}:::\n',
            _LINE_START + """'::: {.callout-note title="T" collapse="true"}'""",
            id="div_callout_with_another_attribute",
        ),
        pytest.param(
            f"::: {{#demo-2d-text .hidden}}\n{_HIDDEN}:::\n",
            _LINE_START + "'::: {#demo-2d-text .hidden}'",
            id="div_id_with_a_class",
        ),
        pytest.param(
            f"::: {{#notes}}\n{_HIDDEN}:::\n",
            _LINE_START + "'::: {#notes}'",
            id="div_of_another_id",
        ),
        pytest.param(
            f'::::: {{.callout-note title="T"}}\n{_HIDDEN}:::::\n',
            _LINE_START + """'::::: {.callout-note title="T"}'""",
            id="div_of_another_colon_count",
        ),
        # Raw HTML: only a canonical clip embed is a raw block.
        pytest.param(
            f"```{{=html}}\n<div hidden>\n```\n\n{_HIDDEN}\n"
            "```{=html}\n</div>\n```\n",
            _RAW_BLOCK_REPORT + "'<div hidden>'",
            id="raw_block_opening_a_hidden_element",
        ),
        # Front matter: a title and aliases only.
        pytest.param(
            f'---\ntitle: "T"\ncss: hide.css\n---\n\n{_HIDDEN}',
            _FRONT_MATTER_REPORT + "'css: hide.css'",
            id="front_matter_stylesheet",
        ),
        pytest.param(
            '---\ntitle: "T"\nformat:\n  html:\n    include-in-header: x.html\n---\n\n'
            + _HIDDEN,
            _FRONT_MATTER_REPORT + "'format:'",
            id="front_matter_format",
        ),
        # Titles: plain text only. Pandoc passes a front matter title's raw
        # HTML through, and Quarto parses a callout title as Markdown after
        # its entities are decoded, so each of these is a stylesheet that
        # hides every paragraph (measured with Quarto 1.11.9).
        pytest.param(
            '---\ntitle: "T<style>p{display:none}</style>"\n---\n\n' + _HIDDEN,
            _FRONT_MATTER_REPORT + """'title: "T<style>p{display:none}</style>"'""",
            id="front_matter_title_with_a_style_element",
        ),
        pytest.param(
            f"{_ENCODED_STYLE_FENCE}\nShown.\n:::\n\n{_HIDDEN}",
            _LINE_START + repr(_ENCODED_STYLE_FENCE),
            id="callout_title_with_an_encoded_style_element",
        ),
        # Refused by form, though not measured to hide anything: Quarto
        # writes no alias into the page, takes only true or false for
        # code-fold, and puts a renderings value in an escaped attribute.
        pytest.param(
            f'---\ntitle: "T"\naliases:\n  - _old_.html\n---\n\n{_HIDDEN}',
            _FRONT_MATTER_REPORT + "'- _old_.html'",
            id="alias_outside_a_slug",
        ),
        pytest.param(
            f"```{{python}}\n#| code-fold: show\nx = 1\n```\n\n{_HIDDEN}",
            _OTHER_OPTION_LINE + "'#| code-fold: show'",
            id="code_fold_with_another_value",
        ),
        pytest.param(
            f"```{{python}}\n#| renderings: [dark]\nx = 1\n```\n\n{_HIDDEN}",
            _OTHER_OPTION_LINE + "'#| renderings: [dark]'",
            id="renderings_with_another_value",
        ),
        # Already refused before this round, kept as cases.
        pytest.param(
            'Shown [hidden]{style="display:none"} text.\n',
            _MARKUP_OUTSIDE + """'[hidden]{style="display:none"}'""",
            id="span_with_a_style",
        ),
        pytest.param(
            "Shown [hidden]{.content-hidden} text.\n",
            _MARKUP_OUTSIDE + "'[hidden]{.content-hidden}'",
            id="span_content_hidden",
        ),
        pytest.param(
            "Shown <span hidden>hidden</span> text.\n",
            _MARKUP_OUTSIDE + "'<span'",
            id="inline_span_tag",
        ),
        pytest.param(
            "<details>\n\nHidden.\n\n</details>\n",
            _LINE_START + "'<details>'",
            id="details_at_a_line_start",
        ),
        pytest.param(
            "Shown `<b>`{=html} text.\n",
            _MARKUP_OUTSIDE + "'`<b>`{=html}'",
            id="raw_inline",
        ),
        pytest.param(
            "## Title {.hidden}\n",
            _MARKUP_OUTSIDE + "'{.hidden}'",
            id="heading_attributes",
        ),
    ],
)
def test_the_guard_refuses_each_way_to_hide_text(text: str, reported: str) -> None:
    """A guarded page has no construct that renders text hidden: a binder
    reading ``_visible_paragraphs`` would otherwise match text no reader
    sees. Each case is one way Quarto or Pandoc can hide text, or, where its
    comment says so, a form refused only because no page uses it."""
    assert reported in _prose_number_violations(text, ())


# One title for each character a plain-text title may not hold, then the
# shapes it may not have: a leading, trailing or doubled space, a list
# marker, a title of punctuation alone, an empty one.
_REFUSED_TITLE_CHARACTERS = (
    '<>&*_[]{}`\\"$~^@#|:;()=+/%.\t'
    "\N{NO-BREAK SPACE}\N{RIGHT SINGLE QUOTATION MARK}"
    "\N{EN DASH}\N{EM DASH}\N{LATIN SMALL LETTER E WITH ACUTE}"
)
_REFUSED_TITLES = [
    *(
        pytest.param(f"Two{character}masses", id=f"U+{ord(character):04X}")
        for character in _REFUSED_TITLE_CHARACTERS
    ),
    pytest.param(" Two", id="leading_space"),
    pytest.param("Two ", id="trailing_space"),
    pytest.param("Two  masses", id="doubled_space"),
    pytest.param("- Two", id="bullet_marker"),
    pytest.param("-Two", id="leading_hyphen"),
    pytest.param("?", id="punctuation_alone"),
    pytest.param("", id="empty"),
]


@pytest.mark.parametrize("title", _REFUSED_TITLES)
def test_a_title_outside_plain_text_is_reported(title: str) -> None:
    """A front matter title and a callout title are both ``_PLAIN_TEXT``:
    admitting any one more character or shape to it fails a case here."""
    fence = f'::: {{.callout-note title="{title}"}}'
    front = f'title: "{title}"'
    assert _LINE_START + repr(fence) in _prose_number_violations(
        f"{fence}\nShown.\n:::\n", ()
    )
    assert _FRONT_MATTER_REPORT + repr(front) in _prose_number_violations(
        f"---\n{front}\n---\n\nShown.\n", ()
    )


@pytest.mark.parametrize(
    "title",
    [
        # The story pages' titles when the rule was written, then the callouts'.
        "Clocks as Gravimeters",
        "One Clock Is Not Enough",
        "The Search",
        "Where to Put the Clocks",
        "Point or Blob?",
        "Two Hidden Masses",
        "How Many Masses?",
        "Gravitational Echolocation",
        "One number per clock",
        "The noise floor",
        "The question behind the question",
        "Reproduce",
        # Every kind of character the rule admits beyond letters and spaces.
        "It's 7-sided, right? Yes!",
    ],
)
def test_a_plain_text_title_is_accepted(title: str) -> None:
    found = _prose_number_violations(
        f'---\ntitle: "{title}"\n---\n\n'
        f'::: {{.callout-note title="{title}"}}\nShown.\n:::\n',
        (),
    )
    assert [message for message in found if message.startswith(_U)] == []


@pytest.mark.parametrize(
    "text",
    [
        '::: {.callout-note title="The question behind the question"}\nShown.\n:::\n',
        "::: {#demo-2d-text}\nShown.\n:::\n",
        '---\ntitle: "T"\naliases:\n  - old-page.html\n---\n\nShown.\n',
        _FIXTURE_EMBED,
    ],
    ids=["note_callout", "description_div", "title_and_aliases", "clip_embed"],
)
def test_the_guard_accepts_the_forms_the_story_pages_use(text: str) -> None:
    found = _prose_number_violations(text, ())
    assert [message for message in found if message.startswith(_U)] == []

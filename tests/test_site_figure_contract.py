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
this module holds the cell's program to an exact pin
(``BUILDER_CELL_PROGRAMS``) and its option block to an exact form, with two
identical captions and, where there is alt text, two identical entries. It
requires any cell in which a builder call is found to be one of them. A builder
call is found when it is resolved from a ``clocks.viz`` import in the cell (any
of the four import forms, with aliases) or when the called name itself is a
builder's name; a builder imported from a private module under another name is
not found. It checks page source, so it does not try to prove that a figure is
visible on the rendered page: a surrounding block that hides its contents, a
stylesheet, or a script could still hide one. The rendered-site check
(``scripts/check_site_figures.py``) covers the rendered structure, and the
contact sheets and the phone-width measurements cover what a visitor sees.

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

Each clip's description and caption is also checked against its archive, and
each page's alt text against the manifest. The readers in ``_site_source`` that
find fences, cells and builder calls are tested here too.
"""

import ast
import html
import importlib.util
import re
import string
import sys
import urllib.parse
from collections.abc import Callable, Sequence
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _site_source import (
    _ALT_BLOCK,
    _CANONICAL_OPTIONS,
    _DIV_CLOSE,
    _DIV_OPEN,
    ARCHIVES,
    BUILDER_CELL_PROGRAMS,
    BUILDER_NAMES,
    COUNT,
    PLOT_PAGES,
    REPLAY_EMBEDS,
    REPO,
    SITE,
    STRAY,
    Embed,
    Fence,
    _builder_calls,
    _demo_1d,
    _description_id,
    _embed_block,
    _facade_builders,
    _fenced_blocks,
    _fences,
    _is_plot_cell,
    _is_show_call,
    _listing,
    _load_population_release,
    _load_uncertainty_diagnostic,
    _manifest_page,
    _masked_cells,
    _masked_fences,
    _option_entries,
    _page_8_section,
    _page_cell_violations,
    _plot_cells,
    _python_blocks,
    _python_cells,
    _read_count,
    _visible_paragraphs,
    _without,
    check_site_figures,
)

from clocks._blob_figures import (
    fit_point_impostor,
)
from clocks._clip_parts import standard_deviations
from clocks._clips import CLIP_HEIGHTS
from clocks._echo_study import (
    load_study,
)
from clocks._figures import trace_decimals
from clocks._impersonator import demo_setup, impersonate
from clocks._replay import Replay, load_replay
from clocks._style import style

FIGURE_PAGES: tuple[str, ...] = tuple(sorted(set(PLOT_PAGES) | set(REPLAY_EMBEDS)))

_EXCLUDED_DIRS = {"_output", ".quarto"}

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


def _quoted_fences(text: str) -> list[Fence]:
    """Return the fenced blocks inside block quotes, at any depth, in order.

    A quoted fence's lines carry its quote's markers, which its body leaves
    out, and it ends where that quote ends if no closing fence comes first.
    """
    return [block for depth, block in _fences(text) if depth > 0]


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


ORDINAL = {10: "tenth", 20: "twentieth"}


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


_SMALL_PROGRAM = "# A note.\nx = 1\n"
_CANONICAL_CELL = _CANONICAL_OPTIONS + _SMALL_PROGRAM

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


REAL_ALT = check_site_figures.EXPECTED_ALT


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

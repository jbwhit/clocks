"""No plot on the site draws two look-alike colour roles in the same form.

Three pairs of roles are too close in colour to tell apart: ``ink`` and
``ordered[2]`` are both nearly black on the light theme, and on both themes
``ordered[1]`` is ``belief`` and ``muted`` is ``threshold``. Artists in such a
pair may share an axes only if they differ in form: line style, marker shape,
or filled against open.

The page test runs each page's cells with a palette in which every role has its
own colour, so that an artist's colour names its role, and then compares the
forms. It reads the lines, collections and patches of each of a figure's axes.
It does not read text, legends, images or inset axes, does not compare twin
axes with each other, and takes no account of ``markevery``.
"""

from collections.abc import Iterator, Sequence
from dataclasses import astuple
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _page_7_sentences import split_two, unanimous_one
from matplotlib.axes import Axes
from matplotlib.collections import (
    Collection,
    FillBetweenPolyCollection,
    LineCollection,
    PathCollection,
)
from matplotlib.colors import to_hex, to_rgba
from matplotlib.contour import QuadContourSet
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.patches import Circle, Patch
from matplotlib.path import Path as MarkerPath
from matplotlib.transforms import Affine2D
from test_site_figure_style import PLOT_PAGES, SITE, _is_plot_cell, _python_cells

import clocks._model_study
import clocks._style
import clocks.viz
from clocks._style import THEMES, Palette, style

SENTINEL = Palette(
    background="#10e0e0",
    ink="#e01010",
    muted="#10e010",
    rule="#1010e0",
    grid="#e0e010",
    truth="#e010e0",
    belief="#f08030",
    belief_alt="#8030f0",
    threshold="#30f080",
    ordered=("#804020", "#208040", "#402080"),
)

ROLES = {
    colour: role for role, colour in vars(SENTINEL).items() if role != "ordered"
} | {colour: f"ordered[{i}]" for i, colour in enumerate(SENTINEL.ordered)}

# Each pair of look-alike roles, with the themes on which they look alike.
LOOK_ALIKE: dict[tuple[str, str], tuple[str, ...]] = {
    ("ink", "ordered[2]"): ("light",),
    ("ordered[1]", "belief"): THEMES,
    ("muted", "threshold"): THEMES,
}

# (line, shape, outline), as ``data_marks`` describes them.
Form = tuple[Any, Any, Any]
AREA: Form = (None, "area", "filled")


def data_marks(ax: Axes) -> set[tuple[str, Form]]:
    """Return ``(role, form)`` for the lines, collections and patches of ``ax``.

    A form is ``(line, shape, outline)``. ``line`` is the drawn line's dash
    pattern before scaling by line width, ``"solid"``, or ``None`` for no line.
    ``shape`` is the marker's path at a common size, ``"area"`` for a filled
    region, or ``None``. ``outline`` is ``"filled"``, the dash pattern of the
    edge of a marker that is open or cannot be filled, or ``None`` without a
    marker. No mark comes from colours that are not ``SENTINEL``'s, or from what
    draws nothing: a hidden artist; a line or region whose path has no two
    different finite vertices in a row; a line or outline of width 0; a line's markers
    without a finite data point; a marker of size 0; a scatter point that is not
    finite.
    """
    lines, items, patches = (
        [artist for artist in artists if artist.get_visible()]
        for artists in (ax.lines, ax.collections, ax.patches)
    )
    marks = [mark for line in lines for mark in _line2d_marks(line)]
    marks += [mark for item in items for mark in _collection_marks(item)]
    marks += [mark for patch in patches for mark in _patch_marks(patch)]
    return {(role, form) for role, form in marks if role is not None}


def collisions(fig: Figure, theme: str) -> list[tuple[int, tuple[str, str], Form]]:
    """Return ``(axes index, pair, form)`` for each pair of roles that look
    alike on ``theme`` and appear in one axes in the same form."""
    found = []
    for index, ax in enumerate(fig.axes):
        marks = data_marks(ax)
        for pair, themes in LOOK_ALIKE.items():
            first, second = pair
            found += [
                (index, pair, form)
                for role, form in marks
                if theme in themes and role == first and (second, form) in marks
            ]
    return found


def run_page(cells: Sequence[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Run a page's cells in one namespace and check the figures they show.

    Each plotting cell must show one figure per theme, in ``THEMES`` order, with
    no collision. The theme is the cell's own ``theme`` variable at each call
    of ``show``, since both sentinel palettes have the same colours. Collisions
    are found at that call, so later changes to the figure do not hide them.
    """
    namespace: dict[str, Any] = {}
    shown: list[tuple[str, list[tuple[int, tuple[str, str], Form]]]] = []

    def record(fig: Figure) -> None:
        theme = namespace.get("theme")
        shown.append((theme, collisions(fig, theme)))

    monkeypatch.setattr(clocks.viz, "show", record)
    try:
        for cell in cells:
            shown.clear()
            exec(compile(cell, "page-cell", "exec"), namespace)
            if not _is_plot_cell(cell):
                continue
            themes = tuple(theme for theme, _ in shown)
            assert themes == THEMES, f"figures shown for {themes}, not {THEMES}"
            for theme, found in shown:
                assert not found, f"look-alike roles on the {theme} theme: {found}"
    finally:
        plt.close("all")


# Unscaled dash patterns and a line's marker with its transform are private:
# ``_unscaled_dash_pattern``, ``_us_linestyles`` and ``_marker``.
def _dash(pattern: tuple[float, Sequence[float] | None]) -> str | tuple[float, ...]:
    _, dashes = pattern
    return "solid" if dashes is None else tuple(dashes)


def _role(colour: Any) -> str | None:
    """Return the role of ``colour`` at any alpha above zero, else ``None``."""
    *rgb, alpha = to_rgba(colour)
    return ROLES.get(to_hex(rgb)) if alpha > 0 else None


def _is_open(face: Any) -> bool:
    """Whether a face of this colour leaves a marker or a region unfilled."""
    return to_rgba(face)[3] == 0 or _role(face) == "background"


def _shape(path: MarkerPath) -> tuple[Any, ...]:
    vertices = path.vertices / np.abs(path.vertices).max()
    codes = None if path.codes is None else tuple(path.codes)
    return tuple(map(tuple, vertices.round(6))), codes


# Markers without a face. A scatter does not record this, so it is told by its
# shape: an unfilled marker with a custom transform would be read as filled.
UNFILLED = {
    _shape(marker.get_path().transformed(marker.get_transform()))
    for marker in map(MarkerStyle, MarkerStyle.markers)
    if not marker.is_filled() and len(marker.get_path().vertices)
}


def _has_segment(path: MarkerPath) -> bool:
    """Whether two consecutive vertices are finite and differ: a one-point step
    repeats its point. A filled band over one point has a segment, so it counts
    as an area although it has none."""
    finite = np.isfinite(path.vertices).all(axis=1)
    moves = (path.vertices[1:] != path.vertices[:-1]).any(axis=1)
    return bool((finite[1:] & finite[:-1] & moves).any())


def _line2d_marks(line: Line2D) -> list[tuple[str | None, Form]]:
    """One mark if the line and its markers share a role, else one for each."""
    if not np.isfinite(line.get_xydata()).all(axis=1).any():
        return []
    line_role, dash = None, None
    drawn = line.get_linestyle() != "None" and line.get_linewidth() > 0
    if drawn and _has_segment(line.get_path()):  # the path has a step's corners
        line_role = _role(to_rgba(line.get_color(), line.get_alpha()))
        dash = _dash(line._unscaled_dash_pattern)
    marker_role, shape, outline = _line2d_marker(line)
    if line_role == marker_role:
        return [(line_role, (dash, shape, outline))]
    return [(line_role, (dash, None, None)), (marker_role, (None, shape, outline))]


def _line2d_marker(line: Line2D) -> tuple[str | None, Any, str | None]:
    """Return the role, shape and outline of a line's markers."""
    marker = line._marker
    path = marker.get_path()
    if not len(path.vertices) or line.get_markersize() == 0:
        return None, None, None
    face = to_rgba(line.get_markerfacecolor(), line.get_alpha())
    edge = to_rgba(line.get_markeredgecolor(), line.get_alpha())
    edge_only = not marker.is_filled() or _is_open(face)
    if edge_only and line.get_markeredgewidth() == 0:
        return None, None, None
    colour, outline = (edge, "solid") if edge_only else (face, "filled")
    return _role(colour), _shape(path.transformed(marker.get_transform())), outline


def _collection_marks(item: Collection) -> list[tuple[str | None, Form]]:
    item.update_scalarmappable()  # resolves colour-mapped faces and edges
    faces, edges = item.get_facecolor(), item.get_edgecolor()
    if isinstance(item, PathCollection):
        return _scatter_marks(item)
    if isinstance(item, LineCollection | QuadContourSet | FillBetweenPolyCollection):
        return _region_marks(
            item.get_paths(), faces, edges, item._us_linestyles, item.get_linewidth()
        )
    assert not any(_role(colour) for colour in (*faces, *edges)), (
        f"data_marks cannot read a {type(item).__name__} in a palette colour"
    )
    return []


def _scatter_marks(item: PathCollection) -> list[tuple[str | None, Form]]:
    """One mark for each marker that draws, by Matplotlib's cycling rule."""
    faces, edges = item.get_facecolor(), item.get_edgecolor()
    dashes, sizes, widths = item._us_linestyles, item.get_sizes(), item.get_linewidth()
    shape = _shape(item.get_paths()[0])
    offsets = np.ma.asarray(item.get_offsets(), dtype=float).filled(np.nan)
    marks = []
    for index in np.flatnonzero(np.isfinite(offsets).all(axis=1)):
        if _cycled(sizes, index) == 0:
            continue
        face = _cycled(faces, index)
        if shape not in UNFILLED and face is not None and not _is_open(face):
            marks.append((_role(face), (None, shape, "filled")))
        elif len(edges) and _cycled(widths, index) > 0:
            outline = _dash(_cycled(dashes, index))
            marks.append((_role(_cycled(edges, index)), (None, shape, outline)))
    return marks


def _cycled(values: Sequence[Any], index: int) -> Any:
    """Return the value Matplotlib gives item ``index``, or ``None`` for none."""
    return values[index % len(values)] if len(values) else None


def _patch_marks(patch: Patch) -> list[tuple[str | None, Form]]:
    faces, edges = [patch.get_facecolor()], [patch.get_edgecolor()]
    dashes, widths = [patch._unscaled_dash_pattern], [patch.get_linewidth()]
    return _region_marks([patch.get_path()], faces, edges, dashes, widths)


def _region_marks(
    paths: Sequence[MarkerPath],
    faces: Sequence[Any],
    edges: Sequence[Any],
    patterns: Sequence[tuple[float, Sequence[float] | None]],
    widths: Sequence[float],
) -> list[tuple[str | None, Form]]:
    """Each path with a filled face is an area; else its outline is a line."""
    marks: list[tuple[str | None, Form]] = []
    for index, path in enumerate(paths):
        if not _has_segment(path):
            continue
        face = _cycled(faces, index)
        if face is not None and not _is_open(face):
            marks.append((_role(face), AREA))
        elif len(edges) and _cycled(widths, index) > 0:
            dash = _dash(_cycled(patterns, index))
            marks.append((_role(_cycled(edges, index)), (dash, None, None)))
    return marks


@pytest.fixture
def sentinel_palette(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Give both themes the sentinel palette, and close the test's figures."""
    for theme in THEMES:
        monkeypatch.setitem(clocks._style._PALETTES, theme, SENTINEL)
    yield
    plt.close("all")


def test_every_sentinel_colour_is_different() -> None:
    *single, ordered = astuple(SENTINEL)
    colours = [*single, *ordered]
    assert len(set(colours)) == len(colours)


@pytest.mark.parametrize("page", PLOT_PAGES)
def test_no_plot_uses_two_look_alike_roles_in_one_form(
    page: str, monkeypatch: pytest.MonkeyPatch, sentinel_palette: None
) -> None:
    monkeypatch.chdir((SITE / page).parent)
    if page == "story/how-many-masses.qmd":  # the real study takes over a minute
        fixtures = {"one mass": unanimous_one, "two masses": split_two}
        monkeypatch.setattr(
            clocks._model_study, "study", lambda case: fixtures[case.name]()
        )
    run_page(_python_cells(SITE / page), monkeypatch)


# --- controls ----------------------------------------------------------------


ROTATED = MarkerStyle("s", transform=Affine2D().rotate_deg(45))


def _draw(theme: str, code: str) -> Figure:
    """Run ``code``, which draws on ``ax`` in ``colors``, inside ``style``."""
    with style(theme) as colors:
        fig, ax = plt.subplots()
        names = {"ax": ax, "fig": fig, "colors": colors}
        exec(code, names | {"Circle": Circle, "ROTATED": ROTATED})
    return fig


_TWO_LINES = """\
ax.plot([0, 1], [0, 1], color=colors.ink)
ax.plot([0, 1], [1, 2], color=colors.ordered[2])
"""

_APART = {
    "ink alone": "ax.plot([0, 1], color=colors.ink)",
    "ordered[2] alone": "ax.plot([0, 1], color=colors.ordered[2])",
    "ordered[1] alone": "ax.plot([0, 1], color=colors.ordered[1])",
    "belief alone": "ax.plot([0, 1], color=colors.belief)",
    "solid and dashed lines": """\
ax.plot([0, 1], [0, 1], color=colors.ink)
ax.plot([0, 1], [1, 2], color=colors.ordered[2], linestyle="--")
""",
    "filled square and open ring": """\
ax.scatter([0], [0], marker="s", color=colors.ink)
ax.scatter([1], [1], marker="o", facecolors="none", edgecolors=colors.ordered[2])
""",
    "open square and open ring": """\
ax.scatter([0], [0], marker="s", facecolors="none", edgecolors=colors.ink)
ax.scatter([1], [1], marker="o", facecolors="none", edgecolors=colors.ordered[2])
""",
    "one marker, filled and open": """\
ax.plot([0], [0], "o", color=colors.ink)
ax.plot([1], [1], "o", color=colors.ordered[2], markerfacecolor=colors.background)
""",
    "solid lines with different markers": """\
ax.plot([0, 1], [0, 1], color=colors.ink, marker="o")
ax.plot([0, 1], [1, 2], color=colors.ordered[2], marker="s")
""",
    "one marker, solid and dashed lines": """\
ax.plot([0, 1], [0, 1], color=colors.ink, marker="o")
ax.plot([0, 1], [1, 2], color=colors.ordered[2], marker="o", linestyle="--")
""",
    "dashed line through rings and dashed rings": """\
ax.plot([0, 1], [0, 1], "--o", color=colors.ink, markerfacecolor="none")
ax.scatter(
    [0], [1], facecolors="none", edgecolors=colors.ordered[2], linestyles="--"
)
""",
    "solid-edged and dashed-edged rings": """\
ax.scatter([0], [0], facecolors="none", edgecolors=colors.ink)
ax.scatter(
    [1], [1], facecolors="none", edgecolors=colors.ordered[2], linestyles="--"
)
""",
    "solid-edged and dashed-edged rings in mixed scatters": """\
ax.scatter(
    [0, 1], [0, 0], facecolors=["none", colors.muted], edgecolors=colors.ink
)
ax.scatter(
    [0, 1],
    [1, 1],
    facecolors=["none", colors.muted],
    edgecolors=colors.ordered[2],
    linestyles="--",
)
""",
    "rotated and unrotated squares": """\
ax.plot([0], [0], marker=ROTATED, linestyle="none", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    "hidden line": """\
ax.plot([0, 1], color=colors.ink, visible=False)
ax.plot([1, 2], color=colors.ordered[2])
""",
    "zero-width collection line": """\
ax.hlines(0, 0, 1, color=colors.ink, linewidth=0)
ax.hlines(1, 0, 1, color=colors.ordered[2])
""",
    "zero-width patch outline": """\
ax.add_patch(Circle((0, 0), 1, fill=False, edgecolor=colors.ink, linewidth=0))
ax.plot([0, 1], color=colors.ordered[2])
""",
    "zero-size scatter": """\
ax.scatter([0], [0], s=0, color=colors.ink)
ax.scatter([1], [1], color=colors.ordered[2])
""",
    "zero-width ring edges": """\
ax.plot(
    [0], [0], "o", color=colors.ink, markerfacecolor="none", markeredgewidth=0
)
ax.scatter([0], [1], facecolors="none", edgecolors=colors.ink, linewidths=0)
ax.scatter([1], [1], facecolors="none", edgecolors=colors.ordered[2])
""",
    "empty scatter": """\
ax.scatter([], [], color=colors.ink)
ax.scatter([1], [1], color=colors.ordered[2])
""",
    "scatter point that is not finite": """\
ax.scatter([0], [0], color=colors.ink).set_offsets([[float("nan"), 0]])
ax.scatter([1], [1], color=colors.ordered[2])
""",
    "unfilled marker without an edge": """\
ax.plot([0], [0], "x", color=colors.ink, markeredgewidth=0)
ax.scatter([1], [1], marker="x", color=colors.ordered[2])
""",
    "square plot without data": """\
ax.plot([], [], marker="s", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    "square plot of missing values": """\
ax.plot([float("nan")] * 2, [float("nan")] * 2, marker="s", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    "band masked everywhere": """\
ax.fill_between([0, 1], 1, where=[False, False], color=colors.ink)
ax.fill_between([0, 1], 2, color=colors.ordered[2])
""",
    "stem ending in a missing value": """\
ax.vlines([0], [0], [float("nan")], color=colors.ink)
ax.plot([0, 1], color=colors.ordered[2])
""",
    "separate axes": """\
ax.plot([0, 1], color=colors.ink)
fig.add_axes((0.5, 0.5, 0.3, 0.3)).plot([0, 1], color=colors.ordered[2])
""",
}


@pytest.mark.parametrize("code", _APART.values(), ids=_APART.keys())
def test_control_roles_that_differ_by_form_or_place(
    code: str, sentinel_palette: None
) -> None:
    assert collisions(_draw("light", code), "light") == []


def test_control_ink_and_ordered_2_are_apart_on_the_dark_theme(
    sentinel_palette: None,
) -> None:
    assert collisions(_draw("dark", _TWO_LINES), "dark") == []


_ALIKE = {
    "solid lines": ("light", _TWO_LINES),
    "filled squares from plot and scatter": (
        "light",
        """\
ax.plot([0], [0], marker="s", linestyle="none", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    ),
    "open scatter rings": (
        "light",
        """\
ax.scatter([0], [0], facecolors="none", edgecolors=colors.ink)
ax.scatter([1], [1], facecolors="none", edgecolors=colors.ordered[2])
""",
    ),
    "open rings from plot and scatter": (
        "light",
        """\
ax.plot([0], [0], "o", color=colors.ink, markerfacecolor="none")
ax.scatter([1], [1], facecolors="none", edgecolors=colors.ordered[2])
""",
    ),
    "scatter circles, one translucent": (
        "light",
        """\
ax.scatter([0], [0], color=colors.ink)
ax.scatter([1], [1], color=colors.ordered[2], alpha=0.3)
""",
    ),
    "open ring in a mixed scatter": (
        "light",
        """\
ax.scatter(
    [0, 1],
    [0, 0],
    facecolors=[colors.ink, "none"],
    edgecolors=colors.ink,
    linestyles=["-", "--"],
)
ax.scatter(
    [1], [1], facecolors="none", edgecolors=colors.ordered[2], linestyles="--"
)
""",
    ),
    "squares, one line of zero width": (
        "light",
        """\
ax.plot([0, 1], [0, 0], marker="s", color=colors.ink, linewidth=0)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    ),
    "solid lines, one with zero-size markers": (
        "light",
        """\
ax.plot([0, 1], [0, 1], color=colors.ink, marker="o", markersize=0)
ax.plot([0, 1], [1, 2], color=colors.ordered[2])
""",
    ),
    "rotated squares from plot and scatter": (
        "light",
        """\
ax.plot([0], [0], marker=ROTATED, linestyle="none", color=colors.ink)
ax.scatter([1], [1], marker=ROTATED, color=colors.ordered[2])
""",
    ),
    "background-faced and transparent-faced rings": (
        "light",
        """\
ax.plot([0], [0], "o", color=colors.ink, markerfacecolor=colors.background)
ax.plot([1], [1], "o", color=colors.ordered[2], markerfacecolor="none")
""",
    ),
    "open rings, the first of zero width": (
        "light",
        """\
ax.scatter(
    [0, 1], [0, 0], facecolors="none", edgecolors=colors.ink, linewidths=[0, 2]
)
ax.scatter([1], [1], facecolors="none", edgecolors=colors.ordered[2])
""",
    ),
    "one square from plot and one from scatter": (
        "light",
        """\
ax.plot([0], [0], marker="s", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    ),
    "squares on points a gap keeps apart": (
        "light",
        """\
ax.plot([0, 1, 2], [0, float("nan"), 0], marker="s", color=colors.ink)
ax.scatter([1], [1], marker="s", color=colors.ordered[2])
""",
    ),
    "unfilled markers from plot and scatter": (
        "light",
        """\
ax.plot(
    [0], [0], "x", markerfacecolor=colors.muted, markeredgecolor=colors.ink
)
ax.scatter([1], [1], marker="x", color=colors.ordered[2])
""",
    ),
    "open band, the first region of zero width": (
        "light",
        """\
ax.fill_between(
    [0, 1, 2, 3, 4],
    1,
    where=[True, True, False, True, True],
    facecolor="none",
    edgecolor=colors.ink,
    linewidths=[0, 2],
)
ax.plot([0, 4], [2, 2], color=colors.ordered[2])
""",
    ),
    "open band, the second region dashed": (
        "light",
        """\
ax.fill_between(
    [0, 1, 2, 3, 4],
    1,
    where=[True, True, False, True, True],
    facecolor="none",
    edgecolor=colors.ink,
    linestyles=["-", "--"],
)
ax.plot([0, 4], [2, 2], color=colors.ordered[2], linestyle="--")
""",
    ),
    "steps with missing values": (
        "light",
        """\
nan = float("nan")
ax.step([0, 1, 2, 3], [1, nan, 1.5, nan], where="post", color=colors.ink)
ax.step([0, 1, 2, 3], [2, 2, 2, 2], where="post", color=colors.ordered[2])
""",
    ),
    "band with one filled and one open region": (
        "light",
        """\
ax.fill_between(
    [0, 1, 2, 3, 4],
    1,
    where=[True, True, False, True, True],
    facecolor=[colors.muted, "none"],
    edgecolor=colors.ink,
)
ax.plot([0, 4], [2, 2], color=colors.ordered[2])
""",
    ),
    "marker on a one-point step and a scatter": (
        "light",
        """\
ax.step([1], [2], where="mid", marker="o", color=colors.ink)
ax.scatter([2], [3], color=colors.ordered[2])
""",
    ),
    "filled bands": (
        "light",
        """\
ax.fill_between([0, 1], 1, color=colors.ink, linewidth=0)
ax.fill_between([0, 1], 1, 2, color=colors.ordered[2], linewidth=0)
""",
    ),
    "line and circle patch": (
        "light",
        """\
ax.plot([0, 1], color=colors.ink)
ax.add_patch(Circle((0, 0), 1, fill=False, edgecolor=colors.ordered[2]))
""",
    ),
    **{
        f"{first} and {second} lines, {theme}": (
            theme,
            f"""\
ax.plot([0, 1], [0, 1], color=colors.{first})
ax.plot([0, 1], [1, 2], color=colors.{second})
""",
        )
        for first, second in (("belief", "ordered[1]"), ("muted", "threshold"))
        for theme in THEMES
    },
}


@pytest.mark.parametrize(("theme", "code"), _ALIKE.values(), ids=_ALIKE.keys())
def test_control_roles_that_look_alike_are_reported(
    theme: str, code: str, sentinel_palette: None
) -> None:
    assert collisions(_draw(theme, code), theme)


def test_control_an_unreadable_artist_in_a_role_is_refused(
    sentinel_palette: None,
) -> None:
    fig = _draw("light", "ax.quiver([0], [0], [1], [1], color=colors.ink)")
    with pytest.raises(AssertionError, match="cannot read a Quiver"):
        collisions(fig, "light")


_CELL_HEAD = """\
#| renderings: [light, dark]
import matplotlib.pyplot as plt
from clocks.viz import THEMES, show, style
"""


def test_control_a_plotting_cell_that_shows_nothing_is_refused(
    monkeypatch: pytest.MonkeyPatch, sentinel_palette: None
) -> None:
    with pytest.raises(AssertionError, match="figures shown for"):
        run_page([_CELL_HEAD], monkeypatch)


def test_control_a_collision_on_the_dark_figure_alone_is_refused(
    monkeypatch: pytest.MonkeyPatch, sentinel_palette: None
) -> None:
    cell = (
        _CELL_HEAD
        + """\
for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        if theme == "dark":
            ax.plot([0, 1], [0, 1], color=colors.belief)
            ax.plot([0, 1], [1, 2], color=colors.ordered[1])
        show(fig)
"""
    )
    with pytest.raises(AssertionError, match="on the dark theme"):
        run_page([cell], monkeypatch)


def test_control_a_figure_cleared_after_show_is_still_checked(
    monkeypatch: pytest.MonkeyPatch, sentinel_palette: None
) -> None:
    cell = (
        _CELL_HEAD
        + """\
for theme in THEMES:
    with style(theme) as colors:
        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1], color=colors.ink)
        ax.plot([0, 1], [1, 2], color=colors.ordered[2])
        show(fig)
        fig.clear()
"""
    )
    with pytest.raises(AssertionError, match="on the light theme"):
        run_page([cell], monkeypatch)

"""What several test modules need to read the site's source pages.

It holds the plot pages and the clip table, the fence-aware scan that finds a
page's cells, the readers that turn a guarded page into its blocks, the
prose-number guard those readers rely on, the pinned values more than one test
file uses, and the one copy of ``scripts/check_site_figures.py`` they share.

It defines no test. ``tests/conftest.py`` registers it with pytest, so that a
failed assert here says what was wrong, as one in a test file does.
"""

import ast
import enum
import functools
import html
import importlib.util
import inspect
import re
import unicodedata
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import NamedTuple

import clocks
import clocks.viz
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
from clocks._figures import PROFILE_BAND
from clocks._model_study import (
    one_mass_case,
)
from clocks._population_study import (
    PopulationStudy,
    read_population_study,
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
from clocks._scenarios import ECHO_M_TRUE, ECHO_NOISE_STD, build_head_lattice
from clocks._uncertainty_diagnostic import (
    COVERAGE_LEVEL,
    UncertaintyDiagnostic,
    coverage_mass_split_sentence,
    coverage_summary_sentence,
    read_uncertainty_diagnostic,
    uncertainty_verdict_sentence,
)
from clocks.physics import WEAK_FIELD_LIMIT

# --- pages, cells and fences ---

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

# A digit, ASCII, subscript or superscript: what the prose-number guard scans
# reader-facing prose for (``_prose_number_violations``).
STRAY = re.compile(r"[0-9₀-₉¹²³⁰⁴-⁹]")

# A CommonMark fence line: up to three spaces, then three or more backticks or
# tildes, then the rest of the line (an opener's info string).
_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
# One block-quote marker, with the space after it that belongs to the marker.
_QUOTE_MARKER = re.compile(r" {0,3}> ?")
# A line of text, with its newline when it has one.
_LINE = re.compile(r"[^\n]*\n|[^\n]+")
_LIST_ENTRY = re.compile(r'^#\|\s{2,}-\s*"(.*)"\s*$')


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


_DIV_CLOSE = re.compile(r"^:{3,}[ \t]*$")


_DIV_OPEN = re.compile(r"^:{3,}[ \t]*\{#([^\s{}]+)\}[ \t]*$")


def _without(description: str, sentences: Sequence[str]) -> str:
    """Return the description with each sentence removed once, in turn.

    Raises AssertionError naming the first sentence not in what is left.
    """
    for sentence in sentences:
        assert sentence in description, f"not in the description: {sentence!r}"
        description = description.replace(sentence, "", 1)
    return description


ARCHIVES = REPO / "assets" / "replays"


def _listing(items: Sequence[str]) -> str:
    """``a``, ``a and b``, ``a, b and c``."""
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]


COUNT = {3: "three", 4: "four", 5: "five", 6: "six", 8: "eight", 10: "ten"}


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

_ALT_BLOCK = '#| fig-alt:\n#|   - "An alt."\n#|   - "An alt."\n'


# --- values more than one test file uses ---

_INLINE = re.compile(r"(?<!`)`\{python\}[ \t]([^`\s](?:[^`\n]*[^`\s])?)`")

REAL_PROSE = check_site_figures.EXPECTED_PROSE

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


def _demo_1d() -> Replay:
    return load_replay(ARCHIVES / "demo_1d.npz")


def _demo_density() -> Replay:
    return load_replay(ARCHIVES / "demo_density.npz")


def _demo_multi_mass() -> Replay:
    return load_replay(ARCHIVES / "demo_multi_mass.npz")


# --- a guarded page's blocks and phrases ---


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


_PAGE_8 = SITE / "story/gravitational-echolocation.qmd"


def _population_manifest() -> dict:
    return load_manifest(REPO / "assets" / "echolocation_population_manifest.json")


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


# --- numbers in prose, pages 5-8: one binder per number ---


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


def _guarded_source(path: Path) -> str:
    """A guarded page's text with its line endings as written: ``read_text``
    would turn CRLF and a bare CR into LF before ``_control_problems`` saw
    them."""
    return path.read_bytes().decode("utf-8")


_U = "unsupported Markdown: "

"""Check the figure contract for the rendered site.

Pages draw their plots twice each, once per colour theme. Quarto wraps the
two outputs in elements with the classes `light-content` and `dark-content`,
and the site shows one at a time. A clip is embedded as two themed `<video>`
elements in one `<figure class="replay">`, which Quarto writes as
`class="replay figure"`. `EXPECTED_FIGURES` lists, for each page, its figures
in document order, each a plot or a clip. This check parses the rendered HTML
and requires, for every listed page:

- exactly two themed elements per figure, in document order light then dark,
  none carrying both theme classes and no plot wrapper nested inside another;
  a themed `<video>` inside a replay figure and outside any plot wrapper is a
  clip, any other themed element a plot wrapper, and each figure must be of the
  kind its manifest entry names;
- for a plot: exactly one image in each wrapper, declared 750 pixels wide and
  the figure's expected height, whose URL path (query and fragment dropped)
  names a file inside the site, the two files existing, different, and
  differing in content; exactly one `figcaption` in each wrapper, with the same
  text in both;
- for a clip: both videos in one replay figure whose classes are exactly
  `replay` and `figure`, with one non-empty `figcaption`; each video declared
  750 by the clip's height, with `controls`, `playsinline` and
  `preload="none"`, no `autoplay` or `loop`, a non-empty `aria-label` and an
  `aria-describedby` naming exactly one non-empty element on the page, the
  same for both themes; `src` and `poster` naming `media/<clip>.<theme>.mp4`
  and `.png`, light differing from dark; a poster that Pillow opens as a PNG,
  verifies and loads, at twice the declared size; and a stream that decodes
  (with the encoder, `clocks._video.probe`) as H.264 `yuv420p` at twice the
  declared size, 20 frames per second, `moov` before `mdat`, to the frame count
  the dwell schedule gives the clip's archive under `assets/replays/`, read
  once per clip;
- no clip, and no element its `aria-describedby` names, inside an element
  marked hidden (decision D39): a class in `HIDING_CLASSES`, the attribute
  `hidden`, `aria-hidden="true"`, an inline `display:none` or
  `visibility:hidden`, a `<template>`, a `<noscript>` or a `<details>` without
  `open`; and a description's text is counted only outside such elements
  (and outside `<style>` and `<script>`, whose contents are code), so
  a visible description element whose every word sits inside a nested hidden
  one fails as having text only inside a hidden element.

Three checks read a page's visible text: the text outside `<script>`,
`<style>` and `<pre>` and outside every element marked hidden as above (a
closed `<details>`, Quarto's code fold, among them), inline `<code>` included:

- no page, listed or not, may show `{python}` there: an inline expression that
  was not substituted renders as `<code>{python} ...</code>`;
- `EXPECTED_ALT` gives, for a listed page, the alt text of each plot in plot
  order (clips skipped), and both renderings of the n-th plot must carry exactly
  the n-th string;
- `EXPECTED_PROSE` gives, for a listed page, patterns for its computed
  sentences in rendered order, each found after the one before in the visible
  text of body paragraphs (inside a `<p>` with no `figcaption`, `li`, `td`,
  `th`, `dd`, `dt` or `blockquote` around it), outside `<code>`: so code never
  satisfies one, and neither does a caption, a heading, a list item (bare or
  as Pandoc's loose-list `<li><p>`), a table cell, a definition list or a
  quotation.

A fourth check reads a page's text one run at a time, a run being the text
that no tag but inline markup interrupts: the words of one paragraph, list
item, heading or table cell. `EXPECTED_CLAIMS` gives, for a listed page,
phrases that one run must hold, whole: no claim is put together from two
elements. Words are read casefolded, whatever the inline tags between them,
and the mark of a footnote reference is no word. Each claim is read:

- once in its home, or as often as the claim says (`Claim.inside`): the
  paragraphs or the list items of the one `<section>` with a given `id`, a
  `<p>` that is the section's own child, or an `<li>` of a `<ul>` that is (or
  a `<p>` that Pandoc puts in the item of a loose list). The check does not
  ask what hides an element. It reads a home only on a path it knows a reader
  is shown: from `<main>` down through sections to that element, every
  element carrying nothing but what Quarto writes there (`_PLAIN_ATTRIBUTES`,
  `_PLAIN_CLASSES`), and inside the element only through inline tags that
  carry no attribute (a link's `href` aside) and do not strike their text
  through (`<del>`, `<s>`). So a claim under a `hidden` or `aria-hidden`
  attribute, an inline style, a class such as `d-none`, a `<div>`, a closed
  `<details>` or a heading that opened another section is read nowhere, and
  fails;
- and a set number of times in all the page's runs (`Claim.shown`), hidden
  or not, code blocks and captions included: a copy beyond that number fails
  wherever it is.

Such a page may hold no `<style>` element but Pandoc's default styles
(`KNOWN_STYLES`) and link no stylesheet but the site's (`SITE_STYLESHEETS`),
since a rule in either can hide what the path shows; and the output must hold
one of each of the site's compiled stylesheets, so that the one the page links
is not a theme of its own. The page's source is pinned by tests for its
wording only; this check is what establishes where the rendered page shows
each claim, and that it reads it the number of times the claim is configured
with: `Claim.inside` times in its home and `Claim.shown` times on the whole
page (once each by default; "twin" is read three times in its home and four
on the page).

A key of any of the manifests that `EXPECTED_FIGURES` does not list is a
failure, and so is an `EXPECTED_ALT` entry with one string too few or too many
for the page's plots.

Alt coverage is a check of the manifests alone, which `main` reports beside
the site's failures (`_alt_coverage_failures`; `figure_failures` does not make
it): every page of `EXPECTED_FIGURES` with at least one plot must have an
`EXPECTED_ALT` entry, and no string of an entry may be blank.

A page not in the manifest must hold no themed element at all. Images outside
the wrappers are ignored. The output's `media/` must hold only
the clips and posters of the clips the manifest lists. When the manifest lists
a clip, the encoder is looked up once (its absence is one failure; the other
checks still run), the output's `replay.css` must be exactly `REPLAY_CSS`, and
each page with a clip must link it; a plot-only manifest needs neither.

Page 2 also holds the Match the clocks interactive (`_match_clocks_failures`).
Its section must be headed "Match the clocks" and hold the one widget root,
a hidden `div`; inside the root, the three "Show me" buttons, both sliders,
the status region, the worked example's text, the rows' heading, the band's
note and the map's heading must be shown once the script removes the root's
`hidden`; the one `script#match-clocks-data`, inside the
root and outside any `template` or `noscript`, must parse as JSON equal, value
for value, to the payload Python builds from the demo's archive; exactly one
classic script on the page must load `../match-clocks.js`, which the output
must hold byte for byte; the one no-JavaScript note must be a
`p` in a `noscript` in the section, outside the root, shown when scripts are
off and reading `WIDGET_TEXT["noscript"]`; and `MATCH_CLOCKS_PROSE` must read,
in order, in the shown paragraphs of the section before the root, its last
sentence in "Which worlds survive" before the figure that section must hold.

The limit. The check refuses only the markers above; it does not compute
visibility: a stylesheet rule, a script, an ancestor's opacity, an ancestor
that clips it (`clip-path`, or `overflow: hidden` on a box too small to hold
it) or any other marker can still hide a clip, and only the browser check
(Task 13), which looks at the painted page, finds those. It establishes that a
clip page links a `replay.css` holding exactly the canonical rule, not that the
rule takes effect: another stylesheet or a script can override it, and the
390-pixel browser check is what shows a clip shrinking with its column. No
stylesheet is parsed (decision D45). It establishes that a clip has the frame
count of its archive's schedule, not that its frames show that archive; the
full render, which redraws every clip from `assets/replays/` and fails the
build when it cannot, ties the published files to their inputs (decision D27).
The claim check has the same limit one step further out: it refuses a style or
stylesheet the site does not have, and reads no rule of the ones it has, so a
rule of the site's own stylesheets, or a script, can still hide a claim.

Run from the repo root, after rendering the site:

    cd site && uv run --frozen quarto render && cd ..
    uv run python scripts/check_site_figures.py
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import sys
import textwrap
import zlib
from collections import Counter
from collections.abc import Iterator, Sequence
from html.parser import HTMLParser
from itertools import takewhile
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote, urlsplit

from PIL import Image, UnidentifiedImageError

from clocks._match_clocks import WIDGET_TEXT, match_clocks_payload
from clocks._replay import load_replay
from clocks._video import FPS, EncoderNotFound, dwell_frames, find_encoder, probe
from clocks._worlds_figures import region_mass

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "site" / "_output"
ARCHIVES = ROOT / "assets" / "replays"
MEDIA = "media"  # the output's directory of clips and posters
HIDING_CLASSES = frozenset(
    {"d-none", "hidden", "invisible", "visually-hidden", "collapse"}
)
REPLAY_CSS = b"figure.replay video { max-width: 100%; height: auto; }\n"

THEMES = ("light", "dark")
EXPECTED_WIDTH = 750
_KINDS = ("plot", "clip")
_POSTER_ERRORS = (OSError, SyntaxError, ValueError, zlib.error)

# Elements with no end tag; one of these carrying a theme class wraps nothing.
_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"}
    | {"source", "track", "wbr"}
)
# Elements whose paragraphs are not body prose for `EXPECTED_PROSE`: a figure's
# caption; a list item, which Pandoc writes as `<li><p>` in a loose list; a
# table cell or header; a definition list's term or definition; and a block
# quote, which quotes rather than states. A computed sentence belongs in a
# paragraph of the page's own running text.
_NOT_BODY_TAGS = frozenset({"figcaption", "li", "td", "th", "dd", "dt", "blockquote"})
# Elements whose contents are code, never counted as a description's text.
_RAW_TEXT_TAGS = frozenset({"style", "script"})
# Elements that only mark up the words of a sentence: HTML's phrasing content,
# as far as Pandoc writes it. A run of text (`_Run`) ends at any other tag.
_PHRASING_TAGS = frozenset(
    {"a", "abbr", "b", "bdi", "bdo", "br", "cite", "code", "data", "del", "dfn"}
    | {"em", "i", "img", "ins", "kbd", "mark", "q", "s", "samp", "small", "span"}
    | {"strong", "sub", "sup", "time", "u", "var", "wbr"}
)
# What an element may carry on the path where a claim is read (`_is_plain`):
# the attributes Quarto 1.11.9 writes on `<main>`, on a section and on a link,
# and for `class` its values. Any other element may carry nothing. An attribute
# or class outside these is not known to leave the element shown, so the claim
# under it is not read. Measured on renders of Reproducibility: as it is, and
# with a note in the margin, for which Quarto adds the two layout classes to
# `<main>` and to the section that holds the note.
_LAYOUT_CLASSES = frozenset({"page-columns", "page-full"})
# Inline tags that show their text struck through, as Pandoc writes `~~text~~`
# (`<del>`): a claim through one is taken back, not shown.
_STRUCK_TAGS = frozenset({"del", "s"})
_PLAIN_ATTRIBUTES = {
    "main": frozenset({"class", "id", "tabindex"}),
    "section": frozenset({"class", "id"}),
    "a": frozenset({"href"}),
}
_PLAIN_CLASSES = {
    "main": _LAYOUT_CLASSES | {"content"},
    "section": _LAYOUT_CLASSES | {f"level{level}" for level in range(1, 7)},
}
# A claim's element, by `Claim.element`: what the messages call it, and the
# tags from its home section down to the element that holds its text. A list
# item's text is the item's own, or that of a paragraph Pandoc puts in it when
# the list is loose.
_ELEMENT_NAMES = {"p": "paragraphs", "li": "list items"}
_ELEMENT_PATHS = {"p": (("p",),), "li": (("ul", "li"), ("ul", "li", "p"))}
# SHA-256 of each `<style>` element a page with claims may hold, its text
# whitespace-folded: the default styles Pandoc writes into the head of a page
# with a code block (measured on a clean Quarto 1.11.9 render of a page whose
# front matter sets no CSS).
KNOWN_STYLES = frozenset(
    {"e21e5ab4f1fc2034f1b869570ad463985ed11c031ea298e835d4ad2266440a67"}
)
# The site's compiled stylesheets: the directory of each from the site's root,
# and its name around the hash Quarto gives it, which is of its text and
# differs from one machine to the next (measured: a macOS and a Linux render
# of the same sources). A page that sets its own theme links a compiled
# stylesheet of its own, told from the site's only by that hash (measured with
# Quarto 1.11.9), so the output must hold one of each
# (`_compiled_stylesheet_failures`).
_HASH = r"[0-9a-f]{32}"
_COMPILED_STYLESHEETS = (
    ("site_libs/bootstrap", "bootstrap-", ".min.css"),
    ("site_libs/bootstrap", "bootstrap-dark-", ".min.css"),
    ("site_libs/quarto-html", "quarto-syntax-highlighting-", ".css"),
    ("site_libs/quarto-html", "quarto-syntax-highlighting-dark-", ".css"),
)
# The stylesheets a page with claims may link, as paths from the site's root
# or as whole URLs: the ones a clean render of Reproducibility links, each the
# site's own and none set by the page.
SITE_STYLESHEETS = tuple(
    re.compile(pattern)
    for pattern in (
        *(
            rf"{directory}/{re.escape(prefix)}{_HASH}{re.escape(suffix)}"
            for directory, prefix, suffix in _COMPILED_STYLESHEETS
        ),
        r"site_libs/quarto-html/tippy\.css",
        r"site_libs/bootstrap/bootstrap-icons\.css",
        r"https://fonts\.googleapis\.com/css2\?family=[^\s\"'<>]+",
        r"styles\.css",
        r"replay\.css",
    )
)


class Fig(NamedTuple):
    """One figure on a page: its kind, declared image height, and a clip name."""

    kind: str
    height: int
    clip: str | None = None


# Page (relative to the output directory) -> its figures, in document order.
EXPECTED_FIGURES: dict[str, tuple[Fig, ...]] = {
    "index.html": (Fig("clip", 450, "demo_2d"),),
    "story/clocks-as-gravimeters.html": (Fig("plot", 420),),
    "story/one-clock-is-not-enough.html": (Fig("plot", 300),),
    "story/the-search.html": (
        Fig("clip", 450, "demo_1d"),
        Fig("plot", 540),
        Fig("plot", 540),
    ),
    "story/where-to-put-the-clocks.html": (
        Fig("plot", 400),
        Fig("clip", 450, "demo_2d"),
    ),
    "story/point-or-blob.html": (
        Fig("plot", 540),
        Fig("plot", 420),
        Fig("plot", 540),
        Fig("plot", 420),
        Fig("plot", 420),
    ),
    "story/two-hidden-masses.html": (
        Fig("clip", 500, "demo_multi_mass"),
        Fig("clip", 550, "demo_multi_mass_2d"),
        Fig("plot", 500),
        Fig("plot", 420),
    ),
    "story/how-many-masses.html": (
        Fig("plot", 420),
        Fig("clip", 420, "demo_model_comparison"),
        Fig("plot", 420),
        Fig("plot", 420),
    ),
    "story/gravitational-echolocation.html": (
        Fig("plot", 540),
        Fig("plot", 420),
        Fig("clip", 550, "demo_echolocation_3d"),
        Fig("plot", 540),
        Fig("plot", 540),
        Fig("plot", 420),
    ),
    "method/the-particle-filter.html": (Fig("plot", 540),),
    "reproduce/reproducibility.html": (Fig("plot", 420),),
}

# Page -> the alt text of each of its plots, in plot order; clips are skipped.
# Every page with a plot has an entry (`_alt_coverage_failures`).
EXPECTED_ALT: dict[str, tuple[str, ...]] = {
    "story/clocks-as-gravimeters.html": (
        "Line chart of tick rate against distance from a point mass, in "
        "simulation units. Three curves, one per mass, labeled M = 0.02, "
        "M = 0.05 and M = 0.1, each rise toward a horizontal line at a rate of 1 "
        "as the distance grows. The heavier the mass, the lower its curve.",
    ),
    "story/one-clock-is-not-enough.html": (
        "Three panels side by side with shared axes, position x across and mass M "
        "up. Each shades how plausible every world is after the first reading, "
        "relative to the most plausible one, and draws contours enclosing about 50% "
        "and 90% of the probability. The first panel uses "
        "the centre clock, the second the centre and right clocks, the third all "
        "three clocks. In every panel a circle marks the truth and a diamond its "
        "twin.",
    ),
    "story/the-search.html": (
        "Four panels in a two by two grid, position x across and mass M up, each "
        "titled with how many readings it follows. The top left panel shows a "
        "sample of the cloud of hypotheses before any reading, over the whole prior "
        "box, with an outline marking the weak-field limit. The other three, each "
        "zoomed to its own range, show the sample over shading and contours of the "
        "posterior computed on a grid for the same readings, enclosing about 50% "
        "and 90% of the posterior probability. A circle marks the truth in every "
        "panel.",
        "Two stacked line charts sharing a reading axis, position x above and mass "
        "M below. Each shows the weighted mean of the cloud after every reading, "
        "inside a shaded band one standard deviation either side, and a "
        "horizontal line labeled truth at the true value.",
    ),
    "story/where-to-put-the-clocks.html": (
        "Two square panels side by side, position x across and position y up, "
        "each showing eight clocks as squares, a dot at the true mass position "
        "and three circles. Every mass position on a circle gives one pair of "
        "clocks the same ratio of potentials as the true mass, and rings round "
        "two clocks, in the colour and line style of that circle, mark its "
        "pair. On the left the clocks are scattered, the three circles run off "
        "the edge of the box and show only as arcs, and they meet only at the "
        "true position. On the right the clocks stand in a row along the x "
        "axis, every circle is centred on the row, and each passes through both "
        "the true position and a diamond at its mirror image across the row.",
    ),
    "story/point-or-blob.html": (
        "A wide panel above three small line charts. The wide panel plots mass density "
        "along the track: the true profile, the pointwise median profile of a sample "
        "from the final posterior inside a shaded central band, and squares on the "
        "axis for the clocks. The three charts below, one each for centre, width and "
        "amplitude, show the posterior mean after each observation, with a band of one "
        "standard deviation, and a horizontal line at the true value.",
        "Line chart of tick rate against clock position. One curve is for a point "
        "mass, labeled point mass, and two are for Gaussian profiles of equal total "
        "mass at two widths, each labeled with its width. Each curve dips near the "
        "mass, and spreading the mass flattens and broadens the dip.",
        "Two stacked panels sharing a position axis along the track. The top panel "
        "plots two bell-shaped mass densities, the true profile, labeled truth with "
        "its width, and a narrower, taller twin, labeled with its own width, above "
        "squares on the axis for the clocks. The bottom panel shows, at each clock, "
        "the noise-free tick rate of the truth as a dot and of the twin as a diamond, "
        "with a vertical bar reaching one observation-noise standard deviation either "
        "side of the true rate.",
        "Stem plot along the track with a tick at each clock. At each clock two stems "
        "rise or fall from a dashed zero line: a dashed stem ending in an open diamond "
        "for the twin, set just left of the clock, and a solid stem ending in a filled "
        "circle for the fitted point mass, set just right. A wide shaded band spans "
        "one reading's noise either side of zero and a narrow one the noise of the "
        "averaged readings. A triangle marks the blob's centre.",
        "Scatter plot with width sigma across and amplitude A up. Small dots, a sample "
        "of the final cloud of hypotheses, slope down from left to right: wider "
        "hypotheses tend to have lower amplitudes. One larger dot marks the true width "
        "and amplitude.",
    ),
    "story/two-hidden-masses.html": (
        "Scatter plot of the position of mass one across and the position of mass two "
        "up, both over the prior range, with a legend. Small dots, a sample of the "
        "final cloud, all lie above a dashed diagonal line of equal positions; dots in "
        "a second colour, the same sample with its labels swapped, all lie below it. "
        "Two open rings mark the truth under either labeling, one on each side of the "
        "line. A diamond on the line marks the average over both labelings.",
        "Line chart of tick rate against position along the track, with a legend. One "
        "curve, with circles at the five clocks, is for the two demo masses; the "
        "other, with squares at the clocks, is for a single mass of their combined "
        "weight placed between them. The single mass makes one dip where the pair "
        "makes two, and at the five clocks the circles and squares differ by up to "
        "about three times the observation noise.",
    ),
    "story/how-many-masses.html": (
        "Strip chart for the one-mass case. For each candidate count, one, two "
        "and three masses, it shows the estimated posterior probability from "
        "every run on one fixed dataset. Circles are the main runs, 30 at 2,000 "
        "particles, ranked by value within each count, so that runs with equal "
        "values form a strip, with a line at their median. Diamonds are the "
        "four runs at ten times the particles. The true count is one.",
        "Strip chart for the two-mass case. For each candidate count, one, two "
        "and three masses, it shows the estimated posterior probability from "
        "every run on one fixed dataset. Circles are the main runs, 30 at 2,000 "
        "particles, ranked by value within each count, so that runs with equal "
        "values form a strip, with a line at their median. Diamonds are the "
        "four runs at ten times the particles. The true count is two.",
        "Two panels side by side. The left panel has position along the track "
        "across and mass up. Five clocks are filled squares on the axis and a "
        "candidate sixth clock is an open square. Two solid stems topped with "
        "dots mark the two masses of the truth; three dashed stems topped with "
        "open diamonds mark the three masses of the other world: two lighter "
        "masses either side of the left mass of the truth, and one almost on "
        "top of its right mass. The right panel has position along the track "
        "across and, up, the rate of the three-mass world minus that of the "
        "truth in standard errors, with a shaded band from minus one to plus "
        "one. The points at the five clocks sit at zero; the point at the sixth "
        "clock lies far above the band.",
    ),
    "story/gravitational-echolocation.html": (
        "Two stacked scatter plots sharing a logarithmic range axis in head "
        "circumradii, divided into six bands by vertical lines. The top panel "
        "plots each case of the population study by its direction error in "
        "degrees on a logarithmic axis, the bottom panel by its signed distance "
        "error as a fraction of the true distance, with a dashed line at zero. "
        "In each band a larger dot marks the median error and a vertical bar "
        "spans the middle half of the cases.",
        "Line chart on a logarithmic vertical axis of the largest absolute "
        "component, in the 26 orthonormal contrasts, of the noise-free rates "
        "an exterior mass of 0.080 gives the head along the range study's "
        "off-axis direction, against range in circumradii. The curve, labeled "
        "differential signal with its mass, falls as the range grows. A dashed "
        "horizontal line, labeled with one contrast's noise standard deviation, "
        "marks 0.001, and the region below it is shaded.",
        "Two stacked panels sharing a logarithmic range axis in circumradii, "
        "position error above and mass error below, each in model units on a "
        "logarithmic scale. Dots are individual runs. At each range a circle "
        "marks the median error and a square the median posterior standard "
        "deviation, each series joined by a line. A dashed line in each panel "
        "marks the pass limit, and counts along the top give the runs within "
        "both limits. At each range the square is drawn slightly left and the "
        "circle slightly right, for readability; both are medians at that "
        "same range.",
        "Four scatter panels in two rows, position on the left and mass on the "
        "right, each plotting a run's error against its claimed spread. The top "
        "panels show every run on logarithmic axes: circles for nearer ranges, "
        "squares for the second-farthest range and diamonds for the farthest, a "
        "dashed line where error equals spread, and a dotted box around the "
        "farthest runs. The bottom panels enlarge that box on linear axes and "
        "repeat only the squares and diamonds.",
        "Dot plot across six range bands on a logarithmic axis in head "
        "circumradii, with the vertical axis giving the share of cases inside "
        "the 95% interval. In each band a circle gives the share covering the "
        "true distance and a diamond the share covering the true mass, each "
        "with a vertical Wilson interval bar, set slightly apart. A dashed "
        "horizontal line marks the nominal 95%.",
    ),
    "method/the-particle-filter.html": (
        "Two stacked panels sharing an axis that numbers the observations. The "
        "top panel is a line chart of the final effective sample size after each "
        "observation, with a dot at each, and a dashed horizontal line labeled "
        "ESS target. The bottom panel draws the number of tempering stages each "
        "observation took as a step line, on a vertical axis of whole numbers.",
    ),
    "reproduce/reproducibility.html": (
        "Dot plot of success rate across six bands on a logarithmic range axis in "
        "head circumradii. Each band has a dot for the success rate, a vertical "
        "line for its Wilson interval, and a label above it giving the number of "
        "passes out of all cases in the band.",
    ),
}

# The sentences of `clocks._model_study`, as patterns: a probability rounded to
# two decimals, a run count, a comma-grouped particle count, a count's words.
_P = r"(?:0\.\d{2}|1\.00)"
_N = r"\d{1,3}(?:,\d{3})*"
_COUNT = r"(?:one mass|two masses|three masses)"
_SPREAD = re.compile(
    rf"Over \d+ runs with {_N} particles per candidate, the median estimated "
    rf"probability, rounded to two decimals, was {_P} for one mass, {_P} for two "
    rf"and {_P} for three; the runs ranged from {_P} to {_P}, {_P} to {_P} and "
    rf"{_P} to {_P}\."
)
_RANKING = re.compile(
    r"One mass led in \d+ of the \d+ runs, two masses in \d+ and three in \d+; "
    rf"with {_N} particles, in \d+, \d+ and \d+ of \d+\."
)
_VERDICT = re.compile(
    rf"Every run, at both budgets, ranked {_COUNT} first\."
    rf"|The runs disagree on which count ranks first: {_COUNT}(?:, {_COUNT})* "
    rf"and {_COUNT} each led in at least one run\."
    rf"|Most runs at each budget ranked {_COUNT} first, but {_COUNT} also led "
    r"in at least one run; these finite-particle estimates do not establish "
    r"the exact ranking or the size of the gap\."
    rf"|Most runs at each budget ranked {_COUNT} first, but {_COUNT} and "
    rf"{_COUNT} each also led in at least one run; these finite-particle "
    r"estimates do not establish the exact ranking or the size of the gap\."
)
_CLIP = re.compile(
    rf"The animated run above, inference seed \d+, ended at {_P} for two masses "
    rf"and {_P} for three; the \d+ runs below, at the same budget, ranged from "
    rf"{_P} to {_P} for two masses\."
)

# The population study's band counts and nominal intervals, then its overall rate.
_BAND = rf"\d+\.\d{{2}} to \d+\.\d{{2}}: \d+/\d+ \({_P} to {_P}\)"
_BANDS = re.compile(
    rf"By range band, in head circumradii, the runs that passed were {_BAND}"
    rf"(?:; {_BAND}){{5}}, each with a nominal 95% pointwise Wilson interval\."
)
_OVERALL_RATE = re.compile(
    rf"Weighting the six bands equally, the stratified estimate of the success "
    rf"rate over the whole declared population is {_P}; the preregistered "
    rf"stratified-bootstrap interval for it is not computed\."
)

# Page 1's scale sentence (`clocks._scale`): Earth's surface term to one decimal,
# and the ratio of the model's ceiling to it to one significant figure.
_SCALE = re.compile(
    r"At Earth’s surface, \|2Φ/c²\| is about [1-9]\.\d × 10⁻⁹\. This model "
    r"allows \|2Φ\| up to 0\.1, a ceiling about [1-9] × 10⁷ times Earth’s "
    r"surface value\."
)

# Page 2's sentences (`clocks._worlds_figures`): noise-free rates to six
# decimals, clock positions as `:g` prints them, separations in noise standard
# deviations to one decimal, and each world inside or outside the region the
# outer contour encloses, named by its percentage (`region_mass`).
_RATE = r"\d\.\d{6}"
_X = r"-?\d+(?:\.\d+)?"
_SIDE = r"(?:inside|outside)"
_TWIN = re.compile(
    rf"At the centre clock, both worlds give the noise-free rate {_RATE}\. "
    rf"At the clock at x = {_X}, they give {_RATE} and {_RATE}, \d+\.\d noise "
    rf"standard deviations apart; at x = {_X}, {_RATE} and {_RATE}, \d+\.\d "
    r"apart\."
)


def _surviving_pattern() -> re.Pattern[str]:
    """Return the pattern of page 2's surviving sentence, its percentage read
    from ``region_mass()`` now: a test that patches the contour levels calls
    this again rather than reading the pattern compiled at import."""
    region = rf"{round(100 * region_mass())}% region"
    return re.compile(
        rf"With the centre clock alone, the truth is {_SIDE} the {region} and its "
        rf"twin is {_SIDE} it\. With the centre and right clocks, they are {_SIDE} "
        rf"and {_SIDE}; with all three, {_SIDE} and {_SIDE}\."
    )


_SURVIVING = _surviving_pattern()

# Page 3's sentences (`clocks._worlds_figures`): a count of updates out of the
# run's readings; spreads as whole percents after the first reading and to one
# decimal after the last; narrowing factors and √n to one decimal, with the
# same reading count in all three places.
_MOVES = re.compile(
    r"In the run above, that step was taken during \d+ of the \d+ reading updates\."
)
_SPREAD_1D = re.compile(
    r"After the first reading, the standard deviation of the filter’s weighted "
    r"cloud is \d+% of the true value for x and \d+% for M; after (\d+) readings "
    r"it is \d+\.\d% and \d+\.\d%\. That is a narrowing by factors of \d+\.\d and "
    r"\d+\.\d, against √\1 ≈ \d+\.\d for averaging \1 independent, equally noisy "
    r"readings\."
)

# Page 5's sentences (`clocks._blob_figures`): gaps in noise standard
# deviations to two decimals, a clock or truth position as `:g` prints it,
# fitted position to two decimals, masses to four decimals, repeated-reading
# gaps to one decimal, the clock, reading and hypothesis counts, and a negative
# width-amplitude correlation to two decimals that does not round to zero.
_GAP = r"\d+\.\d{2}"
_POSITION = r"-?\d+\.\d{2}"
_TWIN_GAP = re.compile(
    r"The largest gap between the two profiles’ noise-free rates at any one "
    rf"clock is about {_GAP} noise standard deviations, at the clock at x = {_X}; "
    rf"across all \d+ clocks, their predicted rate vectors are about {_GAP} noise "
    r"standard deviations apart\."
)
_POINT_IMPOSTOR = re.compile(
    r"An actual point mass comes even closer than the Gaussian twin\. Fitted "
    r"to the blob’s noise-free predicted rates at these \d+ clocks, it lands "
    rf"at x = {_POSITION} with mass \d+\.\d{{4}} \(versus the blob’s total "
    rf"mass of \d+\.\d{{4}} at x = {_X}\)\. Its joint gap is {_GAP} noise "
    rf"units against {_GAP} for the twin(?: — closer at every clock)?\."
)
_POINT_READINGS = re.compile(
    r"Across all \d+ clocks, both gaps are smaller than one reading’s noise "
    r"scale\. Averaging (\d+) readings reduces that scale by √\1, putting the "
    r"fitted point \d+\.\d and the twin \d+\.\d average-reading noise units "
    r"from the truth\."
)
_RIDGE = re.compile(
    r"Across the \d+ hypotheses drawn, width and amplitude have a correlation of "
    r"-(?:0\.(?!00)\d{2}|1\.00): in this cloud, wider profiles tend to have "
    r"lower peaks\."
)

# Page 6's sentence (`clocks._labels_figure`): the label average and the two
# true positions, each to two decimals.
_LABEL_AVERAGE = re.compile(
    rf"Averaged over both labelings, the cloud puts each mass at x = {_POSITION}, "
    rf"on the diagonal, while the true masses sit at x = {_POSITION} and "
    rf"x = {_POSITION}\."
)

# Page 8's population mass sentence (`clocks._reach_figure`): the guess and the
# study's mass bounds to two decimals, the prior midpoint to four decimals, and
# the prior-pass, total and filter-pass counts.
_MASS = r"\d+\.\d{2}"
_POPULATION_MASS = re.compile(
    rf"In the population study, guessing {_MASS} — halfway between its mass "
    rf"bounds of {_MASS} and {_MASS} — passes every case on mass, though the "
    r"filter is never given those bounds\. The same guess as in the range "
    r"study, \d\.\d{4}, passes \d+ of \d+ cases on mass, against \d+ for the "
    r"filter, and every case the filter passed on position also passed on mass\."
)

# Page 8's population-study sentences (`clocks._reach_figure`): pass counts,
# the tolerances as `:g` prints them and the spacing in head circumradii to two
# decimals; each of six bands' median and middle half, angles to one decimal
# and distances as whole signed percents; the far-band saturation comparison
# with radii to two decimals and whole percents; and the verdict's band edges
# to two decimals, pass rate and 95% Wilson interval as whole percents,
# optional open clause, and largest direction median to one decimal.
_TOLERANCE = r"\d+(?:\.\d+)?"
_BAND_PASSES = re.compile(
    r"Nearest band first, \d+(?:, \d+)* and \d+ of the \d+ cases in each band "
    rf"passed, where passing means a straight-line position error of at most "
    rf"{_TOLERANCE} in model units \(one clock spacing, about \d+\.\d{{2}} head "
    rf"circumradii\) and a mass error of at most {_TOLERANCE}\."
)
_ANGLES = r"\d+\.\d° \(\d+\.\d–\d+\.\d°\)"
_DIRECTION = re.compile(
    r"Median angle between the estimated and true directions, nearest band first, "
    rf"with the middle half of cases in brackets: {_ANGLES}(?:; {_ANGLES}){{5}}\."
)
_SIGNED_INT = r"(?:[+−][1-9]\d*|0)"
_SHARES = rf"{_SIGNED_INT}% \({_SIGNED_INT} to {_SIGNED_INT}%\)"
_DISTANCE = re.compile(
    r"Median signed distance error, as a share of the true distance \(positive "
    r"means too far\), nearest band first, with the middle half in brackets: "
    rf"{_SHARES}(?:; {_SHARES}){{5}}\."
)
_NONNEG_SHARE = r"(?:\+[1-9]\d*|0)%"
_SATURATION = re.compile(
    r"A smaller percentage error in the farthest band need not mean better range "
    r"sensing\. In the two farthest bands, the filter placed the mass too far out "
    r"in \d+ of \d+ cases\. Its median estimates were \d+\.\d{2} and "
    r"(\d+\.\d{2}) head circumradii\. Even a fixed guess of \1 head circumradii "
    r"for every case in both bands would also show a drop: its median error "
    rf"falls from {_NONNEG_SHARE} in the second-farthest band to "
    rf"{_NONNEG_SHARE} in the farthest\. The median true distance in the "
    r"farthest band is closer to that guess\."
)
_PERCENT = r"(?:100|[1-9]?\d)%"
_REACH_VERDICT = re.compile(
    r"In this sample, the farthest band where most cases passed was "
    r"\d+\.\d{2} to \d+\.\d{2} head circumradii: \d+ of \d+ passed "
    rf"\({_PERCENT}; 95% Wilson interval {_PERCENT} to {_PERCENT}\)"
    r"(?:, leaving it open whether the true rate beats half)?\. "
    r"The largest median direction error was \d+\.\d°\."
)

# Page 8's range-study sentences (`clocks._echo_study`): a whole-number fold,
# ranges as `:g` prints them, run counts, error/spread values to two decimals;
# the mass guess and its error to four decimals, the true mass to three, and
# the tolerance.
_RANGE_SPREAD = re.compile(
    r"From the closest range to the farthest, the filter’s median claimed "
    r"position spread grows about \d+-fold alongside rising median position "
    r"error\."
)
_PAIRED_SPREAD = re.compile(
    r"Pairing each run’s error with its own claimed spread reverses the story "
    r"inside the two farthest ranges\. Overall across all \d+ runs, larger "
    r"errors go with wider spreads, yet inside both far ranges larger errors "
    rf"tend to come with smaller spreads\. At {_TOLERANCE} circumradii, the "
    r"run with the largest position error \(\d+\.\d{2} model units\) claimed "
    r"the smallest spread \(\d+\.\d{2}\), while the run with the smallest "
    r"error \(\d+\.\d{2}\) claimed the largest spread \(\d+\.\d{2}\)\."
)
_RANGE_MASS = re.compile(
    r"In the range study, a fixed guess halfway across the prior’s nominal mass "
    r"range, \d+\.\d{4}, would sit \d+\.\d{4} from the true mass of \d+\.\d{3}, "
    rf"inside the mass tolerance of {_TOLERANCE}\."
)

# Page 8's population-coverage and uncertainty-verdict sentences
# (`clocks._uncertainty_diagnostic`): whole percents (with D9 equal-endpoint
# range collapse), counts, and mass threshold as `:g` prints it.
_PERCENT_RANGE = rf"{_PERCENT}(?: to {_PERCENT})?"
_COVERAGE_SUMMARY = re.compile(
    r"Across all \d+ population cases, the 95% interval covered the true "
    rf"distance in \d+ cases \({_PERCENT}\) and the true mass in \d+ "
    rf"\({_PERCENT}\)\. Coverage stayed near 95% in the two closest bands "
    rf"\({_PERCENT_RANGE}\), dipped to {_PERCENT_RANGE} in the middle three "
    r"bands, and hit 100% \(all \d+ cases\) in the farthest band\."
)
_COVERAGE_SPLIT = re.compile(
    rf"Splitting at {_TOLERANCE}, the median of the study’s mass distribution, "
    r"shows where the misses fall: the 95% distance interval covered the true "
    rf"distance in \d+ of \d+ heavier-mass cases \({_PERCENT}\), against \d+ "
    rf"of \d+ lighter-mass cases \({_PERCENT}\)\."
)
_UNCERTAINTY_VERDICT = re.compile(
    r"The uncertainty checks add a caution: median position spread widens "
    r"with range, yet inside both far ranges larger errors tend to come with "
    rf"smaller spreads\. Across the population, the 95% intervals covered "
    rf"{_PERCENT} of distances and {_PERCENT} of masses\."
)

# Page 8's coda sentences (`clocks._coda`): powers of ten and values to two
# significant figures in Unicode superscripts, number words, durations in one
# unit, and orders of magnitude named in words.
_POWER = r"10⁻?[⁰¹²³⁴-⁹]+"
_VALUE = rf"\d\.\d × {_POWER}"
_WORD = r"[a-z]+"
_DURATION = r"about \d+ (?:seconds|minutes|hours|days|years)"
_ORDER = (
    r"more than (?:ten|a hundred|(?:a|ten|a hundred) "
    r"(?:thousand|million|billion|trillion))"
)
_ASSUMPTIONS = re.compile(
    r"Give the head a \d+ cm clock baseline, and assume that comparing two of her "
    rf"clocks has a fractional-frequency instability near {_POWER}/√τ and a "
    rf"systematic floor around {_POWER}\."
)
_KILOMETRES = r"\d{1,3}(?:,\d{3})* km"
_EARTH = re.compile(
    rf"Earth clears the assumed systematic floor by a factor of about {_WORD}: the "
    r"fractional frequency difference across her \d+ cm baseline is "
    rf"{_VALUE}\. Averaging brings it level with her clocks’ statistical noise, a "
    rf"signal-to-noise ratio of one, in {_DURATION}, the table’s sitting time; a "
    rf"ratio of {_WORD} takes {_WORD} times longer, {_DURATION}\. The same gravity "
    rf"predicts a fractional frequency gradient, g/c², of about {_VALUE} per "
    r"millimeter\."
)
_SUN = re.compile(
    r"Held static at one astronomical unit, the full solar gradient would give a "
    rf"fractional frequency difference across the baseline of {_VALUE}: "
    rf"{_DURATION} of averaging would bring it level with the statistical noise "
    r"alone, but it sits about \d+(?:\.\d)? times beneath the assumed systematic "
    r"floor\. From a chair on Earth, the tidal differential at its most favorable "
    rf"alignment is {_VALUE}, {_ORDER} times smaller again and {_ORDER} times "
    r"beneath the floor\."
)
_JUPITER = re.compile(
    rf"From a chair on Earth, Jupiter’s tidal differential is {_VALUE}, {_ORDER} "
    rf"times beneath the floor\. Held static {_KILOMETRES} from Jupiter’s center, "
    r"the head would see a fractional frequency difference across the baseline "
    rf"of {_VALUE}, about {_WORD} times the floor and about \d+\.\d times what "
    rf"Earth gives it from a chair, and {_DURATION} of averaging would bring it "
    r"level with the statistical noise\."
)
_HORIZON = re.compile(
    rf"Setting the static solar gradient against the {_POWER} floor gives the "
    r"head a detection horizon of about \d+\.\d{2} AU for a Sun-sized mass, and "
    rf"the Sun sits about {_WORD} times beyond it\. At the horizon, where the "
    r"leading signal only just reaches the floor, the curvature term that "
    r"separates mass from distance is weaker by a further factor of range over "
    rf"baseline, {_ORDER}\. Even at the Sun’s surface, {_KILOMETRES} from its "
    rf"center, that term is only {_VALUE}, {_ORDER} times beneath the floor\."
)

# Page 7's impersonator sentences (`clocks._impersonator`): the solved world's
# masses, their total and its positions to four decimals; the truth's masses,
# their total and its positions, the fixed light mass and the sixth clock's
# position as `:g` prints them; a power of ten as superscripts; the rounded
# world's gap bound to two decimals; and the sixth clock's gap to one decimal
# with its direction.
_FOUR = r"\d\.\d{4}"
_X4 = r"-?\d+\.\d{4}"
_COUNTING = re.compile(
    r"A three-mass world has six numbers to choose, a position and a mass for each, "
    r"and the five clocks give five readings to match, so there is room for a whole "
    r"family of three-mass worlds whose noise-free readings all match the truth’s\. "
    rf"The figure shows one member, found by fixing the lightest mass at {_X} and "
    r"solving for the other five numbers\."
)
_WORLD = re.compile(
    rf"The world in the figure has masses {_FOUR}, {_FOUR} and {_FOUR} at x = "
    rf"{_X4}, {_X4} and {_X4}, where the truth has {_X} at x = {_X} and {_X} at "
    rf"x = {_X}; its masses add up to {_FOUR}, against the truth’s {_X}\."
)
_MATCH = re.compile(
    r"As solved, before rounding, its noise-free rates at the five clocks differ "
    r"from the truth’s by less than 10⁻?[⁰¹²³⁴⁵⁶⁷⁸⁹]+ standard errors of the average "
    r"of \d+ readings; with the values rounded as printed here, by less than "
    r"\d+\.\d{2}\."
)
_SIXTH = re.compile(
    rf"At a sixth clock at x = {_X}, on the same line, the three-mass world’s clock "
    r"would tick (?:faster|slower) than the truth’s by \d+\.\d standard errors of "
    r"the same average\."
)

# Page -> patterns for its computed sentences, in rendered order.
EXPECTED_PROSE: dict[str, tuple[re.Pattern[str], ...]] = {
    "story/clocks-as-gravimeters.html": (_SCALE,),
    "story/one-clock-is-not-enough.html": (_TWIN, _SURVIVING),
    "story/the-search.html": (_MOVES, _SPREAD_1D),
    "story/point-or-blob.html": (
        _TWIN_GAP,
        _POINT_IMPOSTOR,
        _POINT_READINGS,
        _RIDGE,
    ),
    "story/two-hidden-masses.html": (_LABEL_AVERAGE,),
    "story/how-many-masses.html": (
        _SPREAD,
        _RANKING,
        _VERDICT,
        _CLIP,
        _SPREAD,
        _RANKING,
        _VERDICT,
        _COUNTING,
        _WORLD,
        _MATCH,
        _SIXTH,
    ),
    "story/gravitational-echolocation.html": (
        _BAND_PASSES,
        _DIRECTION,
        _DISTANCE,
        _SATURATION,
        _RANGE_SPREAD,
        _PAIRED_SPREAD,
        _COVERAGE_SUMMARY,
        _COVERAGE_SPLIT,
        _RANGE_MASS,
        _POPULATION_MASS,
        _REACH_VERDICT,
        _UNCERTAINTY_VERDICT,
        _ASSUMPTIONS,
        _EARTH,
        _SUN,
        _JUPITER,
        _HORIZON,
    ),
    "reproduce/reproducibility.html": (_BANDS, _OVERALL_RATE),
}


class Claim(NamedTuple):
    """A phrase one element of a page must hold, where, and how often its
    home and the page's whole text read it."""

    phrase: str
    home: str  # the ``id`` of the section whose own elements hold it
    element: str  # "p", a paragraph of that section, or "li", an item of its list
    shown: int = 1  # how many times all the page's text reads it
    inside: int = 1  # how many of those times are in its home


# Reproducibility's four pinned passages, each as the rendered page reads it: a
# link is its label, a code span its text, and an apostrophe is typographic.
# Tests tie each to the source passage word for word
# (tests/test_check_site_claims.py).
_DEPLOY_ITEM = (
    "site.yml is triggered by each push to main and re-renders and redeploys "
    "this site, so every figure and animation is redrawn at deploy time: the "
    "six animations and the density, range-study, paired-spread, "
    "population-study, direction-and-distance and population-coverage figures "
    "from committed data files; the figures on One Clock Is Not Enough and "
    "The Search, the ridge figure on Point or Blob? and the label-switching "
    "figure on Two Hidden Masses from the committed replay archives; the "
    "figure on Where to Put the Clocks and the twin-profile and "
    "point-comparison figures on Point or Blob? from a committed replay "
    "archive and the library; and the rest by running the model again from "
    "source."
)
_REPLAY_FIGURES = (
    "The twin-profile figure on Point or Blob? computes noise-free rates by "
    "quadrature at the demo_density archive’s clocks, for its truth and for a "
    "twin profile set in the library (TWIN_PROFILE in "
    "src/clocks/_blob_figures.py); the point-comparison figure there fits one "
    "point mass to the same true rates by least squares with an analytic "
    "Jacobian (fit_point_impostor in the same file), with no inference run: "
    "it lands at x = 1.4989 with M = 0.05099, against the blob’s total mass "
    "of 0.05013, and its largest one-clock gap is 0.488 noise standard "
    "deviations at x = 6, against 0.522 for the fixed Gaussian; the ridge "
    "figure there draws that archive’s final cloud. The label-switching "
    "figure on Two Hidden Masses draws the demo_multi_mass archive’s final "
    "cloud and its reflection."
)
_POPULATION_DEPARTURES = (
    "The implementation departs from the August design. One figure and "
    "computed prose replace the six-row table. The overall estimate omits the "
    "stratified-bootstrap interval, and the report omits secondary metrics, "
    "Fisher diagnostics, and further figures. The runner has no checkpoint, "
    "resume, or figure-rendering subcommand. For each case, the result stores "
    "the posterior mean, the two errors, and the pass flags alongside the case "
    "identifiers, band index, range, and mass. The manifest holds the truth "
    "position and seeds. The files are "
    "assets/echolocation_population_{manifest,study}.json in place of "
    "docs/reliability/echolocation_population_v1_{manifest,results}.json. The "
    "pass rule and both errors follow the preregistration. The position error "
    "uses floating-point subtraction for the residuals, then a fixed 40-digit "
    "decimal calculation for the norm before conversion back to float. The "
    "story’s account of the study is on Gravitational Echolocation, whose "
    "direction-and-distance figure is drawn from each case’s stored posterior "
    "mean and the manifest’s true position."
)
_UNCERTAINTY_DIAGNOSTIC = (
    "The four-file population release above is unchanged, and it stored no "
    "spreads, intervals or clouds. The coverage figure and sentences on "
    "Gravitational Echolocation come from a separate post-release diagnostic, "
    "assets/echolocation_population_uncertainty.json, which reran the same "
    "384 cases of the same manifest and recorded, for each case, the final "
    "cloud’s standard deviations, its central 95% intervals for distance and "
    "for each coordinate and the mass, whether each interval covered the "
    "truth, and its effective sample size and number of distinct particles. "
    "On the recording machine its posterior means matched the release’s "
    "exactly; that is a consistency check, not proof that the original clouds "
    "were identical. CI checks the file’s SHA-256, its match to the release’s "
    "means, its interval bounds and its coverage flags, without rerunning "
    "inference on Linux, where cross-platform drift is unmeasured."
)

# Page -> the claims it must show (`_claim_failures`). Each passage is one
# claim, whole, so no clause of it can go. A whole passage cannot catch a
# second, different sentence on its subject ("The ridge is drawn by hand."),
# so the word that names each subject is a claim too, with the number of
# times the rendered page reads it (measured on a clean render). The "Replay
# data" paragraph names the surviving-worlds figure once. It and the CI list
# each name the ridge, label-switching and point-comparison figures once. The
# list reads "twin" once and the paragraph three times: the twin-profile
# figure, a twin profile and ``TWIN_PROFILE``. The uncertainty subsection
# names the post-release diagnostic once.
EXPECTED_CLAIMS: dict[str, tuple[Claim, ...]] = {
    "reproduce/reproducibility.html": (
        Claim(_DEPLOY_ITEM, "ci", "li"),
        Claim("redrawn at deploy time", "ci", "li"),
        Claim(_REPLAY_FIGURES, "sec-figures", "p"),
        Claim("surviving-worlds", "sec-figures", "p"),
        Claim("twin", "sec-figures", "p", 4, inside=3),
        Claim("ridge", "sec-figures", "p", 2),
        Claim("label-switching", "sec-figures", "p", 2),
        Claim("point-comparison", "sec-figures", "p", 2, inside=1),
        Claim(_POPULATION_DEPARTURES, "sec-population-study", "p"),
        Claim("the implementation departs", "sec-population-study", "p"),
        Claim("August design", "sec-population-study", "p"),
        Claim("direction-and-distance figure", "sec-population-study", "p"),
        Claim(_UNCERTAINTY_DIAGNOSTIC, "sec-population-uncertainty", "p"),
        Claim("post-release diagnostic", "sec-population-uncertainty", "p", 1),
    ),
}

# Page 2's interactive (`_match_clocks_failures`), and the script the output
# must ship byte for byte.
MATCH_CLOCKS_PAGE = "story/one-clock-is-not-enough.html"
MATCH_CLOCKS_SCRIPT = ROOT / "site" / "match-clocks.js"
_ASCII_WHITESPACE = " \t\n\f\r"
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
# The eight sentences of its introduction, then the one that bridges to the
# figure under "Which worlds survive", as the rendered page reads them:
# whitespace-folded, a link as its text and an apostrophe typographic.
MATCH_CLOCKS_PROSE: tuple[str, ...] = (
    "Before reading on, try it.",
    "Here the clocks sit at x = -5, 0 and 5, each one unit to the side of the "
    "line the mass lies on.",
    "Each clock has a target rate: the rate the hidden mass gives it, without noise.",
    "A real reading is that rate plus random noise whose standard deviation is "
    "the observation noise σ, a typical size rather than a bound: a single "
    "reading can land farther than σ from the rate.",
    "Below, you place a candidate mass on the line.",
    "For each clock, the interactive draws a bar: the rate your guess predicts "
    "minus that clock’s target, in units of σ.",
    "A shaded band of ±1σ marks what counts as close, and a guess fits when at "
    "least one clock is in use and the bar of every clock in use lies inside "
    "the band.",
    "Some guesses are outside the model: a mass too heavy for its distance from "
    "any of the three clocks would push that clock past the weak-field limit, "
    "and the model refuses such a world even when that clock is not in use.",
    "It is the question the interactive above asked, now put to that noisy "
    "reading rather than to the noise-free target rates.",
)

# Dropped text (inline code, hidden elements, scripts) leaves this in the prose
# stream, so a sentence interrupted by excluded content cannot match across it.
_PROSE_GAP = "\x00"
_CLAIM_WORD = re.compile(r"[^\W_]+")


class _Open:
    """An open element whose end is found by counting its own tag."""

    def __init__(self, tag: str, serial: int) -> None:
        self.tag = tag
        self.serial = serial  # the order in which tracked elements opened
        self.depth = 1


class _Wrapper(_Open):
    """One plot wrapper: an element carrying a theme class, and what it contains."""

    def __init__(self, tag: str, themes: list[str], serial: int) -> None:
        super().__init__(tag, serial)
        self.themes = themes
        self.nested = False
        self.images: list[dict[str, str | None]] = []
        self.captions: list[str] = []


class _Video:
    """One clip rendering: a themed ``<video>`` inside a replay figure."""

    tag = "video"

    def __init__(
        self,
        themes: list[str],
        attrs: dict[str, str | None],
        figure: int,
        hidden_by: str | None,
    ) -> None:
        self.themes = themes
        # A boolean attribute is present when its key is: bare (None), as
        # Quarto writes it (""), or with any other value, as HTML reads it.
        self.attrs = attrs
        self.figure = figure  # index into the parser's replay_* lists
        self.hidden_by = hidden_by


class _ReplayFigure(_Open):
    def __init__(self, index: int, serial: int) -> None:
        super().__init__("figure", serial)
        self.index = index


class _Hider(_Open):
    def __init__(self, tag: str, start_tag: str, serial: int) -> None:
        super().__init__(tag, serial)
        self.start_tag = start_tag


class _Text:
    """The text of one element carrying an ``id``, and what hides it.

    ``parts`` holds only the text outside every hiding element that opened
    inside this one, and outside ``<style>`` and ``<script>``;
    ``hidden_text_by`` is the start tag of the first such hiding element that
    held text, or ``None``.
    """

    def __init__(self, hidden_by: str | None) -> None:
        self.parts: list[str] = []
        self.hidden_by = hidden_by
        self.hidden_text_by: str | None = None

    @property
    def text(self) -> str:
        return " ".join("".join(self.parts).split())


class _TextElement(_Open):
    def __init__(self, tag: str, entry: _Text, serial: int) -> None:
        super().__init__(tag, serial)
        self.entry = entry


class _FigureParser(HTMLParser):
    """Collect each page's themed elements and what the checks need about them.

    Any element whose class list names `light-content` or `dark-content` is
    themed: a clip rendering if it is a `<video>` that opens inside a replay
    figure (a `<figure>` whose class list holds `replay`) and outside any plot
    wrapper, else a plot wrapper. A wrapper's end is found by counting its own
    tag, so a `section` wrapper with `div`s inside closes at its own
    `</section>`; replay figures, hiding elements and elements with an `id` are
    tracked the same way. Images belong to the innermost open wrapper; a
    `figcaption` to the innermost open wrapper or replay figure; a wrapper that
    opens while another is open is marked as nested.
    """

    def __init__(self) -> None:
        super().__init__()
        self.themed: list[_Wrapper | _Video] = []
        self.replay_captions: list[list[str]] = []
        self.replay_classes: list[list[str]] = []
        self.texts: dict[str, list[_Text]] = {}
        self.stylesheets: list[str] = []
        self._open: list[_Wrapper] = []
        self._figures: list[_ReplayFigure] = []
        self._hiders: list[_Hider] = []
        self._text_elements: list[_TextElement] = []
        self._caption: tuple[list[str], list[str]] | None = None
        self._serial = 0
        self._in_raw_text = 0  # inside a <style> or <script>, whose text is code
        self._in_pre = 0
        self._in_code = 0
        self._in_paragraph = 0  # inside a <p>
        # open elements of each of `_NOT_BODY_TAGS`, by tag
        self._not_body = dict.fromkeys(_NOT_BODY_TAGS, 0)
        self._visible: list[str] = []  # text a reader sees, inline code included
        # The same in body paragraphs only: inside a <p> and outside every
        # element of `_NOT_BODY_TAGS`, without inline code.
        self._prose: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _RAW_TEXT_TAGS:
            self._in_raw_text += 1
        if tag == "pre":
            self._in_pre += 1
        if tag == "code":
            self._in_code += 1
        if tag == "p":
            self._in_paragraph += 1
        if tag in self._not_body:
            self._not_body[tag] += 1
        for element in self._tracked():
            if element.tag == tag:
                element.depth += 1
        self._serial += 1
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        start_tag = self.get_starttag_text() or f"<{tag}>"
        marked = _is_marked_hidden(tag, attributes, classes)
        if self._hiders:
            hidden_by: str | None = self._hiders[0].start_tag
        else:
            hidden_by = start_tag if marked else None
        void = tag in _VOID_TAGS
        if marked and not void:
            self._hiders.append(_Hider(tag, start_tag, self._serial))
        if (
            tag == "link"
            and "stylesheet" in (attributes.get("rel") or "").lower().split()
        ):
            self.stylesheets.append(attributes.get("href") or "")
        if attributes.get("id") is not None:
            self._start_text(tag, attributes["id"] or "", hidden_by, void)
        themes = [theme for theme in THEMES if f"{theme}-content" in classes]
        if themes:
            self._start_themed(tag, themes, attributes, hidden_by, void)
        elif self._open and tag == "img":
            self._open[-1].images.append(attributes)
        elif tag == "figcaption":
            self._start_caption()
        if tag == "figure" and "replay" in classes:
            index = len(self.replay_classes)
            self.replay_classes.append(classes)
            self.replay_captions.append([])
            self._figures.append(_ReplayFigure(index, self._serial))

    def handle_endtag(self, tag: str) -> None:
        if tag in _RAW_TEXT_TAGS and self._in_raw_text:
            self._in_raw_text -= 1
        if tag == "pre" and self._in_pre:
            self._in_pre -= 1
        if tag == "code" and self._in_code:
            self._in_code -= 1
        if tag == "p" and self._in_paragraph:
            self._in_paragraph -= 1
        if self._not_body.get(tag):
            self._not_body[tag] -= 1
        if tag == "figcaption" and self._caption is not None:
            sink, parts = self._caption
            sink.append(" ".join("".join(parts).split()))
            self._caption = None
        for element in self._tracked():
            if element.tag == tag:
                element.depth -= 1
        self._open = [e for e in self._open if e.depth > 0]
        self._figures = [e for e in self._figures if e.depth > 0]
        self._hiders = [e for e in self._hiders if e.depth > 0]
        self._text_elements = [e for e in self._text_elements if e.depth > 0]

    def handle_data(self, data: str) -> None:
        if self._caption is not None:
            self._caption[1].append(data)
        if self._in_raw_text:
            self._prose.append(_PROSE_GAP)
            return  # style and script contents are not description text
        if not self._hiders and not self._in_pre:
            self._visible.append(data)
            body = self._in_paragraph and not any(self._not_body.values())
            self._prose.append(data if body and not self._in_code else _PROSE_GAP)
        else:
            self._prose.append(_PROSE_GAP)
        for element in self._text_elements:
            inner = next((h for h in self._hiders if h.serial > element.serial), None)
            if inner is None:
                element.entry.parts.append(data)
            elif data.strip() and element.entry.hidden_text_by is None:
                element.entry.hidden_text_by = inner.start_tag

    @property
    def visible_text(self) -> str:
        """The page's visible text, whitespace-normalised (see the module doc)."""
        return " ".join("".join(self._visible).split())

    @property
    def prose_text(self) -> str:
        """The visible text of body paragraphs (inside a ``<p>``, outside every
        element of ``_NOT_BODY_TAGS``) outside inline ``<code>``,
        whitespace-normalised; any other text leaves a gap."""
        return " ".join("".join(self._prose).split())

    def _tracked(self) -> Iterator[_Open]:
        yield from self._open
        yield from self._figures
        yield from self._hiders
        yield from self._text_elements

    def _start_text(
        self, tag: str, element_id: str, hidden_by: str | None, void: bool
    ) -> None:
        entry = _Text(hidden_by)
        self.texts.setdefault(element_id, []).append(entry)
        if not void:
            self._text_elements.append(_TextElement(tag, entry, self._serial))

    def _start_themed(
        self,
        tag: str,
        themes: list[str],
        attributes: dict[str, str | None],
        hidden_by: str | None,
        void: bool,
    ) -> None:
        if tag == "video" and self._figures and not self._open:
            figure = self._figures[-1].index
            self.themed.append(_Video(themes, attributes, figure, hidden_by))
            return
        wrapper = _Wrapper(tag, themes, self._serial)
        wrapper.nested = bool(self._open)
        self.themed.append(wrapper)
        if not void:
            self._open.append(wrapper)

    def _start_caption(self) -> None:
        wrapper = self._open[-1] if self._open else None
        figure = self._figures[-1] if self._figures else None
        if figure is not None and (wrapper is None or figure.serial > wrapper.serial):
            self._caption = (self.replay_captions[figure.index], [])
        elif wrapper is not None:
            self._caption = (wrapper.captions, [])


def _is_marked_hidden(
    tag: str, attributes: dict[str, str | None], classes: list[str]
) -> bool:
    """Whether the start tag carries one of decision D39's hiding markers."""
    if tag in ("template", "noscript"):
        return True
    if tag == "details" and "open" not in attributes:
        return True
    if HIDING_CLASSES.intersection(classes) or "hidden" in attributes:
        return True
    if attributes.get("aria-hidden") == "true":
        return True
    style = "".join((attributes.get("style") or "").lower().split())
    return "display:none" in style or "visibility:hidden" in style


class _Element(NamedTuple):
    """An open element, for the claim check."""

    tag: str
    attributes: dict[str, str | None]
    start_tag: str


class _Run:
    """One run of a page's text: what no tag but inline markup interrupts.

    ``path`` is the open elements down to the one whose text this is, the
    innermost that is not inline markup. ``text`` is all of the run. ``shown``
    is the same with a gap for the text inside an inline element that is not
    plain (`_is_plain`), and ``broken_by`` is the start tag of the first such
    element that held text.
    """

    def __init__(self, path: tuple[_Element, ...]) -> None:
        self.path = path
        self.text: list[str] = []
        self.shown: list[str] = []
        self.broken_by: str | None = None


class _ClaimParser(HTMLParser):
    """Collect a page's text in runs (`_Run`), with its ``id``s, the text of
    its ``<style>`` elements and the stylesheets it links.

    Every element with an end tag is kept on a stack until that end tag, or
    the end tag of an element around it, so a run knows what it is inside.
    The contents of ``<script>`` and ``<style>`` are code, in no run, and so
    is the mark of a footnote reference (a ``<sup>`` inside Pandoc's
    ``a.footnote-ref``). A ``<br>`` separates words.
    """

    def __init__(self) -> None:
        super().__init__()
        self.runs: list[_Run] = []
        self.ids: Counter[str] = Counter()
        self.styles: list[str] = []
        self.stylesheets: list[str] = []
        self._stack: list[_Element] = []
        self._run: _Run | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids[attributes["id"] or ""] += 1
        if tag not in _PHRASING_TAGS:
            self._run = None
        elif tag == "br" and self._run is not None:
            self._run.text.append(" ")
            self._run.shown.append(" ")
        rel = (attributes.get("rel") or "").lower().split()
        if tag == "link" and "stylesheet" in rel:
            self.stylesheets.append(attributes.get("href") or "")
        if tag == "style":
            self.styles.append("")
        if tag not in _VOID_TAGS:
            start_tag = " ".join((self.get_starttag_text() or f"<{tag}>").split())
            self._stack.append(_Element(tag, attributes, start_tag))

    def handle_endtag(self, tag: str) -> None:
        if tag not in _PHRASING_TAGS:
            self._run = None
        for index in reversed(range(len(self._stack))):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        inside = self._stack[-1].tag if self._stack else ""
        if inside == "style":
            self.styles[-1] += data
        if inside in _RAW_TEXT_TAGS or self._in_a_footnote_mark():
            return
        if self._run is None:
            self._run = _Run(self._path())
            self.runs.append(self._run)
        run = self._run
        run.text.append(data)
        broken = next(
            (e for e in self._stack[len(run.path) :] if not _is_plain(e)), None
        )
        run.shown.append(data if broken is None else _PROSE_GAP)
        if broken is not None and run.broken_by is None and data.strip():
            run.broken_by = broken.start_tag

    def _path(self) -> tuple[_Element, ...]:
        """The stack down to its innermost element that is not inline markup."""
        length = len(self._stack)
        while length and self._stack[length - 1].tag in _PHRASING_TAGS:
            length -= 1
        return tuple(self._stack[:length])

    def _in_a_footnote_mark(self) -> bool:
        for index, element in enumerate(self._stack):
            classes = (element.attributes.get("class") or "").split()
            if element.tag == "a" and "footnote-ref" in classes:
                return any(inner.tag == "sup" for inner in self._stack[index + 1 :])
        return False


def _is_plain(element: _Element) -> bool:
    """Whether the element carries nothing but what Quarto writes on it, and
    does not strike its text through."""
    attributes = _PLAIN_ATTRIBUTES.get(element.tag, frozenset())
    classes = _PLAIN_CLASSES.get(element.tag, frozenset())
    carried = (element.attributes.get("class") or "").split()
    return (
        element.tag not in _STRUCK_TAGS
        and set(element.attributes) <= attributes
        and set(carried) <= classes
    )


def _is_in_home(run: _Run, claim: Claim) -> bool:
    """Whether the run is the text of one of the claim's home elements.

    Its path from ``<main>`` must be sections, the last of them the home,
    then the tags of the claim's element (`_ELEMENT_PATHS`), and every
    element on it plain: nothing stands between, and nothing on the way is
    marked in a way that could hide it.
    """
    tags = [element.tag for element in run.path]
    if "main" not in tags:
        return False
    path = run.path[tags.index("main") :]
    sections = list(takewhile(lambda element: element.tag == "section", path[1:]))
    below = tuple(element.tag for element in path[1 + len(sections) :])
    return (
        bool(sections)
        and sections[-1].attributes.get("id") == claim.home
        and below in _ELEMENT_PATHS[claim.element]
        and all(map(_is_plain, path))
    )


def figure_failures(output_dir: Path) -> list[str]:
    """Return one message per violated rule across the manifest and the site."""
    failures = _manifest_failures()
    lists_a_clip = bool(_listed_clips())
    encoder: str | None = None
    if lists_a_clip:
        try:
            encoder = find_encoder()
        except EncoderNotFound as error:
            failures.append(f"clips cannot be decoded: {error}")
    for page, figures in EXPECTED_FIGURES.items():
        path = output_dir / page
        if not path.is_file():
            failures.append(f"{page}: page is missing from {output_dir}")
            continue
        failures.extend(_page_failures(page, path, figures, output_dir, encoder))
    failures.extend(_unlisted_page_failures(output_dir))
    failures.extend(_unsubstituted_failures(output_dir))
    failures.extend(_media_set_failures(output_dir))
    if lists_a_clip:
        failures.extend(_stylesheet_failures(output_dir))
    if any(EXPECTED_CLAIMS.get(page) for page in EXPECTED_FIGURES):
        failures.extend(_compiled_stylesheet_failures(output_dir))
    return failures


def _manifest_failures() -> list[str]:
    """Every page the alt, prose and claim manifests name must be a listed page."""
    return [
        f"{page}: in {name} but not in EXPECTED_FIGURES"
        for name, manifest in (
            ("EXPECTED_ALT", EXPECTED_ALT),
            ("EXPECTED_PROSE", EXPECTED_PROSE),
            ("EXPECTED_CLAIMS", EXPECTED_CLAIMS),
        )
        for page in manifest
        if page not in EXPECTED_FIGURES
    ]


def _alt_coverage_failures() -> list[str]:
    """Every page with a plot needs an ``EXPECTED_ALT`` entry, none of it blank.

    A check of the manifests alone, which ``main`` reports with
    ``figure_failures``. It is not called inside ``figure_failures``, whose
    fixture tests build pages without alt text on purpose.
    """
    failures: list[str] = []
    for page, figures in EXPECTED_FIGURES.items():
        alts = EXPECTED_ALT.get(page)
        plots = sum(figure.kind == "plot" for figure in figures)
        if alts is None and plots:
            failures.append(f"{page}: has {plots} plot(s) but no EXPECTED_ALT entry")
        failures.extend(
            f"{page}: alt {number} is blank"
            for number, alt in enumerate(alts or (), start=1)
            if not alt.strip()
        )
    return failures


def _listed_clips() -> set[str]:
    return {
        str(figure.clip)
        for figures in EXPECTED_FIGURES.values()
        for figure in figures
        if figure.kind == "clip"
    }


def _parse(path: Path) -> _FigureParser:
    parser = _FigureParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def _unlisted_page_failures(output_dir: Path) -> list[str]:
    failures: list[str] = []
    for path in sorted(output_dir.rglob("*.html")):
        relative = path.relative_to(output_dir)
        if "site_libs" in relative.parts or relative.as_posix() in EXPECTED_FIGURES:
            continue
        parser = _parse(path)
        if parser.themed:
            failures.append(
                f"{relative.as_posix()}: not in the figure manifest, "
                f"but has {len(parser.themed)} theme wrapper(s)"
            )
    return failures


def _unsubstituted_failures(output_dir: Path) -> list[str]:
    """No page, listed or not, may show an unsubstituted inline expression."""
    failures: list[str] = []
    for path in sorted(output_dir.rglob("*.html")):
        relative = path.relative_to(output_dir)
        if "site_libs" in relative.parts:
            continue
        if "{python}" in _parse(path).visible_text:
            failures.append(
                f"{relative.as_posix()}: unsubstituted {{python}} in visible text"
            )
    return failures


def _media_set_failures(output_dir: Path) -> list[str]:
    """Every entry directly inside the output's media/ must be a listed clip's."""
    directory = output_dir / MEDIA
    if not directory.is_dir():
        return []
    expected = {
        f"{clip}.{theme}.{suffix}"
        for clip in _listed_clips()
        for theme in THEMES
        for suffix in ("mp4", "png")
    }
    return [
        f"{MEDIA}/{entry.name}: not one of the site's clips and posters"
        for entry in sorted(directory.iterdir())
        if entry.name not in expected
    ]


def _stylesheet_failures(output_dir: Path) -> list[str]:
    path = output_dir / "replay.css"
    if not path.is_file():
        return ["replay.css: missing from the site"]
    if path.read_bytes() != REPLAY_CSS:
        return ["replay.css: not the canonical rule"]
    return []


def _page_failures(
    page: str,
    path: Path,
    figures: tuple[Fig, ...],
    output_dir: Path,
    encoder: str | None,
) -> list[str]:
    parser = _parse(path)
    failures = _figure_list_failures(page, parser, figures, path, output_dir, encoder)
    has_a_clip = any(figure.kind == "clip" for figure in figures)
    if has_a_clip and not _links_the_replay_stylesheet(
        parser.stylesheets, path, output_dir
    ):
        failures.append(f"{page}: no stylesheet link to replay.css")
    failures.extend(_alt_failures(page, parser, figures))
    failures.extend(_prose_failures(page, parser))
    failures.extend(_claim_failures(page, path))
    failures.extend(_match_clocks_failures(page, path, output_dir))
    return failures


def _alt_failures(
    page: str, parser: _FigureParser, figures: tuple[Fig, ...]
) -> list[str]:
    """Both renderings of the n-th plot must carry the n-th ``EXPECTED_ALT`` string.

    A figure is numbered among all the page's figures, clips included.
    """
    alts = EXPECTED_ALT.get(page)
    if alts is None:
        return []
    plots = [n for n, figure in enumerate(figures, start=1) if figure.kind == "plot"]
    if len(alts) != len(plots):
        return [f"{page}: {len(alts)} alt strings for {len(plots)} plots"]
    if len(parser.themed) != 2 * len(figures):
        return []  # the figure checks report the miscount
    failures: list[str] = []
    for index, expected in zip(plots, alts, strict=True):
        for element in parser.themed[2 * index - 2 : 2 * index]:
            if not isinstance(element, _Wrapper) or len(element.images) != 1:
                continue  # the figure checks report a clip or an image miscount
            actual = element.images[0].get("alt")
            if actual != expected:
                failures.append(
                    f"{page}: figure {index} {element.themes[0]}-content: "
                    f"alt {actual!r}, expected {expected!r}"
                )
    return failures


def _prose_failures(page: str, parser: _FigureParser) -> list[str]:
    """Find each pattern after the one before; report the first that is not."""
    text = parser.prose_text
    position = 0
    for number, pattern in enumerate(EXPECTED_PROSE.get(page, ()), start=1):
        match = pattern.search(text, position)
        if match is None:
            return [f"{page}: prose {number}: not found in order"]
        position = match.end()
    return []


def _claim_failures(page: str, path: Path) -> list[str]:
    """Each of the page's claims is read ``inside`` times in its home and
    ``shown`` times in all the page's text, one run at a time (see the module
    doc), and the page holds no style or stylesheet but the site's.
    """
    claims = EXPECTED_CLAIMS.get(page, ())
    if not claims:
        return []
    parser = _ClaimParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    failures = _style_failures(page, parser)
    for claim in claims:
        label = f"{page}: claim {textwrap.shorten(claim.phrase, 60)!r}"
        with_id = parser.ids[claim.home]
        problems = [f"{with_id} elements with the id {claim.home!r}"]
        if with_id == 1:
            problems = _reading_problems(claim, parser.runs)
        failures.extend(f"{label}: {problem}" for problem in problems)
    return failures


def _reading_problems(claim: Claim, runs: Sequence[_Run]) -> list[str]:
    """What is wrong with how often the runs read a claim: in its home,
    where a failure also names each place outside it whose text has the
    claim, and in all."""
    in_home, in_all, elsewhere = 0, 0, []
    for run in runs:
        times = _times_read("".join(run.text), claim)
        shown = _times_read("".join(run.shown), claim) if _is_in_home(run, claim) else 0
        in_all += times
        in_home += shown
        if times and not shown:
            elsewhere.append(_place(run))
    problems = []
    if in_home != claim.inside:
        where = f"the {_ELEMENT_NAMES[claim.element]} of #{claim.home}"
        places = "".join(f"; it is in {place}" for place in elsewhere)
        problems.append(f"read {in_home} times in {where}, not {claim.inside}{places}")
    if in_all != claim.shown:
        problems.append(
            f"read {in_all} times in all the page's text, not {claim.shown}"
        )
    return problems


def _place(run: _Run) -> str:
    """The start tags a run is inside, and the inline element that breaks
    its reading, if one does: from under ``<main>`` when the run is in a
    plain one, which then goes without saying."""
    tags = [element.tag for element in run.path]
    path = run.path[tags.index("main") :] if "main" in tags else run.path
    if path and path[0].tag == "main" and _is_plain(path[0]):
        path = path[1:]
    return " ".join(
        [element.start_tag for element in path]
        + ([run.broken_by] if run.broken_by else [])
    )


def _style_failures(page: str, parser: _ClaimParser) -> list[str]:
    """A page with claims holds no ``<style>`` but the known ones and links
    no stylesheet but the site's: a rule in another could hide a claim."""
    failures: list[str] = []
    for style in parser.styles:
        digest = hashlib.sha256(" ".join(style.split()).encode()).hexdigest()
        if digest not in KNOWN_STYLES:
            failures.append(
                f"{page}: a <style> element that is not in KNOWN_STYLES "
                f"(SHA-256 {digest}): {textwrap.shorten(style, 60)!r}"
            )
    for href in parser.stylesheets:
        name = _from_the_site_root(href, page)
        if not any(pattern.fullmatch(name) for pattern in SITE_STYLESHEETS):
            failures.append(f"{page}: a stylesheet that is not the site's: {href!r}")
    return failures


def _compiled_stylesheet_failures(output_dir: Path) -> list[str]:
    """The output holds one of each of the site's compiled stylesheets.

    `SITE_STYLESHEETS` takes any hash in such a name. With one file of each
    name, the one a page links is the site's, and not a theme of the page's
    own. An output that was not rendered whole can hold a stale second.
    """
    failures: list[str] = []
    for directory, prefix, suffix in _COMPILED_STYLESHEETS:
        name = re.compile(f"{re.escape(prefix)}{_HASH}{re.escape(suffix)}")
        folder = output_dir / directory
        entries = sorted(folder.iterdir()) if folder.is_dir() else []
        found = [entry.name for entry in entries if name.fullmatch(entry.name)]
        if len(found) != 1:
            failures.append(
                f"{directory}: {len(found)} files named {prefix}<hash>{suffix}, "
                f"not the site's one: {found}"
            )
    return failures


def _from_the_site_root(href: str, page: str) -> str:
    """A stylesheet's ``href`` as a path from the site's root when it is
    relative to the page; a whole URL as it stands."""
    try:
        url = urlsplit(href)
    except ValueError:
        return href
    if url.scheme or url.netloc:
        return href
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), href))


def _times_read(text: str, claim: Claim) -> int:
    """How many times ``text`` reads the claim's phrase: its words,
    casefolded, whole and in order, with no gap (``_PROSE_GAP``) among them."""
    wanted = _CLAIM_WORD.findall(claim.phrase.casefold())
    count = 0
    for stretch in text.split(_PROSE_GAP):
        words = _CLAIM_WORD.findall(stretch.casefold())
        count += sum(
            words[start : start + len(wanted)] == wanted for start in range(len(words))
        )
    return count


def _figure_list_failures(
    page: str,
    parser: _FigureParser,
    figures: tuple[Fig, ...],
    path: Path,
    output_dir: Path,
    encoder: str | None,
) -> list[str]:
    themed = parser.themed
    ambiguous = [e for e in themed if len(e.themes) > 1]
    if ambiguous:
        # Such an element counts for neither theme, so per-theme checks would
        # only repeat the same fault.
        return [f"{page}: <{e.tag}> wrapper has both theme classes" for e in ambiguous]
    # The outer wrapper is hidden in the other theme and takes the inner one
    # with it, so a nested wrapper never shows.
    failures = [
        f"{page}: <{e.tag}> {e.themes[0]}-content: theme wrapper nested inside another"
        for e in themed
        if isinstance(e, _Wrapper) and e.nested
    ]
    if len(themed) != 2 * len(figures):
        failures.append(
            f"{page}: expected {len(figures)} figure(s), "
            f"{2 * len(figures)} theme wrappers; found {len(themed)}"
        )
        return failures
    for index, figure in enumerate(figures, start=1):
        label = f"{page}: figure {index}"
        if figure.kind not in _KINDS:
            raise ValueError(f"{label}: no check for kind {figure.kind!r}")
        pair = themed[2 * index - 2 : 2 * index]
        problem = _kind_problem(figure.kind, pair) or _order_problem(pair)
        if problem:
            failures.append(f"{label}: {problem}")
        elif figure.kind == "plot":
            wrappers = [e for e in pair if isinstance(e, _Wrapper)]
            failures.extend(_plot_failures(label, wrappers, figure, path, output_dir))
        else:
            videos = [e for e in pair if isinstance(e, _Video)]
            failures.extend(
                _clip_failures(label, videos, figure, parser, path, output_dir, encoder)
            )
    return failures


def _kind_problem(kind: str, pair: list[_Wrapper | _Video]) -> str:
    if kind == "clip" and not all(isinstance(e, _Video) for e in pair):
        return "expected a clip, found a plot wrapper"
    if kind == "plot" and not all(isinstance(e, _Wrapper) for e in pair):
        return "expected a plot, found a clip video"
    return ""


def _order_problem(pair: list[_Wrapper | _Video]) -> str:
    if [e.themes[0] for e in pair] == list(THEMES):
        return ""
    found = " then ".join(f"{e.themes[0]}-content" for e in pair)
    return f"expected light-content then dark-content, found {found}"


def _plot_failures(
    label: str,
    pair: list[_Wrapper],
    figure: Fig,
    page_path: Path,
    output_dir: Path,
) -> list[str]:
    failures: list[str] = []
    files: dict[str, Path] = {}
    captions: dict[str, str] = {}
    for theme, wrapper in zip(THEMES, pair, strict=True):
        theme_label = f"{label} {theme}-content"
        failures.extend(_image_failures(theme_label, wrapper.images, figure.height))
        if len(wrapper.images) == 1:
            src = wrapper.images[0].get("src") or ""
            resolved, problem = _resolve_source(src, page_path, output_dir)
            if resolved is None:
                failures.append(f"{theme_label}: {problem}")
            else:
                files[theme] = resolved
        texts = wrapper.captions
        if len(texts) != 1:
            failures.append(f"{theme_label}: expected 1 figcaption, found {len(texts)}")
        elif not texts[0]:
            failures.append(f"{theme_label}: empty caption")
        else:
            captions[theme] = texts[0]
    failures.extend(_same_file_failures(label, "image", files))
    if len(captions) == 2 and captions["light"] != captions["dark"]:
        failures.append(
            f"{label}: captions differ: {captions['light']!r} vs {captions['dark']!r}"
        )
    return failures


def _same_file_failures(label: str, what: str, files: dict[str, Path]) -> list[str]:
    """The light and dark files must be two files with different content."""
    if len(files) != 2:
        return []
    if files["light"] == files["dark"]:
        return [f"{label}: light and dark use the same {what} file"]
    if files["light"].read_bytes() == files["dark"].read_bytes():
        return [f"{label}: light and dark {what}s have the same content"]
    return []


def _image_failures(
    label: str, images: list[dict[str, str | None]], height: int
) -> list[str]:
    if len(images) != 1:
        return [f"{label}: expected 1 image, found {len(images)}"]
    failures: list[str] = []
    for name, expected in (("width", EXPECTED_WIDTH), ("height", height)):
        if images[0].get(name) != str(expected):
            value = images[0].get(name)
            failures.append(f"{label}: {name} {value}, expected {expected}")
    return failures


def _clip_failures(
    label: str,
    pair: list[_Video],
    figure: Fig,
    parser: _FigureParser,
    page_path: Path,
    output_dir: Path,
    encoder: str | None,
) -> list[str]:
    light, dark = pair
    if light.figure != dark.figure:
        return [f'{label}: the two videos are not in one <figure class="replay">']
    failures = _replay_figure_failures(label, pair, parser)
    for theme, video in zip(THEMES, pair, strict=True):
        failures.extend(
            _video_attribute_failures(
                f"{label} {theme}-content", video.attrs, figure.height, parser.texts
            )
        )
    files: dict[str, dict[str, Path]] = {"video": {}, "poster": {}}
    intended: dict[str, Path] = {}
    for theme, video in zip(THEMES, pair, strict=True):
        failures.extend(
            _clip_file_failures(
                f"{label} {theme}-content",
                (theme, video.attrs, figure),
                (page_path, output_dir),
                files,
                intended,
            )
        )
    if encoder is not None:
        failures.extend(_decode_failures(label, figure, intended, encoder))
    described = [video.attrs.get("aria-describedby") for video in pair]
    if described[0] != described[1]:
        failures.append(
            f"{label}: aria-describedby differs between themes: "
            f"{described[0]!r} vs {described[1]!r}"
        )
    failures.extend(_same_file_failures(label, "video", files["video"]))
    failures.extend(_same_file_failures(label, "poster", files["poster"]))
    return failures


def _replay_figure_failures(
    label: str, pair: list[_Video], parser: _FigureParser
) -> list[str]:
    failures: list[str] = []
    index = pair[0].figure
    classes = parser.replay_classes[index]
    if sorted(classes) != ["figure", "replay"]:
        failures.append(
            f"{label}: the replay figure's classes are {sorted(classes)}, "
            "expected ['figure', 'replay']"
        )
    hidden_by = next((video.hidden_by for video in pair if video.hidden_by), None)
    if hidden_by:
        failures.append(f"{label}: the clip is inside a hidden element: {hidden_by}")
    captions = parser.replay_captions[index]
    if len(captions) != 1:
        failures.append(f"{label}: expected 1 figcaption, found {len(captions)}")
    elif not captions[0]:
        failures.append(f"{label}: empty caption")
    return failures


def _video_attribute_failures(
    label: str, attrs: dict[str, str | None], height: int, texts: dict[str, list[_Text]]
) -> list[str]:
    failures: list[str] = []
    for name, expected in (("width", EXPECTED_WIDTH), ("height", height)):
        if attrs.get(name) != str(expected):
            failures.append(f"{label}: {name} {attrs.get(name)}, expected {expected}")
    for name in ("controls", "playsinline"):
        if name not in attrs:
            failures.append(f"{label}: no {name} attribute")
    if attrs.get("preload") != "none":
        failures.append(f"{label}: preload {attrs.get('preload')!r}, expected 'none'")
    for name in ("autoplay", "loop"):
        if name in attrs:
            failures.append(f"{label}: {name} is set")
    if not (attrs.get("aria-label") or "").strip():
        failures.append(f"{label}: empty aria-label")
    problem = _description_problem(attrs.get("aria-describedby"), texts)
    if problem:
        failures.append(f"{label}: {problem}")
    return failures


def _description_problem(name: str | None, texts: dict[str, list[_Text]]) -> str:
    if not name or not name.strip():
        return "no aria-describedby"
    elements = texts.get(name, [])
    if not elements:
        return f"aria-describedby {name!r} names no element on the page"
    if len(elements) > 1:
        return f"aria-describedby {name!r} names {len(elements)} elements"
    if not elements[0].text and elements[0].hidden_text_by:
        return (
            f"the description {name!r} has text only inside a hidden element: "
            f"{elements[0].hidden_text_by}"
        )
    if not elements[0].text:
        return f"the description {name!r} is empty"
    if elements[0].hidden_by:
        return (
            f"the description {name!r} is inside a hidden element: "
            f"{elements[0].hidden_by}"
        )
    return ""


def _clip_file_failures(
    label: str,
    clip: tuple[str, dict[str, str | None], Fig],
    where: tuple[Path, Path],
    files: dict[str, dict[str, Path]],
    intended: dict[str, Path],
) -> list[str]:
    """Check one theme's video and poster files; record them in ``files``.

    ``intended`` receives the theme's video when it is the intended file.
    """
    theme, attrs, figure = clip
    page_path, output_dir = where
    failures: list[str] = []
    for what, attribute, suffix in (
        ("video", "src", "mp4"),
        ("poster", "poster", "png"),
    ):
        src = attrs.get(attribute) or ""
        path, problem = _resolve_source(src, page_path, output_dir, what)
        if path is None:
            failures.append(f"{label}: {problem}")
            continue
        files[what][theme] = path
        relative = path.relative_to(output_dir.resolve()).as_posix()
        expected = f"{MEDIA}/{figure.clip}.{theme}.{suffix}"
        if relative != expected:
            failures.append(f"{label}: {what} is {relative!r}, expected {expected}")
        elif what == "video":
            intended[theme] = path
        else:
            failures.extend(_poster_failures(label, path, figure.height))
    return failures


def _poster_failures(label: str, path: Path, height: int) -> list[str]:
    size, problem = _read_poster(path)
    if problem is not None or size is None:
        return [f"{label}: poster {problem}"]
    if size != (2 * EXPECTED_WIDTH, 2 * height):
        return [
            f"{label}: poster is {size[0]} by {size[1]} pixels, "
            f"expected {2 * EXPECTED_WIDTH} by {2 * height}"
        ]
    return []


def _decode_failures(
    label: str, figure: Fig, intended: dict[str, Path], encoder: str
) -> list[str]:
    """Read the clip's archive once, then decode each intended video."""
    failures: list[str] = []
    frames: int | None = None
    try:
        replay = load_replay(ARCHIVES / f"{figure.clip}.npz")
        frames = sum(dwell_frames(int(replay.meta["n_observations"])))
    except (ValueError, OSError) as error:
        failures.append(
            f"{label}: no readable archive for clip {figure.clip!r}: {error}"
        )
    for theme in THEMES:
        if theme in intended:
            failures.extend(
                _stream_failures(
                    f"{label} {theme}-content",
                    intended[theme],
                    encoder,
                    figure.height,
                    frames,
                )
            )
    return failures


def _stream_failures(
    label: str, path: Path, encoder: str, height: int, frames: int | None
) -> list[str]:
    try:
        info = probe(path, encoder)
    except ValueError as error:
        return [f"{label}: video cannot be decoded: {error}"]
    failures: list[str] = []
    if info.codec != "h264":
        failures.append(f"{label}: video codec {info.codec}, expected h264")
    if info.pix_fmt != "yuv420p":
        failures.append(f"{label}: video pixel format {info.pix_fmt}, expected yuv420p")
    if (info.width, info.height) != (2 * EXPECTED_WIDTH, 2 * height):
        failures.append(
            f"{label}: video is {info.width} by {info.height} pixels, "
            f"expected {2 * EXPECTED_WIDTH} by {2 * height}"
        )
    if info.fps != FPS:
        failures.append(
            f"{label}: video runs at {info.fps:g} frames per second, expected {FPS}"
        )
    if frames is not None and info.frames != frames:
        failures.append(
            f"{label}: video decodes to {info.frames} frames, expected {frames}"
        )
    if not info.moov_first:
        failures.append(f"{label}: video has mdat before moov")
    return failures


def _resolve_source(
    src: str, page_path: Path, output_dir: Path, what: str = "image"
) -> tuple[Path | None, str]:
    """Return the existing file ``src`` names, or None and what is wrong."""
    resolved, problem = _site_path(src, page_path, output_dir, what)
    if resolved is None:
        return None, problem
    if not resolved.is_file():
        return None, f"{what} {src!r} does not exist"
    return resolved, ""


def _site_path(
    src: str, page_path: Path, output_dir: Path, what: str = "image"
) -> tuple[Path | None, str]:
    """Return the path inside the site a URL names, or None and what is wrong.

    Only the URL's path names the file: a query or fragment is dropped and
    percent-escapes are decoded. The file must be referenced relative to the
    page and lie inside the site, so the deployed page can load it. An empty
    decoded path names no file.
    """
    try:
        url = urlsplit(src)
    except ValueError:
        return None, f"{what} URL is malformed: {src!r}"
    path = unquote(url.path)
    if "\x00" in path:
        return None, f"{what} path contains a NUL: {src!r}"
    # The decoded path is checked too: %2F decodes to a leading slash.
    if url.scheme or url.netloc or path.startswith("/"):
        return None, f"{what} is outside the site: {src!r}"
    if not path:
        return None, f"{what} {src!r} does not exist"
    resolved = (page_path.parent / path).resolve()
    if not resolved.is_relative_to(output_dir.resolve()):
        return None, f"{what} is outside the site: {src!r}"
    return resolved, ""


def _links_the_replay_stylesheet(
    hrefs: Sequence[str], page_path: Path, output_dir: Path
) -> bool:
    """Whether some ``href`` names the output's ``replay.css``.

    An ``href`` that ``_site_path`` refuses never counts. The file need not
    exist; its content is checked once per site.
    """
    target = (output_dir / "replay.css").resolve()
    return any(
        _site_path(href, page_path, output_dir, "stylesheet")[0] == target
        for href in hrefs
    )


def _read_poster(path: Path) -> tuple[tuple[int, int] | None, str | None]:
    """Return a poster's pixel size, or None and what is wrong with it.

    ``verify()`` and a pixel load are both needed: the first passes invalid
    filter bytes, the second a file with no ``IEND`` chunk (Q15).
    """
    try:
        image = Image.open(path)
    except UnidentifiedImageError:
        return None, "cannot be opened as a PNG"
    except OSError as error:
        return None, f"cannot be read: {type(error).__name__}"
    with image:
        if image.format != "PNG":
            return None, "cannot be opened as a PNG"
        try:
            image.verify()
        except _POSTER_ERRORS as error:
            return None, f"does not decode: {type(error).__name__}"
    try:
        with Image.open(path) as image:
            image.load()
            return image.size, None
    except _POSTER_ERRORS as error:
        return None, f"does not decode: {type(error).__name__}"


class _Node:
    """One element of a page, with its parent, for `_MatchClocksParser`."""

    def __init__(
        self,
        tag: str,
        attributes: dict[str, str | None],
        parent: _Node | None,
        serial: int,
    ) -> None:
        self.tag = tag
        self.attributes = attributes
        self.parent = parent
        self.serial = serial  # its place among the page's start tags

    def lineage(self) -> Iterator[_Node]:
        """The element, then each of its ancestors up to ``<html>``."""
        node: _Node | None = self
        while node is not None:
            yield node
            node = node.parent

    def is_within(self, other: _Node) -> bool:
        return any(node is other for node in self.lineage())


class _MatchClocksParser(HTMLParser):
    """Every element of a page with its ancestors, and every piece of text
    with the element holding it and the number of start tags before it.

    The body of ``script#match-clocks-data`` is kept apart, in ``data``; any
    other ``<script>`` or ``<style>`` body is code and kept nowhere.
    """

    def __init__(self) -> None:
        super().__init__()
        self.elements: list[_Node] = []
        self.chunks: list[tuple[int, _Node, str]] = []
        self.data: dict[int, str] = {}  # a data script's serial -> its body
        self._stack: list[_Node] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        parent = self._stack[-1] if self._stack else None
        node = _Node(tag, dict(attrs), parent, len(self.elements))
        self.elements.append(node)
        if tag not in _VOID_TAGS:
            self._stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        for index in reversed(range(len(self._stack))):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if not self._stack:
            return
        node = self._stack[-1]
        if node.tag == "script" and node.attributes.get("id") == "match-clocks-data":
            self.data[node.serial] = self.data.get(node.serial, "") + data
        elif node.tag not in _RAW_TEXT_TAGS:
            self.chunks.append((len(self.elements), node, data))

    def with_id(self, element_id: str) -> list[_Node]:
        return [e for e in self.elements if e.attributes.get("id") == element_id]

    def only(self, element_id: str, tag: str | None = None) -> _Node | None:
        """The one element with this ``id`` (and tag), or ``None``."""
        found = [e for e in self.with_id(element_id) if tag in (None, e.tag)]
        return found[0] if len(found) == 1 else None


def _match_clocks_failures(page: str, path: Path, output_dir: Path) -> list[str]:
    """Page 2's interactive, rule by rule (see the module doc); ``[]`` for
    every other page."""
    if page != MATCH_CLOCKS_PAGE:
        return []
    parser = _MatchClocksParser()
    parser.feed(path.read_text(encoding="utf-8"))
    rules = {
        "section": _mc_section_problems(parser),
        "root": _mc_root_problems(parser),
        "controls": _mc_control_problems(parser),
        "data": _mc_data_problems(parser),
        "payload": _mc_payload_problems(parser),
        "script": _mc_script_problems(parser, output_dir),
        "note": _mc_note_problems(parser),
        "prose": _mc_prose_problems(parser),
    }
    return [
        f"{page}: match-clocks {rule}: {problem}"
        for rule, problems in rules.items()
        for problem in problems
    ]


def _is_shown(node: _Node, exempt: _Node | None = None) -> bool:
    """Whether neither the element nor any ancestor is marked hidden
    (`_is_marked_hidden`).

    ``exempt`` is read without the one marker its reader never meets: the
    widget root's ``hidden`` attribute, which the script removes, or a
    ``<noscript>``'s own tag, whose contents show when scripts are off.
    """
    for each in node.lineage():
        tag, attributes = each.tag, each.attributes
        if each is exempt and tag == "noscript":
            tag = "div"
        elif each is exempt:
            attributes = {k: v for k, v in attributes.items() if k != "hidden"}
        if _is_marked_hidden(tag, attributes, (attributes.get("class") or "").split()):
            return False
    return True


def _shown_text(
    parser: _MatchClocksParser, element: _Node, exempt: _Node | None
) -> str:
    """The element's shown text (`_is_shown`), whitespace-folded."""
    text = "".join(
        data
        for _, node, data in parser.chunks
        if node.is_within(element) and _is_shown(node, exempt)
    )
    return " ".join(text.split())


def _mc_section_problems(parser: _MatchClocksParser) -> list[str]:
    section = parser.only("match-the-clocks", "section")
    if section is None:
        return ["no single section#match-the-clocks"]
    heading = next(
        (e for e in parser.elements if e.tag == "h2" and e.parent is section), None
    )
    text = "" if heading is None else _shown_text(parser, heading, None)
    if text != "Match the clocks":
        return [f"the section's h2 reads {text!r}, not 'Match the clocks'"]
    return []


def _mc_root_problems(parser: _MatchClocksParser) -> list[str]:
    roots = parser.with_id("match-clocks")
    if len(roots) != 1:
        return [f"{len(roots)} elements with id match-clocks, expected one"]
    root, problems = roots[0], []
    if root.tag != "div":
        problems.append(f"the root is a <{root.tag}>, not a <div>")
    if "hidden" not in root.attributes:
        problems.append("the root lacks the hidden attribute")
    section = parser.only("match-the-clocks", "section")
    if section is None or not root.is_within(section):
        problems.append("the root is not inside section#match-the-clocks")
    return problems


def _mc_control_problems(parser: _MatchClocksParser) -> list[str]:
    root = parser.only("match-clocks")
    if root is None:
        return []  # the root rule reports it
    inside = [e for e in parser.elements if e.is_within(root) and e is not root]
    labels = [WIDGET_TEXT["show_me_label"].format(n=n) for n in (1, 2, 3)]
    controls = {
        **{
            f"button {label!r}": [
                e
                for e in inside
                if e.tag == "button" and e.attributes.get("aria-label") == label
            ]
            for label in labels
        },
        **{
            f"range input #match-clocks-{axis}": [
                e
                for e in inside
                if e.tag == "input"
                and e.attributes.get("type") == "range"
                and e.attributes.get("id") == f"match-clocks-{axis}"
            ]
            for axis in ("x", "m")
        },
        'role="status" element': [
            e for e in inside if e.attributes.get("role") == "status"
        ],
    }
    problems = [
        f"no {name} in the root" if not found else f"the {name} is hidden"
        for name, found in controls.items()
        if not found or not all(_is_shown(e, root) for e in found)
    ]
    text = _shown_text(parser, root, root)
    problems += [
        f"the root's shown text lacks WIDGET_TEXT[{key!r}]"
        for key in _MC_SHOWN_TEXT
        if WIDGET_TEXT[key] not in text
    ]
    return problems


# The WIDGET_TEXT the root must show before the script runs: the worked
# example, the rows' heading, the band's note and the map's heading.
_MC_SHOWN_TEXT = (
    "heading",
    "step1",
    "step2",
    "step3",
    "invite",
    "rows_heading",
    "band_note",
    "map_heading",
)


def _mc_data_problems(parser: _MatchClocksParser) -> list[str]:
    found = parser.with_id("match-clocks-data")
    if len(found) != 1:
        return [f"{len(found)} elements with id match-clocks-data, expected one"]
    data, problems = found[0], []
    if data.tag != "script" or data.attributes.get("type") != "application/json":
        problems.append('#match-clocks-data is not a script of type "application/json"')
    root = parser.only("match-clocks")
    if root is not None and not data.is_within(root):
        problems.append("#match-clocks-data is not inside the root")
    inert = _inert_wrapper(data)
    if inert is not None:
        # document.getElementById, which the widget starts from, sees nothing
        # in a template's contents or, with scripts on, in a noscript.
        problems.append(f"#match-clocks-data lies inside a <{inert}>")
    return problems


def _mc_payload_problems(parser: _MatchClocksParser) -> list[str]:
    data = parser.only("match-clocks-data", "script")
    if data is None:
        return []  # the data rule reports it
    try:
        payload = json.loads(parser.data.get(data.serial, ""))
    except (ValueError, RecursionError) as error:  # JSONDecodeError is a ValueError
        return [f"the JSON does not parse: {error}"]
    expected = match_clocks_payload(load_replay(ARCHIVES / "demo_1d.npz"))
    if not _same_json(payload, expected):
        return ["the JSON is not the payload of demo_1d.npz"]
    return []


def _same_json(found: object, expected: object) -> bool:
    """Whether two decoded JSON values are the same value to the widget.

    A boolean equals only a boolean (Python has ``True == 1``); any other
    number equals a number of the same value, however it is spelled (``1``
    and ``1.0`` are one number in JavaScript); lists match in order and
    objects key by key.
    """
    if isinstance(found, bool) or isinstance(expected, bool):
        return type(found) is type(expected) and found == expected
    if isinstance(found, int | float) and isinstance(expected, int | float):
        return found == expected
    if isinstance(found, list) and isinstance(expected, list):
        return len(found) == len(expected) and all(map(_same_json, found, expected))
    if isinstance(found, dict) and isinstance(expected, dict):
        return found.keys() == expected.keys() and all(
            _same_json(found[key], expected[key]) for key in expected
        )
    return type(found) is type(expected) and found == expected


def _mc_script_problems(parser: _MatchClocksParser, output_dir: Path) -> list[str]:
    problems = []
    shipped = output_dir / "match-clocks.js"
    if not shipped.is_file():
        problems.append("match-clocks.js is missing from the output")
    elif shipped.read_bytes() != MATCH_CLOCKS_SCRIPT.read_bytes():
        problems.append("the output's match-clocks.js is not site/match-clocks.js")
    tags = [
        e
        for e in parser.elements
        if e.tag == "script" and "src" in e.attributes and _loads_the_widget(e)
    ]
    if len(tags) != 1:
        return [*problems, f"{len(tags)} scripts load match-clocks.js, expected one"]
    attributes = tags[0].attributes
    if not _is_classic_type(attributes):
        kind = attributes["type"]
        problems.append(f"its type {kind!r} does not run it as a classic script")
    if "nomodule" in attributes:
        problems.append("it carries nomodule")
    inert = _inert_wrapper(tags[0])
    if inert is not None:
        problems.append(f"it lies inside a <{inert}>")
    if attributes["src"] != "../match-clocks.js":
        problems.append(f"its src is {attributes['src']!r}, not '../match-clocks.js'")
    return problems


def _is_classic_type(attributes: dict[str, str | None]) -> bool:
    """Whether a script's ``type`` makes it a classic script, as HTML reads
    it: absent or exactly empty, or ``text/javascript`` once leading and
    trailing ASCII whitespace is stripped, in any ASCII case. A value of
    whitespace alone is neither, and the script does not run."""
    kind = attributes.get("type")
    if not kind:
        return True
    return kind.strip(_ASCII_WHITESPACE).translate(_ASCII_LOWER) == "text/javascript"


def _inert_wrapper(node: _Node) -> str | None:
    """The tag of the first ancestor that keeps the element from the live
    document, a ``<template>`` or (with scripts on) a ``<noscript>``."""
    return next(
        (e.tag for e in list(node.lineage())[1:] if e.tag in ("template", "noscript")),
        None,
    )


def _loads_the_widget(script: _Node) -> bool:
    """Whether the script's ``src`` names ``match-clocks.js``."""
    try:
        path = urlsplit(script.attributes.get("src") or "").path
    except ValueError:
        return False
    return posixpath.basename(unquote(path)) == "match-clocks.js"


def _mc_note_problems(parser: _MatchClocksParser) -> list[str]:
    found = parser.with_id("match-clocks-note")
    if len(found) != 1:
        return [f"{len(found)} elements with id match-clocks-note, expected one"]
    note = found[0]
    ancestors = list(note.lineage())[1:]
    wrapper = next((e for e in ancestors if e.tag == "noscript"), None)
    if note.tag != "p" or wrapper is None:
        return ["#match-clocks-note is not a <p> inside a <noscript>"]
    problems = []
    if any(e.attributes.get("id") == "match-clocks" for e in ancestors):
        problems.append("the note is inside the root")
    if not _is_shown(note, wrapper):
        problems.append("the note is hidden when scripts are off")
    text = _shown_text(parser, note, wrapper)
    if text != WIDGET_TEXT["noscript"]:
        problems.append(f"the note reads {text!r}, not WIDGET_TEXT['noscript']")
    section = parser.only("match-the-clocks", "section")
    if section is None or not wrapper.is_within(section):
        problems.append("the note's noscript is not inside section#match-the-clocks")
    return problems


def _mc_prose_problems(parser: _MatchClocksParser) -> list[str]:
    """The introduction before the root, the bridge before the next figure."""
    root = parser.only("match-clocks")
    worlds = parser.only("which-worlds-survive", "section")
    figure = worlds and next(
        (e for e in parser.elements if e.tag in ("img", "svg") and e.is_within(worlds)),
        None,
    )
    homes = (
        ("match-the-clocks", root, "the root", MATCH_CLOCKS_PROSE[:-1]),
        (
            "which-worlds-survive",
            figure,
            "its first img or svg",
            MATCH_CLOCKS_PROSE[-1:],
        ),
    )
    problems = []
    if worlds is not None and figure is None:
        problems.append("section#which-worlds-survive holds no img or svg")
    for name, end, before, sentences in homes:
        section = parser.only(name, "section")
        text = "" if section is None else _paragraph_text(parser, section, end)
        missing = _first_missing(text, sentences)
        if missing is not None:
            problems.append(
                f"the shown paragraphs of section#{name} before {before} "
                f"lack, in order, {missing!r}"
            )
    return problems


def _paragraph_text(
    parser: _MatchClocksParser, section: _Node, end: _Node | None
) -> str:
    """The shown text of the section's ``<p>``s before ``end`` (all of them
    when ``None``), whitespace-folded; a hidden piece of text, or the edge of
    a paragraph, leaves a gap no sentence matches across."""
    last = len(parser.elements) if end is None else end.serial
    parts: list[str] = []
    paragraph: _Node | None = None
    for position, node, data in parser.chunks:
        if position > last or not node.is_within(section):
            continue
        holder = next((e for e in node.lineage() if e.tag == "p"), None)
        if holder is None:
            continue
        if holder is not paragraph:
            parts.append(_PROSE_GAP)
            paragraph = holder
        parts.append(data if _is_shown(node) else _PROSE_GAP)
    return " ".join("".join(parts).split())


def _first_missing(text: str, sentences: Sequence[str]) -> str | None:
    """The first sentence not found, in order, in the text, or ``None``."""
    at = 0
    for sentence in sentences:
        found = text.find(sentence, at)
        if found < 0:
            return sentence
        at = found + len(sentence)
    return None


def main() -> int:
    failures = _alt_coverage_failures() + figure_failures(OUTPUT)
    if failures:
        print("Figure contract failures:")
        for failure in failures:
            print(f"  {failure}")
        return 1
    figure_count = sum(len(figures) for figures in EXPECTED_FIGURES.values())
    print(
        f"Figure contract OK: {len(EXPECTED_FIGURES)} pages, "
        f"{figure_count} figures checked."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

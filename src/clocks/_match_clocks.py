"""Payload, fixed text and Python reference rules for "Match the clocks".

Python is the only source of numbers and text for the widget. The reference
functions take every number from the payload argument, never from a replay or
module constants, so a JavaScript core can be compared against them on any
payload.
"""

import html
import json
import math
from typing import cast

import numpy as np

from clocks._grid_posterior import CENTRE, clock_array_of
from clocks._replay import Replay
from clocks.physics import WEAK_FIELD_LIMIT, clock_rates_batch
from clocks.types import ClockArray

# Slider steps 0.05 and 0.0005, as grid points per unit.
X_SCALE = 20
M_SCALE = 2000
_EXAMPLE_XS = (0.0, 0.0, -2.0)

WIDGET_TEXT: dict[str, str] = {
    "heading": "First, an example",
    "step1": (
        "A light mass right under the centre clock, at x = 0. The centre clock’s "
        "bar sits right of the band: the guess predicts a faster rate than the "
        "target, because a lighter mass slows a clock less."
    ),
    "step2": (
        "The same position, with the mass raised until the centre clock’s bar "
        "sits in the band. This guess fits the target within the noise."
    ),
    "step3": (
        "The mass moved to x = -2 and raised until the bar is back in the band. "
        "A heavier mass farther away also fits the centre clock’s target within "
        "the band: two very different worlds, and both fit the one clock. Worlds "
        "that give a clock exactly the same rate come next, under “Two worlds, "
        "one reading”."
    ),
    "show_me": "Show me",
    "show_me_label": "Show me step {n}",
    "invite": (
        "Now try guesses of your own with the centre clock alone, and watch the "
        "dots on the map. Then also put the clock at x = 5 in use."
    ),
    "x_label": "Position x",
    "m_label": "Mass M",
    "x_value": "x = {x}",
    "m_value": "M = {m}",
    "rows_heading": "Predicted rate minus target rate, in noise standard deviations σ",
    "band_note": "The shaded band is ±1σ: a bar inside it is within the noise.",
    "clock_label": "Clock at x = {c}",
    "row_off": "{z}σ, not in use",
    "row_fits": "{z}σ, within the noise",
    "row_misses": "{z}σ, misses",
    "row_outside": "No rate: the guess is outside the model.",
    "map_heading": "Guesses that fitted every clock in use",
    "clear": "Clear dots",
    "cleared": "Dots cleared.",
    "state_outside": (
        "Outside the model: this guess puts a clock past the weak-field limit."
    ),
    "state_none": "No clock in use. Put a clock in use to compare.",
    "state_fits_one": "This guess fits the clock in use, within the noise.",
    "state_fits_many": "This guess fits every clock in use, within the noise.",
    "state_misses": "This guess misses at least one clock in use.",
    "example_announce": "Step {n}: x = {x}, M = {m}. {state} {surviving} {saved}",
    "saved_none": "No saved fits yet.",
    "saved_one": "One saved fit, at x = {x}, M = {m}.",
    "saved_many": "{count} saved fits, x from {x0} to {x1}, M from {m0} to {m1}.",
    "surviving_none_in_use": "No clock in use, so no saved fit is checked.",
    "surviving_zero": "None of the saved fits fits the clocks in use.",
    "surviving_one": "One saved fit still fits the clocks in use, at x = {x}, M = {m}.",
    "surviving_many": (
        "{count} saved fits still fit the clocks in use, "
        "x from {x0} to {x1}, M from {m0} to {m1}."
    ),
    "noscript": (
        "The interactive needs JavaScript. The figure under “Which worlds "
        "survive”, further down, asks the same question of a noisy reading."
    ),
}


def match_clocks_payload(replay: Replay) -> dict[str, object]:
    """Everything the widget needs, JSON-serialisable."""
    clocks = clock_array_of(replay)
    truth = np.asarray(replay.arrays["true_params"], dtype=float)
    targets = clock_rates_batch(truth[:1].reshape(1, 1), truth[1:], clocks)[0]
    grid = _grid_of(replay)
    return {
        "clocks": [float(c) for c in clocks.positions[:, 0]],
        "track_offset": float(clocks.track_offset),
        "targets": targets.tolist(),
        "sigma": float(cast(float, replay.meta["noise_std"])),
        "weak_field_limit": WEAK_FIELD_LIMIT,
        "centre": CENTRE,
        "grid": grid,
        "examples": _examples(grid, truth, clocks),
        "text": WIDGET_TEXT,
    }


def match_clocks_block(replay: Replay) -> str:
    """The page cell's Markdown: a raw HTML block holding the whole widget.

    The root stays hidden until the script has built it, so a reader without
    JavaScript sees only the note in the ``<noscript>``.
    """
    payload = match_clocks_payload(replay)
    text = WIDGET_TEXT
    # "<" is escaped inside the JSON so no value can close the script element.
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    start = cast(list[dict[str, int]], payload["examples"])[0]
    grid = cast(dict[str, dict[str, int]], payload["grid"])
    clocks = cast(list[float], payload["clocks"])
    parts = [
        '<div id="match-clocks" class="mc" hidden>',
        f'<script type="application/json" id="match-clocks-data">{data}</script>',
        _example_html(),
        '<svg class="mc-strip" viewBox="0 0 640 170" aria-hidden="true"'
        ' focusable="false"></svg>',
        '<div class="mc-sliders">',
        _slider_html("x", text["x_label"], grid["x"]["count"] - 1, start["i"]),
        _slider_html("m", text["m_label"], grid["m"]["count"] - 1, start["j"]),
        "</div>",
        # Phones show the map group first, by CSS order; see site/styles.css.
        '<div class="mc-bar-group">',
        f'<h4 class="mc-subheading no-anchor">{_e(text["rows_heading"])}</h4>',
        '<div class="mc-rows">',
        *(_row_html(k, c, k == payload["centre"]) for k, c in enumerate(clocks)),
        "</div>",
        f'<p class="mc-note">{_e(text["band_note"])}</p>',
        "</div>",
        '<div class="mc-map-group">',
        f'<h4 class="mc-subheading no-anchor">{_e(text["map_heading"])}</h4>',
        '<svg class="mc-map" viewBox="0 0 640 300" aria-hidden="true"'
        ' focusable="false"></svg>',
        '<div class="mc-summary"><p class="mc-saved"></p>'
        '<p class="mc-surviving"></p></div>',
        "</div>",
        f'<button type="button" class="mc-clear">{_e(text["clear"])}</button>',
        '<p class="mc-status" role="status" aria-live="polite"></p>',
        "</div>",
        f'<noscript><p id="match-clocks-note">{_e(text["noscript"])}</p></noscript>',
        '<script src="../match-clocks.js" defer></script>',
    ]
    return "\n".join(["```{=html}", *parts, "```"])


def x_of(i: int, payload: dict[str, object]) -> float:
    """Position of grid index i, as an exact decimal division."""
    axis = _axis(payload, "x")
    return (i + axis["offset"]) / axis["scale"]


def m_of(j: int, payload: dict[str, object]) -> float:
    """Mass of grid index j, as an exact decimal division."""
    axis = _axis(payload, "m")
    return (j + axis["offset"]) / axis["scale"]


def reference_outside(i: int, j: int, payload: dict[str, object]) -> bool:
    """True if any clock has m / r above half the weak-field limit."""
    x, m = x_of(i, payload), m_of(j, payload)
    d = cast(float, payload["track_offset"])
    limit = cast(float, payload["weak_field_limit"])
    for c in cast(list[float], payload["clocks"]):
        dx = x - c
        distance = math.sqrt(dx * dx + d * d)
        # Positive mass at zero distance is singular (physics rejects it); in
        # JavaScript m / 0 is Infinity, so it is outside there too.
        if distance == 0.0:
            if m > 0:
                return True
        elif m / distance > limit / 2:
            return True
    return False


def reference_rates(i: int, j: int, payload: dict[str, object]) -> list[float]:
    """Clock rates of the guess; valid (inside the model) points only."""
    clocks = ClockArray(
        positions=np.asarray(payload["clocks"], dtype=float).reshape(-1, 1),
        track_offset=cast(float, payload["track_offset"]),
    )
    positions = np.array([[x_of(i, payload)]])
    masses = np.array([m_of(j, payload)])
    return clock_rates_batch(positions, masses, clocks)[0].tolist()


def reference_residuals(i: int, j: int, payload: dict[str, object]) -> list[float]:
    """(rate - target) / sigma for each clock; valid points only."""
    sigma = cast(float, payload["sigma"])
    targets = cast(list[float], payload["targets"])
    rates = reference_rates(i, j, payload)
    return [(r - t) / sigma for r, t in zip(rates, targets, strict=True)]


def classify(z: float) -> bool:
    """Within the noise: |z| <= 1, inclusive, on the unrounded value."""
    return abs(z) <= 1.0


def format_residual(z: float) -> str:
    """Two decimals with a sign; rounds toward the verdict, never across it."""
    scaled = abs(z) * 100
    hundredths = math.floor(scaled) if classify(z) else math.ceil(scaled)
    sign = "-" if z < 0 and hundredths != 0 else "+"
    return f"{sign}{hundredths // 100}.{hundredths % 100:02d}"


def state_from_residuals(z: list[float], in_use: tuple[bool, bool, bool]) -> str:
    """ "none", "fits" or "misses" for the clocks in use."""
    used = [value for value, flag in zip(z, in_use, strict=True) if flag]
    if not used:
        return "none"
    return "fits" if all(classify(value) for value in used) else "misses"


def reference_state(
    i: int, j: int, in_use: tuple[bool, bool, bool], payload: dict[str, object]
) -> str:
    """ "outside", "none", "fits" or "misses"."""
    if reference_outside(i, j, payload):
        return "outside"
    return state_from_residuals(reference_residuals(i, j, payload), in_use)


def _axis(payload: dict[str, object], name: str) -> dict[str, int]:
    return cast(dict[str, dict[str, int]], payload["grid"])[name]


def _grid_of(replay: Replay) -> dict[str, dict[str, int]]:
    (x_low, x_high), (m_low, m_high) = cast(
        list[list[float]], replay.meta["prior_ranges"]
    )
    return {
        "x": _axis_of("x", x_low, x_high, X_SCALE),
        "m": _axis_of("M", m_low, m_high, M_SCALE),
    }


def _axis_of(name: str, low: float, high: float, scale: int) -> dict[str, int]:
    for edge in (low, high):
        if abs(edge * scale - round(edge * scale)) > 1e-9:
            raise ValueError(
                f"prior box edge {name} = {edge!r} is not a whole grid step (1/{scale})"
            )
    return {
        "offset": round(low * scale),
        "scale": scale,
        "count": round((high - low) * scale) + 1,
    }


def _examples(
    grid: dict[str, dict[str, int]], truth: np.ndarray, clocks: ClockArray
) -> list[dict[str, int]]:
    """Three guesses: too light, centre-fitting, and farther and heavier."""
    d = float(clocks.track_offset)
    centre_x = float(clocks.positions[CENTRE, 0])
    truth_r = math.sqrt((truth[0] - centre_x) ** 2 + d * d)
    mass_per_distance = float(truth[1]) / truth_r

    def j_of(mass: float) -> int:
        return round(mass * M_SCALE) - grid["m"]["offset"]

    def fit_mass(x: float) -> float:
        return mass_per_distance * math.sqrt((x - centre_x) ** 2 + d * d)

    i_values = [round(x * X_SCALE) - grid["x"]["offset"] for x in _EXAMPLE_XS]
    step2 = fit_mass(_EXAMPLE_XS[1])
    masses = [step2 / 2, step2, fit_mass(_EXAMPLE_XS[2])]
    return [{"i": int(i), "j": int(j_of(m))} for i, m in zip(i_values, masses)]


def _e(value: str) -> str:
    return html.escape(value, quote=True)


def _example_html() -> str:
    steps = [
        f'<li class="mc-step" data-step="{n}"><p>{_e(WIDGET_TEXT[f"step{n}"])}</p>'
        f'<button type="button" class="mc-show" data-step="{n}" aria-label='
        f'"{_e(WIDGET_TEXT["show_me_label"].format(n=n))}">'
        f"{_e(WIDGET_TEXT['show_me'])}</button></li>"
        for n in (1, 2, 3)
    ]
    return "\n".join(
        [
            f'<h3 class="mc-heading no-anchor">{_e(WIDGET_TEXT["heading"])}</h3>',
            '<ol class="mc-steps">',
            *steps,
            "</ol>",
            f'<p class="mc-invite">{_e(WIDGET_TEXT["invite"])}</p>',
        ]
    )


def _slider_html(axis: str, label: str, top: int, value: int) -> str:
    slider_id = f"match-clocks-{axis}"
    return (
        f'<label for="{slider_id}">{_e(label)}</label>'
        f'<input type="range" id="{slider_id}" class="mc-slider" data-axis="{axis}"'
        f' min="0" max="{top}" step="1" value="{value}" autocomplete="off">'
        f'<output id="{slider_id}-value" for="{slider_id}" aria-live="off"></output>'
    )


def _row_html(k: int, c: float, in_use: bool) -> str:
    box_id = f"match-clocks-use-{k}"
    checked = " checked" if in_use else ""
    label = WIDGET_TEXT["clock_label"].format(c=f"{c:g}")
    return (
        f'<div class="mc-row" data-clock="{k}">'
        f'<span class="mc-use"><input type="checkbox" id="{box_id}"'
        f' autocomplete="off"{checked}><label for="{box_id}">{_e(label)}</label></span>'
        '<svg class="mc-bar" viewBox="0 0 200 24" preserveAspectRatio="none"'
        ' aria-hidden="true" focusable="false"></svg>'
        '<span class="mc-row-text"></span></div>'
    )

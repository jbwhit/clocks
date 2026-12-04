"""The coda of the echolocation page: could a head of clocks feel the Sun?

An order-of-magnitude estimate in SI units, outside the toy model: a head whose
clocks sit ``BASELINE`` apart, compared with the instability ``SIGMA0 / √τ``
and the systematic floor ``FLOOR`` that the page assumes. ``coda_table`` is the
page's Markdown table, and each ``*_sentence`` function states the numbers of
one coda paragraph, computed here from the constants below. The sentences are
plain Unicode (``1.1 × 10⁻¹⁹``, ``’``), as ``clocks._scale`` writes them: the
page puts any markup (a link, emphasis) around them in its own source.

Every function reads the module's names when it is called, so a test that
patches a constant sees it in the table and the sentences alike.
"""

import math

C2 = 8.987551787e16  # c^2, (m/s)^2
BASELINE = 0.1  # clock baseline inside the head, m
SIGMA0 = 1e-16  # clock instability: sigma_y(tau) = SIGMA0 / sqrt(tau)
FLOOR = 1e-18  # systematic floor
GM_SUN, GM_JUP = 1.327124e20, 1.266865e17  # m^3/s^2
AU, R_EARTH, G_SURFACE = 1.495979e11, 6.371e6, 9.80665
JUPITER_FROM_EARTH = 4.2 * AU  # m, Jupiter's distance from Earth near opposition
JUPITER_HOVER_M = 1.0e8  # m, the hovering head's distance from Jupiter's center
R_SUN = 6.957e8  # m, the nominal solar radius of IAU 2015 Resolution B3
MILLIMETRE = 1e-3  # m
TARGET_SNR = 3  # the signal-to-noise ratio the Earth paragraph also asks for
SECONDS_PER_YEAR = 3.156e7

_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty"
).split()
_SUPERSCRIPTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_LARGE = ("", "thousand", "million", "billion", "trillion")
_LEADS = ("a", "ten", "a hundred")


def gradient(gm: float, r: float) -> float:
    """Differential rate across the baseline, held static at range r."""
    return gm * BASELINE / (r**2 * C2)


def tide(gm: float, r: float) -> float:
    """Surviving differential for a head riding the freely falling Earth.

    Best case: a vertical baseline at the sub-source point, where the
    tidal factor (3 cos^2 theta - 1) reaches its maximum of 2.
    """
    return 2 * gm * R_EARTH * BASELINE / (r**3 * C2)


def sitting_time(signal: float) -> str:
    """The averaging time at which the instability falls to ``signal``, for
    the table (a large power of ten is written as TeX)."""
    tau = (SIGMA0 / signal) ** 2
    for label, unit in [("seconds", 1.0), ("hours", 3600.0), ("days", 86400.0)]:
        if tau < 1000 * unit:
            return f"{tau / unit:.0f} {label}"
    years = tau / SECONDS_PER_YEAR
    if years < 1e4:
        return f"{years:.0f} years"
    return f"$10^{{{round(math.log10(years))}}}$ years"


def vs_floor(signal: float) -> str:
    """``signal`` against the systematic floor, for the table."""
    ratio = signal / FLOOR
    if ratio >= 1:
        return f"{ratio:.0f}× above"
    ratio = 1.0 / ratio
    if ratio < 1000:
        return f"{ratio:.0f}× below"
    return f"$10^{{{round(math.log10(ratio))}}}$× below"


def earth_signal() -> float:
    """Earth's static gradient across the baseline, for a head in a chair."""
    return G_SURFACE * BASELINE / C2


def coda_rows() -> list[tuple[str, float]]:
    """Each source the table lists, with its differential signal."""
    hover = f"{JUPITER_HOVER_M / 1e3:,.0f} km"
    return [
        ("Earth, from a chair", earth_signal()),
        ("Sun, hovering static at 1 AU", gradient(GM_SUN, AU)),
        ("Sun, from a chair on Earth", tide(GM_SUN, AU)),
        ("Jupiter, from a chair on Earth", tide(GM_JUP, JUPITER_FROM_EARTH)),
        (
            f"Jupiter, hovering {hover} from center",
            gradient(GM_JUP, JUPITER_HOVER_M),
        ),
    ]


def coda_table() -> str:
    """The coda's Markdown table: each source's signal, sitting time and
    standing against the floor."""
    lines = [
        "| Source | Differential signal | Sitting time (statistical)"
        " | vs systematic floor |",
        "|---|---|---|---|",
    ]
    for name, s in coda_rows():
        lines.append(f"| {name} | {s:.1e} | {sitting_time(s)} | {vs_floor(s)} |")
    return "\n".join(lines)


def assumptions_sentence() -> str:
    """The baseline, instability and floor the estimate assumes."""
    return (
        f"Give the head a {100 * BASELINE:g} cm clock baseline, and assume that "
        "comparing two of her clocks has a fractional-frequency instability near "
        f"{_power_of_ten(SIGMA0)}/√τ and a systematic floor around "
        f"{_power_of_ten(FLOOR)}."
    )


def earth_sentence() -> str:
    """Earth's difference across the baseline against the floor and the noise,
    and the gradient it predicts per millimetre."""
    signal = earth_signal()
    tau = _sitting_seconds(signal)
    return (
        "Earth clears the assumed systematic floor by a factor of "
        f"{_about(signal / FLOOR)}: the fractional frequency difference across "
        f"her {100 * BASELINE:g} cm baseline is {_scientific(signal)}. Averaging "
        "brings it level with her clocks’ statistical noise, a signal-to-noise "
        f"ratio of one, in {_duration(tau)}, the table’s sitting time; a ratio of "
        f"{_word(TARGET_SNR)} takes {_word(TARGET_SNR**2)} times longer, "
        f"{_duration(TARGET_SNR**2 * tau)}. The same gravity predicts a "
        "fractional frequency gradient, g/c², of about "
        f"{_scientific(G_SURFACE * MILLIMETRE / C2)} per millimeter."
    )


def sun_sentence() -> str:
    """The Sun's static difference across the baseline and its tidal
    differential from Earth, each against the noise or the floor.

    The page says the floor stays above the static signal, so a static signal
    at or above the floor is refused.
    """
    static = gradient(GM_SUN, AU)
    tidal = tide(GM_SUN, AU)
    if static >= FLOOR:
        raise ValueError(f"the static solar signal {static!r} reaches the floor")
    return (
        "Held static at one astronomical unit, the full solar gradient would give "
        "a fractional frequency difference across the baseline of "
        f"{_scientific(static)}: {_duration(_sitting_seconds(static))} of "
        "averaging would bring it level with the statistical noise alone, but it "
        f"sits about {_two_figures(FLOOR / static)} times beneath the assumed "
        "systematic floor. From a chair on Earth, the tidal differential at its "
        f"most favorable alignment is {_scientific(tidal)}, "
        f"{_more_than(static / tidal)} times smaller again and "
        f"{_more_than(FLOOR / tidal)} times beneath the floor."
    )


def jupiter_sentence() -> str:
    """Jupiter's tidal differential from Earth, and the difference across the
    baseline of a head held static at ``JUPITER_HOVER_M``.

    The page says the hovering head clears the floor, so a hover signal at or
    below the floor is refused.
    """
    tidal = tide(GM_JUP, JUPITER_FROM_EARTH)
    hover = gradient(GM_JUP, JUPITER_HOVER_M)
    if hover <= FLOOR:
        raise ValueError(f"the hovering signal {hover!r} does not clear the floor")
    return (
        "From a chair on Earth, Jupiter’s tidal differential is "
        f"{_scientific(tidal)}, {_more_than(FLOOR / tidal)} times beneath the "
        f"floor. Held static {JUPITER_HOVER_M / 1e3:,.0f} km from Jupiter’s "
        "center, the head would see a fractional frequency difference across the "
        f"baseline of {_scientific(hover)}, {_about(hover / FLOOR)} times the "
        f"floor and about {hover / earth_signal():.1f} times what Earth gives it "
        f"from a chair, and {_duration(_sitting_seconds(hover))} of averaging "
        "would bring it level with the statistical noise."
    )


def horizon_sentence() -> str:
    """The range at which the static solar gradient meets the floor, how much
    weaker the curvature term is there, and the curvature term at the Sun's
    surface, the closest an exterior head can come.

    The curvature term is the gradient times baseline over range, an
    order-of-magnitude scaling of the exterior point-mass field, so it is
    evaluated no closer than ``R_SUN``. The page says it stays beneath the
    floor even there, so a surface value at or above the floor is refused.
    """
    horizon = math.sqrt(GM_SUN * BASELINE / (FLOOR * C2))
    surface = solar_surface_curvature()
    if surface >= FLOOR:
        raise ValueError(f"the curvature term {surface!r} reaches the floor")
    return (
        "Setting the static solar gradient against the "
        f"{_power_of_ten(FLOOR)} floor gives the head a detection horizon of about "
        f"{horizon / AU:.2f} AU for a Sun-sized mass, and the Sun sits "
        f"{_about(AU / horizon)} times beyond it. At the horizon, where the "
        "leading signal only just reaches the floor, the curvature term that "
        "separates mass from distance is weaker by a further factor of range over "
        f"baseline, {_more_than(horizon / BASELINE)}. Even at the Sun’s surface, "
        f"{R_SUN / 1e3:,.0f} km from its center, that term is only "
        f"{_scientific(surface)}, {_more_than(FLOOR / surface)} times beneath the "
        "floor."
    )


def solar_surface_curvature() -> float:
    """The curvature term across the baseline at the Sun's surface: the
    static gradient there times baseline over range, GM·L²/(R³c²)."""
    return gradient(GM_SUN, R_SUN) * BASELINE / R_SUN


def _sitting_seconds(signal: float) -> float:
    """Seconds of averaging before the instability falls to ``signal``."""
    return (SIGMA0 / signal) ** 2


def _word(number: int) -> str:
    """``number`` as a word, from zero to twenty."""
    if not 0 <= number < len(_WORDS):
        raise ValueError(f"{number} has no number word here")
    return _WORDS[number]


def _about(value: float) -> str:
    """``value`` rounded to a whole number, in words: 10.9 is "about eleven"."""
    return f"about {_word(round(value))}"


def _superscript(exponent: int) -> str:
    return str(exponent).translate(_SUPERSCRIPTS)


def _scientific(value: float) -> str:
    """``value`` to two significant figures: ``1.1 × 10⁻¹⁹``."""
    mantissa, _, exponent = f"{value:.1e}".partition("e")
    return f"{mantissa} × 10{_superscript(int(exponent))}"


def _power_of_ten(value: float) -> str:
    """An exact power of ten, ``10⁻¹⁸``; anything else is refused."""
    exponent = round(math.log10(value))
    if not math.isclose(value, 10.0**exponent, rel_tol=1e-12):
        raise ValueError(f"{value!r} is not a power of ten")
    return f"10{_superscript(exponent)}"


def _two_figures(value: float) -> str:
    """``value`` rounded to two significant figures: 151.6 is "150"."""
    return f"{float(f'{value:.2g}'):g}"


def _more_than(ratio: float) -> str:
    """The power of ten at or below ``ratio``, from ``floor(log10)``, in words:
    1.78 × 10⁶ is "more than a million"."""
    exponent = math.floor(math.log10(ratio))
    if not 1 <= exponent < 3 * len(_LARGE):
        raise ValueError(f"{ratio!r} is outside the named powers of ten")
    group, lead = divmod(exponent, 3)
    return " ".join(("more than", _LEADS[lead], _LARGE[group])).rstrip()


def _duration(seconds: float) -> str:
    """An averaging time, "about 13 minutes", in the first unit of seconds,
    minutes, hours and days that keeps it under two of the next unit (120 s,
    120 minutes, 48 hours, 730 days), else in years: so 84 s stays "about 84
    seconds", not "about 1 minute"."""
    for label, unit, limit in (
        ("seconds", 1.0, 120.0),
        ("minutes", 60.0, 120.0),
        ("hours", 3600.0, 48.0),
        ("days", 86400.0, 730.0),
    ):
        if seconds / unit < limit:
            return f"about {round(seconds / unit)} {label}"
    years = seconds / SECONDS_PER_YEAR
    if years >= 1e4:
        raise ValueError(f"{seconds!r} s is too long to state in years")
    return f"about {round(years)} years"

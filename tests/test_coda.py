"""The coda's table and sentences, each built here from the module's values.

The expected strings do their own arithmetic and formatting on the module's
constants, with their own number words, so a changed constant changes both
sides and a changed helper changes one. The constants themselves are pinned
by ``test_the_constants_are_the_values_the_page_assumes``.
"""

import math

import pytest

from clocks import _coda
from clocks._coda import (
    AU,
    BASELINE,
    C2,
    FLOOR,
    G_SURFACE,
    GM_JUP,
    GM_SUN,
    MILLIMETRE,
    SIGMA0,
    assumptions_sentence,
    coda_rows,
    coda_table,
    earth_sentence,
    gradient,
    horizon_sentence,
    jupiter_sentence,
    sun_sentence,
    tide,
)

WORDS = {1: "one", 3: "three", 4: "four", 9: "nine", 11: "eleven", 12: "twelve"}
WORDS |= {14: "fourteen"}
SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def scientific(value: float) -> str:
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa} × 10{str(int(exponent)).translate(SUPERSCRIPT)}"


def seconds_to_level(signal: float) -> float:
    return (SIGMA0 / signal) ** 2


def test_the_constants_are_the_values_the_page_assumes() -> None:
    assert (_coda.C2, _coda.BASELINE, _coda.SIGMA0, _coda.FLOOR) == (
        8.987551787e16,
        0.1,
        1e-16,
        1e-18,
    )
    assert (_coda.GM_SUN, _coda.GM_JUP) == (1.327124e20, 1.266865e17)
    assert (_coda.AU, _coda.R_EARTH, _coda.G_SURFACE) == (
        1.495979e11,
        6.371e6,
        9.80665,
    )
    assert _coda.JUPITER_FROM_EARTH == 4.2 * 1.495979e11
    assert _coda.JUPITER_HOVER_M == 1.0e8
    assert (_coda.MILLIMETRE, _coda.TARGET_SNR) == (1e-3, 3)
    assert _coda.R_SUN == 6.957e8


def test_coda_rows_are_each_sources_signal() -> None:
    assert coda_rows() == [
        ("Earth, from a chair", G_SURFACE * BASELINE / C2),
        ("Sun, hovering static at 1 AU", gradient(GM_SUN, AU)),
        ("Sun, from a chair on Earth", tide(GM_SUN, AU)),
        ("Jupiter, from a chair on Earth", tide(GM_JUP, 4.2 * AU)),
        ("Jupiter, hovering 100,000 km from center", gradient(GM_JUP, 1.0e8)),
    ]


def test_gradient_and_tide_are_the_static_and_tidal_differentials() -> None:
    assert gradient(GM_SUN, AU) == GM_SUN * BASELINE / (AU**2 * C2)
    assert tide(GM_SUN, AU) == 2 * GM_SUN * 6.371e6 * BASELINE / (AU**3 * C2)


def test_coda_table_is_the_markdown_table() -> None:
    assert coda_table() == "\n".join(
        [
            "| Source | Differential signal | Sitting time (statistical) "
            "| vs systematic floor |",
            "|---|---|---|---|",
            "| Earth, from a chair | 1.1e-17 | 84 seconds | 11× above |",
            "| Sun, hovering static at 1 AU | 6.6e-21 | 7 years | 152× below |",
            "| Sun, from a chair on Earth | 5.6e-25 | $10^{9}$ years "
            "| $10^{6}$× below |",
            "| Jupiter, from a chair on Earth | 7.2e-30 | $10^{19}$ years "
            "| $10^{11}$× below |",
            "| Jupiter, hovering 100,000 km from center | 1.4e-17 | 50 seconds "
            "| 14× above |",
        ]
    )


def test_assumptions_sentence() -> None:
    assert assumptions_sentence() == (
        f"Give the head a {round(100 * BASELINE)} cm clock baseline, and assume "
        "that comparing two of her clocks has a fractional-frequency instability "
        f"near 10{str(round(math.log10(SIGMA0))).translate(SUPERSCRIPT)}/√τ and a "
        "systematic floor around "
        f"10{str(round(math.log10(FLOOR))).translate(SUPERSCRIPT)}."
    )


def test_earth_sentence() -> None:
    signal = G_SURFACE * BASELINE / C2
    tau = seconds_to_level(signal)
    assert round(signal / FLOOR) == 11  # measured: 10.9
    assert (round(tau), round(9 * tau / 60)) == (84, 13)  # 84.0 s, 12.6 min
    assert earth_sentence() == (
        "Earth clears the assumed systematic floor by a factor of about "
        f"{WORDS[round(signal / FLOOR)]}: the fractional frequency difference "
        f"across her {round(100 * BASELINE)} cm baseline is {scientific(signal)}. "
        "Averaging brings it level with her clocks’ statistical noise, a "
        f"signal-to-noise ratio of one, in about {round(tau)} seconds, the table’s "
        f"sitting time; a ratio of {WORDS[3]} takes {WORDS[9]} times longer, about "
        f"{round(9 * tau / 60)} minutes. The same gravity predicts a fractional "
        "frequency gradient, g/c², of about "
        f"{scientific(G_SURFACE * MILLIMETRE / C2)} per millimeter."
    )


def test_earth_sentence_states_the_predicted_millimetre_gradient() -> None:
    assert scientific(G_SURFACE * MILLIMETRE / C2) == "1.1 × 10⁻¹⁹"
    assert "g/c², of about 1.1 × 10⁻¹⁹ per millimeter." in earth_sentence()


def test_sun_sentence() -> None:
    static, tidal = gradient(GM_SUN, AU), tide(GM_SUN, AU)
    years = seconds_to_level(static) / 3.156e7
    # measured: 7.28 years; 151.6 below the floor; the tide 1.17e4 times
    # weaker than the static gradient and 1.78e6 times below the floor
    assert round(years) == 7
    assert 150 <= FLOOR / static < 155
    assert math.floor(math.log10(static / tidal)) == 4
    assert math.floor(math.log10(FLOOR / tidal)) == 6
    assert sun_sentence() == (
        "Held static at one astronomical unit, the full solar gradient would give a "
        "fractional frequency difference across the baseline of "
        f"{scientific(static)}: about {round(years)} years of averaging "
        "would bring it level with the statistical noise alone, but it sits about "
        "150 times beneath the assumed systematic floor. From a chair on Earth, "
        "the tidal differential at its most favorable alignment is "
        f"{scientific(tidal)}, more than ten thousand times smaller again and "
        "more than a million times beneath the floor."
    )


def _jupiter_text(hover_m: float, hover_label: str) -> str:
    tidal = tide(GM_JUP, 4.2 * AU)
    hover = gradient(GM_JUP, hover_m)
    earth = G_SURFACE * BASELINE / C2
    tau = seconds_to_level(hover)
    duration = (
        f"about {round(tau)} seconds"
        if tau < 120
        else f"about {round(tau / 60)} minutes"
    )
    assert math.floor(math.log10(FLOOR / tidal)) == 11  # measured: 1.38e11
    return (
        f"From a chair on Earth, Jupiter’s tidal differential is {scientific(tidal)}, "
        "more than a hundred billion times beneath the floor. Held static "
        f"{hover_label} from Jupiter’s center, the head would see a fractional "
        f"frequency difference across the baseline of {scientific(hover)}, about "
        f"{WORDS[round(hover / FLOOR)]} times the floor and about "
        f"{hover / earth:.1f} times what Earth gives it from a chair, and "
        f"{duration} of averaging would bring it level with the statistical noise."
    )


def test_jupiter_sentence() -> None:
    assert jupiter_sentence() == _jupiter_text(1.0e8, "100,000 km")


def test_jupiter_follows_its_hover_radius(monkeypatch: pytest.MonkeyPatch) -> None:
    before = jupiter_sentence()
    monkeypatch.setattr(_coda, "JUPITER_HOVER_M", 2.0e8)
    label, signal = coda_rows()[-1]
    assert label == "Jupiter, hovering 200,000 km from center"
    assert signal == gradient(GM_JUP, 2.0e8)
    assert "| Jupiter, hovering 200,000 km from center |" in coda_table()
    assert jupiter_sentence() == _jupiter_text(2.0e8, "200,000 km")
    assert jupiter_sentence() != before


def test_horizon_sentence() -> None:
    horizon = math.sqrt(GM_SUN * BASELINE / (FLOOR * C2))
    surface = GM_SUN * BASELINE**2 / (6.957e8**3 * C2)
    assert round(horizon / AU, 2) == 0.08  # measured: 0.0812
    assert round(AU / horizon) == 12  # measured: 12.3
    # the curvature example sits at the horizon, where range over baseline is
    # 1.2e11; the exterior bound is the Sun's surface, where the term is
    # 4.39e-26, 2.3e7 times beneath the floor
    assert math.floor(math.log10(horizon / BASELINE)) == 11
    # abs=0: the default absolute tolerance, 1e-12, would accept any value
    # near 4e-26, zero included
    assert _coda.solar_surface_curvature() == pytest.approx(surface, rel=1e-12, abs=0)
    assert math.floor(math.log10(FLOOR / surface)) == 7
    assert horizon_sentence() == (
        "Setting the static solar gradient against the "
        f"10{str(round(math.log10(FLOOR))).translate(SUPERSCRIPT)} floor gives the "
        f"head a detection horizon of about {horizon / AU:.2f} AU for a Sun-sized "
        f"mass, and the Sun sits about {WORDS[round(AU / horizon)]} times beyond "
        "it. At the horizon, where the leading signal only just reaches the floor, "
        "the curvature term that separates mass from distance is weaker by a "
        "further factor of range over baseline, more than a hundred billion. Even "
        "at the Sun’s surface, 695,700 km from its center, that term is only "
        f"{scientific(surface)}, more than ten million times beneath the floor."
    )


def test_horizon_sentence_makes_no_claim_inside_the_sun() -> None:
    """The exterior point-mass estimate stops at the Sun's surface: the
    sentence names no distance inside it."""
    text = horizon_sentence()
    assert "within about" not in text
    assert "inside the Sun" not in text


@pytest.mark.parametrize(
    ("name", "value", "sentence", "match"),
    [
        ("FLOOR", 1e-21, "sun_sentence", "reaches the floor"),
        ("JUPITER_HOVER_M", 1.0e9, "jupiter_sentence", "does not clear the floor"),
        ("R_SUN", 1.0e6, "horizon_sentence", "curvature term .* reaches the floor"),
    ],
)
def test_a_coda_claim_the_numbers_no_longer_support_is_refused(
    monkeypatch: pytest.MonkeyPatch, name: str, value: float, sentence: str, match: str
) -> None:
    """The fixed prose around each sentence says the static Sun stays beneath
    the floor, the hovering head clears it, and the curvature term stays
    beneath the floor even at the Sun's surface; a sentence whose numbers say
    otherwise raises."""
    monkeypatch.setattr(_coda, name, value)
    with pytest.raises(ValueError, match=match):
        getattr(_coda, sentence)()


@pytest.mark.parametrize(
    ("ratio", "words"),
    [
        (15.0, "more than ten"),
        (150.0, "more than a hundred"),
        (1.5e3, "more than a thousand"),
        (1.5e4, "more than ten thousand"),
        (1.5e5, "more than a hundred thousand"),
        (1.78e6, "more than a million"),
        (1.38e11, "more than a hundred billion"),
        (1.5e12, "more than a trillion"),
    ],
)
def test_more_than_names_the_power_of_ten_below(ratio: float, words: str) -> None:
    assert _coda._more_than(ratio) == words


@pytest.mark.parametrize("ratio", [0.5, 5.0, 1e15])
def test_more_than_refuses_a_ratio_it_cannot_name(ratio: float) -> None:
    with pytest.raises(ValueError, match="named powers of ten"):
        _coda._more_than(ratio)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (84.0, "about 84 seconds"),
        (756.0, "about 13 minutes"),
        (3.0 * 3600, "about 3 hours"),
        (5.0 * 86400, "about 5 days"),
        (7.28 * 3.156e7, "about 7 years"),
    ],
)
def test_duration_uses_the_largest_fitting_unit(seconds: float, text: str) -> None:
    assert _coda._duration(seconds) == text


def test_number_words_refuse_a_number_they_do_not_name() -> None:
    assert _coda._about(10.9) == "about eleven"
    with pytest.raises(ValueError, match="no number word"):
        _coda._about(21.0)


def test_a_floor_that_is_no_power_of_ten_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_coda, "FLOOR", 2e-18)
    with pytest.raises(ValueError, match="not a power of ten"):
        assumptions_sentence()


@pytest.mark.parametrize(
    "sentence",
    [
        assumptions_sentence,
        earth_sentence,
        sun_sentence,
        jupiter_sentence,
        horizon_sentence,
    ],
)
def test_each_sentence_is_plain_text(sentence) -> None:
    """No TeX, link or emphasis: Quarto escapes inline output, and the page puts
    its markup around the sentence in its own source."""
    text = sentence()
    for markup in ("$", "[", "]", "*", "_", "\\", "'"):
        assert markup not in text, markup

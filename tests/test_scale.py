import pytest

from clocks import _scale
from clocks._scale import GM_EARTH, R_EARTH, C, earth_surface_term, scale_sentence

SENTENCE = (
    "At Earth’s surface, |2Φ/c²| is about 1.4 × 10⁻⁹. This model allows |2Φ| "
    "up to 0.1, a ceiling about 7 × 10⁷ times Earth’s surface value."
)


def test_the_constants_are_the_cited_values() -> None:
    assert (GM_EARTH, R_EARTH, C) == (3.986004418e14, 6.371e6, 299_792_458.0)


def test_earth_surface_term_is_two_gm_over_r_c_squared() -> None:
    independent = 2 * 3.986004418e14 / (6.371e6 * 299_792_458.0**2)
    assert earth_surface_term() == pytest.approx(independent, rel=1e-12, abs=0)
    assert earth_surface_term() == pytest.approx(1.392254917e-9, rel=1e-9, abs=0)


def test_the_ceiling_is_about_seven_times_ten_to_the_seven() -> None:
    assert 0.1 / earth_surface_term() == pytest.approx(7.182592696e7, rel=1e-9)


def test_scale_sentence_is_the_exact_text() -> None:
    assert scale_sentence() == SENTENCE


def test_scale_sentence_refuses_another_surface_exponent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_scale, "R_EARTH", 6.371e4)
    with pytest.raises(ValueError, match="e-07"):
        scale_sentence()


def test_scale_sentence_refuses_another_ceiling_exponent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_scale, "WEAK_FIELD_LIMIT", 1.0)
    with pytest.raises(ValueError, match="e\\+08"):
        scale_sentence()

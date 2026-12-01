"""Compare the toy model's weak-field ceiling with Earth's surface potential."""

from clocks.physics import WEAK_FIELD_LIMIT

GM_EARTH = 3.986004418e14  # m^3 s^-2, the IERS geocentric gravitational constant
R_EARTH = 6.371e6  # m, Earth's mean radius
C = 299_792_458.0  # m/s

_SURFACE_EXPONENT = -9
_CEILING_EXPONENT = 7
_SUPERSCRIPTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def earth_surface_term() -> float:
    """Return |2Φ/c²| at Earth's surface, 2·GM/(R·c²), for a spherical Earth."""
    return 2.0 * GM_EARTH / (R_EARTH * C**2)


def scale_sentence() -> str:
    """Return the page-1 sentence setting the model's ceiling against Earth's.

    The surface term is given to one decimal and the ratio of the ceiling to it
    to one significant figure. The powers of ten are part of the sentence, so a
    value whose power differs is refused rather than written.
    """
    surface = earth_surface_term()
    e = _mantissa(surface, ".1e", _SURFACE_EXPONENT)
    f = _mantissa(WEAK_FIELD_LIMIT / surface, ".0e", _CEILING_EXPONENT)
    return (
        f"At Earth’s surface, |2Φ/c²| is about {e} × "
        f"10{str(_SURFACE_EXPONENT).translate(_SUPERSCRIPTS)}. This model allows "
        f"|2Φ| up to {WEAK_FIELD_LIMIT:g}, a ceiling about {f} × "
        f"10{str(_CEILING_EXPONENT).translate(_SUPERSCRIPTS)} times Earth’s "
        "surface value."
    )


def _mantissa(value: float, spec: str, exponent: int) -> str:
    """Return ``value``'s mantissa in format ``spec``, checking its power of ten."""
    text = format(value, spec)
    mantissa, _, power = text.partition("e")
    if int(power) != exponent:
        raise ValueError(
            f"{value!r} formats as {text}; the sentence assumes the power 10^{exponent}"
        )
    return mantissa

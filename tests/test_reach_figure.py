import math
import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, off_palette, one
from _population_fixtures import MANIFEST, encode, release_document, stratum_passes
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

from clocks import _reach_figure
from clocks._population_study import (
    PopulationStudy,
    load_population_study,
    read_population_study,
    score,
    stratum_summary,
)
from clocks._reach_figure import (
    REACH_SIZE,
    angle_and_distance_error,
    band_errors,
    band_passes_sentence,
    case_errors,
    direction_sentence,
    distance_sentence,
    population_mass_sentence,
    reach_figure,
    reach_verdict_sentence,
)
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES, load_manifest
from clocks._scenarios import ECHO_R_HEAD, build_head_lattice
from clocks._style import THEMES, style
from clocks.types import ClockArray

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@pytest.fixture(scope="module")
def manifest() -> Mapping[str, object]:
    return load_manifest(ASSETS / "echolocation_population_manifest.json")


@pytest.fixture(scope="module")
def release(manifest: Mapping[str, object]) -> PopulationStudy:
    return read_population_study(
        ASSETS / "echolocation_population_study.json", manifest
    )


def _study_with_mean(index: int, mean: list[float]) -> PopulationStudy:
    document = release_document()
    truth = MANIFEST["cases"][index]
    position, mass, passed = score(
        mean, truth["position"], truth["mass"], document["acceptance"]
    )
    document["cases"][index].update(
        mean=mean,
        position_error=position,
        mass_error=mass,
        passed=passed,
        scenario_passed=passed,
    )
    return load_population_study(encode(document), MANIFEST)


def test_case_errors_by_hand(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    errors = case_errors(release)
    for values in (errors.range_r, errors.direction_deg, errors.distance_error):
        assert values.shape == (384,)
        assert values.dtype == np.float64
    assert errors.stratum.dtype == np.int64
    np.testing.assert_array_equal(errors.range_r, [c.range_r for c in release.cases])
    np.testing.assert_array_equal(
        errors.stratum, [c.stratum_index for c in release.cases]
    )

    for i in (0, 100, 383):
        truth = np.array(manifest["cases"][i]["position"])
        estimate = np.array(release.cases[i].mean[:3])
        true_norm, est_norm = np.linalg.norm(truth), np.linalg.norm(estimate)
        cosine = np.dot(truth, estimate) / (true_norm * est_norm)
        expected_angle = np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))
        expected_distance = abs(est_norm - true_norm) / true_norm
        assert errors.direction_deg[i] == pytest.approx(expected_angle, abs=1e-9)
        np.testing.assert_allclose(
            errors.distance_error[i], expected_distance, rtol=1e-12, atol=0
        )


def test_angle_is_stable_when_parallel() -> None:
    theta = 1e-9
    truth = np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    estimate = np.array([[1.0, 0.0, 0.0], [math.cos(theta), math.sin(theta), 0.0]])
    angles, distances = angle_and_distance_error(truth, estimate)
    assert angles[0] == 0.0
    np.testing.assert_allclose(angles[1], math.degrees(theta), rtol=1e-6, atol=0)
    assert np.all(np.isfinite(angles))
    assert np.all(np.isfinite(distances))


@pytest.mark.parametrize("which", ["truth", "estimate"])
def test_angle_helper_names_the_zero_row(which: str) -> None:
    truth = np.ones((3, 3))
    estimate = truth.copy()
    vectors = truth if which == "truth" else estimate
    vectors[1] = 0.0
    with pytest.raises(ValueError, match=r"\brow 1\b"):
        angle_and_distance_error(truth, estimate)


def test_a_zero_estimate_raises() -> None:
    mass = MANIFEST["cases"][7]["mass"]
    study = _study_with_mean(7, [0.0, 0.0, 0.0, mass + 0.01])
    with pytest.raises(ValueError, match=study.cases[7].case_id):
        case_errors(study)


def test_no_release_case_has_a_zero_estimate(release: PopulationStudy) -> None:
    estimates = [c.mean[:3] for c in release.cases]
    assert np.linalg.norm(estimates, axis=1).min() > 3


def test_band_errors(release: PopulationStudy) -> None:
    errors = case_errors(release)
    bands = band_errors(release)
    assert len(bands) == 6
    for i, (band, summary) in enumerate(
        zip(bands, stratum_summary(release), strict=True)
    ):
        assert (band.lower, band.upper, band.n, band.successes) == (
            summary.lower,
            summary.upper,
            summary.n,
            summary.successes,
        )
        members = errors.stratum == i
        for actual, values in (
            (band.direction, errors.direction_deg),
            (band.distance, errors.distance_error),
        ):
            np.testing.assert_allclose(
                actual, np.percentile(values[members], [25, 50, 75]), rtol=1e-12, atol=0
            )


def test_band_passes_sentence(release: PopulationStudy) -> None:
    bands = band_errors(release)
    *first, last = counts = [b.successes for b in bands]
    listing = ", ".join(map(str, first)) + f" and {last}"
    acceptance = release.header["acceptance"]
    p, m = acceptance["position_error_max"], acceptance["mass_error_max"]
    actual = band_passes_sentence(release)
    assert actual == (
        f"Nearest band first, {listing} of the {bands[0].n} cases in each band "
        f"passed, where passing means a straight-line position error of at most {p:g} "
        f"in model units (one clock spacing, about {p / ECHO_R_HEAD:.2f} head "
        f"circumradii) and a mass error of at most {m:g}."
    )
    assert counts == [64, 58, 33, 17, 2, 0]
    assert {b.n for b in bands} == {64}
    assert (
        "at most 1 in model units (one clock spacing, about 0.58 head circumradii)"
        in actual
    )
    assert actual.endswith("and a mass error of at most 0.04.")


def test_direction_sentence(release: PopulationStudy) -> None:
    bands = [b.direction for b in band_errors(release)]
    clauses = [f"{mid:.1f}° ({lo:.1f}–{hi:.1f}°)" for lo, mid, hi in bands]
    actual = direction_sentence(release)
    assert actual == (
        "Median angle between the estimated and true directions, nearest band first, "
        "with the middle half of cases in brackets: " + "; ".join(clauses) + "."
    )
    body = actual.partition(": ")[2].removesuffix(".").split("; ")
    assert len(body) == 6
    assert [clause.split()[0] for clause in body] == [
        "0.5°",
        "0.9°",
        "1.5°",
        "2.3°",
        "4.3°",
        "6.7°",
    ]
    assert body[-1] == "6.7° (4.7–11.7°)"


def test_distance_sentence(release: PopulationStudy) -> None:
    bands = [b.distance for b in band_errors(release)]
    clauses = [
        f"{100 * mid:.0f}% ({100 * lo:.0f}–{100 * hi:.0f}%)" for lo, mid, hi in bands
    ]
    actual = distance_sentence(release)
    assert actual == (
        "Median error in the estimated distance, as a share of the true distance, "
        "nearest band first, with the middle half of cases in brackets: "
        + "; ".join(clauses)
        + "."
    )
    body = actual.partition(": ")[2].removesuffix(".").split("; ")
    assert len(body) == 6
    assert [clause.split()[0] for clause in body] == [
        "2%",
        "4%",
        "16%",
        "23%",
        "44%",
        "28%",
    ]


def test_reach_verdict_sentence(release: PopulationStudy) -> None:
    bands = band_errors(release)
    farthest = [b for b in bands if b.successes / b.n > 0.5][-1]
    largest = max(b.direction[1] for b in bands)
    actual = reach_verdict_sentence(release)
    assert actual == (
        "In this sample, the farthest band in which most cases passed was "
        f"{farthest.lower:.2f} to {farthest.upper:.2f} head circumradii, where "
        f"{farthest.successes} of {farthest.n} passed, and the largest median "
        f"direction error in any band was {largest:.1f}°."
    )
    assert "3.17 to 4.00 head circumradii, where 33 of 64 passed" in actual
    assert actual.endswith("was 6.7°.")


def test_population_mass_sentence(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    acceptance = release.header["acceptance"]
    p, m = acceptance["position_error_max"], acceptance["mass_error_max"]
    lo, hi = manifest["population"]["mass"]["bounds"]
    k = sum(c.mass_error > m for c in release.cases)
    actual = population_mass_sentence(release, manifest)
    assert actual == (
        f"In the population study, a fixed guess of {(lo + hi) / 2:.2f}, halfway "
        f"between the population’s mass bounds of {lo:.2f} and {hi:.2f}, would pass "
        f"the mass check for every mass between them. The check rejected {k} of the "
        f"{len(release.cases)} estimates, but every case that placed the mass within "
        f"{p:g} model unit{'' if p == 1 else 's'} of its true position also passed "
        "on mass, so in this "
        "study a case passed exactly when it passed on position."
    )
    assert (
        "fixed guess of 0.05, halfway between the population’s mass bounds "
        "of 0.02 and 0.08" in actual
    )
    assert "rejected 106 of the 384 estimates" in actual
    assert "within 1 model unit of its true position also passed" in actual
    assert all(c.mass_error <= m for c in release.cases if c.position_error <= p)


def test_verdict_needs_a_strict_majority() -> None:
    def study_with_counts(counts: tuple[int, ...]) -> PopulationStudy:
        return load_population_study(
            encode(release_document(stratum_passes(counts))), MANIFEST
        )

    study = study_with_counts((64, 32, 0, 0, 0, 0))
    first = stratum_summary(study)[0]
    assert (
        f"was {first.lower:.2f} to {first.upper:.2f} head circumradii, "
        "where 64 of 64 passed,"
    ) in reach_verdict_sentence(study)
    with pytest.raises(
        ValueError,
        match=(
            "no range band has a majority of cases passing: 32 of 64, 32 of 64, "
            "0 of 64, 0 of 64, 0 of 64, 0 of 64 passed"
        ),
    ):
        reach_verdict_sentence(study_with_counts((32, 32, 0, 0, 0, 0)))


def test_population_mass_sentence_raises_when_false(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    population = manifest["population"]
    wide = {
        **manifest,
        "population": {
            **population,
            "mass": {**population["mass"], "bounds": (0.02, 0.12)},
        },
    }
    guess = (0.02 + 0.12) / 2
    with pytest.raises(
        ValueError,
        match=re.escape(
            f"the midpoint mass guess {guess!r} fails at a population bound: it is "
            "more than the mass tolerance 0.04 from one of 0.02 and 0.12"
        ),
    ):
        population_mass_sentence(release, wide)


def test_population_mass_sentence_counts_the_position_threshold_as_passing() -> None:
    """A case exactly on the position threshold passes on position, as the
    scorer's inclusive rule has it; failing on mass, it is the counterexample
    the sentence refuses, and the message gives both errors and tolerances."""
    truth = MANIFEST["cases"][7]
    x, y, z = truth["position"]
    study = _study_with_mean(7, [x + 1.0, y, z, truth["mass"] + 0.05])
    case = study.cases[7]
    assert case.position_error == 1.0  # exactly the tolerance
    assert study.header["acceptance"]["position_error_max"] == 1.0
    assert case.mass_error > study.header["acceptance"]["mass_error_max"] == 0.04
    with pytest.raises(
        ValueError,
        match=(
            rf"case {re.escape(truth['case_id'])} passed on position \(error 1\.0, "
            rf"tolerance 1\.0\) but failed on mass \(error {case.mass_error!r}, "
            r"tolerance 0\.04\)"
        ),
    ):
        population_mass_sentence(study, MANIFEST)


def test_band_passes_needs_equal_bands(release: PopulationStudy) -> None:
    unequal = replace(release, cases=release.cases[1:])
    sizes = [band.n for band in stratum_summary(unequal)]
    assert len(set(sizes)) == 2
    with pytest.raises(
        ValueError,
        match=re.escape(f"the range bands must all have the same size, not {sizes}"),
    ):
        band_passes_sentence(unequal)


def test_band_passes_needs_one_clock_spacing(release: PopulationStudy) -> None:
    acceptance = {**release.header["acceptance"], "position_error_max": 2.0}
    other = replace(release, header={**release.header, "acceptance": acceptance})
    with pytest.raises(
        ValueError,
        match=r"tolerance, 2\.0, must be one clock spacing, 1\.0$",
    ):
        band_passes_sentence(other)


def test_one_clock_spacing_is_the_head_lattices(
    release: PopulationStudy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "One clock spacing" is measured on the head lattice, not assumed to be
    1: with a lattice twice as wide, the release's tolerance of 1 is no longer
    one spacing, and a tolerance of 2 is."""
    assert _reach_figure.clock_spacing() == 1.0
    assert release.header["acceptance"]["position_error_max"] == 1.0

    def wide_lattice() -> ClockArray:
        lattice = build_head_lattice()
        return ClockArray(positions=2.0 * lattice.positions, track_offset=0.0)

    monkeypatch.setattr(_reach_figure, "build_head_lattice", wide_lattice)
    assert _reach_figure.clock_spacing() == 2.0
    with pytest.raises(
        ValueError, match=r"tolerance, 1\.0, must be one clock spacing, 2\.0$"
    ):
        band_passes_sentence(release)
    acceptance = {**release.header["acceptance"], "position_error_max": 2.0}
    other = replace(release, header={**release.header, "acceptance": acceptance})
    assert "at most 2 in model units (one clock spacing," in band_passes_sentence(other)


@pytest.mark.parametrize("theme", THEMES)
def test_reach_figure_draws_every_case_and_band(
    release: PopulationStudy, theme: str
) -> None:
    errors, bands = case_errors(release), band_errors(release)
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    with style(theme) as colors:
        fig = reach_figure(release, colors)
        try:
            assert tuple(fig.get_size_inches()) == REACH_SIZE == (7.5, 5.4)
            direction, distance = fig.axes
            assert direction.get_shared_x_axes().joined(direction, distance)
            assert direction.get_ylabel() == "direction error (degrees)"
            assert distance.get_ylabel() == "distance error (fraction of true distance)"
            assert distance.get_xlabel() == "range (head circumradii)"
            fig.canvas.draw()
            assert off_palette(fig, colors) == set()

            for ax, name, values in (
                (direction, "direction", errors.direction_deg),
                (distance, "distance", errors.distance_error),
            ):
                assert ax.get_xscale() == "log"
                assert ax.get_xlim() == (edges[0], edges[-1])
                np.testing.assert_array_equal(ax.get_xticks(), edges)
                rules = [line for line in ax.lines if line.get_color() == colors.grid]
                np.testing.assert_array_equal(
                    [line.get_xdata() for line in rules],
                    np.repeat(np.array(edges)[:, None], 2, axis=1),
                )

                dots = one(ax, f"{name}-cases")
                assert isinstance(dots, PathCollection)
                assert_shown(dots, "scatter")
                np.testing.assert_array_equal(
                    dots.get_facecolors()[0, :3], to_rgba(colors.belief)[:3]
                )
                offsets = dots.get_offsets()
                np.testing.assert_allclose(
                    offsets,
                    np.column_stack((errors.range_r, values)),
                    rtol=1e-12,
                    atol=0,
                )
                for axis_values, (lo, hi) in zip(
                    offsets.T, (ax.get_xlim(), ax.get_ylim()), strict=True
                ):
                    assert lo < axis_values.min() <= axis_values.max() < hi

                for i, band in enumerate(bands):
                    middle = math.sqrt(band.lower * band.upper)
                    lo, median, hi = getattr(band, name)
                    mark = one(ax, f"{name}-median-{i}")
                    assert isinstance(mark, Line2D)
                    assert_shown(mark, "marks")
                    assert mark.get_color() == colors.ink
                    np.testing.assert_allclose(
                        mark.get_xydata(), [[middle, median]], rtol=1e-12, atol=0
                    )
                    iqr = one(ax, f"{name}-iqr-{i}")
                    assert isinstance(iqr, LineCollection)
                    assert_shown(iqr, "segments")
                    np.testing.assert_allclose(
                        iqr.get_segments(),
                        [[[middle, lo], [middle, hi]]],
                        rtol=1e-12,
                        atol=0,
                    )
        finally:
            plt.close(fig)


@pytest.mark.parametrize(
    ("length", "text"),
    [(1.0, "1 model unit"), (0.5, "0.5 model units"), (2.0, "2 model units")],
)
def test_model_units_is_singular_only_for_one(length: float, text: str) -> None:
    from clocks._reach_figure import _model_units

    assert _model_units(length) == text
